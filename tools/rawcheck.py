"""rawcheck: checks the indexes used by RAW-ALLOWED scripts against the module interfaces of the project.

Raw generated forms (obj:get/set/execute/add_event with an index, setVar/getVar) are forbidden in scripts unless the
operator ordered them; such a script carries `-- RAW-ALLOWED: op. YYYY-MM-DD <reason>` in its header (op. 2026-11-30,
docs/03-oml-generator.md rule 12). An index means something only for one module interface: the same number can name
another feature or method after a module or firmware change. This module resolves every raw call of such scripts
against the interfaces in system-gm.json (tools/interfaces.py):
- object given by its technical name (DIM1000 or rawget(_G, "DIM1000")) and a static index (number or a
  `local NAME = <number>` constant of the file): ERROR when the object's interface has no such index for that call
  kind, else an OK line with the name the index has;
- `<controller>:execute(0, ...)`: the generator's remote-call form, accepted;
- object or index known only at run time: WARN naming the script, the call, the index and what the index means on
  each class the script names (technical names of its controller's objects or class names in its text);
- getVar/setVar with a literal name: ERROR when the controller has no such user feature.
Library use: check(project_dir) -> (errors, warnings, ok_lines), each a list of strings.
"""
import os
import re
from pathlib import Path

import interfaces
import oml_lint
import omplib

KIND_RE = r'(get|set|execute|add_event)'
OBJ_RE = r'([A-Za-z_][\w.]*)'
IDX_RE = r'(-?\d+|[A-Za-z_]\w*)'
CALL_PATTERNS = [
    re.compile(OBJ_RE + r'\s*:\s*' + KIND_RE + r'\s*\(\s*' + IDX_RE),                          # obj:get(0)
    re.compile(r'\bpcall\s*\(\s*' + OBJ_RE + r'\.' + KIND_RE + r'\s*,\s*[\w.]+\s*,\s*' + IDX_RE),  # pcall(o.get, o, 0)
    re.compile(OBJ_RE + r'\.' + KIND_RE + r'\s*\(\s*[\w.]+\s*,\s*' + IDX_RE),                  # o.get(o, 0)
]
ALIAS_RE = re.compile(r'\blocal\s+([A-Za-z_]\w*)\s*=\s*' + OBJ_RE + r'\.' + KIND_RE + r'\s*$')
CONST_RE = re.compile(r'^\s*local\s+([A-Za-z_]\w*)\s*=\s*(-?\d+)\s*(?:--.*)?$')
VAR_RE = re.compile(r'\b(getVar|setVar)\s*\(\s*"(\w+)"')
RAWGET_RE = re.compile(r'rawget\s*\(\s*_G\s*,\s*"(\w+)"\s*\)')
REMOTE_CALL_INDEX = 0   # <controller>:execute(0, "<lua>") is the generator's remote-call form (from OM code)


def _code_lines(text):
    """(line number, code without comments) of every line; string literals are kept, long strings blanked."""
    out, state = [], ''
    for n, line in enumerate(text.replace('\r', '').split('\n'), 1):
        code, _comment, state = oml_lint.split_code_comment(line, state)
        out.append((n, code))
    return out


def _calls(lines):
    """(line, object expression, kind, index expression) of every raw call, aliases of obj.kind included. String
    contents are not searched (text sent to another controller runs there); rawget(_G, "X") counts as X."""
    aliases, out = {}, []
    for n, code in lines:
        code = oml_lint.strip_strings(RAWGET_RE.sub(lambda r: r.group(1), code))
        m = ALIAS_RE.search(code)
        if m:
            aliases[m.group(1)] = (m.group(2), m.group(3))
        for rx in CALL_PATTERNS:
            for c in rx.finditer(code):
                out.append((n, c.group(1), c.group(2), c.group(3)))
        for name, (obj, kind) in aliases.items():
            rx = r'(?:\bpcall\s*\(\s*' + name + r'\s*,|\b' + name + r'\s*\()\s*([\w.]+)\s*,\s*' + IDX_RE
            for c in re.finditer(rx, code):
                out.append((n, c.group(1), kind, c.group(2)))
    return out


def _index(expr, consts):
    """Integer value of an index expression (number or file constant), or None."""
    if re.fullmatch(r'-?\d+', expr):
        return int(expr)
    return consts.get(expr)


def _tech(expr, techs):
    """Technical name an object expression names statically, or None."""
    return expr if expr in techs else None


def _assumed_classes(text, lines, own, all_types):
    """Classes the script names: types of its controller's objects whose technical names appear in the code, plus
    class names written anywhere in the file (comments included)."""
    words = set()
    for _n, code in lines:
        words.update(re.findall(r'\w+', code))
    found = {own[w]['type'] for w in words if w in own}
    found.update(t for t in all_types if re.search(r'(?<![\w])' + re.escape(t) + r'(?![\w])', text))
    return sorted(found)


