"""Documentation rules: required knowledge is present, no forbidden content, code examples pass the linter and luac.
Run: python3 -I -m unittest discover -s tests -t .

REQUIRED lists facts the documentation must keep (id, file, regex). When a fact is reworded, update its regex here
in the same commit; deleting an entry needs a reason in the CHANGELOG ("nothing lost").
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.support import fixture
import luatools
import oml_lint

DOCS = Path(fixture.ROOT, 'docs')
SKILL = Path(fixture.ROOT, 'skills', 'grenton-clu', 'SKILL.md')

REQUIRED = [
    ('macOS uses Lua 5.4 from Homebrew', '07-workflow.md', r'Homebrew no longer has lua@5\.3'),
    ('nothing outside the house folder without permission', '07-workflow.md',
     r"Everything the toolset installs lives inside the house folder"),
    ('two install modes', '07-workflow.md', r'Two install modes \(design decision'),
    ('work files in the toolset work folder', '07-workflow.md', r'`<toolset>/work/<project>-<x\.y\.z>/`'),
    ('handover lists controller serials', '07-workflow.md', r'serial numbers Object Manager shows must match'),
    ('assignment takes rest of line', '03-oml-generator.md', r'takes the rest of the line'),
    ('no -> in comments', '03-oml-generator.md', r'No `->` in any comment'),
    ('untranslatable line blocks send', '03-oml-generator.md', r'Configuration will not be sent'),
    ('INACTIVE prefix', '03-oml-generator.md', r'--INACTIVE'),
    ('name regex', '03-oml-generator.md', r'\^\[A-Za-z_\]\[A-Za-z0-9_\]\*'),
    ('reserved words', '03-oml-generator.md', r'`toboolean`, `setVar`, `getVar`, `OnInit`, `STO99999`, `_type`'),
    ('3-decimal rounding', '03-oml-generator.md', r'to 3 decimal places, half up'),
    ('script parameters defaults', '03-oml-generator.md', r'--BEGIN_INIT'),
    ('set vs execute index spaces', '01-platform.md', r'two separate numberings that overlap'),
    ('get wrong index returns nil', '01-platform.md', r'returns `nil` without an error'),
    ('OBJECT.equal broken', '01-platform.md', r'`OBJECT.equal` is broken'),
    ('user.lua before om.lua', '01-platform.md', r'`user.lua` loads before `om.lua`'),
    ('main.lua 5 s rule', '01-platform.md', r'about 5\s+seconds'),
    ('missing libraries', '01-platform.md', r'`debug`, `io`, `os`, `bit32`'),
    ('Gate reduced environment', '06-clu-vs-gate.md', r'metafunc'),
    ('clu.await', '06-clu-vs-gate.md', r'clu\.await'),
    ('Gate float precision', '06-clu-vs-gate.md', r'1\.19e-07'),
    ('LocalTime vs UnixTime', '01-platform.md', r'`UnixTime` and `ResetReason`\s+exist on Gates'),
    ('dimmer event_args corrupt', '01-platform.md', r'`event_args\[1\]` holds a\s+corrupt number'),
    ('double events', '01-platform.md', r'can arrive twice'),
    ('sender light userdata', '04-writing-scripts.md', r'light userdata'),
    ('add_event returns nil', '04-writing-scripts.md', r'`add_event` returns `nil` also on success'),
    ('register once', '04-writing-scripts.md', r'Register exactly once per runtime'),
    ('relay opt-in', '04-writing-scripts.md', r'Opt-in lists for relays'),
    ('remote call returns simple values', '01-platform.md', r'sends back only the last value'),
    ('remote timeout error', '01-platform.md', r'the caller gets the string `error`'),
    ('no Lua text from external data', '04-writing-scripts.md', r'Never build Lua text from external data'),
    ('remote parameters via own feature', '04-writing-scripts.md',
     r'copy it into a user feature of the calling controller'),
    ('listener response without Clear', '04-writing-scripts.md', r'Do not call `Clear\(\)` after `SendResponse\(\)`'),
    ('json.decode under pcall', '04-writing-scripts.md', r'`json.decode` on Gate only under `pcall`'),
    ('feature write raises no event', '01-platform.md', r'Writing a user feature raises\s+no event'),
    ('persist via storage', '01-platform.md', r'STO99999:execute\(4'),
    ('toboolean', '05-objects-and-devices.md', r'`toboolean`: `nil`, `false`, `0`, `"0"`'),
    ('fetchValues not JSON', '05-objects-and-devices.md', r'Do not parse it as\s+JSON'),
    ('SwitchOn milliseconds', '05-objects-and-devices.md', r'`SwitchOn\(14400\)` is 14\.4 s'),
    ('presence seconds', '05-objects-and-devices.md', r'`SetTimeout` \(s\)'),
    ('LED sequence', '05-objects-and-devices.md', r'`SetMaxValue\(pwm\)`'),
    ('value ranges', '05-objects-and-devices.md', r'\| Dimmer \(DIMM\) \| 0\.\.1 \|'),
    ('restart state depends on configuration', '01-platform.md', r'after a restart depends on their configuration'),
    ('thermostat indexes', '05-objects-and-devices.md', r'`HolidayModeStop`\s+execute 6'),
    ('thermostat schedule format', '05-objects-and-devices.md', r'first index x 90 \+ second\s+index'),
    ('thermostat schedule scale', '05-objects-and-devices.md', r'number x \(`Max` - `Min`\) / 8100'),
    ('auto mode follows schedule', '05-objects-and-devices.md', r'follows the schedule in `Data`, not `PointValue`'),
    ('no history in scripts', '04-writing-scripts.md', r'No change history and no list of past decisions'),
    ('comments reach controller', '04-writing-scripts.md', r'Comments reach the controller'),
    ('no shared log script', '04-writing-scripts.md', r'A shared log script per controller with one-line'),
    ('new script params in manifest', '02-project-package.md', r'A new script entry may carry `"params"`'),
    ('answers in Polish', '07-workflow.md', r'Claude answers the user in Polish'),
    ('one folder per project', '07-workflow.md', r'`working/<project>/`, one folder per project'),
    ('house CLAUDE.md names repository', '07-workflow.md', r'names this toolset by\s+its repository address'),
    ('timer catch-up', '01-platform.md', r'catch up'),
    ('event queue limits', '01-platform.md', r'command queue of 2048'),
    ('config send restarts', '01-platform.md', r'Sending a configuration restarts the controller'),
    ('start-up log lines missing', '01-platform.md', r'often missing in collected logs'),
    ('xstream ids', '02-project-package.md', r'reference="N"'),
    ('scripts list rebuilt on open', '02-project-package.md', r'OM rebuilds each controller.s scripts list'),
    ('send flag isDirty', '02-project-package.md',
     r'Every package must\s+set the flag\s+of each controller it changes'),
    ('project key secret', '11-safety.md', r'`keyBytes`, `ivBytes`'),
    ('never overwrite omp', '11-safety.md', r'Never overwrite an `\.omp` file'),
    ('version in package name', '07-workflow.md', r'the next PATCH; MAJOR or MINOR only when the operator ordered it'),
    ('build result lines', '07-workflow.md', r'matches manifest'),
    ('console read-only', '09-diagnostics.md', r'Use only read commands'),
    ('no FTP', '09-diagnostics.md', r'Starting FTP hung a\s+production controller'),
    ('watchdog log', '09-diagnostics.md', r'WATCHDOG\.LOG'),
    ('OM has no Lua parser', '03-oml-generator.md', r'OM has no Lua parser'),
    ('remote call sends text not values', '03-oml-generator.md', r'The generator never sends a value'),
    ('this only built-in', '03-oml-generator.md', r'only for the controller.s built-in features and methods'),
    ('compound operators', '03-oml-generator.md', r'Compound operators are copied without parentheses'),
    ('remote result two decimals', '01-platform.md', r'numbers\s+with at most two decimals'),
    ('coroutine pool 256', '01-platform.md', r'256 coroutines'),
    ('memory in use not free', '01-platform.md', r'reports the memory Lua uses, not the free memory'),
    ('log nil raises error', '01-platform.md', r'raises an error'),
    ('no persistence on Gate', '06-clu-vs-gate.md', r'OM offers no "persist" option'),
    ('persist only CLU Z-Wave 0x1FF', '01-platform.md',
     r'OM offers "persist"[^.]{0,80}? only on a CLU Z-Wave \(hardware type 0x13\) with\s+interface version 0x1FF or newer'),
    ('Gate om.lua wifi secret', '03-oml-generator.md', r'Wi-Fi password\s+in clear text'),
    ('log stream port 23', '09-diagnostics.md', r'TCP port 23'),
    ('TelnetLogLevel', '09-diagnostics.md', r'`TelnetLogLevel`'),
    ('thermostat non-number source', '05-objects-and-devices.md', r'taken as 0 °C'),
    ('event commands edit', '02-project-package.md', r'set_event_commands'),
    ('questions one at a time', '07-workflow.md', r'Ask the user one question at a time'),
    ('events before polling', '04-writing-scripts.md', r'## Events before polling'),
    ('PC tests on generated code', '08-testing.md', r'Test the generated Lua, not the source'),
    ('bare object reference refused', '03-oml-generator.md', r'a bare object reference does not'),
    ('comment after OML assignment', '03-oml-generator.md', r'a comment after the value'),
    ('feature name per controller', '03-oml-generator.md', r'same user feature\s+name may exist on two controllers'),
    ('event commands limit warning', '03-oml-generator.md', r'`omp.py check` warns about\s+more'),
    ('listener status codes', '04-writing-scripts.md', r'403 for a wrong key'),
    ('LED_CCT class', '05-objects-and-devices.md', r'LED_CCT'),
    ('DOUT Switch index', '05-objects-and-devices.md', r'Switch=0, SwitchOn=1'),
    ('DIMM execute 0 HoldValue', '05-objects-and-devices.md', r'execute 0 is `HoldValue`'),
    ('raw forms need RAW-ALLOWED', '03-oml-generator.md', r'`-- RAW-ALLOWED: op\. YYYY-MM-DD <reason>`'),
    ('raw index check in build', '02-project-package.md',
     r'raw index: scripts=<n> resolved=<n> dynamic=<n> errors=<n>'),
    ('every arrow in a comment', '03-oml-generator.md', r'not in a commented-out\s+statement'),
    ('reserved list for given names', '03-oml-generator.md', r'never for\s+identifiers inside script text'),
    ('feature name 100 characters', '03-oml-generator.md', r'A user feature name has at most\s+100 characters'),
    ('send dialog names the line', '03-oml-generator.md', r'the whole wrong line and the script'),
    ('feature initial values', '05-objects-and-devices.md', r'for a persistent STRING at most 1000'),
    ('events compared with om.lua', '07-workflow.md', r'event handlers\s+\(`_events\.lua`\) with `om\.lua`'),
    ('draft build line', '02-project-package.md', r'`build: DRAFT <file>`'),
    ('Wi-Fi device Gate-class', '01-platform.md', r'OM treats it as a Gate-class controller'),
    ('log level recommendation', '09-diagnostics.md', r'The toolset recommends no level'),
    ('script rename rule', '02-project-package.md', r'`<controller>-><old>\(` changed to `<controller>-><new>\(`'),
    ('script rename keeps TABLE values', '02-project-package.md', r'TABLE values are not changed \(from OM code\)'),
    ('script rename only calls', '02-project-package.md', r'since OM changes only calls'),
    ('OM rename kinds', '02-project-package.md', r'OM has these renames \(from OM code\)'),
    ('folder reference refused', '02-project-package.md', r'the toolset refuses an object\s+rename when such'),
    ('no user feature rename', '02-project-package.md', r'OM has no rename of a user feature'),
    ('feature rename interfaces', '02-project-package.md', r'every myGrenton interface entry that names the feature'),
    ('feature rename refusals', '02-project-package.md', r'when `<old>` is used in code other than through'),
    ('controller definition in a Gate object', '02-project-package.md',
     r'On Gates it was a peripheral object of the\s+Gate itself'),
    ('controller-carrying object not found', '02-project-package.md', r'is not found by the toolset: `omp.py build` stops'),
    ('controller placeholder', '02-project-package.md', r'renames the carrying object to a placeholder'),
    ('script rename plain Lua refused', '02-project-package.md', r'uses `<old>` as plain Lua code'),
    ('tree folder rename bare name', '02-project-package.md', r'replaces the bare `<old folder>` everywhere'),
    ('OM leaves old script files', '02-project-package.md', r'deletes no old file'),
]

EXAMPLE_SERIALS = {'CLU221000001', 'CLU521000001'}   # the only controller serials the docs may show

FORBIDDEN = [
    (r'(?i)firmware (code|source)', 'claim of vendor sources'),
    (r'0x[0-9A-Fa-f]{5,}', 'raw firmware address'),
    (r'\b(?!192\.0\.2\.)(?:\d{1,3}\.){3}\d{1,3}\b', 'IP address outside 192.0.2.0/24'),
    (r'(?i)\bCLU(?!221000001\b|521000001\b)\d{9}\b', 'controller serial other than the examples'),
    (r'[\u2014]', 'em dash'),
]


def private_patterns():
    """Extra forbidden patterns (one regex per line) from the file named by CLUAI_PRIVATE_PATTERNS (default
    ~/.config/cluai/private-patterns.txt), kept outside the
    repository: real serials and other facts of the maintainer's installation must not appear in the repository,
    so they cannot be listed in it either."""
    path = os.environ.get('CLUAI_PRIVATE_PATTERNS') or os.path.expanduser('~/.config/cluai/private-patterns.txt')
    if not path or not os.path.isfile(path):
        return []
    lines = Path(path).read_text(encoding='utf-8').splitlines()
    return [(ln.strip(), 'entry of the private pattern list') for ln in lines if ln.strip() and not ln.startswith('#')]


def doc_files():
    """Every Markdown file of docs/ plus the skill and the README."""
    return sorted(DOCS.glob('*.md')) + [SKILL, Path(fixture.ROOT, 'README.md')]


def public_files():
    """Every text file the repository publishes (docs, skill, tools, tests, rules, changelog)."""
    root = Path(fixture.ROOT)
    out = []
    for pattern in ('*.md', 'docs/*.md', 'skills/**/*.md', 'tools/**/*.py', 'tools/**/*.java', 'tools/**/*.lua',
                    'tests/**/*.py', 'tests/**/*.lua', 'tests/**/*.xml', 'scripts/*.py',
                    'templates/*.md', 'tests/fixtures/**/*.json', '**/*.lua.vd', '.gitignore', '.gitattributes'):
        out.extend(p for p in root.glob(pattern) if p.is_file())
    # work/ and .local/ are git-ignored (unpacked packages, downloads): never published
    return sorted(p for p in set(out) if p.relative_to(root).parts[0] not in ('work', '.local'))


def lua_blocks(text):
    """Contents of ```lua fenced blocks."""
    return re.findall(r'```lua\n(.*?)```', text, re.S)


class RequiredKnowledgeTest(unittest.TestCase):
    def test_every_required_fact_is_documented(self):
        missing = []
        for fid, name, rx in REQUIRED:
            path = DOCS / name
            if not path.exists() or not re.search(rx, path.read_text(encoding='utf-8')):
                missing.append(f'{fid} ({name})')
        self.assertEqual(missing, [])

    def test_ids_are_unique(self):
        ids = [r[0] for r in REQUIRED]
        self.assertEqual(len(ids), len(set(ids)))


LABELS = ('confirmed on device', 'confirmed in snapshot', 'from OM code', 'design decision', 'unconfirmed')
LABEL_LIKE = [r'\((?:confirmed|observed|tested(?! with))[^)]*\)',
              r'\b(?:confirmed|observed) (?:in(?! snapshot)|by)\b', r'\bgenerator behaviour\b', r'\bobserved\b']


def label_violations(text):
    """Label-like phrases of `text` that are not one of the LABELS; the 'confirmed in snapshot' prefix is allowed."""
    bad = []
    for rx in LABEL_LIKE:
        for m in re.finditer(rx, text):
            phrase = m.group(0).lstrip('(')
            if not any(phrase.startswith(label) for label in LABELS):
                bad.append(m.group(0))
    return bad


LABEL_TABLE_ROW = re.compile(r'^\| design decision \|', re.M)


class TrustLabelTest(unittest.TestCase):
    def test_labels_are_defined_once(self):
        where = [p.name for p in doc_files() if LABEL_TABLE_ROW.search(p.read_text(encoding='utf-8'))]
        self.assertEqual(where, ['01-platform.md'])
        text = (DOCS / '01-platform.md').read_text(encoding='utf-8')
        self.assertIn('| design decision | A way of working this toolset prescribes: an operator decision or '
                      'established practice.', text)

    def test_label_like_phrases_use_the_allowed_labels(self):
        bad = []
        for path in doc_files():
            for n, line in enumerate(path.read_text(encoding='utf-8').split('\n'), 1):
                bad.extend(f'{path.name}:{n}: {v}' for v in label_violations(line))
        self.assertEqual(bad, [])

    def test_detector_rejects_non_standard_labels(self):
        for text in ('(confirmed in operation)', '(observed)', '(tested)', 'confirmed by the operator',
                     'generator behaviour', 'observed in production'):
            self.assertTrue(label_violations(text), text)

    def test_detector_accepts_allowed_labels(self):
        for text in ('(confirmed on device)', '(confirmed in snapshot)', '(from OM code, confirmed on device)',
                     '(confirmed on device, 2026-11-30)', 'confirmed in snapshot'):
            self.assertEqual(label_violations(text), [], text)


class ForbiddenContentTest(unittest.TestCase):
    def test_no_forbidden_content(self):
        hits = []
        for path in public_files():
            for n, line in enumerate(path.read_text(encoding='utf-8').split('\n'), 1):
                for rx, why in FORBIDDEN + private_patterns():
                    if re.search(rx, line):
                        hits.append(f'{path.name}:{n}: {why}')
        self.assertEqual(hits, [])

    def test_internal_links_resolve(self):
        broken = []
        for path in doc_files():
            for target in re.findall(r'\]\(([^)#:]+\.md)(?:#[^)]*)?\)', path.read_text(encoding='utf-8')):
                if not (path.parent / target).exists():
                    broken.append(f'{path.name} -> {target}')
        self.assertEqual(broken, [])


class CodeExamplesTest(unittest.TestCase):
    def test_lua_examples_pass_the_linter(self):
        errors = []
        for path in doc_files():
            for block in lua_blocks(path.read_text(encoding='utf-8')):
                for level, line, msg in oml_lint.lint_text(block):
                    if level == 'ERROR':
                        errors.append(f'{path.name}: block line {line}: {msg}')
        self.assertEqual(errors, [])

    def test_plain_lua_examples_compile(self):
        luac = luatools.find('luac')
        if luac is None:
            self.fail('NOT RUN: luac 5.3 not found (python3 -I tools/luatools.py)')
        bad = []
        with tempfile.TemporaryDirectory() as tmp:
            for path in doc_files():
                for i, block in enumerate(lua_blocks(path.read_text(encoding='utf-8'))):
                    if '->' in block:
                        continue
                    f = os.path.join(tmp, f'{path.stem}_{i}.lua')
                    Path(f).write_text(block)
                    r = subprocess.run([luac, '-p', f], capture_output=True, text=True, env=luatools.run_env())
                    if r.returncode:
                        bad.append(f'{path.name} block {i}: {r.stderr.strip()}')
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
