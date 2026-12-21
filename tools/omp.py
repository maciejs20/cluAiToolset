"""omp: command line for Object Manager project packages (.omp). Uses omplib.

Commands (paths are files or directories; a directory is an unpacked project):
  unpack <file.omp> <dir>                 extract a package into an empty directory
  check <dir>                             static checks; exit 1 on errors
  summary <dir|file.omp>                  JSON model summary (controllers, scripts, features, objects, properties)
  diff <old dir|omp> <new dir|omp> [--manifest <manifest.json>]
                                          what was removed, added, changed; exit 1 when anything was removed;
                                          with --manifest the manifest's renames are applied to the old side first
                                          (a renamed item is then not reported as removed and added)
  raw <dir|file.omp>                      check the indexes of RAW-ALLOWED scripts against the module interfaces
                                          (tools/rawcheck.py); exit 1 on a mismatch
  controllers <dir|file.omp>              name, serial number, IP address and persist=yes|no (user features can be
                                          persistent) of every controller, as CLU discovery in Object Manager shows
                                          them (handover check against the wrong project)
  features <dir|file.omp>                 one line per user feature: 'feature: <controller> <name> type=<TYPE>
                                          default=<value> persist=yes|no', sorted, then 'features: <n>'
  scripts <dir|file.omp>                  one line per script: 'script: <controller> <name>(<param> <TYPE>, ...)
                                          <purpose>', sorted by controller, then name, then 'scripts: <n>';
                                          purpose = first comment line of the script file that is not its name
                                          (leading '--' and a 'Word:' prefix removed, at most 100 characters)
  modules <dir|file.omp> [<controller>]   per controller and module (sorted by serial): 'module: <controller>
                                          serial=<moduleID> class=<moduleClass> fw=<firmware>.<version>
                                          active=<true|false> io=<TYPE:count ...>', then one indented line per IO
                                          object '  <name> (<nameOnCLU>, <type>)'; 'modules: <n>'; objects without
                                          a module (virtual objects) are not listed; two entries with one
                                          moduleID are printed separately
  refs <dir|file.omp> <object>            every use of an object (whole OML name), one line each: 'script:
                                          <controller>/<script>.lua:<line>: <text>', 'event: <object>.<event>:
                                          <commands>' (its own events), 'event-call: <owner>.<event>: <command>'
                                          (commands of other objects), 'property: <owner>.<property>=<value>';
                                          then 'refs: <n>'; exit 1 when the object does not exist
  thermostats <dir|file.omp>              thermostat settings and decoded weekly schedules (tools/thermostat.py)
  build <manifest.json> (--om-home DIR | --no-transpile) [--keep-work DIR]
                                          --keep-work keeps the work directory and, with --om-home, the generated
                                          Lua of every controller in DIR/generated/<controller>/
                                          build a new package from a manifest (docs/02-project-package.md); without
                                          --om-home the generator check is skipped and the package is a draft
                                          (last line "build: DRAFT <file>" instead of "build: OK <file>")
Usage: python3 -I omp.py <command> ...
"""
import collections
import json
import os
import re
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyver  # noqa: E402
pyver.require('omp.py')
import omplib  # noqa: E402
import ompedit  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION_RE = re.compile(r'^\d+\.\d+\.\d+$')


def load_project(path):
    """Unpacked project dir for path; an .omp file is unpacked into a temporary directory (caller cleans up). The
    temporary directory is removed again when the file cannot be unpacked (missing, not a zip, unsafe paths)."""
    if os.path.isdir(path):
        return path, None
    if not os.path.isfile(path):
        raise omplib.OmpError(f'no such package or project directory: {path}')
    tmp = tempfile.mkdtemp(prefix='omp_')
    try:
        d = os.path.join(tmp, 'p')
        omplib.unpack(path, d)
    except (omplib.OmpError, OSError, zipfile.BadZipFile) as e:
        shutil.rmtree(tmp, ignore_errors=True)
        raise omplib.OmpError(f'{path}: cannot unpack: {e}')
    return d, tmp


