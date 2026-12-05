"""luatools: finds Lua 5.3 binaries (lua, luac) on Linux, macOS and Windows; on macOS Lua 5.4 from Homebrew when
there is no 5.3 (Homebrew no longer has lua@5.3 and its `lua` is 5.5, found on the first macOS run, op. 2026-12-05).

Search order for each tool: environment variable (CLUAI_LUAC / CLUAI_LUA, full path), then the names
luac5.3 / luac53 / luac (lua5.3 / lua53 / lua) on PATH and in the Homebrew keg-only directories of lua@5.3,
accepted only when `-v` reports Lua 5.3. On Linux with apt-get, `fetch_debian()` can unpack the distribution
packages into a cache directory without root.
On macOS without a 5.3, lua5.4 / lua54 / lua (and luac) on PATH, in the Homebrew bin directories and in the
keg-only directory of lua@5.4 are taken when `-v` reports Lua 5.4 (a Lua 5.5 `lua` is skipped); version() tells
which one was found. 5.4 accepts every 5.3 script; the 5.4-only local attributes `<const>` and `<close>` are blocked
by oml_lint.
Install hints (see hint()): macOS `brew install lua@5.4` (Lua 5.4, keg-only, found without PATH changes; Homebrew is
required on macOS); Windows LuaBinaries 5.3 (luac53.exe, lua53.exe) on PATH;
Linux `apt install lua5.3` or `python3 -I tools/luatools.py --fetch`.
Usage: python3 -I luatools.py [--fetch]   prints LUAC=<path> and LUA=<path> or a hint.
"""
import glob
import os
import shutil
import subprocess
import sys

NAMES = {'luac': ('luac5.3', 'luac53', 'luac'), 'lua': ('lua5.3', 'lua53', 'lua')}
ENV = {'luac': 'CLUAI_LUAC', 'lua': 'CLUAI_LUA'}
# Homebrew installs lua@5.3 keg-only: its binaries are not linked into the PATH (Apple silicon and Intel prefixes)
KEG_DIRS = ('/opt/homebrew/opt/lua@5.3/bin', '/usr/local/opt/lua@5.3/bin')
# Homebrew's own binary: a GUI-started shell often lacks these directories in PATH (Apple silicon and Intel prefixes)
BREW_PATHS = ('/opt/homebrew/bin/brew', '/usr/local/bin/brew')
NAMES_54 = {'luac': ('luac5.4', 'luac54', 'luac'), 'lua': ('lua5.4', 'lua54', 'lua')}
# where Homebrew links its formulas (Apple silicon and Intel prefixes), searched also when PATH lacks them
BREW_BIN_DIRS = ('/opt/homebrew/bin', '/usr/local/bin')
# Homebrew installs lua@5.4 keg-only too (its `lua` formula is 5.5): not linked into PATH, Apple silicon and Intel
KEG_DIRS_54 = ('/opt/homebrew/opt/lua@5.4/bin', '/usr/local/opt/lua@5.4/bin')
CACHE = os.path.join(os.path.expanduser('~'), '.cache', 'cluAiToolset', 'lua53')


