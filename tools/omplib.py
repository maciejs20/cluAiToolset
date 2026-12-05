"""omplib: read, change, check, pack and compare Grenton Object Manager project packages (.omp).

An .omp file is a zip archive. The project model is system.xml, an XStream serialisation: every object is written in
full once (element with id="N") and referenced elsewhere (reference="N"); OM objects also carry a numeric <id>.
Changes are made as text edits that keep the rest of the file byte for byte, then the result is parsed again.
Only the edits this module implements are supported: add a script, add a user feature, change one property value,
replace the commands of one object event, set a controller's send flag.
Everything else (new modules, objects, events) is done by the operator in Object Manager.

Every edit reports the character ranges it changed and write_model refuses a system.xml that differs from the file on
disk (line by line) anywhere else.

Public functions: unpack, pack, read_model, write_model, element_span, controllers, controller, next_ids,
script_names, add_script, add_feature, persistence_supported,
set_property, set_event_commands, mark_dirty, is_dirty, object_controller,
check_project, check_edit_spans, summarize, diff_summaries. Errors are raised as OmpError with an English message.
"""
import collections
import difflib
import os
import re
from pathlib import Path
import shutil
import zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, unescape

BOM = b'\xef\xbb\xbf'                # UTF-8 byte order mark, kept when present
GATE_HW_TYPES = {'00000012'}         # hardwareType of the Gate family (HTTP, Alarm, Modbus) in system.xml
MAIN_HW_TYPES = {'00000013'}         # hardwareType of the main CLU (Z-Wave) controller
# user feature types offered by OM's user-feature window (from OM code); real projects hold NUMBER and STRING
FEATURE_TYPES = {'NUMBER', 'STRING', 'BOOLEAN', 'OTHER'}
PARAM_TYPES = {'NUMBER', 'STRING'}    # script parameter types this tool writes
NAME_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')
FEATURE_NAME_MAX = 100        # OM refuses longer user feature names (from OM code)
PERSIST_STRING_MAX = 1000     # OM refuses a longer initial value of a persistent STRING feature (from OM code)
PERSIST_MIN_API = 0x1FF       # OM writes storage code only for hardware type 0x13 from this interface version on
NUMBER_VALUE_RE = re.compile(r'^[0-9.-]+$')  # characters OM accepts in a NUMBER initial value (from OM code)
# Names on Object Manager's reserved-word list (compared without regard to case; OM refuses them for every name it
# gives, never in script text; the toolset refuses them for names it creates and oml_lint warns about them in script
# text: design decision, op. 2026-11-30) plus globals of the generated code and of the firmware run time (tool
# decision): a user feature or script with such a name would overwrite them.
OM_RESERVED = {
    'and', 'break', 'do', 'else', 'elseif', 'end', 'false', 'for', 'function', 'if', 'in', 'local', 'nil', 'not', 'or',
    'repeat', 'return', 'then', 'true', 'until', 'while', '_g', '_version', 'arg', 'assert', 'collectgarbage',
    'coroutine', 'debug', 'error', 'getmetatable', 'io', 'ipairs', 'jit', 'load', 'loadfile', 'math', 'module', 'next',
    'os', 'package', 'pairs', 'pcall', 'print', 'rawequal', 'rawget', 'rawset', 'require', 'select', 'setmetatable',
    'string', 'table', 'tonumber', 'tostring', 'type', 'unpack', 'xpcall', 'boolean', 'number', 'thread', 'userdata',
    'toboolean', 'setvar', 'getvar', 'oninit', 'sto99999', '_type', 'goto', 'discovered clu', 'object manager',
    'visual builder', 'mygrenton', 'this', 'log', 'value', 'scripts', 'applications', 'skrypty', 'aplikacje',
}
GENERATED_GLOBALS = {
    't', 'clu', 'json', 'system', 'object', 'gate', 'checkalive', 'loginfo', 'logwarning', 'logerror', 'logdebug',
    'utf8', 'bit32', '_fresk', 'loadstring', 'dofile', 'rawlen',
}
RESERVED = OM_RESERVED | GENERATED_GLOBALS


class OmpError(Exception):
    """Raised for every refused or impossible operation; the message says what to fix."""


# ---------------------------------------------------------------- archive

def unpack(omp_path, dest):
    """Extracts omp_path into the empty or missing directory dest; refuses paths leaving dest."""
    if os.path.exists(dest) and os.listdir(dest):
        raise OmpError(f'destination not empty: {dest}')
    os.makedirs(dest, exist_ok=True)
    root = os.path.realpath(dest)
    with zipfile.ZipFile(omp_path) as z:
        for info in z.infolist():
            target = os.path.realpath(os.path.join(dest, info.filename))
            if not target.startswith(root + os.sep) and target != root:
                raise OmpError(f'unsafe path in archive: {info.filename}')
        z.extractall(dest)


def pack(base_omp, workdir, out_omp, allow_remove=False, moves=None):
    """Writes out_omp with the entry order and compression of base_omp and the content of workdir.
    moves: {old: new} of entries that were moved: folder prefixes ending in '/' (a renamed controller's script
    folder) or whole entry names (renamed script files); a moved entry keeps its place in the order under its new
    name.

    New files in workdir are appended. An entry missing in workdir is an error unless allow_remove is true. The package
    is written to <out_omp>.partial and renamed only when complete; nothing is left behind on failure. Returns a dict
    with lists 'changed', 'added', 'removed'. Refuses to overwrite an existing out_omp.
    """
    if os.path.exists(out_omp):
        raise OmpError(f'refusing to overwrite {out_omp}')
    if not os.path.isfile(os.path.join(workdir, 'system.xml')):
        raise OmpError(f'no system.xml in {workdir}')
    partial = out_omp + '.partial'
    try:
        result = _pack_to(base_omp, workdir, partial, moves or {})
        if result['removed'] and not allow_remove:
            raise OmpError(f'package would drop entries: {result["removed"]}')
        os.replace(partial, out_omp)
    finally:
        if os.path.exists(partial):
            os.remove(partial)
    return result


def _moved(name, moves):
    """name moved by the first matching entry of moves: a key ending in '/' is a folder prefix, any other key a
    whole entry name (a renamed script file)."""
    for old, new in moves.items():
        if name == old or (old.endswith('/') and name.startswith(old)):
            return new + name[len(old):]
    return name


def _pack_to(base_omp, workdir, out_path, moves):
    """Writes the package to out_path (see pack); returns the changed/added/removed lists."""
    result = {'changed': [], 'added': [], 'removed': []}
    seen = set()
    with zipfile.ZipFile(base_omp) as zin, zipfile.ZipFile(out_path, 'w') as zout:
        for info in zin.infolist():
            name = _moved(info.filename, moves)
            src = info
            if name != info.filename:
                info = _renamed_info(info, name)
            seen.add(name.rstrip('/'))
            if info.is_dir():
                zout.writestr(info, b'')
                continue
            path = os.path.join(workdir, name)
            if not os.path.exists(path):
                result['removed'].append(name)
                continue
            data = Path(path).read_bytes()
            if data != zin.read(src):
                result['changed'].append(name)
                zout.writestr(_new_info(name), data)
            else:
                zout.writestr(info, data)
        for rel in _walk_files(workdir):
            if rel not in seen:
                result['added'].append(rel)
                zout.writestr(_new_info(rel), Path(os.path.join(workdir, rel)).read_bytes())
    return result