def cmd_check(args):
    """Prints errors and warnings; returns 1 when there are errors."""
    errors, warns = omplib.check_project(args[0])
    for e in errors:
        print('ERROR', e)
    for w in warns:
        print('WARN ', w)
    print(f'check: errors={len(errors)} warnings={len(warns)}')
    return 1 if errors else 0


def cmd_summary(args):
    """Prints the JSON summary of a project or package."""
    d, tmp = load_project(args[0])
    try:
        s = omplib.summarize(d)
        s.pop('event_commands')
        s.pop('hashes')
        print(json.dumps(s, indent=1, ensure_ascii=False))
    finally:
        if tmp:
            shutil.rmtree(tmp)
    return 0


def cmd_features(args):
    """Prints one 'feature: <controller> <name> type=<T> default=<v> persist=yes|no' line per user feature of a
    project or package (sorted by controller, then name; same model reading as summary) and 'features: <n>'."""
    if len(args) != 1:
        raise omplib.OmpError('usage: omp.py features <dir|file.omp>')
    d, tmp = load_project(args[0])
    try:
        ctrls = omplib.summarize(d)['controllers']
    finally:
        if tmp:
            shutil.rmtree(tmp)
    rows = sorted((c, f[0], f[1], f[2], 'yes' if f[3] == 'true' else 'no')
                  for c, v in ctrls.items() for f in v['features'])
    for c, name, ftype, default, persist in rows:
        print(f'feature: {c} {name} type={ftype} default={default} persist={persist}')
    print(f'features: {len(rows)}')
    return 0


PURPOSE_MAX = 100  # characters of the purpose shown by `omp.py scripts`
PURPOSE_PREFIX_RE = re.compile(r'^\w+:\s*')  # a leading word with a colon: "Cel:", "Purpose:"


def script_purpose(project_dir, controller, name):
    """Purpose of a script for `omp.py scripts`: the first comment line of the leading comment block of
    scripts/<controller>/<name>.lua that is not just the script's name, without the leading '--' and a leading
    'Word:' prefix, cut to PURPOSE_MAX characters; '' when there is none or the file cannot be read."""
    try:
        text = Path(project_dir, 'scripts', controller, name + '.lua').read_text(encoding='utf-8', errors='replace')
    except OSError:
        return ''
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if not line.startswith('--'):
            break
        body = line[2:].strip()
        if body and body != name:
            return PURPOSE_PREFIX_RE.sub('', body)[:PURPOSE_MAX].rstrip()
    return ''


def cmd_scripts(args):
    """Prints one 'script: <controller> <name>(<param> <TYPE>, ...) <purpose>' line per script of a project or
    package (sorted by controller, then name; parameters from the model, purpose from the script file) and
    'scripts: <n>'."""
    if len(args) != 1:
        raise omplib.OmpError('usage: omp.py scripts <dir|file.omp>')
    d, tmp = load_project(args[0])
    try:
        text = omplib.read_model(d)
        names = [x['name'] for x in omplib.controllers(text)]
        rows = sorted((c, n, ps, script_purpose(d, c, n))
                      for c in names for n, ps in omplib.script_params(text, c).items())
    finally:
        if tmp:
            shutil.rmtree(tmp)
    for c, n, ps, purpose in rows:
        sig = ', '.join(f'{pn} {pt}' for pn, pt in ps)
        print(f'script: {c} {n}({sig}) {purpose}'.rstrip())
    print(f'scripts: {len(rows)}')
    return 0


