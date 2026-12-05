"""oml_lint: static checks of Object Manager script sources (Lua with OML lines) before generation.

Catches the mistakes that make Object Manager refuse the configuration (it refuses the send when a line cannot be
translated), that produce Lua the generator does not check, or that break the controller at run time; warns about
style rules and run-time risks.
Raw post-preprocessor forms (obj:get/set/execute/add_event with indexes, setVar/getVar) are forbidden (ERROR) unless
the script header carries `-- RAW-ALLOWED: op. YYYY-MM-DD <reason>` (the operator's order, op. 2026-11-30); then they
are warnings and `omp.py build` checks their indexes against the project's module interfaces (tools/rawcheck.py).
Usage: python3 -I oml_lint.py [--gate] <file.lua> ...   (--gate: the file runs on a Gate controller)
Exit code 1 when any ERROR is found, 2 on a usage error. Library use: lint_text(text, gate=False) -> list of
(level, line, message); raw_allowed(text) -> True, False or None (malformed RAW-ALLOWED line).
"""
import re
import sys
from pathlib import Path

import os as _os  # noqa: E402
sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import pyver  # noqa: E402
pyver.require('oml_lint.py')
from omplib import OM_RESERVED, RESERVED  # noqa: E402  (one reserved-name list for the whole toolset)

# names a script must not define or assign: reserved by OM or used by the generated code (case-insensitive), except
# the standard Lua functions a script legitimately calls but never defines
LUA_KEYWORDS = {'and', 'break', 'do', 'else', 'elseif', 'end', 'false', 'for', 'function', 'if', 'in', 'local', 'nil',
                'not', 'or', 'repeat', 'return', 'then', 'true', 'until', 'while', 'goto'}
OML_ASSIGN_RE = re.compile(r'\w+->\w+(?:->\w+%?)?\s*([+\-*/]?)=(?!=)')
GATE_UNCONFIRMED_LIBS = ('string.', 'table.', 'math.', 'coroutine.', 'utf8.')
# library functions confirmed on device on a Gate HTTP (docs/06-clu-vs-gate.md)
GATE_CONFIRMED = ('string.format', 'string.sub', 'table.insert', 'table.concat')
RESERVED_REASON = ("is on Object Manager's reserved name list; OM checks that list for the names it gives "
                   '(controllers, objects, scripts, parameters, user features), not for script text; '
                   'rename for clarity')
# names of OM's reserved list that are neither Lua globals nor globals of the generated code: harmless in a script
OM_ONLY = {'this', 'log', 'value', 'mygrenton', 'jit', 'module', 'arg', 'boolean', 'number', 'thread', 'userdata',
           'scripts', 'applications', 'skrypty', 'aplikacje'}
FORBIDDEN = [
    (re.compile(r'\b(os|io|debug|bit32)\.'), 'library not available on the controller (os, io, debug, bit32)'),
    (re.compile(r'\brequire\b'), 'require is not used in user scripts: there are no own modules on the controller'),
    (re.compile(r'\bwhile\s+true\s+do\b'), 'own endless loop starves the controller; use Timer objects'),
    (re.compile(r'\bOBJECT\.equal\b'), 'OBJECT.equal is broken (always true); compare technical objects with =='),
    (re.compile(r'\blua_timer_'), 'internal timer functions are not an API; use Timer objects'),
    (re.compile(r'\b_fresk\b'), '_fresk is an internal global of the thermostat mechanism'),
    (re.compile(r'\blocal\b[^=]*<\s*(?:const|close)\s*>'),
     'local attribute <const>/<close> is Lua 5.4; the controllers run Lua 5.3'),
]
# raw forms of the generated code (docs/03-oml-generator.md, rule 12): group 1 names the form
RAW_CALL_RE = re.compile(r'[\w\])]\s*[:.]\s*(get|set|execute|add_event)\b')
RAW_VAR_RE = re.compile(r'\b(setVar|getVar)\s*\(')
RAW_ALLOWED_RE = re.compile(r'^--\s*RAW-ALLOWED:\s*op\.\s*\d{4}-\d{2}-\d{2}\s+\S')
# a header line that starts with the marker word is a marker attempt; a later mention (change history) is not
RAW_ALLOWED_START_RE = re.compile(r'^--\s*RAW-ALLOWED\b')
RAW_ERROR = ('raw generated form {}: write the OML path (CLU->object->Feature); raw forms only on the operator\'s '
             'order with a header line "-- RAW-ALLOWED: op. YYYY-MM-DD <reason>"')