def _renamed_info(info, name):
    """Copy of ZipInfo info under name (date, compression and attributes kept); the caller reads the base entry with
    the original ZipInfo."""
    new = zipfile.ZipInfo(name, info.date_time)
    new.compress_type = info.compress_type
    new.external_attr = info.external_attr
    new.create_system = info.create_system
    return new


def _new_info(name):
    """ZipInfo for a changed or new entry: deflated, current time, rw-r--r--."""
    import time
    info = zipfile.ZipInfo(name, time.localtime()[:6])
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    return info


def _walk_files(root):
    """Sorted relative paths (with '/') of all files below root."""
    out = []
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            out.append(os.path.relpath(os.path.join(dirpath, f), root).replace(os.sep, '/'))
    return sorted(out)


# ---------------------------------------------------------------- model reading

def read_model(project_dir):
    """Returns the text of <project_dir>/system.xml exactly as stored (line ends kept, a UTF-8 BOM removed)."""
    with open(os.path.join(project_dir, 'system.xml'), encoding='utf-8-sig', newline='') as f:
        return f.read()


def _has_bom(project_dir):
    """True when system.xml starts with a UTF-8 byte order mark."""
    with open(os.path.join(project_dir, 'system.xml'), 'rb') as f:
        return f.read(3) == BOM


def _outside(text, ranges):
    """text with the (start, end) ranges cut out, in range order (ranges sorted, not overlapping)."""
    parts, pos = [], 0
    for start, end in ranges:
        parts.append(text[pos:start])
        pos = end
    parts.append(text[pos:])
    return ''.join(parts)


def check_edit_spans(old, new, edits):
    """Fails unless old and new are identical outside the edits. An edit is (old_start, old_end, new_start,
    new_end): the character range of old that was replaced and the range of new that replaced it (an insertion has
    old_start == old_end). The error lists the changed lines outside the edits (line difference, difflib)."""
    edits = sorted(edits)
    before = _outside(old, [(e[0], e[1]) for e in edits])
    after = _outside(new, [(e[2], e[3]) for e in edits])
    if before == after:
        return
    diff = [d[1:].strip()[:100] for d in difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm='', n=0)
            if d[:1] in '+-' and d[:3] not in ('+++', '---')]
    raise OmpError(f'edit changed system.xml outside the parts it reports ({len(diff)} changed lines): {diff[:6]}')


def _compose_edits(first, second):
    """Edits of two successive text changes (second is in the coordinates of the text after first) as one list in
    (original text, final text) coordinates."""
    d1 = (first[3] - first[2]) - (first[1] - first[0])
    d2 = (second[3] - second[2]) - (second[1] - second[0])
    if second[0] >= first[3]:
        return [first, (second[0] - d1, second[1] - d1, second[2], second[3])]
    return [(first[0], first[1], first[2] + d2, first[3] + d2), second]


def write_model(project_dir, text, edits):
    """Writes system.xml after checking that it still parses and that it differs from the file on disk only inside
    edits, the (old_start, old_end, new_start, new_end) ranges the calling edit replaced (see check_edit_spans)."""
    try:
        ET.fromstring(text)
    except ET.ParseError as e:
        raise OmpError(f'edit produced invalid XML: {e}')
    check_edit_spans(read_model(project_dir), text, edits)
    if '\r\n' in text:
        text = re.sub(r'(?<!\r)\n', '\r\n', text)
    encoding = 'utf-8-sig' if _has_bom(project_dir) else 'utf-8'
    with open(os.path.join(project_dir, 'system.xml'), 'w', encoding=encoding, newline='') as f:
        f.write(text)


def element_span(text, start, tag):
    """End offset of the element <tag ...> opened at offset start (handles nesting and self-closing tags)."""
    tok = re.compile(r'<(/?)' + tag + r'\b[^>]*?(/?)>')
    depth = 0
    for m in tok.finditer(text, start):
        closing, selfclose = m.group(1), m.group(2)
        if closing:
            depth -= 1
        elif not selfclose:
            depth += 1
        elif depth == 0:
            return m.end()
        if depth == 0:
            return m.end()
    raise OmpError(f'unterminated <{tag}> at offset {start}')


def _own_child_span(text, start, end, tag):
    """(open_start, open_end, close_start) of the first <tag id=...> inside [start, end) that is not inside a
    nested full <clu id=...> definition; close_start is None for a self-closing element; None when absent."""
    nested = []
    for m in re.finditer(r'<clu id="\d+">', text[start + 1:end]):
        s = start + 1 + m.start()
        nested.append((s, element_span(text, s, 'clu')))
    for m in re.finditer(r'<' + tag + r'(?: class="[^"]*")? id="\d+"(/?)>', text[start:end]):
        pos = start + m.start()
        if any(a <= pos < b for a, b in nested):
            continue
        open_end = start + m.end()
        if m.group(1):
            return pos, open_end, None
        close = text.index('</' + tag + '>', open_end)
        return pos, open_end, close
    return None


def controllers(text):
    """List of controller dicts: name, name_on_clu, hw_type, fw (interface version, hex text, '' when absent),
    kind ('clu', 'gate', 'other'), start, end."""
    out = []
    for m in re.finditer(r'<clu id="\d+">\s*<name>(\w+)</name>', text):
        start = m.start()
        end = element_span(text, start, 'clu')
        body = text[start:end]
        on_clu = re.search(r'<nameOnCLU>(\w+)</nameOnCLU>', body)
        hw = re.search(r'<hardwareType>(\w+)</hardwareType>', body)
        hw_type = hw.group(1) if hw else ''
        fw = re.search(r'<firmwareVersion>(\w+)</firmwareVersion>', body)
        kind = 'gate' if hw_type in GATE_HW_TYPES else ('clu' if hw_type in MAIN_HW_TYPES else 'other')
        out.append({'name': m.group(1), 'name_on_clu': on_clu.group(1) if on_clu else '', 'hw_type': hw_type,
                    'fw': fw.group(1) if fw else '', 'kind': kind, 'start': start, 'end': end})
    return out


def controller_identity(text):
    """List of (name, serial, ip) per controller as Object Manager shows them in CLU discovery: serial is the decimal
    form of the hex <serialNumber> ('' when absent), ip the <ipAddress> text ('' when absent)."""
    out = []
    for c in controllers(text):
        body = text[c['start']:c['end']]
        sn = re.search(r'<serialNumber>([0-9a-fA-F]+)</serialNumber>', body)
        ip = re.search(r'<ipAddress>([^<]*)</ipAddress>', body)
        out.append((c['name'], str(int(sn.group(1), 16)) if sn else '', ip.group(1) if ip else ''))
    return out


def controller(text, name):
    """The controller dict for name, or OmpError listing the known controllers."""
    for c in controllers(text):
        if c['name'] == name:
            return c
    raise OmpError(f'unknown controller {name}; known: {[c["name"] for c in controllers(text)]}')


def next_ids(text):
    """(next free XStream id, next free OM object <id>)."""
    xid = max(int(v) for v in re.findall(r' id="(\d+)"', text)) + 1
    oid = max([int(v) for v in re.findall(r'<id>(\d+)</id>', text)] or [0]) + 1
    return xid, oid