def cmd_modules(args):
    """Prints the modules of a project or package per controller (optionally only controller args[1]): a 'module:'
    line per module entry with its IO counts, one indented line per IO object, then 'modules: <n>'."""
    if len(args) not in (1, 2):
        raise omplib.OmpError('usage: omp.py modules <dir|file.omp> [<controller>]')
    d, tmp = load_project(args[0])
    try:
        mods = omplib.modules(omplib.read_model(d))
    finally:
        if tmp:
            shutil.rmtree(tmp)
    if len(args) == 2 and args[1] not in mods:
        raise omplib.OmpError(f'no modules for controller {args[1]}; with modules: {sorted(mods)}')
    n = 0
    for c in sorted(mods):
        if len(args) == 2 and c != args[1]:
            continue
        for m in mods[c]:
            counts = collections.Counter(io[2] for io in m['ios'])
            io = ' '.join(f'{t}:{k}' for t, k in sorted(counts.items()))
            print(f"module: {c} serial={m['serial']} class={m['class']} fw={m['fw']} active={m['active']} io={io}")
            for name, on_clu, ty in m['ios']:
                print(f'  {name} ({on_clu}, {ty})')
            n += 1
    print(f'modules: {n}')
    return 0


def script_refs(project_dir, text, name):
    """['script: <controller>/<script>.lua:<line>: <stripped line>', ...] for every script line of the project that
    contains name as a whole OML name (O1 does not match O10), sorted by controller, file, line."""
    pat = re.compile(r'(?<![\w])' + re.escape(name) + r'(?![\w])')
    out = []
    for c in sorted(x['name'] for x in omplib.controllers(text)):
        folder = Path(project_dir, 'scripts', c)
        for f in sorted(folder.glob('*.lua')) if folder.is_dir() else []:
            lines = f.read_text(encoding='utf-8', errors='replace').splitlines()
            out.extend(f'script: {c}/{f.name}:{i}: {s.strip()}' for i, s in enumerate(lines, 1) if pat.search(s))
    return out


def cmd_refs(args):
    """Prints every use of an object (scripts, its own events, event commands of other objects, property values) and
    'refs: <n>'; returns 1 when the object does not exist."""
    if len(args) != 2:
        raise omplib.OmpError('usage: omp.py refs <dir|file.omp> <object name>')
    d, tmp = load_project(args[0])
    try:
        text = omplib.read_model(d)
        if not omplib.object_exists(text, args[1]):
            print(f'ERROR object {args[1]} not found')
            return 1
        lines = script_refs(d, text, args[1])
        own, calls, props = omplib.object_mentions(text, args[1])
    finally:
        if tmp:
            shutil.rmtree(tmp)
    lines += [f"event: {k}: {'; '.join(cmds)}" for k, cmds in own]
    lines += [f'event-call: {k}: {c}' for k, c in calls]
    lines += [f'property: {k}={v}' for k, v in props]
    print('\n'.join(lines + [f'refs: {len(lines)}']))
    return 0


def print_controllers(project_dir):
    """Prints one 'controller: <name> serial=<n> ip=<a> persist=yes|no' line per controller of an unpacked project;
    persist says whether OM offers "persist" for a user feature there (omplib.persistence_supported)."""
    text = omplib.read_model(project_dir)
    for c, (name, serial, ip) in zip(omplib.controllers(text), omplib.controller_identity(text)):
        persist = 'yes' if omplib.persistence_supported(c) else 'no'
        print(f'controller: {name} serial={serial or "-"} ip={ip or "-"} persist={persist}')


def cmd_controllers(args):
    """Prints the controller identity lines of a project or package."""
    if len(args) != 1:
        raise omplib.OmpError('usage: omp.py controllers <dir|file.omp>')
    d, tmp = load_project(args[0])
    try:
        print_controllers(d)
    finally:
        if tmp:
            shutil.rmtree(tmp)
    return 0


def cmd_diff(args):
    """Prints the model difference; returns 1 when something was removed. No temporary copy is left behind, also
    when the second input cannot be read."""
    manifest = _opt(args, '--manifest')
    renames = json.loads(Path(manifest).read_text(encoding='utf-8')).get('renames', []) if manifest else []
    old, t1 = load_project(args[0])
    t2 = None
    try:
        new, t2 = load_project(args[1])
        d = omplib.diff_summaries(_renamed_summary(old, renames), omplib.summarize(new))
    finally:
        for t in (t1, t2):
            if t:
                shutil.rmtree(t, ignore_errors=True)
    for kind in ('removed', 'added', 'changed'):
        for line in d[kind]:
            print(f'{kind.upper():8} {line}')
    print(f'diff: removed={len(d["removed"])} added={len(d["added"])} changed={len(d["changed"])}')
    return 1 if d['removed'] else 0


