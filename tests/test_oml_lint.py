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

    def test_commented_out_oml_statement_is_warning(self):
        self.assertEqual([f[0] for f in findings('-- CLU1->lamp->SwitchOn(0)\n')], ['WARN'])

    def test_arrow_inside_string_is_not_a_comment(self):
        self.assertEqual(findings('local t = "a -- b->c"\n'), [])

    def test_split_oml_path(self):
        self.assertRule('local v = CLU1->', 'local v = CLU1->lamp->Value', 'split across lines')

    def test_forbidden_libraries_and_constructs(self):
        self.assertRule('local t = os.time()', 'local t = CLU1->LocalTime', 'library not available')
        self.assertRule('require "x"', 'local x = 1', 'require is not available')
        self.assertRule('local f = load(code)', 'local f = 1', 'dynamic code loading')
        self.assertRule('while true do', 'while n < 3 do', 'own endless loop')
        self.assertRule('if OBJECT.equal(a, b) then', 'if a == b then', 'OBJECT.equal is broken')
        self.assertRule('lua_timer_start(1)', 'CLU1->timer1->Start()', 'internal timer')
        self.assertRule('local x = OBJECT:new(4, "X")', 'local x = rawget(_G, "X")', 'creating objects')

    def test_reserved_identifiers(self):
        self.assertRule('local setVar = 1', 'local setValue = 1', 'reserved by Object Manager')
        self.assertRule('function T() end', 'function tt() end', 'reserved by Object Manager or the generated code')
        self.assertRule('PRINT = 1', 'printer = 1', 'reserved by Object Manager')

    def test_local_may_shadow_generated_global(self):
        self.assertEqual(findings('local t = {}\n'), [])
        self.assertEqual([f[0] for f in findings('t = {}\n')], ['WARN'])

    def test_oml_assignment_rules(self):
        self.assertRule('if x then CLU1->a = 1 end', 'CLU1->a = 1', 'takes the rest of the line')
        self.assertRule('CLU1->a = 1; b = 2', 'CLU1->a = b', 'takes the rest of the line')
        self.assertEqual([f[0] for f in findings('CLU1->a -= 1\n')], ['WARN'])
        self.assertRule('function OnInit()', 'function onInitLocal()', 'reserved by Object Manager or the generated code')

    def test_warnings(self):
        self.assertRule('local v = event_args[1]', 'local v = DIM1:get(0)', 'event_args[1]', 'WARN')
        self.assertRule('local f = function() end', 'local function f() end', 'anonymous function', 'WARN')
        self.assertRule('if x then y = 1 end', 'if x then', 'one-line if', 'WARN')
        self.assertRule('print("x")', 'logInfo("x")', 'print is not', 'WARN')

    def test_gate_only_rules(self):
        self.assertRule('local s = string.rep("x", n)', 'local s = string.format("%d", n)', 'not confirmed on Gate',
                        'WARN', gate=True)
        self.assertEqual(findings('local s = string.rep("x", n)\n', gate=False), [])

    def test_non_ascii_crlf_and_final_newline(self):
        got = oml_lint.lint_text('-- zażółć\r\nx = 1')
        self.assertEqual([f[2] for f in got], [
            'non-ASCII characters (OM sources are ASCII; write Polish without diacritics)',
            'CRLF line endings', 'no final newline'])

    def test_long_comment_block_code_rules_skipped_arrow_still_error(self):
        # the generator works line by line, so "->" inside a block comment is still parsed as OML
        got = findings('--[[\nos.time()\nsee A->b\n]]\nx = 1\n')
        self.assertEqual(got, [('ERROR', 3, '"->" in a comment: the generator may treat it as OML')])


if __name__ == '__main__':
    unittest.main()