RAW_WARN = 'raw generated form {} (RAW-ALLOWED): omp.py build checks its indexes against the module interfaces'
ARROW_IN_COMMENT = ('"->" in a comment: Object Manager translates paths in comments and refuses the configuration when '
                    'a name does not exist; write "of" or "to" instead')
WARNINGS = [
    (re.compile(r'\bevent_args\s*\[\s*1\s*\]'), 'event_args[1] is unreliable (dimmer value is corrupt); read the '
                                                'feature through its OML path instead'),
    (re.compile(r'\bOBJECT\s*:\s*new\b|\bOBJECT\.new\b'), 'OBJECT:new creates an object outside the Object Manager '
                                                        'configuration; OM does not know it'),
    (re.compile(r'\bfunction\s*\('), 'anonymous function; use a named function'),
    (re.compile(r'^\s*if\b.*\bthen\b\s*\S.*\bend\s*$'), 'one-line if; write a full block'),
    (re.compile(r'\bprint\s*\('), 'print is not the controller log; use logInfo'),
    (re.compile(r'\b(load|loadstring|dofile|loadfile)\s*\('), 'loads code at run time; neither the generator nor '
                                                              'luac checks it'),
]


LONG_OPEN_RE = re.compile(r'\[(=*)\[')


def _skip_long(line, start, close):
    """Index just after `close` in `line` searched from `start`, or -1 when the long bracket stays open."""
    end = line.find(close, start)
    return -1 if end < 0 else end + len(close)


def _open_long(line, i):
    """(closing delimiter, index after the opening bracket) when a long bracket opens at `i`, else None."""
    m = LONG_OPEN_RE.match(line, i)
    return None if m is None else (']' + m.group(1) + ']', m.end())


def split_code_comment(line, in_long):
    """Splits a line into (code, comment, long_state). `long_state` is '' or the open long bracket carried to the
    next line: 'c' (comment) or 's' (string) followed by its closing delimiter, e.g. 'c]==]'. Quotes, long strings
    `[[ ]]`, `[==[ ]==]` and long comments `--[[ ]]` are honoured; long string contents are blanked to `""` and long
    comment contents go to the comment part, so neither is linted as code."""
    code = []
    comment = ''
    i = 0
    if in_long:
        end = _skip_long(line, 0, in_long[1:])
        if end < 0:
            return '', line if in_long[0] == 'c' else '', in_long
        if in_long[0] == 'c':
            comment = line[:end]
        else:
            code.append('""')
        i = end
    quote = None
    while i < len(line):
        ch = line[i]
        if quote:
            code.append(ch)
            if ch == '\\':
                code.append(line[i + 1:i + 2])
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in ('"', "'"):
            quote = ch
            code.append(ch)
        elif line.startswith('--', i):
            opened = _open_long(line, i + 2)
            if opened is None:
                return ''.join(code), comment + line[i:], ''
            end = _skip_long(line, opened[1], opened[0])
            if end < 0:
                return ''.join(code), comment + line[i:], 'c' + opened[0]
            comment += line[i:end]
            i = end
            continue
        elif ch == '[' and _open_long(line, i):
            close, after = _open_long(line, i)
            end = _skip_long(line, after, close)
            code.append('""')
            if end < 0:
                return ''.join(code), comment, 's' + close
            i = end
            continue
        else:
            code.append(ch)
        i += 1
    return ''.join(code), comment, ''