def script_names(text, clu_name):
    """Names of the scripts in the script folder of controller clu_name (tree order)."""
    folder = _script_folder(text, clu_name)
    if folder is None:
        return []
    start, end = folder
    return re.findall(r'<TreeObject id="\d+">\s*<name>(\w+)</name>\s*<parent reference="\d+"/>\s*<children id="\d+"/>'
                      r'\s*<type>SCRIPT</type>', text[start:end])


def script_params(text, clu_name):
    """{script name: [(parameter name, type), ...]} for the scripts in the script folder of controller clu_name
    (the parameters of the model, in declaration order)."""
    folder = _script_folder(text, clu_name)
    if folder is None:
        return {}
    out = {}
    for m in re.finditer(r'<TreeObject id="\d+">\s*<name>(\w+)</name>\s*<parent reference="\d+"/>\s*'
                         r'<children id="\d+"/>\s*<type>SCRIPT</type>.*?<specificObject class="Script"[^>]*>'
                         r'(.*?)</specificObject>', text[folder[0]:folder[1]], re.S):
        out[m.group(1)] = re.findall(r'<ScriptParameter id="\d+">\s*<name>(\w+)</name>.*?<paramType>(\w+)</paramType>',
                                     m.group(2), re.S)
    return out


def _script_folder(text, clu_name):
    """(start, end) of the SCRIPT_CONTAINER TreeObject below the tree node named clu_name, or None."""
    ids = re.findall(r'<TreeObject id="(\d+)">\s*<name>' + re.escape(clu_name) + r'</name>\s*<parent reference="\d+"/>',
                     text)
    for tid in ids:
        pattern = r'<TreeObject id="\d+">\s*<name>[^<]*</name>\s*<parent reference="' + tid + r'"/>'
        for m in re.finditer(pattern, text):
            end = element_span(text, m.start(), 'TreeObject')
            if _own_type(text, m.start(), end) == 'SCRIPT_CONTAINER':
                return m.start(), end
    return None


def _own_type(text, start, end):
    """Value of the <type> element of the TreeObject spanning [start, end), skipping its nested children."""
    m = re.search(r'<children id="\d+"(/?)>', text[start:end])
    if m is None:
        return None
    pos = start + m.end()
    if not m.group(1):
        pos = element_span(text, start + m.start(), 'children')
    t = re.match(r'\s*<type>(\w+)</type>', text[pos:end])
    return t.group(1) if t else None


# ---------------------------------------------------------------- edits

def _check_name(name, what):
    """Refuses names OM rejects or that break generated code (reserved words compared without regard to case)."""
    if not NAME_RE.match(name or '') or set(name) == {'_'}:
        raise OmpError(f'{what} name {name!r} must match ^[A-Za-z_][A-Za-z0-9_]* (ASCII, no spaces or hyphens)')
    if name.lower() in RESERVED:
        raise OmpError(f'{what} name {name!r} is reserved')


def _without_foreign_features(text, clu_name):
    """text with the user feature lists of every controller other than clu_name blanked (same length)."""
    spans = []
    for c in controllers(text):
        span = _own_child_span(text, c['start'], c['end'], 'definedFeaturesList')
        if c['name'] != clu_name and span and span[2] is not None:
            spans.append((span[1], span[2]))
    for start, end in sorted(spans, reverse=True):
        text = text[:start] + ' ' * (end - start) + text[end:]
    return text


def _name_taken(project_dir, text, name, feature_of=None):
    """True when the name, compared without regard to case, is already used by a tree object, script, feature,
    technical name (nameOnCLU, including controller serial names) or a script file of any controller (a second file
    differing only in case would overwrite the first on Windows and macOS). With feature_of (a controller name) the
    name is for a new user feature of that controller: user features of other controllers do not count, because OM
    allows the same feature name on different controllers, each a separate Lua state (confirmed in snapshot,
    op. 2026-11-30). Script parameter names do not count here."""
    low = name.lower()
    if feature_of is not None:
        text = _without_foreign_features(text, feature_of)
    # script parameters are checked per controller by their callers (OM scope)
    text = re.sub(r'(<ScriptParameter id="\d+">\s*)<name>[^<]*</name>', r'\1', text)
    used = re.findall(r'<name>([^<]+)</name>', text) + re.findall(r'<nameOnCLU>([^<]+)</nameOnCLU>', text)
    if any(u.lower() == low for u in used):
        return True
    root = os.path.join(project_dir, 'scripts')
    if os.path.isdir(root):
        for d in os.listdir(root):
            sub = os.path.join(root, d)
            if os.path.isdir(sub) and any(f.lower() in (low + '.lua', low + '.lua.vd') for f in os.listdir(sub)):
                return True
    return False


def _insert_child(text, span, xml, tag):
    """Inserts xml as the last child of the element described by span (from _own_child_span); expands a
    self-closing element. Returns (new text, edit) with edit as in check_edit_spans."""
    open_start, open_end, close = span
    if close is None:
        opened = text[open_start:open_end - 2] + '>'
        indent = _indent_of(text, open_start)
        block = opened + '\n' + xml + indent + '</' + tag + '>'
        return text[:open_start] + block + text[open_end:], (open_start, open_end, open_start, open_start + len(block))
    line_start = text.rfind('\n', 0, close) + 1
    return text[:line_start] + xml + text[line_start:], (line_start, line_start, line_start, line_start + len(xml))


def _indent_of(text, pos):
    """Leading whitespace of the line containing pos."""
    line_start = text.rfind('\n', 0, pos) + 1
    m = re.match(r'[ \t]*', text[line_start:])
    return m.group(0)


def _param_xml(xid, param, indent):
    """XStream ScriptParameter for {'name', 'type', 'default'}; returns (xml, next_xid)."""
    ptype = param.get('type', 'NUMBER')
    if ptype not in PARAM_TYPES:
        raise OmpError(f'parameter type {ptype} not supported (use {sorted(PARAM_TYPES)})')
    default = escape(str(param.get('default', '0' if ptype == 'NUMBER' else 'default')))
    i = indent
    xml = (f'{i}<ScriptParameter id="{xid}">\n{i}  <name>{param["name"]}</name>\n{i}  <value></value>\n'
           f'{i}  <defaultValue>{default}</defaultValue>\n{i}  <extendParamType id="{xid + 1}">\n'
           f'{i}    <paramType>{ptype}</paramType>\n{i}  </extendParamType>\n{i}  <unit></unit>\n'
           f'{i}  <divisor>1.0</divisor>\n{i}  <optional>false</optional>\n{i}</ScriptParameter>\n')
    return xml, xid + 2


def _params_xml(xid, params, indent):
    """XStream <parameters> element with id xid for the parameter list; ids xid+1.. go to the parameters."""
    if not params:
        return f'{indent}<parameters id="{xid}"/>\n'
    body = ''
    nxt = xid + 1
    for p in params:
        pxml, nxt = _param_xml(nxt, p, indent + '  ')
        body += pxml
    return f'{indent}<parameters id="{xid}">\n{body}{indent}</parameters>\n'