def folder_moves(renames):
    """Package entry moves for the renames in order: first the files of renamed scripts
    ('scripts/<original controller>/<original>.lua.vd' and '.lua' to their final controller folder and name), then
    {'scripts/<original>/': 'scripts/<final>/'} for the controllers (A to B then B to C gives A to C). A controller or
    script renamed back to its own name is left out."""
    final = {}            # original controller name to its name at this point
    scripts = {}          # (original controller, original script) to the script name at this point
    for r in renames:
        if r['kind'] == 'script':
            orig = next((k for k, v in final.items() if v == r['controller']), r['controller'])
            key = next((k for k, v in scripts.items() if k[0] == orig and v == r['old']), (orig, r['old']))
            scripts[key] = r['new']
            continue
        if r['kind'] != 'controller':
            continue
        hit = [k for k, v in final.items() if v == r['old']]
        for k in hit:
            final[k] = r['new']
        if not hit:
            final[r['old']] = r['new']
    moves = {}
    for (ctrl, name), new in scripts.items():
        if new != name:
            for ext in ('.lua.vd', '.lua'):
                moves[f'scripts/{ctrl}/{name}{ext}'] = f'scripts/{final.get(ctrl, ctrl)}/{new}{ext}'
    moves.update({f'scripts/{k}/': f'scripts/{v}/' for k, v in final.items() if k != v})
    return moves


def _renamed_summary(project_dir, renames):
    """Summary of project_dir with the renames of a manifest applied in order (object renames name their controller
    as it is called at that point)."""
    current = {}          # original controller name to its name at this point
    original = {}         # object name at this point to its name in project_dir
    summary = omplib.summarize(project_dir)
    for r in renames:
        r = dict(r)
        if r['kind'] == 'controller':
            hit = [k for k, v in current.items() if v == r['old']]
            for k in hit:
                current[k] = r['new']
            if not hit:
                current[r['old']] = r['new']
        elif r['kind'] == 'object':
            owner = omplib.object_controller(project_dir, original.get(r['old'], r['old']))
            original[r['new']] = original.pop(r['old'], r['old'])
            r['controller'] = current.get(owner, owner)
        summary = ompedit.rename_summary(summary, [r])
    return summary


def report_raw(project_dir, verbose=False):
    """Runs rawcheck on the project and prints its result; returns the number of errors. ERROR and WARN lines are
    always printed, OK lines only when verbose."""
    import rawcheck
    errors, warns, oks = rawcheck.check(project_dir)
    for e in errors:
        print('ERROR', e)
    for w in warns:
        print('WARN ', w)
    for o in oks if verbose else []:
        print('OK   ', o)
    n = len(rawcheck.raw_allowed_scripts(project_dir))
    print(f'raw index: scripts={n} resolved={len(oks)} dynamic={len(warns)} errors={len(errors)}')
    return len(errors)


def cmd_raw(args):
    """Prints the RAW-ALLOWED index check of a project or package; returns 1 on a mismatch."""
    d, tmp = load_project(args[0])
    try:
        return 1 if report_raw(d, verbose=True) else 0
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- build