def strip_strings(code):
    """Code with the content of string literals blanked (so patterns do not match inside strings)."""
    return re.sub(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', '""', code)


def raw_allowed(text):
    """True when the header (the comment and blank lines before the first code line) holds a valid
    `-- RAW-ALLOWED: op. YYYY-MM-DD <reason>` line, None when a header line starts with RAW-ALLOWED but lacks the
    colon, date or reason, False otherwise; the word later in a comment line (change history) does not count."""
    found = False
    for line in text.replace('\r', '').split('\n'):
        stripped = line.strip()
        if stripped and not stripped.startswith('--'):
            break
        if RAW_ALLOWED_START_RE.match(stripped):
            if not RAW_ALLOWED_RE.match(stripped):
                return None
            found = True
    return found


def lint_text(text, gate=False):
    """Returns a list of (level, line_number, message) for one script source."""
    out = []
    allowed = raw_allowed(text)
    if allowed is None:
        out.append(('ERROR', 0, 'RAW-ALLOWED header line needs the form "-- RAW-ALLOWED: op. YYYY-MM-DD <reason>"'))
    raw = text.encode('utf-8')
    if re.search(rb'[^\x00-\x7F]', raw):
        out.append(('ERROR', 0, 'non-ASCII characters (OM sources are ASCII; write Polish without diacritics)'))
    if '\r' in text:
        out.append(('WARN', 0, 'CRLF line endings'))
    if text and not text.endswith('\n'):
        out.append(('WARN', 0, 'no final newline'))
    in_long = ''
    for n, line in enumerate(text.replace('\r', '').split('\n'), 1):
        code, comment, in_long = split_code_comment(line, in_long)
        trailing = bool(comment) and line.rstrip().endswith(comment.rstrip())
        out.extend(_lint_line(n, code, comment if trailing else '', comment, gate))
        out.extend(_lint_raw(n, strip_strings(code), allowed is True))
    return out


def _lint_raw(n, bare, allowed):
    """Raw generated forms on one line: ERROR, or WARN when the script header allows them (RAW-ALLOWED)."""
    forms = [m.group(1) for m in RAW_CALL_RE.finditer(bare)] + [m.group(1) for m in RAW_VAR_RE.finditer(bare)]
    if not forms:
        return []
    names = ', '.join(sorted(set(forms)))
    return [('WARN', n, RAW_WARN.format(names))] if allowed else [('ERROR', n, RAW_ERROR.format(names))]


def _lint_line(n, code, trailing, comment, gate):
    """Checks of one line: OML layout, forbidden constructs, warnings and Gate library use. `trailing` is the
    comment that ends the line ('' when none), `comment` every comment text of the line. Every "->" in a comment
    is an ERROR, commented-out statements included (op. 2026-11-30)."""
    out = []
    if '->' in comment:
        out.append(('ERROR', n, ARROW_IN_COMMENT))
    bare = strip_strings(code)
    if bare.rstrip().endswith('->') or bare.lstrip().startswith('->'):
        out.append(('ERROR', n, 'OML path split across lines: keep every OML command on one line'))
    for rx, msg in FORBIDDEN:
        if rx.search(bare):
            out.append(('ERROR', n, msg))
    out.extend(_lint_names(n, bare))
    out.extend(_lint_oml_assignment(n, bare, trailing))
    out.extend(_lint_two_commands(n, bare))
    for rx, msg in WARNINGS:
        if rx.search(bare):
            out.append(('WARN', n, msg))
    if gate:
        for fn in re.findall(r'\b(?:string|table|math|coroutine|utf8)\.\w+', bare):
            if fn not in GATE_CONFIRMED:
                out.append(('WARN', n, f'{fn} is not confirmed on Gate controllers; test before use'))
        if 'json.decode' in bare and 'pcall' not in bare:
            out.append(('WARN', n, 'json.decode outside a pcall line: make sure the caller runs it under pcall'))
    return out


def _lint_names(n, bare):
    """Reserved names (case-insensitive). A local, function or global named from OM's reserved list is a WARN: OM
    checks that list for the names it gives, never for script text, and the generator copies such script names
    unchanged (checked with the real generator; op. 2026-11-30). A function or global that overwrites a global of
    the generated code or a standard Lua global (setVar, OnInit, t, print, ...) is an ERROR. A local may shadow
    those inside its own scope (production scripts do, generator output checked)."""
    loc = re.match(r'\s*local\s+([A-Za-z_]\w*)\s*=', bare)
    if loc:
        name = loc.group(1).lower()
        if name in OM_RESERVED and name not in LUA_KEYWORDS:
            return [('WARN', n, f'{loc.group(1)} {RESERVED_REASON}')]
        return []
    m = re.match(r'\s*(?:local\s+function|function)\s+([A-Za-z_]\w*)', bare)
    if m is None:
        m = re.match(r'\s*([A-Za-z_]\w*)\s*=(?!=)', bare)
    if m is None or m.group(1).lower() not in RESERVED or m.group(1).lower() in LUA_KEYWORDS:
        return []
    name = m.group(1)
    if name.lower() in OM_ONLY:
        return [('WARN', n, f'{name} {RESERVED_REASON}')]
    if bare.lstrip().startswith('local'):
        return [('WARN', n, f'{name} {RESERVED_REASON}')] if name.lower() in OM_RESERVED else []
    if re.match(r'\s*function\b', bare) or name.lower() in OM_RESERVED:
        return [('ERROR', n, f'{name} overwrites a global of the generated code or of Lua')]
    # the line alone cannot tell a global from an earlier local of the same name
    return [('WARN', n, f'assignment to {name}: fine for a local, breaks the generated code as a global')]


def _lint_oml_assignment(n, bare, trailing):
    """Assignment to an OML path: it takes the rest of the line (ERROR when more code or a trailing comment follows:
    the generator puts its closing parenthesis into the comment, a syntax error, or refuses an object feature line);
    compound operators are copied without parentheses (WARN)."""
    m = OML_ASSIGN_RE.search(bare)
    if m is None:
        return []
    out = []
    before, after = bare[:m.start()], bare[m.end():]
    if re.search(r'\b(if|then|do|else)\b', before) or re.search(r';|\bend\b|\belse\b', after):
        out.append(('ERROR', n, 'assignment to an OML path takes the rest of the line: put it alone on its line'))
    elif trailing:
        out.append(('ERROR', n, 'comment after an assignment to an OML path: the generated code becomes invalid; '
                                'put the comment on its own line'))
    if m.group(1):
        out.append(('WARN', n, f'"{m.group(1)}=" on an OML path is copied without parentheses; write a plain '
                               'assignment'))
    return out


OML_PATH_RE = re.compile(r'[A-Za-z_]\w*->\w+(?:->\w+%?)?')
NEXT_COMMAND_RE = re.compile(r'[A-Za-z_]\w*->')


def _closing_paren(text, start):
    """Index just after the parenthesis that closes the one opening at `text[start]`, or -1 when unbalanced."""
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] == '(') - (text[i] == ')')
        if depth == 0:
            return i + 1
    return -1


