"""Tests of tools/oml_lint.py: every rule fires on a bad line and stays quiet on the correct form.
Run: python3 -I -m unittest discover -s tests -t ."""
import unittest

from tests.support import fixture  # noqa: F401  (puts tools/ on sys.path)
import oml_lint


def findings(text, gate=False):
    """(level, line, message) list without the final-newline warning noise."""
    return [f for f in oml_lint.lint_text(text, gate) if f[2] != 'no final newline']


class LintRulesTest(unittest.TestCase):
    def assertRule(self, bad, good, fragment, level='ERROR', gate=False):
        hits = [f for f in findings(bad + '\n', gate) if fragment in f[2]]
        self.assertEqual(len(hits), 1, f'{bad!r}: {findings(bad + chr(10), gate)}')
        self.assertEqual(hits[0][0], level)
        self.assertEqual([f for f in findings(good + '\n', gate) if fragment in f[2]], [], good)

    def test_arrow_in_comment(self):
        self.assertRule('x = 1 -- copied from A->b', 'x = 1 -- copied from object b of A', '"->" in a comment')

    def test_every_arrow_in_a_comment_is_error(self):
        # OM translates paths in comments and refuses unknown names; commented-out statements too (op. 2026-11-30)
        for line in ('-- CLU1->lamp->SwitchOn(0)', '-- set CLU1->tempLiving here', '-- a -> b', '-- step 1->2',
                     "-- don't use CLU1->x", 'x = 1 --[[ CLU1->a ]]', '-- a->b->c'):
            self.assertEqual(findings(line + '\n'), [('ERROR', 1, oml_lint.ARROW_IN_COMMENT)], line)

    def test_arrow_inside_string_is_not_a_comment(self):
        self.assertEqual(findings('local t = "a -- b->c"\n'), [])

    def test_split_oml_path(self):
        self.assertRule('local v = CLU1->', 'local v = CLU1->lamp->Value', 'split across lines')

    def test_forbidden_libraries_and_constructs(self):
        self.assertRule('local t = os.time()', 'local t = CLU1->LocalTime', 'library not available')
        self.assertRule('require "x"', 'local x = 1', 'require is not used')
        self.assertRule('while true do', 'while n < 3 do', 'own endless loop')
        self.assertRule('if OBJECT.equal(a, b) then', 'if a == b then', 'OBJECT.equal is broken')
        self.assertRule('lua_timer_start(1)', 'CLU1->timer1->Start()', 'internal timer')
        self.assertRule('local n <const> = 3', 'local n = 3', 'is Lua 5.4')
        self.assertRule('local a, f <close> = 1, g()', 'local ok = a < b and c > d', 'is Lua 5.4')

    def test_object_new_is_warning(self):
        self.assertRule('local x = OBJECT:new(4, "X")', 'local x = rawget(_G, "X")', 'OBJECT:new creates', 'WARN')

    def test_reserved_identifiers(self):
        self.assertRule('local setVar = 1', 'local setValue = 1', "Object Manager's reserved name list", 'WARN')
        self.assertRule('function T() end', 'function tt() end', 'overwrites a global')
        self.assertRule('function OnInit()', 'function onInitLocal()', 'overwrites a global')
        self.assertRule('PRINT = 1', 'printer = 1', 'overwrites a global')
        self.assertEqual(findings('local function T() end\n'), [])

    def test_om_only_reserved_names_are_warnings(self):
        # the real generator copies these unchanged (op. 2026-11-30); OM checks the list only for names it gives
        for line in ('local value = 1', 'local log = 2', 'local this = 3', 'value = 4', 'function log() end'):
            name = line.replace('function ', '').replace('local ', '').split()[0].split('(')[0]
            got = findings(line + '\n')
            self.assertEqual(got, [('WARN', 1, name + ' ' + oml_lint.RESERVED_REASON)], line)
        self.assertIn('not for script text', oml_lint.RESERVED_REASON)

    def test_run_time_code_loading_is_warning(self):
        for line in ('local f = load(code)', 'dofile("a.lua")', 'local g = loadstring(s)', 'loadfile("x")'):
            self.assertEqual(findings(line + '\n'), [('WARN', 1, 'loads code at run time; neither the generator nor '
                                                              'luac checks it')], line)

    def test_local_may_shadow_generated_global(self):
        self.assertEqual(findings('local t = {}\n'), [])
        self.assertEqual([f[0] for f in findings('t = {}\n')], ['WARN'])

    def test_oml_assignment_rules(self):
        self.assertRule('if x then CLU1->a = 1 end', 'CLU1->a = 1', 'takes the rest of the line')
        self.assertRule('CLU1->a = 1; b = 2', 'CLU1->a = b', 'takes the rest of the line')
        self.assertEqual([f[0] for f in findings('CLU1->a -= 1\n')], ['WARN'])

    def test_comment_after_oml_assignment_is_error(self):
        msg = 'comment after an assignment to an OML path'
        self.assertRule('CLU1->tempLiving = 1 -- note', 'CLU1->tempLiving = 1', msg)
        self.assertRule('CLU1->thermo->Value = 1 --[[ c ]]', '-- note\nCLU1->thermo->Value = 1', msg)
        self.assertEqual([f for f in findings('CLU1->lamp->SwitchOn(0) -- note\n') if msg in f[2]], [])
        self.assertEqual([f for f in findings('--[[ c ]] CLU1->tempLiving = 1\n') if msg in f[2]], [])

    def test_warnings(self):
        self.assertRule('local v = event_args[1]', 'local v = CLU1->dim1->Value', 'event_args[1]', 'WARN')
        self.assertRule('local f = function() end', 'local function f() end', 'anonymous function', 'WARN')
        self.assertRule('if x then y = 1 end', 'if x then', 'one-line if', 'WARN')
        self.assertRule('print("x")', 'logInfo("x")', 'print is not', 'WARN')

    def test_gate_only_rules(self):
        self.assertRule('local s = string.rep("x", n)', 'local s = string.format("%d", n)', 'not confirmed on Gate',
                        'WARN', gate=True)
        for fn in ('string.match', 'string.len', 'math.floor', 'math.abs'):
            self.assertRule(f'local v = {fn}(x)', 'local v = table.concat(x)', 'not confirmed on Gate', 'WARN',
                            gate=True)
        self.assertEqual(findings('local s = string.rep("x", n)\n', gate=False), [])

    def test_non_ascii_crlf_and_final_newline(self):
        got = oml_lint.lint_text('-- zażółć\r\nx = 1')
        self.assertEqual([f[2] for f in got], [
            'non-ASCII characters (OM sources are ASCII; write Polish without diacritics)',
            'CRLF line endings', 'no final newline'])

    def test_long_comment_block_code_rules_skipped_arrow_still_error(self):
        # the generator works line by line, so "->" inside a block comment is still parsed as OML
        got = findings('--[[\nos.time()\nsee A->b\n]]\nx = 1\n')
        self.assertEqual(got, [('ERROR', 3, oml_lint.ARROW_IN_COMMENT)])