def read_manifest(path):
    """Loads and validates a build manifest; relative paths are resolved against the manifest directory."""
    m = json.loads(Path(path).read_text(encoding='utf-8'))
    base_dir = os.path.dirname(os.path.abspath(path))
    for key in ('base', 'output', 'version'):
        if key not in m:
            raise omplib.OmpError(f'manifest: missing "{key}"')
    if not VERSION_RE.match(m['version']):
        raise omplib.OmpError('manifest: version must be MAJOR.MINOR.PATCH')
    m['base'] = os.path.join(base_dir, m['base'])
    m['output'] = os.path.join(base_dir, m['output'])
    if not any(m.get(k) for k in ('scripts', 'features', 'properties', 'events', 'renames', 'timers')):
        raise omplib.OmpError('manifest: nothing to change')
    for r in m.get('renames', []):
        if r.get('kind') not in ('controller', 'object', 'script', 'feature') or not r.get('old') or not r.get('new'):
            raise omplib.OmpError('manifest: a rename needs kind (controller, object, script or feature), old and new')
        if r['kind'] in ('script', 'feature') and not r.get('controller'):
            raise omplib.OmpError(f'manifest: a {r["kind"]} rename needs controller (its name at that point)')
    if not os.path.basename(m['output']).endswith('-' + m['version'] + '.omp'):
        raise omplib.OmpError('manifest: output file name must end with -<version>.omp')
    if os.path.exists(m['output']):
        raise omplib.OmpError(f'output exists, refusing to overwrite: {m["output"]}')
    _check_version_order(m)
    for s in m.get('scripts', []):
        s['source'] = os.path.join(base_dir, s['source'])
        if not os.path.isfile(s['source']):
            raise omplib.OmpError(f'manifest: missing source {s["source"]}')
    return m


def _version_of(path):
    """(major, minor, patch) from a file name ending in -x.y.z.omp, or None."""
    mm = re.search(r'-(\d+)\.(\d+)\.(\d+)\.omp$', os.path.basename(path))
    return tuple(int(x) for x in mm.groups()) if mm else None


def _check_version_order(m):
    """The new version must be higher than the base package and every versioned package next to the output."""
    new = tuple(int(x) for x in m['version'].split('.'))
    others = [m['base']] + [os.path.join(os.path.dirname(m['output']), f)
                            for f in os.listdir(os.path.dirname(m['output']) or '.') if f.endswith('.omp')]
    for path in others:
        v = _version_of(path)
        if v is not None and v >= new:
            raise omplib.OmpError(f'version {m["version"]} is not higher than {os.path.basename(path)}')


def apply_renames(m, work):
    """Applies the renames and new timers of manifest m; returns the script files whose text a rename changed
    (relative paths in the renamed project). Object renames record their controller in the manifest entry; the
    myGrenton interface files a feature rename changed go to m['_rename_nodes']."""
    changed, nodes = [], []
    convert = bool(m.get('convert_visual'))
    for r in m.get('renames', []):
        if r['kind'] == 'feature':
            files, ifaces = ompedit.rename_feature(work, r['controller'], r['old'], r['new'], convert)
            changed += files
            nodes += ifaces
        elif r['kind'] == 'controller':
            changed = [p.replace(f'scripts/{r["old"]}/', f'scripts/{r["new"]}/', 1) for p in changed]
            changed += ompedit.rename_controller(work, r['old'], r['new'], convert)
        elif r['kind'] == 'script':
            prefix = f'scripts/{r["controller"]}/'
            changed = [prefix + r['new'] + '.lua' if p == prefix + r['old'] + '.lua' else p for p in changed]
            changed += ompedit.rename_script(work, r['controller'], r['old'], r['new'], convert)
        else:
            r['controller'] = omplib.object_controller(work, r['old'])
            changed += ompedit.rename_object(work, r['old'], r['new'], convert)
    for t in m.get('timers', []):
        t['tech'] = ompedit.add_timer(work, t['controller'], t['name'], t['time_ms'], t.get('mode', 1), t.get('tech'))
    m['_rename_files'] = sorted(set(changed))
    m['_rename_nodes'] = sorted(set(nodes))
    return m['_rename_files']