def _lint_two_commands(n, bare):
    """WARN when a complete OML statement is followed on the same line by another one (after `;` or only
    whitespace). The generator translates both; one command per line is a style rule that keeps the line readable
    and the OM round-trip simple."""
    pos = 0
    for m in OML_PATH_RE.finditer(bare):
        if m.start() < pos:
            continue
        pos = m.end()
        if bare[pos:].lstrip().startswith('('):
            pos = _closing_paren(bare, bare.index('(', pos))
            if pos < 0:
                return []
        rest = bare[pos:]
        if rest.lstrip().startswith(';'):
            rest = rest.lstrip()[1:].lstrip()
        elif rest[:1].isspace() or not rest:
            rest = rest.lstrip()
        else:
            continue
        if NEXT_COMMAND_RE.match(rest):
            return [('WARN', n, 'two OML commands on one line: put each command on its own line (style: '
                                'readability and OM round-trip)')]
    return []


def main(argv):
    """CLI: lints every file, prints findings; returns 1 when an ERROR was found, 2 on an unknown option or a file
    that cannot be read (message, no traceback)."""
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    gate = '--gate' in argv
    files = [a for a in argv[1:] if a != '--gate']
    unknown = [a for a in files if a.startswith('-')]
    if unknown or not files:
        print(f'oml_lint: unknown option {unknown[0]}' if unknown else 'oml_lint: no file given')
        print('usage: python3 -I oml_lint.py [--gate] <file.lua> ...')
        return 2
    errors = 0
    for path in files:
        try:
            text = Path(path).read_text(encoding='utf-8', errors='replace')
        except OSError as e:
            print(f'oml_lint: cannot read {path}: {e.strerror}')
            return 2
        for level, line, msg in lint_text(text, gate):
            print(f'{level} {path}:{line}: {msg}')
            errors += level == 'ERROR'
    print(f'oml_lint: files={len(files)} errors={errors}')
    return 1 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