def _meanings(objects, cls, kind, idx):
    """'Name' (or 'A|B' when interfaces differ) of index idx for kind on every object of class cls, or 'undefined'."""
    names = sorted({o['indexes'][kind].get(idx, 'undefined') for o in objects if o['type'] == cls})
    return '|'.join(names) or 'undefined'


def _check_call(where, call, ctx):
    """One raw call: returns ('error'|'warn'|'ok', message)."""
    _n, obj, kind, idx_expr = call
    label = f'{where} {kind}({idx_expr})'
    idx = _index(idx_expr, ctx['consts'])
    tech = _tech(obj, ctx['techs'])
    if idx is None:
        return 'warn', f'{label}: index not static; check it by hand against the interface'
    if tech is None:
        classes = ', '.join(f'{c} {kind} {idx}={_meanings(ctx["objects"], c, kind, idx)}' for c in ctx['classes'])
        return 'warn', f'{label} on a run-time object {obj}: classes named in the script: {classes or "none"}'
    target = ctx['techs'][tech]
    if target['is_controller'] and kind == 'execute' and idx == REMOTE_CALL_INDEX:
        return 'ok', f'{label} on {tech}: remote call form'
    name = target['indexes'][kind].get(idx)
    if name is None:
        return 'error', f'{label}: {tech} ({target["type"]}) has no {kind} index {idx} in its interface'
    return 'ok', f'{label} on {tech} ({target["type"]}) = {name}'


def _context(gm_ctrl, gm_all, text, lines):
    """Lookup data for the raw calls of one script on controller gm_ctrl."""
    own = {o['tech']: o for o in gm_ctrl['objects']}
    techs = {t: dict(o, is_controller=False) for t, o in own.items()}
    for c in gm_all:
        techs[c['tech']] = {'type': 'controller', 'indexes': c['indexes'], 'is_controller': True}
    objects = [o for c in gm_all for o in c['objects']]
    consts = {}
    for _n, code in lines:
        m = CONST_RE.match(code)
        if m:
            consts[m.group(1)] = int(m.group(2))
    classes = _assumed_classes(text, lines, own, {o['type'] for o in objects})
    return {'techs': techs, 'objects': objects, 'consts': consts, 'classes': classes}


def check_script(where, text, gm_ctrl, gm_all, user_features):
    """Raw calls of one RAW-ALLOWED script; returns (errors, warnings, ok_lines)."""
    errors, warns, oks = [], [], []
    lines = _code_lines(text)
    ctx = _context(gm_ctrl, gm_all, text, lines)
    target = {'error': errors, 'warn': warns, 'ok': oks}
    for call in _calls(lines):
        level, msg = _check_call(f'{where}:{call[0]}', call, ctx)
        target[level].append(msg)
    for n, code in lines:
        for fn, name in VAR_RE.findall(code):
            if name not in user_features:
                errors.append(f'{where}:{n} {fn}("{name}"): no user feature {name} on this controller')
    return errors, warns, oks


def raw_allowed_scripts(project_dir):
    """(controller, script name, text) of every script whose header carries a valid RAW-ALLOWED line."""
    out = []
    root = os.path.join(project_dir, 'scripts')
    for clu in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        d = os.path.join(root, clu)
        for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if f.endswith('.lua'):
                text = Path(d, f).read_text(encoding='utf-8', errors='replace')
                if oml_lint.raw_allowed(text) is True:
                    out.append((clu, f[:-4], text))
    return out


def check(project_dir):
    """Checks every RAW-ALLOWED script of the unpacked project; returns (errors, warnings, ok_lines)."""
    scripts = raw_allowed_scripts(project_dir)
    if not scripts:
        return [], [], []
    try:
        gm_all = interfaces.load(project_dir)
    except ValueError as e:
        return [f'system-gm.json does not parse: {e}'], [], []
    if gm_all is None:
        return ['system-gm.json lists no controllers: the indexes of RAW-ALLOWED scripts cannot be checked'], [], []
    features = {name: {f[0] for f in c['features']} for name, c in omplib.summarize(project_dir)['controllers'].items()}
    errors, warns, oks = [], [], []
    techs = {c['name']: c['name_on_clu'] for c in omplib.controllers(omplib.read_model(project_dir))}
    for clu, name, text in scripts:
        gm_ctrl = interfaces.controller(gm_all, clu, techs.get(clu))
        if gm_ctrl is None:
            errors.append(f'{clu}/{name}: controller not in system-gm.json; indexes cannot be checked')
            continue
        e, w, o = check_script(f'{clu}/{name}.lua', text, gm_ctrl, gm_all, features.get(clu, set()))
        errors += e
        warns += w
        oks += o
    return errors, warns, oks
