"""ompedit: renames and new timer objects in an unpacked Object Manager project (system.xml and script files).

These edits follow what Object Manager itself does (from OM code, rename actions and periphery creation):
- Renaming a controller replaces every "<old>->" with "<new>->" and renaming an object of a controller replaces
  "<controller>-><old>->" with "<controller>-><new>->", in both cases only where the character before the match is
  not a letter or digit, in the Lua text of every script, in every event command and in the initial values of
  TABLE features. The tree node and the object definition get the new name; a controller's script folder is moved.
- Renaming a script of a controller replaces "<controller>-><old>(" with "<controller>-><new>(" by the same rule in
  the Lua text of every script and in every event command, not in TABLE values; the tree node and the Script
  definition get the new name and the files scripts/<controller>/<old>.lua and .lua.vd are renamed.
- Renaming a user feature of a controller (OM has none; design decision, same rule as an object rename) replaces
  "<controller>-><old>" with "<controller>-><new>" in the Lua text of every script, in every event command and in
  TABLE values, and every myGrenton interface entry that names the feature ("index" with the controller's technical
  name as "objectName" in nodes/*/*.json); the DefinedFeature gets the new name.
- A new timer is a copy of an existing timer definition of the project (same controller kind and interface version)
  with fresh XStream ids, the target controller reference, no event commands, the given Time and Mode, a technical
  name "TIM" + 4 random digits that no object of the project uses and existsOnCLU false; it goes into the
  controller's peripheryList and gets a tree node of type HARDWARE_PERIPHERY below the controller node.

A visual script (isManualEdit false) has its Lua text generated from its diagram, which this module cannot change.
Its .lua.vd diagram keeps the old names: switching the script back to visual in OM brings them back.
When such a script refers to a renamed name, the rename is refused unless convert_visual is true: the script is then
marked as edited by hand and its Lua text is changed (OM keeps the old diagram and uses the text).

Every edit goes through omplib.write_model with the exact ranges it changed; any reference to the old name left in
system.xml afterwards fails the edit. Public functions: rename_controller, rename_object, rename_feature, add_timer,
om_replace, rename_script, rename_summary, renamed_event_keys. Errors are raised as omplib.OmpError.
"""
import os
import random
import re
from pathlib import Path
from xml.sax.saxutils import unescape

import omplib

TIMER_TYPE = 'Timer'
TIMER_PREFIX = 'TIM'        # OM: first 3 characters of the type name, upper case (from OM code)
TIMER_MODES = (0, 1)        # 0 CountDown, 1 Interval (restriction values of the Mode feature)


def om_replace(text, old, new):
    """text with every old replaced by new where the preceding character is not an ASCII letter or digit (OM rule)."""
    return re.sub(r'(?<![0-9A-Za-z])' + re.escape(old), lambda _m: new, text)


def _apply_spans(text, spans):
    """Applies (start, end, replacement) spans (non-overlapping) to text. Returns (new text, edits) with edits as in
    omplib.check_edit_spans."""
    out, edits, pos, shift = [], [], 0, 0
    for a, b, rep in sorted(spans):
        if a < pos:
            raise omplib.OmpError('overlapping edits')
        out.append(text[pos:a])
        out.append(rep)
        edits.append((a, b, a + shift, a + shift + len(rep)))
        shift += len(rep) - (b - a)
        pos = b
    out.append(text[pos:])
    return ''.join(out), edits


def _escaped_spans(text, regex, old, new):
    """Spans (start, end, replacement) of group 1 of every regex match whose unescaped text changes with
    om_replace(old, new); the replacement is escaped as OM writes it."""
    spans = []
    for m in re.finditer(regex, text, re.S):
        if re.search(r'&(#|apos;)', m.group(1)):
            if old in unescape(m.group(1), {'&quot;': '"', '&apos;': "'"}):
                raise omplib.OmpError(f'a value that refers to {old} holds a character reference; change it in OM')
            continue
        raw = unescape(m.group(1), {'&quot;': '"'})
        changed = om_replace(raw, old, new)
        if changed != raw:
            spans.append((m.start(1), m.end(1), omplib.xml_value(changed)))
    return spans