def _controller_feature_names(project_dir, text, clu_name):
    """Names of the user features (system.xml) and built-in features (system-gm.json, when it lists the controller)
    of controller clu_name."""
    import interfaces
    c = controller(text, clu_name)
    names = []
    span = _own_child_span(text, c['start'], c['end'], 'definedFeaturesList')
    if span and span[2] is not None:
        names = re.findall(r'<DefinedFeature id="\d+">\s*<name>(\w+)</name>', text[span[1]:span[2]])
    gm = interfaces.controller(interfaces.load(project_dir), clu_name, controller(text, clu_name)['name_on_clu'])
    return names + (gm['builtin_features'] if gm else [])


def _check_params(project_dir, text, clu_name, params):
    """Parameter rules of OM's script editor (from OM code): name format, reserved words, no two parameters with the
    same name, no parameter named like a built-in or user feature of the controller (case-sensitive, as OM)."""
    features = set(_controller_feature_names(project_dir, text, clu_name))
    seen = set()
    for p in params:
        _check_name(p['name'], 'parameter')
        if p['name'] in seen:
            raise OmpError(f'parameter {p["name"]} given twice')
        if p['name'] in features:
            raise OmpError(f'parameter {p["name"]} has the name of a feature of {clu_name}')
        seen.add(p['name'])


def _check_script_name(project_dir, text, clu_name, name):
    """Script name rules: format and reserved words; unique in the whole project (toolset rule, stricter than OM,
    which checks the script's own controller); not a built-in or user feature or method of its controller
    (from OM code). All compared without regard to case."""
    import interfaces
    _check_name(name, 'script')
    if _name_taken(project_dir, text, name):
        raise OmpError(f'name {name} already used in the project (names are compared without regard to case)')
    gm = interfaces.controller(interfaces.load(project_dir), clu_name, controller(text, clu_name)['name_on_clu'])
    own = _controller_feature_names(project_dir, text, clu_name) + (gm['methods'] if gm else [])
    if name.lower() in {n.lower() for n in own}:
        raise OmpError(f'script name {name} is a feature or method name of {clu_name}')


def add_script(project_dir, clu_name, name, source_path, params=None, vd_template=None):
    """Adds script name to controller clu_name: tree node in its script folder, entry in its scripts list,
    scripts/<clu>/<name>.lua copied from source_path and a .lua.vd file (vd_template or the most common .vd of the
    controller). params: list of {'name', 'type' NUMBER|STRING, 'default'}. Returns the new script's object id."""
    text = read_model(project_dir)
    c = controller(text, clu_name)
    _check_script_name(project_dir, text, clu_name, name)
    _check_params(project_dir, text, clu_name, params or [])
    folder = _script_folder(text, clu_name)
    if folder is None:
        raise OmpError(f'{clu_name} has no script folder; create the first script in Object Manager')
    xid, oid = next_ids(text)
    fstart, fend = folder
    folder_id = re.match(r'<TreeObject id="(\d+)">', text[fstart:]).group(1)
    child = re.search(r'<children id="\d+"(/?)>', text[fstart:fend])
    indent = _indent_of(text, fstart + child.start()) + '  '
    params_xml = _params_xml(xid + 3, params or [], indent + '    ')
    node = (f'{indent}<TreeObject id="{xid}">\n{indent}  <name>{name}</name>\n'
            f'{indent}  <parent reference="{folder_id}"/>\n{indent}  <children id="{xid + 1}"/>\n'
            f'{indent}  <type>SCRIPT</type>\n{indent}  <id>{oid}</id>\n'
            f'{indent}  <specificObject class="Script" id="{xid + 2}">\n{indent}    <name>{name}</name>\n'
            f'{params_xml}{indent}    <isManualEdit>true</isManualEdit>\n{indent}    <isRemoved>false</isRemoved>\n'
            f'{indent}    <visible>false</visible>\n{indent}  </specificObject>\n{indent}  <selected>false</selected>\n'
            f'{indent}  <link>false</link>\n{indent}  <removedLink>false</removedLink>\n'
            f'{indent}  <isDirty>false</isDirty>\n{indent}</TreeObject>\n')
    open_start, open_end = fstart + child.start(), fstart + child.end()
    close = None
    if not child.group(1):
        close = element_span(text, open_start, 'children') - len('</children>')
    text, node_edit = _insert_child(text, (open_start, open_end, close), node, 'children')
    c = controller(text, clu_name)
    slist = _own_child_span(text, c['start'], c['end'], 'scripts')
    if slist is None:
        raise OmpError(f'{clu_name} has no scripts list in its definition')
    ref = _indent_of(text, slist[0]) + f'  <Script reference="{xid + 2}"/>\n'
    text, ref_edit = _insert_child(text, slist, ref, 'scripts')
    write_model(project_dir, text, _compose_edits(node_edit, ref_edit))
    _copy_script_files(project_dir, clu_name, name, source_path, vd_template)
    return oid


def _copy_script_files(project_dir, clu_name, name, source_path, vd_template):
    """Copies the Lua source and a visual-diagram file for a new script."""
    d = os.path.join(project_dir, 'scripts', clu_name)
    os.makedirs(d, exist_ok=True)
    shutil.copyfile(source_path, os.path.join(d, name + '.lua'))
    template = vd_template or _common_vd(d)
    if template is None:
        raise OmpError(f'no .lua.vd template in {d}; pass vd_template')
    shutil.copyfile(template, os.path.join(d, name + '.lua.vd'))


def _common_vd(d):
    """Path of a .lua.vd file whose content is the most common in d (the empty diagram of hand-written scripts)."""
    counts = {}
    for f in sorted(os.listdir(d)):
        if f.endswith('.lua.vd'):
            data = Path(os.path.join(d, f)).read_bytes()
            counts.setdefault(data, []).append(f)
    if not counts:
        return None
    best = max(counts.values(), key=len)
    return os.path.join(d, best[0])


def persistence_supported(c):
    """True when OM offers 'persist' for controller dict c: hardware type 0x13 (CLU Z-Wave) with interface version
    0x1FF or newer; OM writes no storage code for any other controller (from OM code)."""
    try:
        return c['hw_type'] in MAIN_HW_TYPES and int(c['fw'], 16) >= PERSIST_MIN_API
    except ValueError:
        return False


def _check_feature_value(name, ftype, default, persist):
    """Initial value and persistence rules of OM's user-feature window (from OM code)."""
    if ftype not in FEATURE_TYPES:
        raise OmpError(f'feature type {ftype} not supported (use {sorted(FEATURE_TYPES)})')
    value = str(default)
    if ftype == 'NUMBER':
        try:
            ok = NUMBER_VALUE_RE.match(value) is not None and float(value) == float(value)
        except ValueError:
            ok = False
        if not ok:
            raise OmpError(f'feature {name}: NUMBER initial value {value!r} must be digits, "." and "-" only')
    if ftype == 'BOOLEAN' and value not in ('true', 'false'):
        raise OmpError(f'feature {name}: BOOLEAN initial value must be true or false, not {value!r}')
    if persist and ftype == 'OTHER':
        raise OmpError(f'feature {name}: Object Manager does not persist features of type OTHER')
    if persist and ftype == 'STRING' and len(value) > PERSIST_STRING_MAX:
        raise OmpError(f'feature {name}: a persistent STRING value has at most {PERSIST_STRING_MAX} characters')


