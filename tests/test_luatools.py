"""Tests of tools/luatools.py (finding Lua 5.3 binaries) with fake executables in temporary directories.
Run: python3 -I -m unittest discover -s tests -t ."""
import contextlib
import io
import os
import stat
import sys
import zipfile
import unittest
from pathlib import Path
from unittest import mock

from tests.support import fixture
import luatools


def fake_bin(directory, name, banner):
    """Executable shell script that prints banner for -v; returns its path."""
    path = os.path.join(directory, name)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f'#!/bin/sh\necho "{banner}"\n')
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    return path


@unittest.skipIf(os.name == 'nt', 'fake executables are shell scripts')
class FindTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.bin = os.path.join(self.tmp, 'bin')
        self.keg = os.path.join(self.tmp, 'keg')
        os.makedirs(self.bin)
        os.makedirs(self.keg)
        env = {k: v for k, v in os.environ.items() if k not in ('CLUAI_LUAC', 'CLUAI_LUA')}
        env['PATH'] = self.bin
        for patcher in (mock.patch.dict(os.environ, env, clear=True),
                        mock.patch.object(luatools, 'KEG_DIRS', (self.keg,)),
                        # the real Homebrew directories of the machine running the tests stay out of every test
                        mock.patch.object(luatools, 'BREW_BIN_DIRS', ()),
                        mock.patch.object(luatools, 'KEG_DIRS_54', ()),
                        mock.patch.object(luatools, 'LOCAL_LUA', os.path.join(self.tmp, 'cache'))):
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_macos_finds_keg_only_lua_54_when_path_has_lua_55(self):
        fake_bin(self.bin, 'lua', 'Lua 5.5.0  Copyright')
        keg54 = os.path.join(self.tmp, 'keg54')
        os.makedirs(keg54)
        p = fake_bin(keg54, 'lua5.4', 'Lua 5.4.8  Copyright')
        with mock.patch.object(sys, 'platform', 'darwin'), mock.patch.object(luatools, 'BREW_BIN_DIRS', ()), \
                mock.patch.object(luatools, 'KEG_DIRS_54', (keg54,)):
            self.assertEqual(luatools.find('lua'), p)

    def test_finds_luac_on_path(self):
        p = fake_bin(self.bin, 'luac5.3', 'Lua 5.3.6  Copyright')
        self.assertEqual(luatools.find('luac'), p)

    def test_rejects_other_lua_version(self):
        fake_bin(self.bin, 'luac', 'Lua 5.4.6  Copyright')
        with mock.patch.object(sys, 'platform', 'linux'):
            self.assertIsNone(luatools.find('luac'))

    def test_macos_takes_lua_54_when_there_is_no_53(self):
        p = fake_bin(self.bin, 'luac', 'Lua 5.4.7  Copyright')
        with mock.patch.object(sys, 'platform', 'darwin'), mock.patch.object(luatools, 'BREW_BIN_DIRS', ()):
            self.assertEqual(luatools.find('luac'), p)
        self.assertEqual(luatools.version(p), '5.4')

    def test_macos_prefers_53_over_54(self):
        fake_bin(self.bin, 'lua', 'Lua 5.4.7  Copyright')
        p = fake_bin(self.keg, 'lua5.3', 'Lua 5.3.6  Copyright')
        with mock.patch.object(sys, 'platform', 'darwin'), mock.patch.object(luatools, 'BREW_BIN_DIRS', ()):
            self.assertEqual(luatools.find('lua'), p)

    def test_finds_in_keg_only_directory(self):
        p = fake_bin(self.keg, 'luac5.3', 'Lua 5.3.6  Copyright')
        self.assertEqual(luatools.find('luac'), p)

    def test_finds_plain_name_in_keg_directory(self):
        p = fake_bin(self.keg, 'lua', 'Lua 5.3.6  Copyright')
        self.assertEqual(luatools.find('lua'), p)

    def test_path_wins_over_keg(self):
        p = fake_bin(self.bin, 'lua5.3', 'Lua 5.3.6  Copyright')
        fake_bin(self.keg, 'lua5.3', 'Lua 5.3.6  Copyright')
        self.assertEqual(luatools.find('lua'), p)

    def test_nothing_found(self):
        self.assertIsNone(luatools.find('lua'))

    def test_nothing_found_on_macos(self):
        with mock.patch.object(sys, 'platform', 'darwin'):
            self.assertIsNone(luatools.find('lua'))

    def test_explicit_env_variable_is_used_and_validated(self):
        good = fake_bin(self.tmp, 'mine', 'Lua 5.3.6  Copyright')
        with mock.patch.dict(os.environ, {'CLUAI_LUA': good}):
            self.assertEqual(luatools.find('lua'), good)
        bad = fake_bin(self.tmp, 'other', 'Lua 5.1')
        with mock.patch.dict(os.environ, {'CLUAI_LUA': bad}):
            self.assertIsNone(luatools.find('lua'))

    def test_local_lua_is_searched_before_path(self):
        local = os.path.join(self.tmp, 'cache', 'bin')
        os.makedirs(local)
        want = fake_bin(local, 'luac5.3', 'Lua 5.3.6')
        fake_bin(self.bin, 'luac5.3', 'Lua 5.3.6')
        self.assertEqual(luatools.find('luac'), want)

    def test_system_wide_lua_is_found_when_local_lua_is_absent(self):
        self.assertFalse(os.path.exists(luatools.LOCAL_LUA))
        want = fake_bin(self.bin, 'lua5.3', 'Lua 5.3.6')
        self.assertEqual(luatools.find('lua'), want)

    def test_local_lua_finds_the_unpacked_debian_layout(self):
        local = os.path.join(self.tmp, 'cache', 'usr', 'bin')
        os.makedirs(local)
        want = fake_bin(local, 'lua5.3', 'Lua 5.3.6')
        self.assertEqual(luatools.find('lua'), want)