def _reference_spans(text, old, new, tables=True):
    """Spans of event command strings and (when tables) TABLE initial values that refer to old."""
    spans = []
    for block in re.finditer(r'<commands class="linked-list" id="\d+">(.*?)</commands>', text, re.S):
        for s in _escaped_spans(block.group(1), r'<string>([^<]*)</string>', old, new):
            spans.append((block.start(1) + s[0], block.start(1) + s[1], s[2]))
    if not tables:
        return spans
    table = (r'<EmbeddedFeature id="\d+">(?:(?!</EmbeddedFeature>).)*?<paramType>TABLE</paramType>'
             r'(?:(?!</EmbeddedFeature>).)*?<initValue>([^<]*)</initValue>')
    spans += _escaped_spans(text, table, old, new)
    return spans


def _script_modes(text):
    """{(controller, script): (isManualEdit value, start, end of the value)} for every script of the project."""
    out = {}
    for c in omplib.controllers(text):
        folder = omplib._script_folder(text, c['name'])
        if folder is None:
            continue
        pat = (r'<specificObject class="Script" id="\d+">\s*<name>(\w+)</name>(?:(?!</specificObject>).)*?'
               r'<isManualEdit>(true|false)</isManualEdit>')
        for m in re.finditer(pat, text[folder[0]:folder[1]], re.S):
            out[(c['name'], m.group(1))] = (m.group(2), folder[0] + m.start(2), folder[0] + m.end(2))
    return out


def _script_changes(project_dir, text, old, new, convert_visual):
    """Script files whose text changes, as {path: new text}, and the isManualEdit spans to set to true.
    A visual script that would change is refused unless convert_visual."""
    files, flags = {}, []
    modes = _script_modes(text)
    for c in omplib.controllers(text):
        missing = [s for s in omplib.script_names(text, c['name']) if (c['name'], s) not in modes]
        if missing:
            raise omplib.OmpError(f'{c["name"]}: script definitions outside the script folder {missing}; not supported')
    for (ctrl, name), (manual, a, b) in sorted(modes.items()):
        path = os.path.join(project_dir, 'scripts', ctrl, name + '.lua')
        if not os.path.isfile(path):
            continue
        src = Path(path).read_text(encoding='utf-8')
        changed = om_replace(src, old, new)
        if changed == src:
            continue
        if manual == 'false':
            if not convert_visual:
                raise omplib.OmpError(f'{ctrl}/{name} is a visual script that refers to {old}; pass convert_visual to '
                                      'mark it as edited by hand and change its text')
            flags.append((a, b, 'true'))
        files[path] = changed
    return files, flags


def _left_references(text, old):
    """Count of unescaped references to old (OM rule) left anywhere in system.xml."""
    plain = unescape(text, {'&quot;': '"'})
    return len(re.findall(r'(?<![0-9A-Za-z])' + re.escape(old), plain))


def _check_suffix_names(project_dir, text, old_ref):
    """Refuses when old_ref follows "_" anywhere in system.xml or a script: the OM rule would also rewrite the end of
    that other name (MAIN-> inside CLU_MAIN->)."""
    rx = re.compile(r'(?<=_)' + re.escape(old_ref))
    if any(rx.search(s) for s in _sources(project_dir, text)):
        raise omplib.OmpError(f'{old_ref} is also the end of another name after "_"; the rename would change that '
                              'name too; rename the other name first or choose another order')


def _rewrite(project_dir, text, name_spans, old_ref, new_ref, convert_visual, tables=True):
    """Writes the name spans plus every reference change old_ref -> new_ref in system.xml and scripts (TABLE values
    only when tables); returns the changed script paths (relative, with '/')."""
    _check_suffix_names(project_dir, text, old_ref)
    files, flags = _script_changes(project_dir, text, old_ref, new_ref, convert_visual)
    refs = _reference_spans(text, old_ref, new_ref, tables)
    new_text, edits = _apply_spans(text, name_spans + refs + flags)
    left = _left_references(new_text, old_ref)
    if left:
        raise omplib.OmpError(f'{left} references to {old_ref} would stay in system.xml (not an event command or a '
                              'TABLE value); change them first')
    omplib.write_model(project_dir, new_text, edits)
    for path, src in files.items():
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(src)
    return sorted(os.path.relpath(p, project_dir).replace(os.sep, '/') for p in files)


def _name_span(text, start, end, name):
    """(start, end) of the first <name>name</name> value in text[start:end]."""
    m = re.compile(r'<name>(' + re.escape(name) + r')</name>').search(text, start, end)
    if m is None:
        raise omplib.OmpError(f'name {name} not found where expected')
    return m.start(1), m.end(1)