def _check_feature_name(project_dir, text, clu_name, name):
    """User feature name rules (from OM code): format, reserved words, at most FEATURE_NAME_MAX characters; not used
    by a user or built-in feature or a script parameter of the same controller, nor by any tree object of the
    project (all compared without regard to case). The same name on another controller is allowed."""
    _check_name(name, 'feature')
    if len(name) > FEATURE_NAME_MAX:
        raise OmpError(f'feature name {name} is longer than {FEATURE_NAME_MAX} characters')
    low = name.lower()
    taken = _name_taken(project_dir, text, name, feature_of=clu_name)
    if not taken:
        params = []
        folder = _script_folder(text, clu_name)
        if folder:
            params = re.findall(r'<ScriptParameter id="\d+">\s*<name>(\w+)</name>', text[folder[0]:folder[1]])
        own = _controller_feature_names(project_dir, text, clu_name) + params
        taken = low in {n.lower() for n in own}
    if taken:
        raise OmpError(f'name {name} already used on {clu_name} or in the project (names are compared without regard '
                       'to case)')


def add_feature(project_dir, clu_name, name, ftype='NUMBER', default='0', persist=False):
    """Adds a user feature to controller clu_name. persist=True makes the controller keep its value across restarts
    (storage); refused on every controller where OM does not offer it (persistence_supported) and for type OTHER."""
    _check_feature_value(name, ftype, default, persist)
    text = read_model(project_dir)
    c = controller(text, clu_name)
    if persist and not persistence_supported(c):
        raise OmpError(f'feature {name}: {clu_name} has no persistent features (Object Manager offers "persist" only '
                       'on a CLU Z-Wave, hardware type 0x13, with interface version 0x1FF or newer)')
    _check_feature_name(project_dir, text, clu_name, name)
    span = _own_child_span(text, c['start'], c['end'], 'definedFeaturesList')
    if span is None:
        raise OmpError(f'{clu_name} has no definedFeaturesList')
    xid, _oid = next_ids(text)
    i = _indent_of(text, span[0]) + '  '
    d = escape(str(default))
    xml = (f'{i}<DefinedFeature id="{xid}">\n{i}  <name>{name}</name>\n{i}  <hint></hint>\n'
           f'{i}  <visible>true</visible>\n{i}  <type id="{xid + 1}">\n{i}    <paramType>{ftype}</paramType>\n'
           f'{i}  </type>\n{i}  <defaultValue>{d}</defaultValue>\n{i}  <currentValue>{d}</currentValue>\n'
           f'{i}  <persist>{"true" if persist else "false"}</persist>\n{i}</DefinedFeature>\n')
    new_text, changed = _insert_child(text, span, xml, 'definedFeaturesList')
    write_model(project_dir, new_text, [changed])


def xml_value(value):
    """Text as OM writes it inside an element (& < > escaped, quotes as &quot;)."""
    return escape(value, {'"': '&quot;'})


def set_property(project_dir, obj, prop, old, new):
    """Changes the initValue of property prop of object obj from old to new (OML text, e.g. a thermostat Source).
    The (prop, old) pair must identify exactly one property of obj."""
    text = read_model(project_dir)
    hits = _property_hits(text, obj, prop, old)
    if len(hits) != 1:
        raise OmpError(f'{obj}.{prop} with value {old!r}: {len(hits)} matches, expected 1')
    a, b = hits[0]
    value = '<initValue>' + xml_value(new) + '</initValue>'
    text = text[:a] + value + text[b:]
    write_model(project_dir, text, [(a, b, a, a + len(value))])
    if len(_property_hits(text, obj, prop, new)) != 1:
        raise OmpError(f'{obj}.{prop}: new value not found after the edit')


def _property_hits(text, obj, prop, value):
    """Offsets (start, end) of <initValue>value</initValue> of property prop inside the object definition of obj
    (the element holding <name>obj</name> and <nameOnCLU>)."""
    hits = []
    head = r'<(\w+)(?: class="[^"]*")? id="\d+">(?:\s*<clu reference="\d+"/>)?\s*<name>' + re.escape(obj) + \
        r'</name>\s*<nameOnCLU>'
    for m in re.finditer(head, text):
        span = _own_features_span(text, m)
        if span is None:
            continue
        body = text[span[0]:span[1]]
        pat = r'<EmbeddedFeature id="\d+">\s*<name>' + re.escape(prop) + r'</name>(?:(?!<name>).)*?(<initValue>' \
            + re.escape(xml_value(value)) + r'</initValue>)'
        for h in re.finditer(pat, body, re.S):
            hits.append((span[0] + h.start(1), span[0] + h.end(1)))
    return hits


def _own_features_span(text, head_match):
    """(start, end) of the features list of the object whose definition starts at head_match, skipping lists inside
    a controller definition nested in it (XStream writes a controller in full where it first appears, with all its
    objects); None when the object has no features list of its own."""
    end = element_span(text, head_match.start(), head_match.group(1))
    span = _own_child_span(text, head_match.start(), end, 'features')
    if span is None or span[2] is None:
        return None
    return span[0], element_span(text, span[0], 'features')


# ---------------------------------------------------------------- checks

def check_project(project_dir, lint=True, strict=None):
    """Static checks of an unpacked project. Returns (errors, warnings) as lists of strings.

    Checks: XML parses; XStream ids unique and every reference resolves; OM object ids unique; every script node has
    scripts/<CLU>/<name>.lua (and .lua.vd); a script node missing from its controller's scripts list and a script file
    without a node are warnings (OM rebuilds the list from the folder on open and ignores a file without a node);
    event commands and scripts call only existing scripts and objects of known controllers; an event with more than
    MAX_EVENT_COMMANDS commands is a warning (move them into a script); oml_lint on sources.
    strict: set of (controller, script) whose lint errors are errors; lint errors of other scripts are reported as
    warnings (existing scripts the change does not touch must not block a build). None: every lint error is an error.
    """
    errors, warns = [], []
    text = read_model(project_dir)
    try:
        ET.fromstring(text)
    except ET.ParseError as e:
        return [f'system.xml does not parse: {e}'], []
    _check_xstream(text, errors)
    ctrls = controllers(text)
    names = _object_names(text)
    per_ctrl = {}
    for c in ctrls:
        _check_controller_scripts(project_dir, text, c, errors, warns)
        per_ctrl[c['name']] = set(script_names(text, c['name']))
    _check_calls(text, project_dir, ctrls, per_ctrl, names, errors, warns)
    for event, cmds in sorted(_all_event_commands(text).items()):
        if len(cmds) > MAX_EVENT_COMMANDS:
            warns.append(f'{event}: {len(cmds)} commands, the Object Manager editor allows {MAX_EVENT_COMMANDS}; move '
                         'the commands into a script')
    if lint:
        _lint_sources(project_dir, ctrls, errors, warns, strict)
    return errors, warns


def _check_xstream(text, errors):
    """Duplicate XStream ids, dangling references, duplicate OM object ids."""
    ids = re.findall(r'<\w+ (?:class="[\w.$]+" )?id="(\d+)"', text)
    seen = set()
    for i in ids:
        if i in seen:
            errors.append(f'duplicate XStream id {i}')
        seen.add(i)
    for r in sorted(set(re.findall(r'reference="(\d+)"', text)) - seen, key=int):
        errors.append(f'reference to missing XStream id {r}')
    counts = collections.Counter(re.findall(r'<id>(\d+)</id>', text))
    for o in sorted((o for o, n in counts.items() if n > 1), key=int):
        errors.append(f'duplicate object id {o}')