class FetchWindowsTest(unittest.TestCase):
    """fetch_windows with a fake opener: no network."""

    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.local = os.path.join(self.tmp, 'lua')
        patcher = mock.patch.object(luatools, 'LOCAL_LUA', self.local)
        patcher.start()
        self.addCleanup(patcher.stop)

    def opener(self, names):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            for n in names:
                z.writestr(n, 'x-' + n)
        data = buf.getvalue()
        calls = []

        def open_(url, timeout=None):
            calls.append((url, timeout))
            return io.BytesIO(data)
        open_.calls = calls
        return open_

    def test_extracts_the_three_files_into_local_lua(self):
        op = self.opener(['lua53.exe', 'luac53.exe', 'lua53.dll', 'wlua53.exe'])
        luatools.fetch_windows(opener=op)
        self.assertEqual(sorted(os.listdir(self.local)), ['lua53.dll', 'lua53.exe', 'luac53.exe'])
        self.assertEqual(Path(self.local, 'lua53.exe').read_text(encoding='utf-8'), 'x-lua53.exe')
        self.assertEqual(op.calls, [(luatools.WIN_ZIP_URL, luatools.FETCH_TIMEOUT_S)])

    def test_zip_without_a_file_is_an_error(self):
        with self.assertRaisesRegex(RuntimeError, 'lacks luac53.exe'):
            luatools.fetch_windows(opener=self.opener(['lua53.exe', 'lua53.dll']))

    def test_download_failure_is_an_error(self):
        def failing(url, timeout=None):
            raise OSError('offline')
        with self.assertRaisesRegex(RuntimeError, 'download from .* failed: offline'):
            luatools.fetch_windows(opener=failing)

    def test_html_page_instead_of_zip_is_an_error(self):
        def html(url, timeout=None):
            return io.BytesIO(b'<html>mirror page</html>')
        with self.assertRaisesRegex(RuntimeError, 'download from .* failed'):
            luatools.fetch_windows(opener=html)

    def test_fetch_on_macos_names_brew_and_downloads_nothing(self):
        with mock.patch.object(sys, 'platform', 'darwin'), self.assertRaisesRegex(RuntimeError, 'lua@5.4'):
            luatools.fetch()

    def test_fetch_on_windows_uses_the_zip(self):
        with mock.patch.object(luatools.os, 'name', 'nt'), mock.patch.object(sys, 'platform', 'win32'), \
                mock.patch.object(luatools, 'fetch_windows') as fw:
            luatools.fetch()
        fw.assert_called_once_with()


class LocalLuaTest(unittest.TestCase):
    """The unpatched constants."""

    def test_local_lua_is_dot_local_lua_of_the_toolset(self):
        self.assertEqual(luatools.LOCAL_LUA, os.path.join(luatools.TOOLSET, '.local', 'lua'))
        self.assertTrue(os.path.isfile(os.path.join(luatools.TOOLSET, 'tools', 'luatools.py')))