def _check_new_name(project_dir, text, clu_name, new, own=None):
    """New object or controller name: format, reserved words, unused in the project (without regard to case), not a
    feature or method of the controller (from OM code). own: the current name; a new name differing from it only in
    case is not checked against the names in use (they hold the item itself)."""
    import interfaces
    omplib._check_name(new, 'object')
    if (own is None or own.lower() != new.lower()) and omplib._name_taken(project_dir, text, new):
        raise omplib.OmpError(f'name {new} already used in the project (names are compared without regard to case)')
    gm = interfaces.controller(interfaces.load(project_dir), clu_name,
                               omplib.controller(text, clu_name)['name_on_clu'])
    own = omplib._controller_feature_names(project_dir, text, clu_name) + (gm['methods'] if gm else [])
    if new.lower() in {n.lower() for n in own}:
        raise omplib.OmpError(f'name {new} is a feature or method name of {clu_name}')


def rename_controller(project_dir, old, new, convert_visual=False):
    """Renames controller old to new: definition and tree node name, script folder, every "old->" reference.
    Returns the changed script paths."""
    text = omplib.read_model(project_dir)
    c = omplib.controller(text, old)
    _check_new_name(project_dir, text, old, new)
    node = omplib._controller_node(text, old)
    spans = [_name_span(text, c['start'], c['end'], old) + (new,), _name_span(text, node[0], node[1], old) + (new,)]
    changed = _rewrite(project_dir, text, spans, old + '->', new + '->', convert_visual)
    src = os.path.join(project_dir, 'scripts', old)
    if os.path.isdir(src):
        os.rename(src, os.path.join(project_dir, 'scripts', new))
    return [p.replace(f'scripts/{old}/', f'scripts/{new}/', 1) for p in changed]


def _tree_node_of(text, name):
    """(start, end) of the only TreeObject named name; OmpError when there is not exactly one."""
    hits = list(re.finditer(r'<TreeObject id="\d+">\s*<name>' + re.escape(name) + r'</name>', text))
    if len(hits) != 1:
        raise omplib.OmpError(f'object {name}: {len(hits)} tree nodes, expected 1')
    return hits[0].start(), omplib.element_span(text, hits[0].start(), 'TreeObject')


def rename_object(project_dir, obj, new, convert_visual=False):
    """Renames object obj (module IO or virtual object) to new: definition and tree node name and every
    "<controller>->obj->" reference. Returns the changed script paths."""
    text = omplib.read_model(project_dir)
    heads = omplib._object_heads(text, obj)
    if len(heads) != 1 or heads[0].group(1) == 'clu':
        raise omplib.OmpError(f'object {obj}: {len(heads)} definitions found, expected 1 (controllers: '
                              'rename_controller)')
    ctrl = omplib.object_controller(project_dir, obj)
    _check_new_name(project_dir, text, ctrl, new)
    _check_container_refs(project_dir, text, obj)
    head = heads[0]
    def_span = _name_span(text, head.start(), head.end(), obj)
    node = _tree_node_of(text, obj)
    tree_span = _name_span(text, node[0], node[0] + 200, obj)
    spans = [def_span + (new,), tree_span + (new,)]
    return _rewrite(project_dir, text, spans, f'{ctrl}->{obj}->', f'{ctrl}->{new}->', convert_visual)


def _sources(project_dir, text):
    """Unescaped system.xml followed by the text of every script file of the project."""
    out = [unescape(text, {'&quot;': '"'})]
    for p in sorted(Path(project_dir, 'scripts').rglob('*.lua')):
        out.append(p.read_text(encoding='utf-8'))
    return out


def _check_container_refs(project_dir, text, obj):
    """Refuses a rename of obj when "<container>->obj->" (a tree folder of type CONTAINER) appears anywhere: OM
    rewrites that form too for a module IO (from OM code), this module does not."""
    names = []
    for m in re.finditer(r'<TreeObject id="\d+">\s*<name>([^<]+)</name>', text):
        if omplib._own_type(text, m.start(), omplib.element_span(text, m.start(), 'TreeObject')) == 'CONTAINER':
            names.append(m.group(1))
    sources = _sources(project_dir, text)
    for n in names:
        rx = re.compile(r'(?<![0-9A-Za-z])' + re.escape(f'{n}->{obj}->'))
        if any(rx.search(s) for s in sources):
            raise omplib.OmpError(f'{obj} is referred to through the container {n} ({n}->{obj}->); rename it in OM')


