"""compare_user_lua: compares the Lua deployed on a controller with the Lua the generator makes for a package.

The generator output of a controller (om_generate.py, <out>/<CLU>/) holds one file per script, whose functions live in
user.lua on the controller, and _events.lua, whose EventsFor_* handlers live in om.lua. The scripts are compared with
the deployed user.lua; _events.lua is left out of that comparison and, with --om, compared with the deployed om.lua
(om.lua functions the headless generator does not write, OM_ONLY_FUNCTIONS, are ignored there).
Both sides are split into top-level functions (`function name(` at column 0 up to the first `end` at column 0, the
layout of the generated code). Per function the result is SAME, DIFFERS, ONLY_DEPLOYED or ONLY_PACKAGE; line ends and
trailing blanks are ignored. Code outside functions (the generated header and top-level statements) is not compared.
A side is a file or a directory (every *.lua below it is read in sorted order, as om_generate.py writes them).
Exit code 0 when every function is SAME, 1 when any differs or is missing on one side, 2 on bad input.
Usage: python3 -I compare_user_lua.py [--diff] [--om <deployed om.lua>] <deployed user.lua|dir> <generated file|dir>
  --diff  also print the unified diff of every DIFFERS function
  --om    also compare the generated _events.lua files with this om.lua
"""
import difflib
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyver  # noqa: E402
pyver.require('compare_user_lua.py')

FUNC_RE = re.compile(r'^function\s+([A-Za-z_][\w.:]*)\s*\(')
END_RE = re.compile(r'^end\b')
STATUSES = ('SAME', 'DIFFERS', 'ONLY_DEPLOYED', 'ONLY_PACKAGE')
USAGE = 'usage: python3 -I compare_user_lua.py [--diff] [--om <deployed om.lua>] <deployed> <generated>'
EVENTS_FILE = '_events.lua'
# om.lua functions that are not event handlers: the generator writes them into om.lua, the headless run does not
# write them into _events.lua (checked on a real project: these four were the only om.lua-only functions)
OM_ONLY_FUNCTIONS = ('OnInit', 'getVar', 'setVar', 'toboolean')


def _lua_files(path, events):
    """Sorted *.lua files below path: only the _events.lua files when events is true, all others otherwise."""
    return sorted(os.path.join(d, f) for d, _s, names in os.walk(path) for f in names
                  if f.endswith('.lua') and (f == EVENTS_FILE) == events)


def read_side(path, events=False):
    """Text of a file, or of the *.lua files below a directory joined in sorted path order: the script files
    (every file except _events.lua) or, with events, only the _events.lua files."""
    if os.path.isdir(path):
        files = _lua_files(path, events)
        if not files:
            raise ValueError(f'no .lua files below {path}')
    elif os.path.isfile(path):
        files = [path]
    else:
        raise ValueError(f'no such file or directory: {path}')
    parts = []
    for f in files:
        with open(f, encoding='utf-8', newline='') as fh:
            parts.append(fh.read())
    return '\n'.join(parts)


def split_functions(text):
    """Dict name -> list of body lines (without trailing blanks) of every top-level function in text.
    A repeated name gets a suffix #2, #3, ... so that no definition is lost."""
    funcs = {}
    name, body = None, []
    for line in text.replace('\r\n', '\n').split('\n'):
        if name is None:
            m = FUNC_RE.match(line)
            if m:
                name, body = m.group(1), [line.rstrip()]
            continue
        body.append(line.rstrip())
        if END_RE.match(line):
            key, n = name, 1
            while key in funcs:
                n += 1
                key = f'{name}#{n}'
            funcs[key] = body
            name = None
    if name is not None:
        funcs[name + ' (unterminated)'] = body
    return funcs


def compare(deployed_text, package_text, ignore=()):
    """List of (status, name) sorted by name, one entry per function present on either side; deployed functions
    named in ignore are left out."""
    dep, pkg = split_functions(deployed_text), split_functions(package_text)
    dep = {k: v for k, v in dep.items() if k.split('#')[0] not in ignore}
    out = []
    for name in sorted(set(dep) | set(pkg)):
        if name not in pkg:
            out.append(('ONLY_DEPLOYED', name))
        elif name not in dep:
            out.append(('ONLY_PACKAGE', name))
        else:
            out.append(('SAME' if dep[name] == pkg[name] else 'DIFFERS', name))
    return out


def function_diff(deployed_text, package_text, name):
    """Unified diff (deployed to package) of function name, as a list of lines."""
    dep, pkg = split_functions(deployed_text)[name], split_functions(package_text)[name]
    return list(difflib.unified_diff(dep, pkg, 'deployed', 'package', lineterm=''))


def _report(label, deployed, package, show_diff, ignore=()):
    """Prints one line per function and the '<label>: same=...' count line; True when every function is SAME."""
    results = compare(deployed, package, ignore)
    for status, name in results:
        print(f'{status:14} {name}')
        if show_diff and status == 'DIFFERS':
            for line in function_diff(deployed, package, name):
                print('    ' + line)
    counts = {s: sum(1 for r, _n in results if r == s) for s in STATUSES}
    print(f'{label}: ' + ' '.join(f'{s.lower()}={n}' for s, n in counts.items()))
    return bool(results) and all(r == 'SAME' for r, _n in results)


def _parse(argv):
    """(deployed, generated, om path or None, show_diff) from the command line; ValueError on bad arguments."""
    args = list(argv[1:])
    show_diff = '--diff' in args
    args = [a for a in args if a != '--diff']
    om = None
    if '--om' in args:
        i = args.index('--om')
        if i + 1 >= len(args):
            raise ValueError('--om needs the path of the deployed om.lua')
        om = args[i + 1]
        del args[i:i + 2]
    if len(args) != 2 or any(a.startswith('-') for a in args):
        raise ValueError('expected <deployed> <generated> and the options --diff, --om <om.lua>')
    return args[0], args[1], om, show_diff


def main(argv):
    """CLI; prints one line per function and a count line per comparison; returns the exit code (module docstring)."""
    try:
        dep_path, gen_path, om, show_diff = _parse(argv)
        deployed, package = read_side(dep_path), read_side(gen_path)
        events = (read_side(om), read_side(gen_path, events=True)) if om else None
    except (ValueError, OSError) as e:
        print('ERROR', e)
        print(USAGE)
        return 2
    ok = _report('compare', deployed, package, show_diff)
    if events:
        ok = _report('events', events[0], events[1], show_diff, OM_ONLY_FUNCTIONS) and ok
    elif os.path.isdir(gen_path) and _lua_files(gen_path, True):
        print('note: _events.lua not compared (pass --om <deployed om.lua> to compare the event handlers)')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
