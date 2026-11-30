"""compare_user_lua: compares the user.lua deployed on a controller with the Lua the generator makes for a package.

Both sides are split into top-level functions (`function name(` at column 0 up to the first `end` at column 0, the
layout of the generated code). Per function the result is SAME, DIFFERS, ONLY_DEPLOYED or ONLY_PACKAGE; line ends and
trailing blanks are ignored. Code outside functions (the generated header and top-level statements) is not compared.
A side is a file or a directory (every *.lua below it is read in sorted order, as om_generate.py writes them).
Exit code 0 when every function is SAME, 1 when any differs or is missing on one side, 2 on bad input.
Usage: python3 -I compare_user_lua.py [--diff] <deployed user.lua|dir> <generated user.lua|dir>
  --diff  also print the unified diff of every DIFFERS function
"""
import difflib
import os
import re
import sys

FUNC_RE = re.compile(r'^function\s+([A-Za-z_][\w.:]*)\s*\(')
END_RE = re.compile(r'^end\b')
STATUSES = ('SAME', 'DIFFERS', 'ONLY_DEPLOYED', 'ONLY_PACKAGE')


def read_side(path):
    """Text of a file, or of every *.lua below a directory joined in sorted path order."""
    if os.path.isdir(path):
        files = sorted(os.path.join(d, f) for d, _s, names in os.walk(path) for f in names if f.endswith('.lua'))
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


def compare(deployed_text, package_text):
    """List of (status, name) sorted by name, one entry per function present on either side."""
    dep, pkg = split_functions(deployed_text), split_functions(package_text)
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


def main(argv):
    """CLI; prints one line per function and a count line; returns the exit code (see the module docstring)."""
    args = [a for a in argv[1:] if a != '--diff']
    show_diff = '--diff' in argv[1:]
    if len(args) != 2:
        print(__doc__)
        return 2
    try:
        deployed, package = read_side(args[0]), read_side(args[1])
    except (ValueError, OSError) as e:
        print('ERROR', e)
        return 2
    results = compare(deployed, package)
    for status, name in results:
        print(f'{status:14} {name}')
        if show_diff and status == 'DIFFERS':
            for line in function_diff(deployed, package, name):
                print('    ' + line)
    counts = {s: sum(1 for r, _n in results if r == s) for s in STATUSES}
    print('compare: ' + ' '.join(f'{s.lower()}={n}' for s, n in counts.items()))
    return 0 if all(r == 'SAME' for r, _n in results) and results else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))