def _script_node(text, ctrl, name):
    """(tree name span, Script name span) of script name in the script folder of controller ctrl."""
    folder = omplib._script_folder(text, ctrl)
    pat = (r'<TreeObject id="\d+">\s*<name>(' + re.escape(name) + r')</name>\s*<parent reference="\d+"/>\s*'
           r'<children id="\d+"/>\s*<type>SCRIPT</type>\s*<id>\d+</id>\s*<specificObject class="Script" id="\d+">\s*'
           r'<name>(' + re.escape(name) + r')</name>')
    m = re.compile(pat).search(text, *folder) if folder else None
    if m is None:
        raise omplib.OmpError(f'{ctrl}: no script {name} with its definition in the script folder')
    return m.span(1), m.span(2)


def _check_plain_lua(project_dir, ctrl, name):
    """Refuses when a script of controller ctrl uses name as plain Lua code (a direct call name(...) or the function
    passed as an event handler): OM renames only "<ctrl>-><name>(" and the generated global function changes its
    name (design decision; OM does not check this). Comments and strings do not count."""
    import oml_lint
    rx = re.compile(r'(?<![\w.:>])' + re.escape(name) + r'\b')
    for p in sorted(Path(project_dir, 'scripts', ctrl).glob('*.lua')):
        state = ''
        for n, line in enumerate(p.read_text(encoding='utf-8').split('\n'), 1):
            code, _comment, state = oml_lint.split_code_comment(line, state)
            if rx.search(oml_lint.strip_strings(code)):
                raise omplib.OmpError(f'{ctrl}/{p.stem}:{n} uses {name} as plain Lua; OM would not change it; '
                                      'change it first')


def _check_calls_only(project_dir, text, ref):
    """Refuses when ref ("<controller>-><script>") appears without "(" right after it: OM changes only calls."""
    rx = re.compile(r'(?<![0-9A-Za-z])' + re.escape(ref) + r'(?![(0-9A-Za-z_])')
    if any(rx.search(s) for s in _sources(project_dir, text)):
        raise omplib.OmpError(f'{ref} is not followed by "(" somewhere; OM would not change it; change it first')


def rename_script(project_dir, ctrl, old, new, convert_visual=False):
    """Renames script old of controller ctrl to new: tree node and Script definition name, the files
    scripts/<ctrl>/<old>.lua and .lua.vd, and every "<ctrl>-><old>(" in scripts and event commands (OM rule; TABLE
    values are not changed, as in OM, so one that refers to the script is a leftover and refused). Returns the
    changed script paths under their new names."""
    text = omplib.read_model(project_dir)
    omplib.controller(text, ctrl)
    if old not in omplib.script_names(text, ctrl):
        raise omplib.OmpError(f'{ctrl}: no script {old}')
    tree, script = _script_node(text, ctrl, old)
    _check_new_name(project_dir, text, ctrl, new, own=old)
    _check_calls_only(project_dir, text, f'{ctrl}->{old}')
    _check_plain_lua(project_dir, ctrl, old)
    spans = [tree + (new,), script + (new,)]
    changed = _rewrite(project_dir, text, spans, f'{ctrl}->{old}(', f'{ctrl}->{new}(', convert_visual, tables=False)
    folder = os.path.join(project_dir, 'scripts', ctrl)
    for ext in ('.lua', '.lua.vd'):
        if os.path.isfile(os.path.join(folder, old + ext)):
            os.rename(os.path.join(folder, old + ext), os.path.join(folder, new + ext))
    mine = f'scripts/{ctrl}/{old}.lua'
    return sorted(f'scripts/{ctrl}/{new}.lua' if p == mine else p for p in changed)


# ---------------------------------------------------------------- user features

def _feature_name_span(text, ctrl, name):
    """(start, end) of the name of user feature name in the definedFeaturesList of controller ctrl."""
    c = omplib.controller(text, ctrl)
    span = omplib._own_child_span(text, c['start'], c['end'], 'definedFeaturesList')
    hits = []
    if span and span[2] is not None:
        rx = re.compile(r'<DefinedFeature id="\d+">\s*<name>(' + re.escape(name) + r')</name>')
        hits = list(rx.finditer(text, span[1], span[2]))
    if len(hits) != 1:
        raise omplib.OmpError(f'{ctrl}: no user feature {name}')
    return hits[0].span(1)