def apply_manifest(m, work):
    """Applies renames, timers, features, scripts, properties and event commands of manifest m to the unpacked
    project work and sets the send flag of every touched controller."""
    apply_renames(m, work)
    for f in m.get('features', []):
        omplib.add_feature(work, f['controller'], f['name'], f.get('type', 'NUMBER'), f.get('default', '0'),
                           f.get('persist', False))
    for s in m.get('scripts', []):
        target = os.path.join(work, 'scripts', s['controller'], s['name'] + '.lua')
        if s.get('new'):
            omplib.add_script(work, s['controller'], s['name'], s['source'], s.get('params'))
        elif not os.path.exists(target):
            raise omplib.OmpError(f'script {s["controller"]}/{s["name"]} does not exist; set "new": true')
        else:
            shutil.copyfile(s['source'], target)
    for p in m.get('properties', []):
        omplib.set_property(work, p['object'], p['property'], p['old'], p['new'])
    for e in m.get('events', []):
        omplib.set_event_commands(work, e['object'], e['event'], e['commands'])
    for name in touched_controllers(m, work):
        omplib.mark_dirty(work, name)
    for v in m.get('version_check', []):
        path = os.path.join(work, 'scripts', v['controller'], v['script'] + '.lua')
        text = Path(path).read_text(encoding='utf-8')
        if f'local PROJECT_VERSION = "{m["version"]}"' not in text:
            raise omplib.OmpError(f'{v["controller"]}/{v["script"]}: PROJECT_VERSION is not "{m["version"]}"')


def touched_controllers(m, work):
    """Sorted names of the controllers whose configuration the manifest changes (they must be sent again): owners of
    new features, scripts, timers, changed properties and events, renamed controllers, objects and scripts, and every
    controller with a script or an event command that a rename changed."""
    names = {f['controller'] for f in m.get('features', [])} | {s['controller'] for s in m.get('scripts', [])}
    names |= {t['controller'] for t in m.get('timers', [])}
    for p in m.get('properties', []) + m.get('events', []):
        names.add(omplib.object_controller(work, p['object']))
    ctrls = {c['name'] for c in omplib.controllers(omplib.read_model(work))}
    for r in m.get('renames', []):
        names.add(r['new'] if r['kind'] == 'controller' else r['controller'])
    names |= {p.split('/')[1] for p in m.get('_rename_files', [])}
    for key in m.get('_rename_events', []) + m.get('_rename_props', []):
        owner = key.split('.')[0]
        names.add(owner if owner in ctrls else omplib.object_controller(work, owner))
    # an object renamed between two renames of its controller names a controller that no longer exists; the final
    # controller is in the set through its own rename
    return sorted(names & ctrls)


def _event_change(e, base_events):
    """The diff line expected for one manifest event entry, given the base model's event commands."""
    key = e['object'] + '.' + e['event']
    return f"event {key}: {base_events.get(key, [])} -> {e['commands']}"


def expected_changes(m):
    """Lines that diff_summaries must report as 'added' and 'changed' for manifest m, nothing else."""
    added, changed = set(), set()
    for f in m.get('features', []):
        added.add(f'{f["controller"]} feature {f["name"]}')
    model_edit = bool(m.get('features') or m.get('properties') or m.get('events'))
    optional = {'content system.xml'}
    for s in m.get('scripts', []):
        if s.get('new'):
            model_edit = True
            added.update({f'{s["controller"]} script {s["name"]}', f'object {s["name"]}',
                          f'file scripts/{s["controller"]}/{s["name"]}.lua',
                          f'file scripts/{s["controller"]}/{s["name"]}.lua.vd'})
        else:
            changed.add(f'content scripts/{s["controller"]}/{s["name"]}.lua')
    for p in m.get('properties', []):
        changed.add(f'property {p["object"]}.{p["property"]}: {p["old"]} -> {p["new"]}')
    for t in m.get('timers', []):
        model_edit = True
        added.update({f'object {t["name"]}', f'property {t["name"]}.Time', f'property {t["name"]}.Mode'})
    if m.get('renames'):
        model_edit = True
        optional |= {f'content {p}' for p in m.get('_rename_files', []) + m.get('_rename_nodes', [])}
    if model_edit:
        changed.add('content system.xml')
    return added, changed, optional


