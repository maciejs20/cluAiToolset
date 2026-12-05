"""Tests of tools/setup.py (skill installation into a temporary skills directory, environment checks).
Run: python3 -I -m unittest discover -s tests -t ."""
import contextlib
import io
import os
import unittest
from pathlib import Path
from unittest import mock

from tests.support import fixture
import setup as toolset_setup


class InstallBase(unittest.TestCase):
    """Temporary toolset with a one-line skill and the install helper; has no tests of its own."""

    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.toolset = os.path.join(self.tmp, 'tool set')
        src = os.path.join(self.toolset, 'skills', 'grenton-clu')
        os.makedirs(src)
        self.skill_text = f'# Skill\n\n{toolset_setup.ANCHOR}\n\nMore.\n'
        Path(src, 'SKILL.md').write_text(self.skill_text, encoding='utf-8')
        self.root = os.path.join(self.tmp, 'home', '.claude', 'skills')
        self.dest = os.path.join(self.root, 'grenton-clu')

    def install(self, check_only=False, python=None):
        return toolset_setup.install_skill(self.root, check_only, self.toolset, python)


class InstallSkillTest(InstallBase):
    def test_installs_copy_with_toolset_path_written_in(self):
        self.assertEqual(self.install(), 'installed')
        text = Path(self.dest, 'SKILL.md').read_text(encoding='utf-8')
        self.assertIn(f'`{self.toolset}`', text)
        self.assertTrue(text.startswith('# Skill'))
        self.assertEqual(Path(self.dest, 'toolset-path.txt').read_text(encoding='utf-8'), self.toolset + '\n')
        self.assertFalse(os.path.islink(self.dest))

    def test_path_line_follows_the_anchor_line(self):
        self.install()
        lines = Path(self.dest, 'SKILL.md').read_text(encoding='utf-8').split('\n')
        self.assertTrue(lines[lines.index(toolset_setup.ANCHOR) + 1].startswith('Installed copy:'))

    def test_second_run_changes_nothing(self):
        self.install()
        before = os.stat(os.path.join(self.dest, 'SKILL.md')).st_mtime_ns
        self.assertEqual(self.install(), 'current')
        self.assertEqual(os.stat(os.path.join(self.dest, 'SKILL.md')).st_mtime_ns, before)

    def test_outdated_copy_is_updated(self):
        self.install()
        Path(self.dest, 'SKILL.md').write_text('old', encoding='utf-8')
        self.assertEqual(self.install(), 'updated')
        self.assertIn('More.', Path(self.dest, 'SKILL.md').read_text(encoding='utf-8'))

    def test_check_mode_changes_nothing(self):
        self.assertEqual(self.install(check_only=True), 'missing')
        self.assertFalse(os.path.exists(self.dest))
        self.install()
        Path(self.dest, 'SKILL.md').write_text('old', encoding='utf-8')
        self.assertEqual(self.install(check_only=True), 'outdated')
        self.assertEqual(Path(self.dest, 'SKILL.md').read_text(encoding='utf-8'), 'old')

    def test_source_without_anchor_gets_the_line_appended(self):
        Path(self.toolset, 'skills', 'grenton-clu', 'SKILL.md').write_text('# Skill\n', encoding='utf-8')
        self.install()
        self.assertTrue(Path(self.dest, 'SKILL.md').read_text(encoding='utf-8').rstrip().endswith(
            'use that path as `<toolset>`.'))


class InstallPythonTest(InstallBase):
    """The Python 3.10+ path is written into the Installed copy line and python-path.txt."""

    def test_python_path_is_written_in_line_and_file(self):
        self.install(python='/opt/homebrew/bin/python3.15')
        text = Path(self.dest, 'SKILL.md').read_text(encoding='utf-8')
        self.assertIn('Python: /opt/homebrew/bin/python3.15; run every tool with it.', text)
        self.assertEqual(Path(self.dest, 'python-path.txt').read_text(encoding='utf-8'),
                         '/opt/homebrew/bin/python3.15\n')

    def test_second_run_with_same_python_is_current_and_other_python_updates(self):
        self.install(python='/a/python3.12')
        self.assertEqual(self.install(python='/a/python3.12'), 'current')
        self.assertEqual(self.install(python='/b/python3.13'), 'updated')
        self.assertEqual(Path(self.dest, 'python-path.txt').read_text(encoding='utf-8'), '/b/python3.13\n')

    def test_without_python_no_file_and_no_python_text(self):
        self.install(python=None)
        self.assertFalse(Path(self.dest, 'python-path.txt').exists())
        self.assertNotIn('Python:', Path(self.dest, 'SKILL.md').read_text(encoding='utf-8'))

    def test_deleted_python_file_is_restored(self):
        self.install(python='/a/python3.12')
        os.remove(os.path.join(self.dest, 'python-path.txt'))
        self.assertEqual(self.install(python='/a/python3.12'), 'updated')

    def test_python_path_uses_running_interpreter_when_new_enough(self):
        self.assertEqual(toolset_setup.python_path((3, 11), '/x/python', finder=lambda: '/y/python'),
                         os.path.abspath('/x/python'))

    def test_python_path_uses_found_interpreter_when_running_one_is_old(self):
        self.assertEqual(toolset_setup.python_path((3, 9), '/usr/bin/python3', finder=lambda: '/y/python3.15'),
                         '/y/python3.15')
        self.assertIsNone(toolset_setup.python_path((3, 9), '/usr/bin/python3', finder=lambda: None))