def _check_feature_uses(project_dir, text, ref, name):
    """Refuses a rename of user feature name (reference ref "<controller>-><name>") when ref is the start of a longer
    name, or when name is used in code other than through ref (a string such as getVar("name"), the same name on
    another path): the rename would change the wrong name or miss a use. Lua comments do not count."""
    import oml_lint
    longer = re.compile(r'(?<![0-9A-Za-z])' + re.escape(ref) + r'(?=[0-9A-Za-z_])')
    bare = re.compile(r'(?<![0-9A-Za-z_])' + re.escape(name) + r'(?![0-9A-Za-z_])')
    # "<any controller>-><name>": this feature, or a feature of the same name on another controller
    via_ref = re.compile(r'(?<![0-9A-Za-z_])[A-Za-z_][0-9A-Za-z_]*->' + re.escape(name) + r'(?![0-9A-Za-z_])')
    sources = _sources(project_dir, text)
    plain = sources[0]
    if any(longer.search(s) for s in sources):
        raise omplib.OmpError(f'{ref} is also the start of a longer name; the rename would change that name too')
    xml_uses = [m.group(1) for m in re.finditer(r'<(?:string|initValue)>([^<]*)</(?:string|initValue)>', plain)]
    code = [via_ref.sub('', u) for u in xml_uses]
    for src in sources[1:]:
        state = ''
        for line in src.split('\n'):
            _part, comment, state = oml_lint.split_code_comment(line, state)
            # the raw line without its comment: split_code_comment blanks long strings ([[...]]), which must count
            raw = line[:len(line) - len(comment)] if comment and line.endswith(comment) else line
            code.append(via_ref.sub('', raw))
    if any(bare.search(c) for c in code):
        raise omplib.OmpError(f'user feature {name} is used other than as {ref} (getVar/setVar, a string or another '
                              'path); change that first')


def _interface_changes(project_dir, serial, old, new):
    """{path: new text} for the myGrenton interface files (nodes/*/*.json) that name user feature old of the
    controller with technical name serial ("index": "<old>" next to "objectName": "<serial>"). Refuses when a file
    names old in any other way, since the rename would leave it behind."""
    import json
    out = {}
    for p in sorted(Path(project_dir, 'nodes').rglob('*.json')):
        rel = p.relative_to(project_dir).as_posix()
        try:
            with open(p, encoding='utf-8', newline='') as f:
                src = f.read()
            if f'"{old}"' not in src:
                continue
            data = json.loads(src)
        except (UnicodeDecodeError, ValueError) as e:
            raise omplib.OmpError(f'{rel}: not readable as JSON ({e}); check it in Object Manager') from None
        hits = []

        def walk(x):
            """Collects the dicts of x whose index is old."""
            if isinstance(x, dict):
                if x.get('index') == old:
                    hits.append(x)
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(data)
        rx = re.compile(r'"index"(\s*:\s*)"' + re.escape(old) + '"')
        if any(h.get('objectName') != serial for h in hits) or len(rx.findall(src)) != len(hits) \
                or src.count(f'"{old}"') != len(hits):
            raise omplib.OmpError(f'{rel} names {old} other than as a user feature of {serial}; change it in Object '
                                  'Manager')
        out[str(p)] = rx.sub(lambda m: f'"index"{m.group(1)}"{new}"', src)
    return out


def rename_feature(project_dir, ctrl, old, new, convert_visual=False):
    """Renames user feature old of controller ctrl to new: its DefinedFeature name, every "<ctrl>-><old>" in the Lua
    text of every script, in event commands and in TABLE values, and every myGrenton interface entry that names it
    ("index" with the controller's technical name as "objectName"). OM has no such rename (design decision, rule of
    the object rename). Returns (changed script paths, changed interface paths), relative with '/'."""
    text = omplib.read_model(project_dir)
    span = _feature_name_span(text, ctrl, old)
    if old.lower() == new.lower():
        omplib._check_name(new, 'feature')
    else:
        omplib._check_feature_name(project_dir, text, ctrl, new)
    if len(new) > omplib.FEATURE_NAME_MAX:
        raise omplib.OmpError(f'feature name {new} is longer than {omplib.FEATURE_NAME_MAX} characters')
    ref_old, ref_new = f'{ctrl}->{old}', f'{ctrl}->{new}'
    _check_feature_uses(project_dir, text, ref_old, old)
    nodes = _interface_changes(project_dir, omplib.controller(text, ctrl)['name_on_clu'], old, new)
    changed = _rewrite(project_dir, text, [span + (new,)], ref_old, ref_new, convert_visual)
    for path, src in nodes.items():
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(src)
    return changed, sorted(os.path.relpath(p, project_dir).replace(os.sep, '/') for p in nodes)


