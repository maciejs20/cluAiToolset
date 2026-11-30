"""Tests of tools/check_generated.py (commented-out code detection, per-controller walk).
Run: python3 -I -m unittest discover -s tests -t ."""
import contextlib
import io
import os
import stat
import unittest
from unittest import mock
from pathlib import Path

from tests.support import fixture
import check_generated


def write(path, text):
    """Writes text to path, creating directories."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Path(path).write_text(text, encoding='utf-8')


class CommentedLinesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.gen = os.path.join(self.tmp, 'gen.lua')
        self.src = os.path.join(self.tmp, 'src.lua')

    def bad(self, gen, src):
        write(self.gen, gen)
        write(self.src, src)
        return check_generated.commented_lines(self.gen, self.src)

    def test_source_code_line_turned_into_comment_is_reported(self):
        self.assertEqual(self.bad('local a = 1\n-- b = 2\n', 'local a = 1\nb = 2\n'), ['-- b = 2'])

    def test_inactive_line_is_reported(self):
        self.assertEqual(self.bad('--INACTIVE x\n', 'x\n'), ['--INACTIVE x'])

    def test_plain_source_comment_is_not_reported(self):
        self.assertEqual(self.bad('-- note\nlocal a = 1\n', '-- note\nlocal a = 1\n'), [])

    def test_trivial_structure_lines_are_ignored(self):
        self.assertEqual(self.bad('-- end\n', 'end\n'), [])

    def test_comment_equal_to_live_code_is_not_flagged_when_source_has_it_as_comment(self):
        src = '-- foo()\nfoo()\n'
        self.assertEqual(self.bad('-- foo()\nfoo()\n', src), [])

    def test_extra_generated_comment_beyond_source_comments_is_flagged(self):
        src = '-- foo()\nfoo()\nfoo()\n'
        self.assertEqual(self.bad('-- foo()\n-- foo()\nfoo()\n', src), ['-- foo()'])

    def test_crlf_source_is_handled(self):
        self.assertEqual(self.bad('-- b = 2\n', 'b = 2\r\n'), ['-- b = 2'])


class MainTest(unittest.TestCase):
    def run_main(self, out, src, luac=None):
        argv = ['check_generated.py', out, src] + ([luac] if luac else [])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = check_generated.main(argv)
        return code, buf.getvalue()

    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.out = os.path.join(self.tmp, 'out')
        self.src = os.path.join(self.tmp, 'src')

    def test_missing_luac_is_refused(self):
        write(os.path.join(self.out, 'CLU1', 'a.lua'), 'x = 1\n')
        write(os.path.join(self.src, 'CLU1', 'a.lua'), 'x = 1\n')
        with mock.patch.object(check_generated.luatools, 'find', return_value=None):
            code, text = self.run_main(self.out, self.src)
        self.assertEqual(code, 2)
        self.assertIn('luac 5.3 not found', text)

    def test_luac_path_that_does_not_exist_is_refused(self):
        write(os.path.join(self.out, 'CLU1', 'a.lua'), 'x = 1\n')
        write(os.path.join(self.src, 'CLU1', 'a.lua'), 'x = 1\n')
        code, text = self.run_main(self.out, self.src, os.path.join(self.tmp, 'no-luac'))
        self.assertEqual(code, 2)
        self.assertIn('check_generated: luac not found or not executable', text)

    def test_inactive_line_in_events_file_fails(self):
        write(os.path.join(self.out, 'CLU1', '_events.lua'),
              'function EventsFor_CLU1_0()\n--INACTIVE DOU1:execute(1, 0)\nend\n')
        os.makedirs(self.src)
        code, text = self.run_main(self.out, self.src)
        self.assertEqual(code, 1)
        self.assertIn("INACTIVE CLU1 _events.lua ['--INACTIVE DOU1:execute(1, 0)']", text)
        self.assertIn('commented_code_lines=1 syntax_errors=0', text)

    def test_commented_code_fails(self):
        write(os.path.join(self.out, 'CLU1', 'a.lua'), '-- x = 1\n')
        write(os.path.join(self.src, 'CLU1', 'a.lua'), 'x = 1\n')
        code, text = self.run_main(self.out, self.src)
        self.assertEqual(code, 1)
        self.assertIn('COMMENTED CLU1 a.lua', text)

    def test_generated_script_without_source_fails(self):
        write(os.path.join(self.out, 'CLU1', 'a.lua'), 'x = 1\n')
        os.makedirs(self.src)
        code, text = self.run_main(self.out, self.src)
        self.assertEqual(code, 1)
        self.assertIn('NOSRC CLU1 a.lua', text)

    @unittest.skipIf(os.name == 'nt', 'fake luac is a shell script')
    def test_events_file_is_syntax_checked_for_controller_without_scripts(self):
        write(os.path.join(self.out, 'CLU2', '_events.lua'), 'broken (\n')
        os.makedirs(self.src)
        luac = os.path.join(self.tmp, 'luac')
        write(luac, '#!/bin/sh\necho "bad syntax" >&2\nexit 1\n')
        os.chmod(luac, os.stat(luac).st_mode | stat.S_IXUSR)
        code, text = self.run_main(self.out, self.src, luac)
        self.assertEqual(code, 1)
        self.assertIn('SYNTAX CLU2 _events.lua bad syntax', text)
        self.assertIn('syntax_errors=1', text)


if __name__ == '__main__':
    unittest.main()