def version(path, env=None):
    """'5.3' or '5.4' as the binary at path reports for -v; None for another version or when it does not run."""
    try:
        r = subprocess.run([path, '-v'], capture_output=True, text=True, timeout=10, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = r.stdout + r.stderr
    for v in ('5.3', '5.4'):
        if f'Lua {v}' in out:
            return v
    return None


def _is_53(path, env=None):
    """True when the binary at path reports Lua 5.3 for -v."""
    return version(path, env) == '5.3'


def run_env():
    """Environment for running the binaries (adds the cache library dir on Linux)."""
    env = dict(os.environ)
    libs = glob.glob(os.path.join(CACHE, 'usr', 'lib', '*', 'liblua5.3.so*'))
    if libs:
        # an empty entry in LD_LIBRARY_PATH means the current directory, so join only non-empty parts
        parts = [os.path.dirname(libs[0])] + [p for p in env.get('LD_LIBRARY_PATH', '').split(os.pathsep) if p]
        env['LD_LIBRARY_PATH'] = os.pathsep.join(parts)
    return env


def find(tool):
    """Path of a Lua 5.3 'luac' or 'lua'; on macOS without one a Lua 5.4 (find_54); None when there is none."""
    env = run_env()
    explicit = os.environ.get(ENV[tool])
    if explicit:
        ok = ('5.3', '5.4') if sys.platform == 'darwin' else ('5.3',)
        return explicit if version(explicit, env) in ok else None
    found = _find_53(tool, env)
    if found is None and sys.platform == 'darwin':
        found = find_54(tool, env)
    return found


def find_54(tool, env=None):
    """Path of a Lua 5.4 'luac' or 'lua' on PATH, then in BREW_BIN_DIRS and KEG_DIRS_54; a binary of another
    version (e.g. Homebrew's Lua 5.5) is skipped; None when there is none."""
    for d in (None,) + BREW_BIN_DIRS + KEG_DIRS_54:
        for name in NAMES_54[tool]:
            p = shutil.which(name, path=d)
            if p and version(p, env) == '5.4':
                return p
    return None


def _find_53(tool, env):
    """Path of a Lua 5.3 'luac' or 'lua' on PATH, in KEG_DIRS or in CACHE; None when there is none."""
    for name in NAMES[tool]:
        p = shutil.which(name)
        if p and _is_53(p, env):
            return p
    for d in KEG_DIRS:
        for name in NAMES[tool]:
            p = shutil.which(name, path=d)
            if p and _is_53(p, env):
                return p
    cached = os.path.join(CACHE, 'usr', 'bin', NAMES[tool][0])
    if os.path.exists(cached) and _is_53(cached, env):
        return cached
    return None


def fetch_debian():
    """Linux only: downloads lua5.3 and liblua5.3-0 with apt-get and unpacks them into CACHE (no root)."""
    if not shutil.which('apt-get') or not shutil.which('dpkg'):
        raise RuntimeError('apt-get/dpkg not available; install Lua 5.3 with the system package manager')
    deb = os.path.join(CACHE, 'deb')
    os.makedirs(deb, exist_ok=True)
    subprocess.run(['apt-get', 'download', 'lua5.3', 'liblua5.3-0'], cwd=deb, check=True, capture_output=True)
    for f in glob.glob(os.path.join(deb, '*.deb')):
        subprocess.run(['dpkg', '-x', f, CACHE], check=True)
    shutil.rmtree(deb)


def find_brew(paths=BREW_PATHS):
    """Path of the Homebrew binary: brew on PATH, else the first existing file of paths; None when absent."""
    p = shutil.which('brew')
    if p:
        return p
    for cand in paths:
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def brew_hint(formula, brew=None):
    """macOS install hint for formula with the full path of brew (found also outside PATH); asks for Homebrew when
    it is absent. brew defaults to find_brew()."""
    brew = brew or find_brew()
    if brew is None:
        return f'macOS: Homebrew not found (https://brew.sh), then brew install {formula}'
    return f'macOS: {brew} install {formula}'


def hint():
    """One-line install hint for Lua (5.3; 5.4 on macOS) for the current operating system."""
    if sys.platform == 'darwin':
        return brew_hint('lua@5.4') + " (Lua 5.4, keg-only; Homebrew's lua is 5.5 and lua@5.3 is gone)"
    if os.name == 'nt':
        return ('Windows: Lua 5.3 Windows binaries (LuaBinaries, lua-5.3.6_Win64_bin.zip from '
                'luabinaries.sourceforge.net); put lua53.exe and luac53.exe on PATH or set CLUAI_LUA/CLUAI_LUAC')
    return 'Linux: apt install lua5.3 (or python3 -I tools/luatools.py --fetch without root on Debian/Ubuntu)'


def main(argv):
    """Prints the found paths; with --fetch tries the Linux package download first when nothing is found."""
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if '--fetch' in argv and find('luac') is None:
        fetch_debian()
    luac, lua = find('luac'), find('lua')
    print(f'LUAC={luac or ""}')
    print(f'LUA={lua or ""}')
    if lua:
        print(f'LUA_VERSION={version(lua, run_env())}')
    if not luac or not lua:
        print('Lua not found. ' + hint(), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    # not at the top: setup.py imports this module on any Python and must reach its own version report
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import pyver
    pyver.require('luatools.py')
    sys.exit(main(sys.argv))