# ---------------------------------------------------------------- timers

def _timer_template(text, target):
    """Text, tag and line indent of a full timer definition of a controller with the hardware type and interface
    version of the target controller dict; OmpError when the project has none."""
    pat = r'<(HardwarePeripheryCLU|specificObject class="HardwarePeripheryCLU") id="\d+">\s*<clu reference="(\d+)"/>'
    for m in re.finditer(pat, text):
        tag = m.group(1).split()[0]
        end = omplib.element_span(text, m.start(), tag)
        body = text[m.start():end]
        if f'<typeName>{TIMER_TYPE}</typeName>' not in body or '<clu id=' in body:
            continue
        owner = [c for c in omplib.controllers(text) if re.match(r'<clu id="' + m.group(2) + '"', text[c['start']:])]
        if owner and owner[0]['hw_type'] == target['hw_type'] and owner[0]['fw'] == target['fw']:
            return body, tag, omplib._indent_of(text, m.start())
    raise omplib.OmpError(f'no timer of a controller with hardware type {target["hw_type"]} and interface version '
                          f'{target["fw"]} in the project to copy; create the first timer in Object Manager')


def _renumber(body, first_id):
    """body with every id="N" renumbered from first_id and references to them changed; returns (body, next id)."""
    ids = re.findall(r' id="(\d+)"', body)
    mapping = {old: str(first_id + i) for i, old in enumerate(ids)}
    body = re.sub(r' (id|reference)="(\d+)"', lambda m: f' {m.group(1)}="{mapping.get(m.group(2), m.group(2))}"', body)
    return body, first_id + len(ids)


def _set_feature(body, feature, value):
    """body with the initValue of embedded feature feature set to value."""
    pat = r'(<EmbeddedFeature id="\d+">\s*<name>' + feature + r'</name>(?:(?!</EmbeddedFeature>).)*?<initValue>)[^<]*'
    new, n = re.subn(pat, lambda m: m.group(1) + str(value), body, count=1, flags=re.S)
    if n != 1:
        raise omplib.OmpError(f'timer template has no {feature} value')
    return new


def _timer_body(template, clu_xid, name, tech, time_ms, mode):
    """Timer definition text from template (tag HardwarePeripheryCLU) for the target controller."""
    body = re.sub(r'<clu reference="\d+"/>', f'<clu reference="{clu_xid}"/>', template, count=1)
    body = re.sub(r'<name>[^<]*</name>', f'<name>{name}</name>', body, count=1)
    body = re.sub(r'<nameOnCLU>[^<]*</nameOnCLU>', f'<nameOnCLU>{tech}</nameOnCLU>', body, count=1)
    body = re.sub(r'<existsOnCLU>\w+</existsOnCLU>', '<existsOnCLU>false</existsOnCLU>', body, count=1)
    body = re.sub(r'(<commands class="linked-list" id="\d+")>.*?</commands>', r'\1/>', body, flags=re.S)
    body = _set_feature(body, 'Time', int(time_ms))
    return _set_feature(body, 'Mode', int(mode))


def _reindent(body, old_indent, indent):
    """body (first line without indent, other lines starting with old_indent) moved to indent."""
    lines = body.split('\n')
    out = [indent + lines[0]]
    for x in lines[1:]:
        out.append(indent + x[len(old_indent):] if x.startswith(old_indent) else x)
    return '\n'.join(out)


def _free_tech_name(text, rng):
    """'TIM' + 4 random digits not used as a technical name anywhere in the project."""
    used = set(re.findall(r'<nameOnCLU>([^<]+)</nameOnCLU>', text))
    for _ in range(10000):
        cand = TIMER_PREFIX + ''.join(rng.choice('0123456789') for _ in range(4))
        if cand not in used:
            return cand
    raise omplib.OmpError('no free technical timer name')


