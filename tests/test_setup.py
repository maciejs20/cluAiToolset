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


class OmInstallBase(unittest.TestCase):
    """Temporary directory tree helper for the Object Manager search; has no tests of its own."""

    def make_om(self, *parts, version='1.14.0.262500'):
        """Creates <tmp>/<parts>/plugins/com.grenton.om_<version>.jar; returns the directory above plugins."""
        d = os.path.join(self.tmp, *parts)
        os.makedirs(os.path.join(d, 'plugins'), exist_ok=True)
        Path(d, 'plugins', f'com.grenton.om_{version}.jar').write_bytes(b'')
        return d

    def setUp(self):
        self.tmp = fixture.tempdir(self)


class FindOmHomeTest(OmInstallBase):
    def test_finds_installation_one_level_below_a_root(self):
        om = self.make_om('Program Files', 'Object Manager')
        self.assertEqual(toolset_setup.find_om_home([os.path.join(self.tmp, 'Program Files')]), om)

    def test_finds_installation_two_levels_below_a_root(self):
        om = self.make_om('home', 'Desktop', 'OM-1.14.0')
        self.assertEqual(toolset_setup.find_om_home([os.path.join(self.tmp, 'home')]), om)

    def test_finds_installation_three_levels_below_a_root(self):
        om = self.make_om('home', 'a', 'b', 'c')
        self.assertEqual(toolset_setup.find_om_home([os.path.join(self.tmp, 'home')]), om)

    def test_does_not_look_four_levels_below(self):
        self.make_om('home', 'a', 'b', 'c', 'd')
        self.assertIsNone(toolset_setup.find_om_home([os.path.join(self.tmp, 'home')]))

    def test_every_hit_is_listed_newest_first_once(self):
        old = self.make_om('r1', 'old', version='1.13.1.262202')
        new = self.make_om('r2', 'new', version='1.14.0.262500')
        roots = [os.path.join(self.tmp, 'r1'), os.path.join(self.tmp, 'r2'), os.path.join(self.tmp, 'r1')]
        self.assertEqual(toolset_setup.find_om_homes(roots), [new, old])

    def test_report_line_names_every_other_hit(self):
        self.assertEqual(toolset_setup._om_line([]), 'object manager: not found (pass --om-home <dir>)')
        self.assertEqual(toolset_setup._om_line(['/a']), 'object manager: /a')
        line = toolset_setup._om_line(['/a', '/b'])
        self.assertIn('object manager: /a (newest; also found: /b;', line)

    def test_newest_version_wins_across_roots(self):
        self.make_om('r1', 'old', version='1.13.1.262202')
        new = self.make_om('r2', 'new', version='1.14.0.262500')
        self.assertEqual(toolset_setup.find_om_home([os.path.join(self.tmp, 'r1'), os.path.join(self.tmp, 'r2')]), new)

    def test_macos_app_bundle_is_found(self):
        d = self.make_om('Applications', 'Object Manager.app', 'Contents', 'Eclipse')
        self.assertEqual(toolset_setup.find_om_home([os.path.join(self.tmp, 'Applications')]), d)

    def test_missing_root_and_empty_tree_give_none(self):
        os.makedirs(os.path.join(self.tmp, 'empty', 'x'))
        self.assertIsNone(toolset_setup.find_om_home([os.path.join(self.tmp, 'nope'), os.path.join(self.tmp, 'empty')]))

    def test_found_directory_is_accepted_by_find_om(self):
        om = self.make_om('home', 'OM')
        os.makedirs(os.path.join(om, 'configuration'))
        found = toolset_setup.find_om_home([os.path.join(self.tmp, 'home')])
        self.assertEqual(toolset_setup.om_generate.find_om(found)[0], os.path.join(om, 'plugins'))


