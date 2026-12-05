"""Tests of tools/luatools.py (finding Lua 5.3 binaries) with fake executables in temporary directories.
Run: python3 -I -m unittest discover -s tests -t ."""
import os
import stat
import sys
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
                        mock.patch.object(luatools, 'CACHE', os.path.join(self.tmp, 'cache'))):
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


class RunEnvTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        libdir = os.path.join(self.tmp, 'usr', 'lib', 'x86_64-linux-gnu')
        os.makedirs(libdir)
        open(os.path.join(libdir, 'liblua5.3.so.0'), 'w').close()
        self.libdir = libdir
        patcher = mock.patch.object(luatools, 'CACHE', self.tmp)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_no_trailing_separator_when_variable_unset(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(luatools.run_env()['LD_LIBRARY_PATH'], self.libdir)

    def test_no_trailing_separator_when_variable_empty(self):
        with mock.patch.dict(os.environ, {'LD_LIBRARY_PATH': ''}, clear=True):
            self.assertEqual(luatools.run_env()['LD_LIBRARY_PATH'], self.libdir)

    def test_keeps_existing_entries_after_cache_dir(self):
        with mock.patch.dict(os.environ, {'LD_LIBRARY_PATH': '/a' + os.pathsep + '/b'}, clear=True):
            self.assertEqual(luatools.run_env()['LD_LIBRARY_PATH'], os.pathsep.join([self.libdir, '/a', '/b']))

    def test_without_cached_library_the_variable_is_untouched(self):
        with mock.patch.object(luatools, 'CACHE', os.path.join(self.tmp, 'nothing')):
            with mock.patch.dict(os.environ, {}, clear=True):
                self.assertNotIn('LD_LIBRARY_PATH', luatools.run_env())


class HintTest(unittest.TestCase):
    def test_windows_hint_names_luabinaries(self):
        with mock.patch.object(luatools.os, 'name', 'nt'), mock.patch.object(sys, 'platform', 'win32'):
            self.assertIn('LuaBinaries', luatools.hint())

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