def add_timer(project_dir, clu_name, name, time_ms, mode, tech=None, seed=None):
    """Adds timer name to controller clu_name with Time time_ms (ms) and Mode mode (0 CountDown, 1 Interval).
    tech: technical name (default random TIMnnnn); seed: random seed for tests. Returns the technical name."""
    if not isinstance(time_ms, int) or not isinstance(mode, int) or mode not in TIMER_MODES or time_ms <= 0:
        raise omplib.OmpError(f'timer {name}: mode must be 0 or 1 and time a positive number of ms')
    text = omplib.read_model(project_dir)
    c = omplib.controller(text, clu_name)
    _check_new_name(project_dir, text, clu_name, name)
    template, tag, old_indent = _timer_template(text, c)
    tech = tech or _free_tech_name(text, random.Random(seed))
    if re.search(r'<nameOnCLU>' + re.escape(tech) + '</nameOnCLU>', text):
        raise omplib.OmpError(f'technical name {tech} already used')
    clu_xid = re.match(r'<clu id="(\d+)"', text[c['start']:]).group(1)
    xid, oid = omplib.next_ids(text)
    if tag != 'HardwarePeripheryCLU':
        template = '<HardwarePeripheryCLU' + template[len('<specificObject class="HardwarePeripheryCLU"'):]
        template = template[:template.rindex('</specificObject>')] + '</HardwarePeripheryCLU>'
    body, nxt = _renumber(_timer_body(template, clu_xid, name, tech, time_ms, mode), xid)
    own = set(re.findall(r' id="(\d+)"', body))
    plist = omplib._own_child_span(text, c['start'], c['end'], 'peripheryList')
    if plist is None:
        raise omplib.OmpError(f'{clu_name} has no peripheryList')
    plist_pos = plist[0]
    before = set(re.findall(r' id="(\d+)"', text[:plist_pos]))
    for ref in re.findall(r'reference="(\d+)"', body):
        if ref not in own and ref not in before:
            raise omplib.OmpError(f'timer template refers to XStream id {ref} defined later; cannot copy it here')
    indent = omplib._indent_of(text, plist[0]) + '  '
    text1, e1 = omplib._insert_child(text, plist, _reindent(body, old_indent, indent) + '\n', 'peripheryList')
    def_pos = text1.index(f'<HardwarePeripheryCLU id="{xid}">')
    node = omplib._controller_node(text1, clu_name)
    child = re.search(r'<children id="\d+"(/?)>', text1[node[0]:node[1]])
    open_start, open_end = node[0] + child.start(), node[0] + child.end()
    close = None if child.group(1) else omplib.element_span(text1, open_start, 'children') - len('</children>')
    i = omplib._indent_of(text1, open_start) + '  '
    # computed outside the f-string: a backslash inside an f-string expression needs Python 3.12
    parent = re.match(r'<TreeObject id=.(\d+)', text1[node[0]:]).group(1)
    tree = (f'{i}<TreeObject id="{nxt}">\n{i}  <name>{name}</name>\n'
            f'{i}  <parent reference="{parent}"/>\n'
            f'{i}  <children id="{nxt + 1}"/>\n{i}  <type>HARDWARE_PERIPHERY</type>\n{i}  <id>{oid}</id>\n'
            f'{i}  <specificObject class="HardwarePeripheryCLU" reference="{xid}"/>\n{i}  <selected>false</selected>\n'
            f'{i}  <link>false</link>\n{i}  <removedLink>false</removedLink>\n{i}  <isDirty>false</isDirty>\n'
            f'{i}</TreeObject>\n')
    text2, e2 = omplib._insert_child(text1, (open_start, open_end, close), tree, 'children')
    if text2.index(f'reference="{xid}"') < def_pos:
        raise omplib.OmpError(f'{clu_name}: the controller definition comes after its tree node; cannot place timer')
    omplib.write_model(project_dir, text2, omplib._compose_edits(e1, e2))
    return tech


# ---------------------------------------------------------------- summaries

def _rename_key(key, old, new):
    """'old.x' -> 'new.x'; other keys unchanged."""
    return new + key[len(old):] if key.startswith(old + '.') else key