class FetchDebianTest(unittest.TestCase):
    """fetch_debian and main --fetch with the system commands mocked."""

    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.local = os.path.join(self.tmp, 'lua')
        patcher = mock.patch.object(luatools, 'LOCAL_LUA', self.local)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_downloads_into_local_lua_and_unpacks_there(self):
        calls = []

        def fake_run(cmd, **kw):
            calls.append((cmd, kw.get('cwd')))
            if cmd[0] == 'apt-get':
                Path(kw['cwd'], 'lua5.3.deb').write_bytes(b'')
        with mock.patch.object(luatools.shutil, 'which', return_value='/usr/bin/x'), \
                mock.patch.object(luatools.subprocess, 'run', side_effect=fake_run):
            luatools.fetch_debian()
        deb = os.path.join(self.local, 'deb')
        self.assertEqual(calls[0], (['apt-get', 'download', 'lua5.3', 'liblua5.3-0'], deb))
        self.assertEqual(calls[1][0], ['dpkg', '-x', os.path.join(deb, 'lua5.3.deb'), self.local])
        self.assertFalse(os.path.exists(deb))

    def test_without_apt_get_it_is_an_error(self):
        with mock.patch.object(luatools.shutil, 'which', return_value=None), \
                self.assertRaisesRegex(RuntimeError, 'apt-get/dpkg not available'):
            luatools.fetch_debian()

    def run_main(self, *args):
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            code = luatools.main(['luatools.py', *args])
        return code, buf.getvalue(), err.getvalue()

    def test_main_fetch_runs_when_only_lua_is_missing(self):
        found = {'luac': '/x/luac', 'lua': None}
        with mock.patch.object(luatools, 'find', side_effect=lambda t: found[t]), \
                mock.patch.object(luatools, 'fetch') as fetch:
            self.run_main('--fetch')
        fetch.assert_called_once_with()

    def test_main_fetch_failure_exits_1_with_a_message(self):
        with mock.patch.object(luatools, 'find', return_value=None), \
                mock.patch.object(luatools, 'fetch', side_effect=RuntimeError('offline')):
            code, _out, err = self.run_main('--fetch')
        self.assertEqual(code, 1)
        self.assertIn('fetch failed: offline', err)


class RunEnvTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        libdir = os.path.join(self.tmp, 'usr', 'lib', 'x86_64-linux-gnu')
        os.makedirs(libdir)
        open(os.path.join(libdir, 'liblua5.3.so.0'), 'w').close()
        self.libdir = libdir
        patcher = mock.patch.object(luatools, 'LOCAL_LUA', self.tmp)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_no_trailing_separator_when_variable_unset(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(luatools.run_env()['LD_LIBRARY_PATH'], self.libdir)

    def test_no_trailing_separator_when_variable_empty(self):
        with mock.patch.dict(os.environ, {'LD_LIBRARY_PATH': ''}, clear=True):
            self.assertEqual(luatools.run_env()['LD_LIBRARY_PATH'], self.libdir)

    def test_keeps_existing_entries_after_local_dir(self):
        with mock.patch.dict(os.environ, {'LD_LIBRARY_PATH': '/a' + os.pathsep + '/b'}, clear=True):
            self.assertEqual(luatools.run_env()['LD_LIBRARY_PATH'], os.pathsep.join([self.libdir, '/a', '/b']))

    def test_without_cached_library_the_variable_is_untouched(self):
        with mock.patch.object(luatools, 'LOCAL_LUA', os.path.join(self.tmp, 'nothing')):
            with mock.patch.dict(os.environ, {}, clear=True):
                self.assertNotIn('LD_LIBRARY_PATH', luatools.run_env())


class HintTest(unittest.TestCase):
    def test_windows_hint_names_fetch_into_local_lua(self):
        with mock.patch.object(luatools.os, 'name', 'nt'), mock.patch.object(sys, 'platform', 'win32'):
            self.assertIn('LuaBinaries 5.3.6 into <toolset>/.local/lua', luatools.hint())

    def test_macos_hint_names_brew_formula(self):
        with mock.patch.object(sys, 'platform', 'darwin'):
            self.assertIn('install lua@5.4', luatools.hint())

    def test_brew_outside_path_is_found_and_named_in_hint(self):
        tmp = fixture.tempdir(self)
        brew = os.path.join(tmp, 'brew')
        Path(brew).write_text('', encoding='utf-8')
        os.chmod(brew, 0o755)
        with mock.patch.object(luatools.shutil, 'which', return_value=None):
            found = luatools.find_brew(paths=(os.path.join(tmp, 'missing'), brew))
        self.assertEqual(found, brew)
        self.assertEqual(luatools.brew_hint('lua@5.3', brew), f'macOS: {brew} install lua@5.3')

    def test_hint_without_brew_points_to_homebrew(self):
        with mock.patch.object(luatools, 'find_brew', return_value=None):
            self.assertIn('Homebrew not found', luatools.brew_hint('lua@5.3'))


if __name__ == '__main__':
    unittest.main()