def verify_diff(before, after, m):
    """Fails unless the model difference is exactly what the manifest asked for (nothing lost, nothing extra).
    Renames are applied to the before summary first (ompedit.rename_summary): a renamed item is not a loss."""
    before = ompedit.rename_summary(before, m.get('renames', []))
    d = omplib.diff_summaries(before, after)
    added, changed, optional = expected_changes(m)
    changed |= {f'content {p}' for p in m.get('_rename_files', []) + m.get('_rename_nodes', [])}
    changed = changed | {_event_change(e, before.get('events', {})) for e in m.get('events', [])
                         if before.get('events', {}).get(e['object'] + '.' + e['event'], []) != e['commands']}
    # the send flag of a touched controller may change from false to true, nothing else
    touched = set(m.get('_touched', []))
    flags = {x for x in d['changed'] if x.startswith('controller ') and x.endswith('send flag: false -> true')
             and x.split()[1] in touched}
    if flags:
        flags = flags | {'content system.xml'}
    changed = changed | flags
    optional = optional | flags
    problems = [f'removed: {x}' for x in d['removed']]
    problems += [f'unexpected added: {x}' for x in sorted(set(d['added']) - added)]
    problems += [f'missing added: {x}' for x in sorted(added - set(d['added']))]
    problems += [f'unexpected change: {x}' for x in sorted(set(d['changed']) - changed)]
    # a script copied with identical content is not an error, but every other expected change must be there
    missing = {x for x in changed - set(d['changed']) - optional if not x.startswith('content scripts/')}
    problems += [f'missing change: {x}' for x in sorted(missing)]
    if problems:
        raise omplib.OmpError('model difference does not match the manifest:\n  ' + '\n  '.join(problems))
    return d


def transpile_check(work, om_home, keep_to=None):
    """Runs the OM generator and check_generated with luac; raises on generator failures, commented OML lines or
    syntax errors. When keep_to is given, the generated Lua tree (<controller>/<script>.lua) is copied there before
    the temporary one is removed. Works on Linux, macOS and Windows (om_generate.py, luatools.py)."""
    import check_generated
    import luatools
    import om_generate
    luac = luatools.find('luac')
    if luac is None:
        raise omplib.OmpError('luac 5.3 not found (python3 -I tools/luatools.py shows how to install it)')
    out = tempfile.mkdtemp(prefix='omp_gen_')
    try:
        try:
            code, summary, problems = om_generate.generate(om_home, work, out)
        except RuntimeError as e:
            raise omplib.OmpError(f'generator: {e}')
        for p in problems:
            print(p)
        print('generator:', summary)
        if code or problems:
            raise omplib.OmpError('generator failed or skipped scripts')
        os.environ.update(luatools.run_env())
        rc = check_generated.main(['check_generated', out, os.path.join(work, 'scripts'), luac])
        if rc:
            raise omplib.OmpError('generated code check failed (commented OML lines or syntax errors)')
        if keep_to:
            shutil.copytree(out, keep_to)
    finally:
        shutil.rmtree(out, ignore_errors=True)