def _move_paths(s, moves):
    """Renames the paths of summary s in files and hashes: exact paths of moves {old: new}, or a folder prefix when
    the key ends in '/'."""
    def moved(p):
        for a, b in moves.items():
            if p == a or (a.endswith('/') and p.startswith(a)):
                return b + p[len(a):]
        return p
    s['files'] = sorted(moved(f) for f in s['files'])
    s['hashes'] = {moved(k): v for k, v in s['hashes'].items()}


def _rename_tree_name(s, old, new):
    """Renames one tree object old to new in the object names of summary s: old stays when name_counts shows another
    tree object with that name (a script named like an object of another controller)."""
    counts = s.setdefault('name_counts', {})
    left = counts.get(old, 1) - 1
    if left > 0:
        counts[old] = left
    else:
        counts.pop(old, None)
    counts[new] = counts.get(new, 0) + 1
    s['objects'] = sorted({o for o in s['objects'] if o != old or left > 0} | {new})


def _summary_script_rename(s, r):
    """Applies script rename r (controller, old, new) to summary s in place."""
    ctrl, old, new = r['controller'], r['old'], r['new']
    if ctrl in s['controllers']:
        c = s['controllers'][ctrl]
        c['scripts'] = sorted(new if x == old else x for x in c['scripts'])
    _rename_tree_name(s, old, new)
    _move_paths(s, {f'scripts/{ctrl}/{old}{ext}': f'scripts/{ctrl}/{new}{ext}' for ext in ('.lua', '.lua.vd')})
    s['events'] = {k: [om_replace(c, f'{ctrl}->{old}(', f'{ctrl}->{new}(') for c in v]
                   for k, v in s['events'].items()}


def _summary_feature_rename(s, r):
    """Applies user feature rename r (controller, old, new) to summary s in place."""
    ctrl, old, new = r['controller'], r['old'], r['new']
    if ctrl in s['controllers']:
        c = s['controllers'][ctrl]
        c['features'] = sorted([new] + f[1:] if f[0] == old else f for f in c.get('features', []))
    ref_old, ref_new = f'{ctrl}->{old}', f'{ctrl}->{new}'
    s['events'] = {k: [om_replace(c, ref_old, ref_new) for c in v] for k, v in s['events'].items()}
    s['properties'] = {k: om_replace(v, ref_old, ref_new) for k, v in s['properties'].items()}


def rename_summary(summary, renames):
    """Copy of an omplib.summarize result as it must look after the renames (list of dicts: controller old/new,
    object old/new with controller, or script or user feature old/new with controller): names, keys, file paths and
    references in event commands and property values. File hashes of renamed scripts and script folders move with
    the files; content changes are checked by the caller."""
    import copy
    s = copy.deepcopy(summary)
    for r in renames:
        old, new = r['old'], r['new']
        if r.get('kind') == 'script':
            _summary_script_rename(s, r)
            continue
        if r.get('kind') == 'feature':
            _summary_feature_rename(s, r)
            continue
        if r.get('kind') == 'controller':
            ref_old, ref_new = old + '->', new + '->'
            if old in s['controllers']:
                s['controllers'][new] = s['controllers'].pop(old)
            _move_paths(s, {f'scripts/{old}/': f'scripts/{new}/'})
        else:
            ref_old, ref_new = f'{r["controller"]}->{old}->', f'{r["controller"]}->{new}->'
        _rename_tree_name(s, old, new)
        s['events'] = {_rename_key(k, old, new): [om_replace(c, ref_old, ref_new) for c in v]
                       for k, v in s['events'].items()}
        s['properties'] = {_rename_key(k, old, new): om_replace(v, ref_old, ref_new)
                           for k, v in s['properties'].items()}
    return s


def renamed_event_keys(summary, renames, section='events'):
    """'object.Event' keys (section 'events') or 'object.property' keys (section 'properties'), with the new names,
    whose commands or values the renames change."""
    keys = set()
    values = summary[section]
    for r in renames:
        empty = {'events': {}, 'properties': {}, 'objects': [], 'files': [], 'hashes': {}, 'controllers': {}}
        one = rename_summary({**empty, section: values}, [r])[section]
        rk = (lambda k: k) if r.get('kind') in ('script', 'feature') else (lambda k: _rename_key(k, r['old'], r['new']))
        old_by_new = {rk(k): v for k, v in values.items()}
        keys = {rk(k) for k in keys}
        keys |= {k for k, v in one.items() if old_by_new.get(k) != v}
        values = one
    return sorted(keys)