def _object_names(text):
    """Names of all tree objects (modules, IO, virtual objects, scripts, features)."""
    return set(re.findall(r'<TreeObject id="\d+">\s*<name>(\w+)</name>', text)) | \
        set(re.findall(r'<DefinedFeature id="\d+">\s*<name>(\w+)</name>', text))


def _check_controller_scripts(project_dir, text, c, errors, warns):
    """Script nodes vs scripts list vs files for one controller."""
    nodes = script_names(text, c['name'])
    d = os.path.join(project_dir, 'scripts', c['name'])
    files = set()
    if os.path.isdir(d):
        files = {f[:-4] for f in os.listdir(d) if f.endswith('.lua')}
    for s in nodes:
        if s not in files:
            errors.append(f'{c["name"]}/{s}: script node without scripts/{c["name"]}/{s}.lua')
        elif not os.path.exists(os.path.join(d, s + '.lua.vd')):
            warns.append(f'{c["name"]}/{s}: no .lua.vd file')
    for f in sorted(files - set(nodes)):
        warns.append(f'{c["name"]}/{f}.lua: file without script node (OM ignores it)')
    slist = _own_child_span(text, c['start'], c['end'], 'scripts')
    refs = set()
    if slist and slist[2] is not None:
        refs = set(re.findall(r'<Script reference="(\d+)"/>', text[slist[1]:slist[2]]))
    folder = _script_folder(text, c['name'])
    if folder:
        for name, sid in re.findall(r'<TreeObject id="\d+">\s*<name>(\w+)</name>(?:(?!<TreeObject).)*?'
                                    r'<specificObject class="Script" id="(\d+)">', text[folder[0]:folder[1]], re.S):
            if sid not in refs:
                warns.append(f'{c["name"]}/{name}: script not in the controller scripts list (Object Manager adds it '
                             'when it opens the project)')


CALL_RE = re.compile(r'(\w+)->(\w+)(?:->(\w+))?\s*(\()?')


def _check_calls(text, project_dir, ctrls, per_ctrl, names, errors, warns):
    """Every <ctrl>->x( names a script of that controller (or a built-in method), every <ctrl>->obj->m names an
    object, in event commands and in script sources."""
    def check(code, where):
        for m in CALL_RE.finditer(code):
            a, b, c, paren = m.groups()
            if a not in per_ctrl:
                continue
            if c is None and paren and b not in per_ctrl[a]:
                _unknown_call(a, b, where, per_ctrl, errors, warns)
            if c is not None and b not in names:
                errors.append(f'{where}: unknown object {a}->{b}')
    for s in re.findall(r'<string>([^<]*-&gt;[^<]*)</string>', text):
        check(s.replace('&gt;', '>').replace('&quot;', '"').replace('&amp;', '&'), 'event command')
    for c in ctrls:
        d = os.path.join(project_dir, 'scripts', c['name'])
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith('.lua'):
                for n, line in enumerate(Path(d, f).read_text(encoding='utf-8', errors='replace').split('\n'), 1):
                    check(line.split('--', 1)[0], f'{c["name"]}/{f}:{n}')


def _unknown_call(a, b, where, per_ctrl, errors, warns):
    """Classifies a call a->b( where b is not a script of controller a."""
    owners = [n for n, scripts in per_ctrl.items() if b in scripts]
    if owners:
        errors.append(f'{where}: script {b} is on {owners[0]}, not on {a}')
    elif b[:1].isupper():
        warns.append(f'{where}: {a}->{b}() taken as a built-in method of the controller (not checked)')
    else:
        errors.append(f'{where}: call to unknown script {a}->{b}()')


def _lint_sources(project_dir, ctrls, errors, warns, strict=None):
    """oml_lint on every script source; Gate rules for Gate and Wi-Fi controllers; see check_project for strict."""
    import oml_lint
    for c in ctrls:
        d = os.path.join(project_dir, 'scripts', c['name'])
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if not f.endswith('.lua'):
                continue
            text = Path(os.path.join(d, f)).read_text(encoding='utf-8', errors='replace')
            is_strict = strict is None or (c['name'], f[:-4]) in strict
            for level, line, msg in oml_lint.lint_text(text, gate=c['kind'] != 'clu'):
                target = errors if level == 'ERROR' and is_strict else warns
                target.append(f'{c["name"]}/{f}:{line}: {msg}')


# ---------------------------------------------------------------- comparison

def summarize(project_dir):
    """Model summary used to prove that nothing was lost: per controller scripts and user features, all tree object
    names and how many tree objects carry each (name_counts), all event commands (as a sorted list), property
    initValues (object, property) -> value."""
    text = read_model(project_dir)
    out = {'controllers': {}, 'objects': sorted(set(re.findall(r'<TreeObject id="\d+">\s*<name>(\w+)</name>', text))),
           'event_commands': sorted(re.findall(r'<commands class="linked-list" id="\d+">(.*?)</commands>', text, re.S)),
           'files': _walk_files(project_dir), 'hashes': _file_hashes(project_dir)}
    for c in controllers(text):
        span = _own_child_span(text, c['start'], c['end'], 'definedFeaturesList')
        feats = []
        if span and span[2] is not None:
            for m in re.finditer(r'<DefinedFeature id="\d+">\s*<name>(\w+)</name>.*?<paramType>(\w+)</paramType>.*?'
                                 r'<defaultValue>([^<]*)</defaultValue>.*?<persist>(\w+)</persist>',
                                 text[span[1]:span[2]], re.S):
                feats.append(list(m.groups()))
        try:
            dirty = _dirty_flag(text, c['name'])[2]
        except OmpError:
            dirty = None
        out['controllers'][c['name']] = {'kind': c['kind'], 'scripts': sorted(script_names(text, c['name'])),
                                         'features': sorted(feats), 'dirty': dirty}
    out['event_commands'] = sorted(re.sub(r'\s+', ' ', x).strip() for x in out['event_commands'])
    names = re.findall(r'<TreeObject id="\d+">\s*<name>(\w+)</name>', text)
    out['name_counts'] = dict(collections.Counter(names))
    out['properties'] = _property_values(text)
    out['events'] = _all_event_commands(text)
    return out


def _all_event_commands(text):
    """'object.Event' -> list of commands for every object event that has commands."""
    out = {}
    for m in _object_heads(text):
        tag, ev = _events_list_span(text, m)
        if ev is None:
            continue
        events = text[ev[1]:element_span(text, ev[0], tag)]
        for name in re.findall(r'<Event id="\d+">\s*<name>(\w+)</name>', events):
            cmds = event_commands(text, m, name)
            if cmds:
                out[m.group(2) + '.' + name] = cmds
    return out


def _file_hashes(project_dir):
    """'relative path' -> sha1 of the content for every file of the project."""
    import hashlib
    out = {}
    for rel in _walk_files(project_dir):
        out[rel] = hashlib.sha1(Path(os.path.join(project_dir, rel)).read_bytes()).hexdigest()
    return out


