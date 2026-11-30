"""Tests of tools/compare_user_lua.py on small fixture files (tests/fixtures/compare).
Run: python3 -I -m unittest tests.test_compare_user_lua"""
import contextlib
import io
import os
import unittest

from tests.support import fixture
import compare_user_lua as cmp

DIR = os.path.join(fixture.ROOT, 'tests', 'fixtures', 'compare')
DEPLOYED = os.path.join(DIR, 'deployed.lua')
PACKAGE = os.path.join(DIR, 'package.lua')


def run(*args):
    """(exit code, printed text) of main with args."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cmp.main(['compare_user_lua.py'] + list(args))
    return code, out.getvalue()


class SplitTest(unittest.TestCase):
    def test_code_outside_functions_is_ignored(self):
        self.assertEqual(cmp.split_functions('local a = 1\nfunction f()\n  x()\nend\nlocal b = 2\n'),
                         {'f': ['function f()', '  x()', 'end']})

    def test_nested_end_is_not_the_end_of_the_function(self):
        funcs = cmp.split_functions('function f()\n  if a then\n    b()\n  end\nend\n')
        self.assertEqual(len(funcs['f']), 5)

    def test_repeated_name_keeps_both_definitions(self):
        self.assertEqual(sorted(cmp.split_functions('function f()\nend\nfunction f()\nend\n')), ['f', 'f#2'])

    def test_method_style_names(self):
        self.assertEqual(list(cmp.split_functions('function a.b:c(x)\nend\n')), ['a.b:c'])

    def test_unterminated_function_is_reported(self):
        self.assertEqual(list(cmp.split_functions('function f()\n  x()\n')), ['f (unterminated)'])

    def test_crlf_and_trailing_blanks_are_ignored(self):
        self.assertEqual(cmp.split_functions('function f()  \r\nend\r\n'), {'f': ['function f()', 'end']})


class CompareTest(unittest.TestCase):
    def test_statuses_per_function(self):
        text = cmp.compare(cmp.read_side(DEPLOYED), cmp.read_side(PACKAGE))
        self.assertEqual(text, [('DIFFERS', 'changed_fn'), ('ONLY_PACKAGE', 'only_in_package'),
                                ('ONLY_DEPLOYED', 'only_on_device'), ('SAME', 'same_fn'), ('SAME', 'twice'),
                                ('SAME', 'twice#2')])

    def test_diff_of_a_changed_function(self):
        d = cmp.function_diff(cmp.read_side(DEPLOYED), cmp.read_side(PACKAGE), 'changed_fn')
        self.assertIn('-  return a * 2', d)
        self.assertIn('+  return a * 3', d)


class MainTest(unittest.TestCase):
    def test_differences_give_exit_1_and_counts(self):
        code, text = run(DEPLOYED, PACKAGE)
        self.assertEqual(code, 1)
        self.assertIn('DIFFERS        changed_fn', text)
        self.assertIn('compare: same=3 differs=1 only_deployed=1 only_package=1', text)

    def test_identical_sides_give_exit_0(self):
        code, text = run(DEPLOYED, DEPLOYED)
        self.assertEqual((code, 'compare: same=5 differs=0 only_deployed=0 only_package=0' in text), (0, True), text)

    def test_diff_option_prints_the_changes(self):
        _code, text = run('--diff', DEPLOYED, PACKAGE)
        self.assertIn('+  return a * 3', text)

    def test_directory_side_reads_every_lua_file(self):
        self.assertEqual(run(DEPLOYED, DIR)[0], 1)
        self.assertIn('ONLY_PACKAGE', run(DEPLOYED, DIR)[1])

    def test_missing_path_and_wrong_arguments(self):
        self.assertEqual(run(DEPLOYED, os.path.join(DIR, 'nope.lua'))[0], 2)
        self.assertEqual(run(DEPLOYED)[0], 2)

    def test_unknown_option_is_a_usage_error(self):
        code, text = run('-x', DEPLOYED, PACKAGE)
        self.assertEqual(code, 2)
        self.assertTrue(text.startswith('ERROR expected <deployed> <generated>'), text)

    def test_side_without_functions_is_a_difference_not_a_pass(self):
        empty = os.path.join(fixture.tempdir(self), 'e.lua')
        with open(empty, 'w', encoding='utf-8', newline='') as f:
            f.write('-- nothing\n')
        self.assertEqual(run(empty, empty)[0], 1)


class EventsTest(unittest.TestCase):
    """Generator output of a controller: scripts go to user.lua, _events.lua handlers to om.lua."""

    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.gen = os.path.join(self.tmp, 'out', 'CLU1')
        os.makedirs(self.gen)
        self.write(os.path.join(self.gen, 'calc.lua'), 'function calc()\n  x()\nend\n')
        self.write(os.path.join(self.gen, '_events.lua'), 'function EventsFor_DOU1_0()\n  calc()\nend\n')
        self.user = self.write(os.path.join(self.tmp, 'user.lua'), '-- user\nfunction calc()\n  x()\nend\n')
        self.om = self.write(os.path.join(self.tmp, 'om.lua'),
                             'DOU1 = OBJECT:new(1, 2)\nfunction setVar(n, v)\n  _G[n] = v\nend\n'
                             'function EventsFor_DOU1_0()\n  calc()\nend\nfunction OnInit()\nend\n')

    @staticmethod
    def write(path, text):
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        return path

    def test_events_file_is_not_compared_with_user_lua(self):
        code, text = run(self.user, self.gen)
        self.assertEqual(code, 0, text)
        self.assertIn('compare: same=1 differs=0 only_deployed=0 only_package=0', text)
        self.assertIn('note: _events.lua not compared', text)

    def test_events_file_is_compared_with_om_lua(self):
        code, text = run('--om', self.om, self.user, self.gen)
        self.assertEqual(code, 0, text)
        self.assertIn('events: same=1 differs=0 only_deployed=0 only_package=0', text)

    def test_changed_event_handler_fails(self):
        self.write(os.path.join(self.gen, '_events.lua'), 'function EventsFor_DOU1_0()\n  other()\nend\n')
        code, text = run('--om', self.om, self.user, self.gen)
        self.assertEqual(code, 1, text)
        self.assertIn('DIFFERS        EventsFor_DOU1_0', text)

    def test_om_without_events_files_is_an_error(self):
        os.remove(os.path.join(self.gen, '_events.lua'))
        self.assertEqual(run('--om', self.om, self.user, self.gen)[0], 2)
        self.assertEqual(run(self.user, self.gen, '--om')[0], 2)


if __name__ == '__main__':
    unittest.main()