class DefaultDirTest(unittest.TestCase):
    def test_skills_dir_is_under_the_home_of_the_user(self):
        home = fixture.tempdir(self)
        with mock.patch.dict(os.environ, {'HOME': home, 'USERPROFILE': home}):
            self.assertEqual(toolset_setup.skills_dir(), os.path.join(home, '.claude', 'skills'))


class ChecksTest(unittest.TestCase):
    def test_old_python_is_reported_with_hint(self):
        ok, text = toolset_setup.check_python((3, 8, 0), finder=lambda: None)
        self.assertFalse(ok)
        self.assertIn('need 3.10+', text)

    def test_old_python_with_newer_one_installed_names_it(self):
        ok, text = toolset_setup.check_python((3, 9, 6), finder=lambda: '/opt/homebrew/bin/python3.12')
        self.assertTrue(ok)
        self.assertIn('run every tool with /opt/homebrew/bin/python3.12', text)

    def test_find_python_skips_old_and_takes_new(self):
        vers = {'/a/python3': (3, 9), '/b/python3.12': (3, 12)}
        which = lambda name, path=None: {('python3', '/a'): '/a/python3',  # noqa: E731
                                         ('python3.12', '/b'): '/b/python3.12'}.get((name, path))
        with mock.patch.object(toolset_setup.shutil, 'which', side_effect=which), \
                mock.patch.object(toolset_setup, '_python_version', side_effect=vers.get):
            self.assertEqual(toolset_setup.find_python(dirs=('/a', '/b')), '/b/python3.12')

    def test_current_python_is_ok(self):
        self.assertEqual(toolset_setup.check_python((3, 10, 1)), (True, '3.10.1'))

    def test_missing_java(self):
        with mock.patch.object(toolset_setup.shutil, 'which', return_value=None):
            ok, text = toolset_setup.check_java()
        self.assertFalse(ok)
        self.assertIn('Java not found', text)

    def test_runtime_without_compiler_is_reported(self):
        with mock.patch.object(toolset_setup.shutil, 'which', return_value='/x/java'), \
                mock.patch.object(toolset_setup.om_generate, '_runs', return_value=True), \
                mock.patch.object(toolset_setup.om_generate, 'has_compiler', return_value=False):
            ok, text = toolset_setup.check_java()
        self.assertFalse(ok)
        self.assertIn('without the compiler', text)

    def test_with_om_home_the_java_of_the_generator_is_checked(self):
        with mock.patch.object(toolset_setup.om_generate, 'find_om', return_value=('/om/plugins', '/om/conf')), \
                mock.patch.object(toolset_setup.om_generate, 'find_java', return_value='/om/jre/bin/java') as fj, \
                mock.patch.object(toolset_setup.om_generate, '_runs', return_value=True), \
                mock.patch.object(toolset_setup.om_generate, 'has_compiler', return_value=True):
            ok, text = toolset_setup.check_java('/om')
        fj.assert_called_once_with('/om/plugins')
        self.assertEqual((ok, text), (True, '/om/jre/bin/java (used by om_generate.py with this Object Manager)'))

    def test_with_om_home_without_object_manager(self):
        with mock.patch.object(toolset_setup.om_generate, 'find_om', side_effect=RuntimeError('no plugins below /x')):
            ok, text = toolset_setup.check_java('/x')
        self.assertFalse(ok)
        self.assertIn('Java not found (no plugins below /x)', text)

    def test_missing_lua_has_hint(self):
        with mock.patch.object(toolset_setup.luatools, 'find', return_value=None):
            ok, text = toolset_setup.check_lua()
        self.assertFalse(ok)
        self.assertIn('Lua not found', text)


class MainTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.join(fixture.tempdir(self), 'skills')
        for name in ('check_python', 'check_java', 'check_lua'):
            patcher = mock.patch.object(toolset_setup, name, return_value=(True, 'fine'))
            patcher.start()
            self.addCleanup(patcher.stop)

    def main(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = toolset_setup.main(['setup.py', '--skills-dir', self.root, *args])
        return code, buf.getvalue()

    def test_check_mode_reports_missing_skill_and_writes_nothing(self):
        code, text = self.main('--check')
        self.assertEqual(code, 1)
        self.assertIn('skill: missing', text)
        self.assertFalse(os.path.exists(self.root))

    def test_install_then_check_passes(self):
        code, text = self.main()
        self.assertEqual(code, 0)
        self.assertIn('skill: installed', text)
        code, text = self.main('--check')
        self.assertEqual(code, 0)
        self.assertIn('setup: all in place', text)

    def test_missing_dependency_gives_exit_1_after_install(self):
        with mock.patch.object(toolset_setup, 'check_lua', return_value=(False, 'Lua 5.3 not found. hint')):
            code, text = self.main()
        self.assertEqual(code, 1)
        self.assertIn('lua: MISSING Lua 5.3 not found. hint', text)

    def test_om_home_option_reaches_the_java_check(self):
        with mock.patch.object(toolset_setup, 'check_java', return_value=(True, 'fine')) as cj:
            self.main('--check', '--om-home', '/om')
        cj.assert_called_once_with('/om')

    def test_unknown_argument_returns_2(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.main('--bogus')[0], 2)


if __name__ == '__main__':
    unittest.main()