def _property_values(text):
    """'object.property' -> initValue for every object definition with an embedded feature initValue."""
    props = {}
    head = r'<(\w+)(?: class="[^"]*")? id="\d+">(?:\s*<clu reference="\d+"/>)?\s*<name>(\w+)</name>\s*<nameOnCLU>'
    for m in re.finditer(head, text):
        span = _own_features_span(text, m)
        if span is None:
            continue
        for f in re.finditer(r'<EmbeddedFeature id="\d+">\s*<name>(\w+)</name>(?:(?!<name>).)*?'
                             r'<initValue>([^<]*)</initValue>', text[span[0]:span[1]], re.S):
            props[m.group(2) + '.' + f.group(1)] = unescape(f.group(2), {'&quot;': '"'})
    return props


def diff_summaries(old, new):
    """Differences between two summaries: dict of lists 'removed', 'added', 'changed' (human-readable lines)."""
    d = {'removed': [], 'added': [], 'changed': []}
    for name in sorted(set(old['controllers']) | set(new['controllers'])):
        o = old['controllers'].get(name)
        n = new['controllers'].get(name)
        if o is None or n is None:
            (d['added'] if o is None else d['removed']).append(f'controller {name}')
            continue
        if o.get('dirty') != n.get('dirty'):
            d['changed'].append(f'controller {name} send flag: {o.get("dirty")} -> {n.get("dirty")}')
        _diff_list(d, f'{name} script', o['scripts'], n['scripts'])
        _diff_list(d, f'{name} feature', [f[0] for f in o['features']], [f[0] for f in n['features']])
        of = {f[0]: f for f in o['features']}
        for f in n['features']:
            if f[0] in of and of[f[0]] != f:
                d['changed'].append(f'{name} feature {f[0]}: {of[f[0]][1:]} -> {f[1:]}')
    _diff_list(d, 'object', old['objects'], new['objects'])
    _diff_list(d, 'file', old['files'], new['files'])
    oh, nh = old.get('hashes', {}), new.get('hashes', {})
    for f in sorted(set(oh) & set(nh)):
        if oh[f] != nh[f]:
            d['changed'].append(f'content {f}')
    op, np_ = old.get('properties', {}), new.get('properties', {})
    _diff_list(d, 'property', list(op), list(np_))
    for k in sorted(set(op) & set(np_)):
        if op[k] != np_[k]:
            d['changed'].append(f'property {k}: {op[k]} -> {np_[k]}')
    oe, ne = old.get('events', {}), new.get('events', {})
    for k in sorted(set(oe) | set(ne)):
        if oe.get(k, []) != ne.get(k, []):
            d['changed'].append(f'event {k}: {oe.get(k, [])} -> {ne.get(k, [])}')
    return d


def _diff_list(d, label, old, new):
    """Appends removed/added items of two name lists."""
    for x in sorted(set(old) - set(new)):
        d['removed'].append(f'{label} {x}')
    for x in sorted(set(new) - set(old)):
        d['added'].append(f'{label} {x}')


# ---------------------------------------------------------------- send flag

def _controller_node(text, clu_name):
    """(start, end) of the tree node TreeObject of controller clu_name (the one holding its script folder)."""
    for m in re.finditer(r'<TreeObject id="\d+">\s*<name>' + re.escape(clu_name) + r'</name>', text):
        end = element_span(text, m.start(), 'TreeObject')
        if _own_type(text, m.start(), end) == 'CLU':
            return m.start(), end
    raise OmpError(f'no tree node of type CLU for controller {clu_name}')


def is_dirty(project_dir, clu_name):
    """True when OM marks controller clu_name as changed (it will be offered for sending)."""
    text = read_model(project_dir)
    return _dirty_flag(text, clu_name)[2] == 'true'


def _dirty_flag(text, clu_name):
    """(start, end, value) of the <isDirty> value of the controller tree node, skipping its children."""
    start, end = _controller_node(text, clu_name)
    child = re.search(r'<children id="\d+"(/?)>', text[start:end])
    pos = start + child.end()
    if not child.group(1):
        pos = element_span(text, start + child.start(), 'children')
    m = re.compile(r'<isDirty>(true|false)</isDirty>').search(text, pos, end)
    if m is None:
        raise OmpError(f'controller {clu_name}: no isDirty flag on its tree node')
    return m.start(1), m.end(1), m.group(1)


def mark_dirty(project_dir, clu_name):
    """Sets the changed flag of controller clu_name, so OM's "Send all" sends it after the package is opened. Without
    any flag set "Send all" reports the configuration as current and only offers to resend every controller."""
    text = read_model(project_dir)
    a, b, value = _dirty_flag(text, clu_name)
    if value != 'true':
        write_model(project_dir, text[:a] + 'true' + text[b:], [(a, b, a, a + 4)])


def object_controller(project_dir, obj):
    """Name of the controller that owns object obj (from the first clu id/reference in its definition)."""
    text = read_model(project_dir)
    m = re.search(_object_head_re(re.escape(obj)), text)
    if m is None:
        raise OmpError(f'object {obj} not found')
    body = text[m.start():element_span(text, m.start(), m.group(1))]
    r = re.search(r'<clu (?:id|reference)="(\d+)"', body)
    if r is None:
        raise OmpError(f'object {obj}: no controller reference')
    for c in controllers(text):
        if re.match(r'<clu id="' + r.group(1) + r'">', text[c['start']:]):
            return c['name']
    raise OmpError(f'object {obj}: controller id {r.group(1)} not found')


# ---------------------------------------------------------------- event commands

# The OM 1.13.1 event editor allows 4 commands per event (1 from a Visual Builder component; from OM code); the
# generator has no limit and a project can hold more. The toolset writes at most 4 (op. 2026-11-30).
MAX_EVENT_COMMANDS = 4


def _object_head_re(name):
    """Regex of an object definition head: element holding <name> and <nameOnCLU>; a controller definition (<clu>)
    has <ipAddress> between them. Group 1 is the element tag, group 2 the name."""
    return (r'<(\w+)(?: class="[^"]*")? id="\d+">(?:\s*<clu reference="\d+"/>)?\s*<name>(' + name +
            r')</name>(?:\s*<ipAddress>[^<]*</ipAddress>)?\s*<nameOnCLU>')


def _object_heads(text, obj=None):
    """Matches of object definitions (objects and controllers), all or only for obj."""
    return list(re.finditer(_object_head_re(re.escape(obj) if obj else r'\w+'), text))


def _events_list_span(text, head_match):
    """_own_child_span of the object's events list: <events> for objects, <eventsList> for controllers."""
    end = element_span(text, head_match.start(), head_match.group(1))
    # a controller definition holds its object definitions too; their <events> are not the controller's own
    tag = 'eventsList' if head_match.group(1) == 'clu' else 'events'
    ev = _own_child_span(text, head_match.start(), end, tag)
    if ev is not None and ev[2] is not None:
        return tag, ev
    return None, None


def _event_commands_span(text, head_match, event):
    """(open_end, close_start, self_closing_start, self_closing_end) of the commands list of event in the object's own
    events list; None when the object or event has none."""
    tag, ev = _events_list_span(text, head_match)
    if ev is None:
        return None
    ev_end = element_span(text, ev[0], tag)
    m = re.compile(r'<Event id="\d+">\s*<name>' + re.escape(event) + r'</name>').search(text, ev[1], ev_end)
    if m is None:
        return None
    ev_close = element_span(text, m.start(), 'Event')
    c = re.compile(r'<commands class="linked-list" id="\d+"(/?)>').search(text, m.end(), ev_close)
    if c is None:
        return None
    if c.group(1):
        return None, None, c.start(), c.end()
    return c.end(), text.index('</commands>', c.end()), None, None