class SearchRootsTest(unittest.TestCase):
    def test_windows_roots(self):
        env = {'ProgramFiles': 'C:\\PF', 'ProgramFiles(x86)': 'C:\\PF86'}
        roots = toolset_setup.om_search_roots('win32', 'H', env)
        self.assertEqual(roots, ['C:\\PF', 'C:\\PF86', os.path.join('H', 'Desktop'), os.path.join('H', 'Downloads')])

    def test_macos_roots(self):
        self.assertEqual(toolset_setup.om_search_roots('darwin', '/Users/u'),
                         ['/Applications', '/Users/u/Applications', '/Users/u/Desktop', '/Users/u/Downloads'])

    def test_linux_roots(self):
        self.assertEqual(toolset_setup.om_search_roots('linux', '/home/u'),
                         ['/home/u', '/home/u/Desktop', '/home/u/Pulpit'])


class InstallOmHomeTest(InstallBase):
    """The found Object Manager directory is written into the Installed copy line and om-home.txt."""

    def test_om_home_is_written_in_line_and_file(self):
        toolset_setup.install_skill(self.root, False, self.toolset, None, '/opt/OM')
        text = Path(self.dest, 'SKILL.md').read_text(encoding='utf-8')
        self.assertIn('Object Manager: /opt/OM; pass it as --om-home.', text)
        self.assertEqual(Path(self.dest, 'om-home.txt').read_text(encoding='utf-8'), '/opt/OM\n')

    def test_other_om_home_updates_and_same_is_current(self):
        args = (self.root, False, self.toolset, None)
        toolset_setup.install_skill(*args, '/opt/OM')
        self.assertEqual(toolset_setup.install_skill(*args, '/opt/OM'), 'current')
        self.assertEqual(toolset_setup.install_skill(*args, '/opt/OM2'), 'updated')

    def test_without_om_home_no_file(self):
        self.install()
        self.assertFalse(Path(self.dest, 'om-home.txt').exists())

    def test_stale_om_home_and_python_files_are_removed_when_values_go(self):
        toolset_setup.install_skill(self.root, False, self.toolset, '/a/python3.12', '/opt/OM')
        self.assertEqual(self.install(check_only=True), 'outdated')
        self.assertEqual(self.install(), 'updated')
        self.assertFalse(Path(self.dest, 'om-home.txt').exists())
        self.assertFalse(Path(self.dest, 'python-path.txt').exists())
        self.assertEqual(self.install(), 'current')


