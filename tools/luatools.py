"""luatools: finds Lua 5.3 binaries (lua, luac) on Linux, macOS and Windows.

Search order for each tool: environment variable (CLUAI_LUAC / CLUAI_LUA, full path), then the names
luac5.3 / luac53 / luac (lua5.3 / lua53 / lua) on PATH and in the Homebrew keg-only directories of lua@5.3,
accepted only when `-v` reports Lua 5.3. On Linux with apt-get, `fetch_debian()` can unpack the distribution
packages into a cache directory without root.
Install hints (see hint()): macOS `brew install lua@5.3`; Windows LuaBinaries 5.3 (luac53.exe, lua53.exe) on PATH;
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
CACHE = os.path.join(os.path.expanduser('~'), '.cache', 'cluAiToolset', 'lua53')


def _is_53(path, env=None):
    """True when the binary at path reports Lua 5.3 for -v."""
    try:
        r = subprocess.run([path, '-v'], capture_output=True, text=True, timeout=10, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return 'Lua 5.3' in (r.stdout + r.stderr)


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
    """Path of a Lua 5.3 'luac' or 'lua', or None."""
    env = run_env()
    explicit = os.environ.get(ENV[tool])
    if explicit:
        return explicit if _is_53(explicit, env) else None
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
    """One-line install hint for Lua 5.3 for the current operating system."""
    if sys.platform == 'darwin':
        return brew_hint('lua@5.3') + ' (found in the keg-only directory without linking)'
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
    if not luac or not lua:
        print('Lua 5.3 not found. ' + hint(), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
