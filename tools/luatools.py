"""luatools: finds Lua 5.3 binaries (lua, luac) on Linux, macOS and Windows; on macOS Lua 5.4 from Homebrew when
there is no 5.3 (Homebrew no longer has lua@5.3 and its `lua` is 5.5, found on the first macOS run, op. 2026-12-05).

Search order for each tool: environment variable (CLUAI_LUAC / CLUAI_LUA, full path), then LOCAL_LUA
(`<toolset>/.local/lua/`, also its bin/ and usr/bin/: what `--fetch` downloaded; nothing is installed outside the
toolset folder, op. 2026-12-05), then the names luac5.3 / luac53 / luac (lua5.3 / lua53 / lua) on PATH and in the
Homebrew keg-only directories of lua@5.3, accepted only when `-v` reports Lua 5.3. `fetch()` downloads into
LOCAL_LUA without root and without a PATH change: on Windows the LuaBinaries 5.3.6 zip (lua53.exe, luac53.exe,
lua53.dll), on Linux with apt-get the distribution packages unpacked there; on macOS it refuses and names the
Homebrew command (a system install, which needs the user's consent).
On macOS without a 5.3, lua5.4 / lua54 / lua (and luac) on PATH, in the Homebrew bin directories and in the
keg-only directory of lua@5.4 are taken when `-v` reports Lua 5.4 (a Lua 5.5 `lua` is skipped); version() tells
which one was found. 5.4 accepts every 5.3 script; the 5.4-only local attributes `<const>` and `<close>` are blocked
by oml_lint.
Install hints (see hint()): macOS `brew install lua@5.4` (Lua 5.4, keg-only, found without PATH changes; Homebrew is
required on macOS); Windows and Linux `python3 -I tools/luatools.py --fetch` (into .local/lua/).
Usage: python3 -I luatools.py [--fetch]   prints LUAC=<path> and LUA=<path> or a hint.
"""
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

TOOLSET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# everything downloaded for the tools lives here (gitignored); also the unpack root of the Linux packages
LOCAL_LUA = os.path.join(TOOLSET, '.local', 'lua')
# LuaBinaries 5.3.6 Windows 64-bit tools (SourceForge redirects /download to a mirror; checked 2026-12-05)
WIN_ZIP_URL = ('https://sourceforge.net/projects/luabinaries/files/5.3.6/Tools%20Executables/'
               'lua-5.3.6_Win64_bin.zip/download')
WIN_FILES = ('lua53.exe', 'luac53.exe', 'lua53.dll')
FETCH_TIMEOUT_S = 120   # one download; the zip is about 350 KB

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
    """Environment for running the binaries (adds the LOCAL_LUA library dir on Linux)."""
    env = dict(os.environ)
    libs = glob.glob(os.path.join(LOCAL_LUA, 'usr', 'lib', '*', 'liblua5.3.so*'))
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
    """Path of a Lua 5.3 'luac' or 'lua' in LOCAL_LUA, on PATH or in KEG_DIRS; None when there is none."""
    for d in local_dirs():
        for name in NAMES[tool]:
            p = shutil.which(name, path=d)
            if p and _is_53(p, env):
                return p
    for name in NAMES[tool]:
        p = shutil.which(name)
        if p and _is_53(p, env):
            return p
    for d in KEG_DIRS:
        for name in NAMES[tool]:
            p = shutil.which(name, path=d)
            if p and _is_53(p, env):
                return p
    return None


def local_dirs():
    """Directories under LOCAL_LUA that can hold the binaries (Windows zip, plain bin, unpacked Debian packages)."""
    return [LOCAL_LUA] + [os.path.join(LOCAL_LUA, *p) for p in (('bin',), ('usr', 'bin'))]


def fetch_debian():
    """Linux only: downloads lua5.3 and liblua5.3-0 with apt-get and unpacks them into LOCAL_LUA (no root)."""
    if not shutil.which('apt-get') or not shutil.which('dpkg'):
        raise RuntimeError('apt-get/dpkg not available; install Lua 5.3 with the system package manager')
    deb = os.path.join(LOCAL_LUA, 'deb')
    os.makedirs(deb, exist_ok=True)
    subprocess.run(['apt-get', 'download', 'lua5.3', 'liblua5.3-0'], cwd=deb, check=True, capture_output=True)
    for f in glob.glob(os.path.join(deb, '*.deb')):
        subprocess.run(['dpkg', '-x', f, LOCAL_LUA], check=True)
    shutil.rmtree(deb)


def fetch_windows(url=WIN_ZIP_URL, opener=urllib.request.urlopen):
    """Windows: downloads the LuaBinaries 5.3.6 zip with urllib (no extra packages) and extracts WIN_FILES into
    LOCAL_LUA. opener(url, timeout=...) returns a readable response. Raises RuntimeError when the download fails
    or the zip lacks a file."""
    os.makedirs(LOCAL_LUA, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        zpath = os.path.join(tmp, 'lua.zip')
        try:
            with opener(url, timeout=FETCH_TIMEOUT_S) as r, open(zpath, 'wb') as out:
                shutil.copyfileobj(r, out)
            with zipfile.ZipFile(zpath) as z:
                missing = [n for n in WIN_FILES if n not in z.namelist()]
                if missing:
                    raise RuntimeError(f'the Lua zip lacks {", ".join(missing)}')
                for n in WIN_FILES:
                    with z.open(n) as src, open(os.path.join(LOCAL_LUA, n), 'wb') as dst:
                        shutil.copyfileobj(src, dst)
        except (OSError, zipfile.BadZipFile) as e:
            raise RuntimeError(f'Lua download from {url} failed: {e}') from e


def fetch():
    """Downloads Lua 5.3 into LOCAL_LUA for the current system (Windows zip, Linux packages); on macOS raises
    RuntimeError with the Homebrew command, because a Homebrew install is a system install."""
    if sys.platform == 'darwin':
        raise RuntimeError('macOS has no download into the toolset folder: ' + hint())
    if os.name == 'nt':
        fetch_windows()
    else:
        fetch_debian()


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
        return 'Windows: python -I tools/luatools.py --fetch downloads LuaBinaries 5.3.6 into <toolset>/.local/lua/'
    return ('Linux: python3 -I tools/luatools.py --fetch (Debian/Ubuntu, into <toolset>/.local/lua/) '
            'or apt install lua5.3')


def main(argv):
    """Prints the found paths; with --fetch downloads into LOCAL_LUA first when no luac is found."""
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if '--fetch' in argv and (find('luac') is None or find('lua') is None):
        try:
            fetch()
        except (RuntimeError, subprocess.CalledProcessError) as e:
            print(f'fetch failed: {e}', file=sys.stderr)
            return 1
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