class LocateToolsetTest(OmInstallBase):
    """locate_toolset: ./cluAiToolset of the house folder, then toolset-path.txt, then CLUAI_HOME."""

    def toolset(self, *parts):
        d = os.path.join(self.tmp, *parts)
        os.makedirs(os.path.join(d, 'tools'))
        Path(d, 'tools', 'setup.py').write_text('', encoding='utf-8')
        return d

    def skill_dir(self, toolset):
        d = os.path.join(self.tmp, 'skill')
        os.makedirs(d)
        Path(d, 'toolset-path.txt').write_text(toolset + '\n', encoding='utf-8')
        return d

    def test_house_folder_clone_wins(self):
        house = self.toolset('house', 'cluAiToolset')
        other = self.toolset('other')
        got = toolset_setup.locate_toolset(os.path.join(self.tmp, 'house'), self.skill_dir(other),
                                           {'CLUAI_HOME': other})
        self.assertEqual(got, house)

    def test_toolset_path_file_is_next(self):
        other = self.toolset('other')
        os.makedirs(os.path.join(self.tmp, 'house'))
        got = toolset_setup.locate_toolset(os.path.join(self.tmp, 'house'), self.skill_dir(other), {})
        self.assertEqual(got, other)

    def test_cluai_home_is_the_fallback(self):
        other = self.toolset('shared')
        os.makedirs(os.path.join(self.tmp, 'house'))
        got = toolset_setup.locate_toolset(os.path.join(self.tmp, 'house'), os.path.join(self.tmp, 'noskill'),
                                          {'CLUAI_HOME': other})
        self.assertEqual(got, other)

    def test_stale_toolset_path_file_falls_through_and_nothing_gives_none(self):
        os.makedirs(os.path.join(self.tmp, 'house'))
        stale = self.skill_dir(os.path.join(self.tmp, 'gone'))
        self.assertIsNone(toolset_setup.locate_toolset(os.path.join(self.tmp, 'house'), stale, {}))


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
        patcher = mock.patch.object(toolset_setup, 'find_om_homes', return_value=['/found/om'])
        self.find_om = patcher.start()
        self.addCleanup(patcher.stop)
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

    def test_om_home_is_searched_when_not_given_and_reaches_the_java_check(self):
        with mock.patch.object(toolset_setup, 'check_java', return_value=(True, 'fine')) as cj:
            code, text = self.main('--check')
        cj.assert_called_once_with('/found/om')
        self.assertIn('object manager: /found/om', text)

    def test_given_om_home_skips_the_search(self):
        self.main('--check', '--om-home', '/om')
        self.find_om.assert_not_called()

    def test_object_manager_not_found_is_reported_once(self):
        self.find_om.return_value = []
        text = self.main('--check')[1]
        self.assertIn('object manager: not found (pass --om-home <dir>)', text)

    def test_fetch_lua_never_installs_the_skill(self):
        with mock.patch.object(toolset_setup.luatools, 'find', return_value=None), \
                mock.patch.object(toolset_setup.luatools, 'fetch'):
            code, text = self.main('--fetch-lua')
        self.assertFalse(os.path.exists(self.root))
        self.assertNotIn('skill:', text)

    def test_fetch_lua_with_check_downloads_and_still_leaves_the_skill_dir_absent(self):
        with mock.patch.object(toolset_setup.luatools, 'find', return_value=None), \
                mock.patch.object(toolset_setup.luatools, 'fetch') as fetch:
            text = self.main('--check', '--fetch-lua')[1]
        fetch.assert_called_once_with()
        self.assertIn('fetch-lua: downloaded', text)
        self.assertFalse(os.path.exists(self.root))

    def test_fetch_lua_downloads_and_reports(self):
        with mock.patch.object(toolset_setup.luatools, 'find', return_value=None), \
                mock.patch.object(toolset_setup.luatools, 'fetch') as fetch:
            text = self.main('--fetch-lua')[1]
        fetch.assert_called_once_with()
        self.assertIn('fetch-lua: downloaded into', text)

    def test_fetch_lua_failure_is_reported(self):
        with mock.patch.object(toolset_setup.luatools, 'find', return_value=None), \
                mock.patch.object(toolset_setup.luatools, 'fetch', side_effect=RuntimeError('offline')):
            self.assertIn('fetch-lua: failed: offline', self.main('--fetch-lua')[1])

    def test_fetch_lua_not_needed_when_lua_exists(self):
        with mock.patch.object(toolset_setup.luatools, 'find', return_value='/x/lua'), \
                mock.patch.object(toolset_setup.luatools, 'fetch') as fetch:
            text = self.main('--fetch-lua')[1]
        fetch.assert_not_called()
        self.assertIn('fetch-lua: not needed', text)

    def test_where_prints_the_toolset_found_from_the_house_folder(self):
        house = fixture.tempdir(self)
        clone = os.path.join(house, 'cluAiToolset', 'tools')
        os.makedirs(clone)
        Path(clone, 'setup.py').write_text('', encoding='utf-8')
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = toolset_setup.main(['setup.py', '--where', house, '--skills-dir', self.root])
        self.assertEqual((code, buf.getvalue().strip()), (0, os.path.join(house, 'cluAiToolset')))

    def test_where_without_toolset_returns_1(self):
        with contextlib.redirect_stdout(io.StringIO()):
            code = toolset_setup.main(['setup.py', '--where', fixture.tempdir(self), '--skills-dir', self.root])
        self.assertEqual(code, 1)

    def test_unknown_argument_returns_2(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.main('--bogus')[0], 2)


if __name__ == '__main__':
    unittest.main()