class RawFormTest(unittest.TestCase):
    """Raw generated forms: ERROR, WARN only with a RAW-ALLOWED header line (op. 2026-11-30)."""
    ALLOWED = '-- probe\n-- RAW-ALLOWED: op. 2026-11-30 dynamic lights scan\n'

    def levels(self, text):
        return [(f[0], f[1]) for f in findings(text) if 'raw generated form' in f[2]]

    def test_raw_forms_are_errors(self):
        for line in ('local v = DIM1:get(0)', 'DIM1:set(0, 1)', 'LED1:execute(1, 0, 500)',
                     'local ok = pcall(o.get, o, 0)',
                     'obj:add_event(0, onChange)', 'setVar("tempHall", 1)', 'local t = getVar("tempHall")',
                     'rawget(_G, "DIM1"):get(0)', 'CLU2:execute(0, "x")'):
            self.assertEqual(self.levels(line + '\n'), [('ERROR', 1)], line)

    def test_message_names_the_form_and_the_header(self):
        got = [f[2] for f in findings('v = DIM1:get(0) + getVar("a")\n') if 'raw' in f[2]]
        self.assertEqual(got, [oml_lint.RAW_ERROR.format('get, getVar')])
        self.assertIn('-- RAW-ALLOWED: op. YYYY-MM-DD <reason>', got[0])

    def test_raw_allowed_header_turns_errors_into_warnings(self):
        self.assertEqual(self.levels(self.ALLOWED + 'local v = DIM1:get(0)\n'), [('WARN', 3)])

    def test_raw_allowed_must_be_in_the_header(self):
        text = 'local x = 1\n-- RAW-ALLOWED: op. 2026-11-30 late\nlocal v = DIM1:get(0)\n'
        self.assertEqual(self.levels(text), [('ERROR', 3)])
        self.assertIs(oml_lint.raw_allowed(text), False)

    def test_raw_allowed_mentioned_in_change_history_is_not_a_marker(self):
        history = '--   2026-12-01: 2.4.1 - RAW-ALLOWED header added\n'
        self.assertIs(oml_lint.raw_allowed(self.ALLOWED + history), True)
        self.assertIs(oml_lint.raw_allowed('-- probe\n' + history), False)
        self.assertEqual(self.levels('-- probe\n' + history + 'local x = 1\n'), [])

    def test_malformed_raw_allowed_line_is_error(self):
        for header in ('-- RAW-ALLOWED: because\n', '-- RAW-ALLOWED: op. 2026-11-30\n', '-- RAW-ALLOWED op. 30.11\n'):
            self.assertIsNone(oml_lint.raw_allowed(header), header)
            got = findings(header + 'local v = DIM1:get(0)\n')
            self.assertIn(('ERROR', 0, 'RAW-ALLOWED header line needs the form "-- RAW-ALLOWED: op. YYYY-MM-DD '
                                       '<reason>"'), got)
            self.assertEqual(self.levels(header + 'local v = DIM1:get(0)\n'), [('ERROR', 2)])

    def test_oml_and_plain_lua_are_not_raw(self):
        for line in ('local v = CLU1->dim1->Value', 'local s = ("x"):sub(1, 2)', 'local g = rawget(_G, "X")',
                     'local s = "DIM1:get(0)"', 'local t = string.format("%d", 1)'):
            self.assertEqual(self.levels(line + '\n'), [], line)


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = oml_lint.main(['oml_lint.py'] + list(args))
        return code, out.getvalue()

    def test_unknown_option_is_a_usage_error(self):
        code, text = self.run_cli('-v', 'x.lua')
        self.assertEqual((code, text.split('\n')[0]), (2, 'oml_lint: unknown option -v'))

    def test_missing_file_is_a_usage_error(self):
        code, text = self.run_cli('/nonexistent/x.lua')
        self.assertEqual(code, 2)
        self.assertTrue(text.startswith('oml_lint: cannot read /nonexistent/x.lua'), text)

    def test_no_file(self):
        self.assertEqual(self.run_cli('--gate')[0], 2)