def event_commands(text, head_match, event):
    """Command texts (OML, unescaped) of event of the object at head_match; [] when none."""
    span = _event_commands_span(text, head_match, event)
    if span is None or span[0] is None:
        return []
    return [unescape(s, {'&quot;': '"'}) for s in re.findall(r'<string>([^<]*)</string>', text[span[0]:span[1]])]


def set_event_commands(project_dir, obj, event, commands):
    """Replaces the command list of event (for example OnSwitchOn) of object obj with commands (OML lines, at most
    MAX_EVENT_COMMANDS). The object must have the event; an empty list removes all commands."""
    if len(commands) > MAX_EVENT_COMMANDS:
        raise OmpError(f'{obj}.{event}: {len(commands)} commands, Object Manager allows {MAX_EVENT_COMMANDS}')
    text = read_model(project_dir)
    heads = _object_heads(text, obj)
    if len(heads) != 1:
        raise OmpError(f'object {obj}: {len(heads)} definitions found, expected 1')
    span = _event_commands_span(text, heads[0], event)
    if span is None:
        raise OmpError(f'object {obj} has no event {event}')
    open_end, close_start, sc_start, sc_end = span
    if sc_start is not None:
        indent = _indent_of(text, sc_start)
        opening = text[sc_start:sc_end - 2] + '>'
        body = ''.join(f'{indent}  <string>{xml_value(c)}</string>\n' for c in commands)
        new = opening + ('\n' + body + indent + '</commands>' if commands else '</commands>')
        text = text[:sc_start] + new + text[sc_end:]
        edits = [(sc_start, sc_end, sc_start, sc_start + len(new))]
    else:
        indent = _indent_of(text, close_start)
        body = ''.join(f'{indent}  <string>{xml_value(c)}</string>\n' for c in commands)
        block = '\n' + body + indent if commands else ''
        text = text[:open_end] + block + text[close_start:]
        edits = [(open_end, close_start, open_end, open_end + len(block))]
    write_model(project_dir, text, edits)
    if event_commands(read_model(project_dir), _object_heads(read_model(project_dir), obj)[0], event) != commands:
        raise OmpError(f'{obj}.{event}: commands not as requested after the edit')


# ---------------------------------------------------------------- modules and references

_MODULE_TAG_RE = re.compile(r'<module(?: class="[^"]*")? (id|reference)="(\d+)"(/?)>')
_TAG_RE = re.compile(r'<(/?)([A-Za-z_][\w.-]*)\b[^>]*?(/?)>')


def _module_parents(text):
    """[(module tag match, parent start offset, parent tag)] for every <module id|reference> element, the parent
    being the element that directly holds it (one pass over the tags with a stack)."""
    out = []
    stack = []
    for m in _TAG_RE.finditer(text):
        closing, tag, selfclose = m.group(1), m.group(2), m.group(3)
        if closing:
            if stack:
                stack.pop()
            continue
        if tag == 'module':
            mm = _MODULE_TAG_RE.match(text, m.start())
            if mm and stack:
                out.append((mm, stack[-1][0], stack[-1][1]))
        if not selfclose:
            stack.append((m.start(), tag))
    return out


def _module_entry(text, start):
    """Module fields of the full <module id> element at offset start: serial, class, fw, active (text values)."""
    body = text[start:element_span(text, start, 'module')]

    def field(tag):
        m = re.search(r'<' + tag + r'>([^<]*)</' + tag + '>', body)
        return m.group(1).strip() if m else ''
    return {'serial': field('moduleID'), 'class': field('moduleClass'), 'active': field('active'),
            'fw': field('moduleTypeFirmware') + '.' + field('moduleVersion'), 'ios': [], 'clu_ref': None}


def _strip_spans(body, tags):
    """body without the full elements <clu id=..> and <module id=..> nested in it."""
    for tag in tags:
        while True:
            m = re.search(r'<' + tag + r' id="\d+">', body)
            if m is None:
                break
            body = body[:m.start()] + body[element_span(body, m.start(), tag):]
    return body


def _io_of_parent(text, start, tag):
    """(name, nameOnCLU, type, clu id) of the IO object element at start, or None when it has no own name,
    nameOnCLU and simple <type> (then it is not an IO object)."""
    body = text[start:element_span(text, start, tag)]
    clu = re.search(r'<clu (?:id|reference)="(\d+)"', body)
    own = _strip_spans(body, ('clu', 'module'))
    n = re.search(r'<name>(\w+)</name>', own)
    c = re.search(r'<nameOnCLU>(\w+)</nameOnCLU>', own)
    ty = re.search(r'<type>(\w+)</type>', own)
    if not (n and c and ty):
        return None
    return n.group(1), c.group(1), ty.group(1), clu.group(1) if clu else None


def modules(text):
    """{controller name: [module dict, ...]}: every full <module> definition with serial (moduleID), class, fw
    ('<moduleTypeFirmware>.<moduleVersion>'), active and ios = [(name, nameOnCLU, type), ...] of the IO objects that
    hold it (document order). Entries are kept separate even when two share a moduleID. Sorted by serial, class."""
    parents = _module_parents(text)
    ids = {}
    for mm, pstart, ptag in parents:
        if mm.group(1) == 'id':
            ids[mm.group(2)] = _module_entry(text, mm.start())
    clu_name = {}
    for c in controllers(text):
        clu_name[re.match(r'<clu id="(\d+)"', text[c['start']:]).group(1)] = c['name']
    owner = {}
    for mm, pstart, ptag in parents:
        entry = ids.get(mm.group(2))
        io = _io_of_parent(text, pstart, ptag) if entry is not None else None
        if io is None:
            continue
        entry['ios'].append(io[:3])
        owner.setdefault(mm.group(2), clu_name.get(io[3]))
    out = {}
    for mid, entry in ids.items():
        ctrl = owner.get(mid)
        if ctrl:
            out.setdefault(ctrl, []).append(entry)
    for lst in out.values():
        lst.sort(key=lambda e: (e['serial'], e['class']))
    return out


def object_mentions(text, name):
    """Event and property places that mention object name as a whole OML name: (own, calls, props) where own is
    [(event key 'object.Event', [commands])] of the object's own events, calls [(event key, command)] of other
    objects' event commands and props [(key 'owner.Property', value)] of embedded feature initial values."""
    pat = re.compile(r'(?<![\w])' + re.escape(name) + r'(?![\w])')
    own, calls = [], []
    for key, cmds in sorted(_all_event_commands(text).items()):
        if key.split('.', 1)[0] == name:
            own.append((key, cmds))
        else:
            calls.extend((key, c) for c in cmds if pat.search(c))
    props = [(k, v) for k, v in sorted(_property_values(text).items()) if pat.search(v)]
    return own, calls, props


def object_exists(text, name):
    """True when name is a tree object name or an object or controller definition name of the model."""
    tree = re.findall(r'<TreeObject id="\d+">\s*<name>(\w+)</name>', text)
    return name in tree or bool(_object_heads(text, name))
