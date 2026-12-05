"""Tests of tools/pyver.py (early refusal of a Python older than 3.10) and its use by every command line tool.
Run: python3 -I -m unittest discover -s tests -t ."""
import contextlib
import io
import os
from pathlib import Path
import re
import unittest

from tests.support import fixture
import pyver

CLI_TOOLS = ('omp.py', 'om_generate.py', 'oml_lint.py', 'check_generated.py', 'compare_user_lua.py', 'clu_log.py',
             'luatools.py', 'thermostat.py')


class RequireTest(unittest.TestCase):
    def refuse(self, version):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit) as cm:
            pyver.require('omp.py', version)
        return cm.exception.code, err.getvalue()

    def test_old_python_gets_one_line_and_exit_2(self):
        self.assertEqual(self.refuse((3, 9, 6)), (2, 'omp.py: needs Python 3.10 or newer, this is 3.9; '
                                                     'run it with the interpreter named by setup.py\n'))

    def test_minor_just_below_the_minimum_is_refused(self):
        self.assertEqual(self.refuse((3, 9))[0], 2)

    def test_minimum_and_newer_pass(self):
        for version in ((3, 10), (3, 10, 0), (3, 15), (4, 0)):
            pyver.require('omp.py', version)

    def test_running_interpreter_passes(self):
        pyver.require('omp.py')


class ToolsUseItTest(unittest.TestCase):
    def test_every_cli_tool_requires_the_version_before_other_toolset_imports(self):
        for name in CLI_TOOLS:
            text = Path(fixture.TOOLS, name).read_text(encoding='utf-8')
            call = re.search(r"^\s*pyver\.require\('%s'\)$" % re.escape(name), text, re.M)
            self.assertIsNotNone(call, name)
            for mod in ('omplib', 'ompedit', 'luatools', 'om_generate'):
                imp = re.search(r'^import %s\b|^from %s import' % (mod, mod), text, re.M)
                if imp and name not in ('luatools.py', 'om_generate.py'):
                    self.assertLess(call.start(), imp.start(), f'{name}: {mod} imported before the check')

    def test_pyver_itself_has_no_new_syntax(self):
        text = Path(fixture.TOOLS, 'pyver.py').read_text(encoding='utf-8')
        self.assertNotRegex(text, r'\bf[\'"]|:=|\bmatch\b')


if __name__ == '__main__':
    unittest.main()