class TwoCommandsTest(unittest.TestCase):
    """Two OML commands on one line: the generator translates both (OM 1.13.1); a style warning only."""

    def test_two_calls_separated_by_semicolon(self):
        self.assertWarned('CLU1->a->On(); CLU1->b->Off()')

    def test_two_calls_separated_by_space(self):
        self.assertWarned('CLU1->a->On() CLU1->b->Off()')

    def test_nested_parentheses_do_not_hide_the_second_command(self):
        self.assertWarned('CLU1->a->SetValue((1 + 2) * 3) CLU1->b->Off()')

    def test_two_getters_on_one_line(self):
        self.assertWarned('local x = CLU1->a->Value CLU1->b->Value')

    def test_single_commands_and_expressions_are_fine(self):
        for line in ('CLU1->a->On()', 'local x = CLU1->a->Value + CLU1->b->Value', 'f(CLU1->a->Value, CLU1->b->Value)',
                     'if CLU1->a->Value == 1 and CLU1->b->Value == 2 then', 'CLU1->a->On() -- CLU1->b->Off',
                     'local s = "CLU1->a->On() CLU1->b->Off()"', 'CLU1->a->On();'):
            self.assertEqual([f for f in findings(line + '\n') if 'two OML' in f[2]], [], line)

    def assertWarned(self, line):
        hits = [f for f in findings(line + '\n') if 'two OML commands' in f[2]]
        self.assertEqual([h[0] for h in hits], ['WARN'], line)


class LongBracketTest(unittest.TestCase):
    def test_long_string_content_is_not_linted(self):
        text = 'local s = [[\nCLU1->a->On() CLU1->b->Off()\nos.time() require "x"\n]]\nlocal y = 1\n'
        self.assertEqual(findings(text), [])

    def test_long_string_with_level(self):
        text = 'local s = [==[ ]] CLU1->a->On() CLU1->b->Off()\nrequire "x" ]==]\nlocal y = 1\n'
        self.assertEqual(findings(text), [])

    def test_code_after_long_string_is_linted(self):
        text = 'local s = [[abc]] .. os.time()\n'
        self.assertEqual([f[1] for f in findings(text) if 'library' in f[2]], [1])

    def test_long_comment_multiline_is_not_code(self):
        text = '--[[\nos.time() while true do\n]]\nlocal y = 1\n'
        self.assertEqual(findings(text), [])

    def test_long_comment_with_level(self):
        text = '--[==[\nrequire "x" ]] still comment\n]==]\nrequire "y"\n'
        self.assertEqual([f[1] for f in findings(text) if 'require' in f[2]], [4])

    def test_arrow_in_long_comment_is_reported(self):
        text = '--[[\ncopy of A->b\n]]\n'
        self.assertEqual([f[1] for f in findings(text) if '"->" in a comment' in f[2]], [2])

    def test_one_line_long_comment_then_code(self):
        self.assertEqual([f[1] for f in findings('--[[ note ]] require "x"\n') if 'require' in f[2]], [1])

    def test_index_brackets_are_not_long_strings(self):
        self.assertEqual(findings('local v = t[a[1]]\n'), [])


if __name__ == '__main__':
    unittest.main()