def cmd_build(args):
    """Builds the package of a manifest; prints each stage result; returns 0 only when every stage passed."""
    om_home = _opt(args, '--om-home')
    keep = _opt(args, '--keep-work')
    no_transpile = '--no-transpile' in args
    if no_transpile:
        args.remove('--no-transpile')
    if not om_home and not no_transpile:
        raise omplib.OmpError('pass --om-home <Object Manager dir> (or --no-transpile for a draft package)')
    m = read_manifest(args[0])
    tmp = tempfile.mkdtemp(prefix='omp_build_')
    work = keep or os.path.join(tmp, 'work')
    try:
        omplib.unpack(m['base'], work)
        before = omplib.summarize(work)
        apply_manifest(m, work)
        m['_rename_events'] = ompedit.renamed_event_keys(before, m.get('renames', []))
        m['_rename_props'] = ompedit.renamed_event_keys(before, m.get('renames', []), 'properties')
        for name in touched_controllers(m, work):
            omplib.mark_dirty(work, name)
        strict = {(s['controller'], s['name']) for s in m.get('scripts', [])}
        errors, warns = omplib.check_project(work, strict=strict)
        for e in errors:
            print('ERROR', e)
        print(f'check: errors={len(errors)} warnings={len(warns)}')
        if errors or report_raw(work):
            return 1
        if not m.get('version_check'):
            print('WARN no version_check: the controllers will not log the package version')
        m['_touched'] = touched_controllers(m, work)
        d = verify_diff(before, omplib.summarize(work), m)
        for name in touched_controllers(m, work):
            if not omplib.is_dirty(work, name):
                raise omplib.OmpError(f'{name}: send flag not set')
        print(f'send flag: set on {", ".join(touched_controllers(m, work))} (Object Manager offers them for sending)')
        print(f'diff: removed=0 added={len(d["added"])} changed={len(d["changed"])} (matches manifest)')
        generated = os.path.join(tmp, 'generated') if om_home and keep else None
        if om_home:
            transpile_check(work, om_home, generated)
        else:
            # a draft never carries the delivery name: it must not be mistaken for a checked package
            m['output'] = m['output'][:-len('.omp')] + '-draft.omp'
            if os.path.exists(m['output']):
                raise omplib.OmpError(f'output exists, refusing to overwrite: {m["output"]}')
            print('transpile: SKIPPED (--no-transpile); DRAFT package, not for delivery')
        res = omplib.pack(m['base'], work, m['output'], moves=folder_moves(m.get('renames', [])))
        print(f'pack: changed={len(res["changed"])} added={len(res["added"])} removed={len(res["removed"])}')
        try:
            _verify_package(m['output'], work)
        except omplib.OmpError:
            os.remove(m['output'])
            raise
        if generated:
            # after pack and re-read, so that the generated tree inside the kept work directory is not part of them
            kept = os.path.join(work, 'generated')
            shutil.rmtree(kept, ignore_errors=True)
            shutil.copytree(generated, kept)
            print(f'generated Lua kept in {kept}')
        print_controllers(work)
        print(f'build: {"OK" if om_home else "DRAFT"} {m["output"]}')
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _verify_package(out_omp, work):
    """Re-reads the written package and compares its model with the work directory."""
    with zipfile.ZipFile(out_omp) as z:
        if z.testzip() is not None:
            raise omplib.OmpError('written package is corrupt')
    d, tmp = load_project(out_omp)
    try:
        diff = omplib.diff_summaries(omplib.summarize(work), omplib.summarize(d))
        if any(diff.values()):
            raise omplib.OmpError(f'package differs from the work directory: {diff}')
    finally:
        shutil.rmtree(tmp)
    print('package: re-read OK, model identical to the work directory')


def cmd_thermostats(args):
    """Prints thermostat settings and schedules of a project or package."""
    import thermostat
    if len(args) != 1:
        raise omplib.OmpError('usage: omp.py thermostats <dir|file.omp>')
    return thermostat.main(['thermostat', args[0]])


def _opt(args, name):
    """Value of option name in args (removed from args), or None."""
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            raise omplib.OmpError(f'option {name} needs a value')
        val = args[i + 1]
        del args[i:i + 2]
        return val
    return None


COMMANDS = {
    'unpack': lambda a: omplib.unpack(a[0], a[1]) or 0,
    'check': cmd_check,
    'summary': cmd_summary,
    'diff': cmd_diff,
    'raw': cmd_raw,
    'build': cmd_build,
    'controllers': cmd_controllers,
    'features': cmd_features,
    'scripts': cmd_scripts,
    'modules': cmd_modules,
    'refs': cmd_refs,
    'thermostats': cmd_thermostats,
}


def main(argv):
    """Dispatches the command; OmpError is printed as 'ERROR <message>' with exit code 2."""
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')  # Windows code pages cannot print every character
    if len(argv) < 2 or argv[1] not in COMMANDS:
        print(__doc__)
        return 2
    try:
        return COMMANDS[argv[1]](argv[2:])
    except (omplib.OmpError, RuntimeError, OSError, ValueError, IndexError) as e:
        print('ERROR', e)
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv))
