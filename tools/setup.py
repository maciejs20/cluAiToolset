"""setup: one-time preparation of a machine for the toolset; run by Claude, not by the user (Linux, macOS, Windows).

Installs the skill `skills/grenton-clu` into the Claude skills directory (`~/.claude/skills/grenton-clu`, on Windows
`%USERPROFILE%\\.claude\\skills\\grenton-clu`; --skills-dir changes it) as a copy (no symlink, so no administrator
rights are needed). That directory is outside the house folder, so Claude asks the user first. The toolset itself is
cloned into the house folder (`<house>/cluAiToolset/`) and everything downloaded for the tools goes to
`<toolset>/.local/` (luatools.py); nothing changes PATH or a shell profile (op. 2026-12-05). The installed copy gets
the absolute path of this toolset in SKILL.md and in `toolset-path.txt` next to it (the skill looks first for
`./cluAiToolset` of the folder Claude was started in; this path is the fallback). The full path of a Python 3.10+
interpreter (the running one, else the one find_python finds) goes into the "Installed copy:" line and into
`python-path.txt`, so tools never run with the older `python3` of PATH (macOS ships 3.9). It then checks Python
3.10+ (when the running Python is older, find_python names a newer interpreter on PATH, from Homebrew or
python.org), Java (a JDK 11+ with the compiler module) and Lua 5.3 (5.4 from Homebrew on macOS) and prints what is
missing with an install hint for the current operating system. --fetch-lua downloads Lua into `<toolset>/.local/lua/`
(Windows and Linux; macOS needs Homebrew, a system install) and then only checks: with it the skill copy is neither
installed nor checked, so it needs no consent, and it also works together with --check.
Object Manager: with --om-home (or the OM_HOME environment variable) that directory is used; without either,
find_om_homes looks in the usual places (Program Files, Desktop, Downloads, Applications, the home folder), up to
three levels below each, the newest version wins and every other hit is printed too. The result goes into
`om-home.txt` next to the installed SKILL.md and into the
"Installed copy:" line. The Java check uses the java om_generate.py will use for that Object Manager (its bundled
Java when that runs here and has the compiler, else java on PATH); without an Object Manager it checks java on PATH.
Idempotent: a second run changes nothing when the installed copy is current. `--check` changes nothing and exits 1
when anything is missing or outdated.
Both modes work (op. 2026-12-05): the house-folder install above, and a manual one (toolset cloned anywhere, Lua
and Java installed system-wide and found through PATH, CLUAI_LUA/CLUAI_LUAC, OM_HOME or CLUAI_HOME); a toolset
outside any house folder simply has no `.local` unless --fetch-lua is used. `--where [<house dir>]` prints the toolset
found by locate_toolset (house folder `cluAiToolset`, then toolset-path.txt of the installed skill, then CLUAI_HOME).
Usage: python3 -I setup.py [--check] [--fetch-lua] [--skills-dir <dir>] [--om-home <Object Manager dir>]
       python3 -I setup.py --where [<house dir>]
Exit code: 0 when the skill is current and Python, Java and Lua are present, 1 otherwise.
"""
import glob
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import luatools  # noqa: E402
import om_generate  # noqa: E402

TOOLSET = os.path.dirname(HERE)
SKILL_NAME = 'grenton-clu'
MIN_PYTHON = (3, 10)
PATH_FILE = 'toolset-path.txt'
PYTHON_FILE = 'python-path.txt'
OM_FILE = 'om-home.txt'
_AUTO = object()  # install_skill: pick the interpreter with python_path()
# the SKILL.md line after which the installed copy states the toolset path
ANCHOR = 'Documentation: `<toolset>/docs/`; tools: `<toolset>/tools/`.'


def skills_dir():
    """Default Claude skills directory of the current user."""
    return os.path.join(os.path.expanduser('~'), '.claude', 'skills')


def installed_text(source_text, toolset, python=None, om_home=None):
    """SKILL.md text for the installed copy: the source plus a line stating the absolute toolset path and, when
    given, the full path of the Python 3.10+ interpreter to run every tool with and the Object Manager directory."""
    line = f'Installed copy: the toolset is at `{toolset}` (written by tools/setup.py); use that path as `<toolset>`.'
    if python:
        line += f' Python: {python}; run every tool with it.'
    if om_home:
        line += f' Object Manager: {om_home}; pass it as --om-home.'
    if ANCHOR in source_text:
        return source_text.replace(ANCHOR, ANCHOR + '\n' + line, 1)
    return source_text.rstrip('\n') + '\n\n' + line + '\n'


def _read(path):
    """Text of a file, or None when it does not exist."""
    try:
        return Path(path).read_text(encoding='utf-8')
    except OSError:
        return None


def python_path(version=None, executable=None, finder=None):
    """Full path of a Python 3.10+ interpreter: the running one (sys.executable) when it is 3.10+, else the one
    found by finder (default find_python); None when there is none."""
    v = tuple(version or sys.version_info[:2])
    if v[:2] >= MIN_PYTHON and (executable or sys.executable):
        return os.path.abspath(executable or sys.executable)
    return (finder or find_python)()


def install_skill(target_root, check_only=False, toolset=TOOLSET, python=_AUTO, om_home=None):
    """Copies the skill into target_root/grenton-clu with the toolset path, the Python 3.10+ path (python;
    default python_path(); None writes none) and the Object Manager directory (om_home; None writes none) written
    in. Returns 'installed', 'updated', 'current' (nothing to do)
    or, with check_only, 'missing' / 'outdated' (nothing changed)."""
    if python is _AUTO:
        python = python_path()
    src = os.path.join(toolset, 'skills', SKILL_NAME)
    dest = os.path.join(target_root, SKILL_NAME)
    want = installed_text(Path(src, 'SKILL.md').read_text(encoding='utf-8'), toolset, python, om_home)
    have = _read(os.path.join(dest, 'SKILL.md'))
    wanted = ((PATH_FILE, toolset), (PYTHON_FILE, python), (OM_FILE, om_home))
    files = {name: value for name, value in wanted if value}
    stale = [name for name, value in wanted if not value and os.path.exists(os.path.join(dest, name))]
    files_ok = not stale and all(_read(os.path.join(dest, name)) == value + '\n' for name, value in files.items())
    if have == want and files_ok:
        return 'current'
    if check_only:
        return 'missing' if have is None else 'outdated'
    shutil.copytree(src, dest, dirs_exist_ok=True)
    Path(dest, 'SKILL.md').write_text(want, encoding='utf-8', newline='\n')
    for name, value in files.items():
        Path(dest, name).write_text(value + '\n', encoding='utf-8', newline='\n')
    for name in stale:   # a path of an earlier run that is no longer valid must not outlive its value
        os.remove(os.path.join(dest, name))
    return 'installed' if have is None else 'updated'


# plugin directories below an Object Manager installation: Windows/Linux `plugins`, macOS .app bundle
OM_PLUGIN_PATTERNS = ('plugins', os.path.join('*', 'plugins'), os.path.join('Contents', '*', 'plugins'))


def om_search_roots(platform=None, home=None, env=None):
    """Directories in which find_om_home looks for an Object Manager (the installation may be in one of their
    sub-folders): Windows Program Files, the user's Desktop and Downloads; macOS /Applications, ~/Applications,
    Desktop and Downloads;
    Linux the home folder, Desktop and Pulpit."""
    platform = platform or sys.platform
    home = home or os.path.expanduser('~')
    env = os.environ if env is None else env
    if platform == 'win32':
        pf = [env.get(k) for k in ('ProgramFiles', 'ProgramFiles(x86)', 'ProgramW6432')]
        return [d for d in pf if d] + [os.path.join(home, d) for d in ('Desktop', 'Downloads')]
    if platform == 'darwin':
        return ['/Applications'] + [os.path.join(home, d) for d in ('Applications', 'Desktop', 'Downloads')]
    return [home] + [os.path.join(home, d) for d in ('Desktop', 'Pulpit')]


def _om_jars(directory):
    """Object Manager plugin jars directly below directory (see OM_PLUGIN_PATTERNS)."""
    return [j for pat in OM_PLUGIN_PATTERNS
            for j in glob.glob(os.path.join(glob.escape(directory), pat, 'com.grenton.om_*.jar'))]


def _subdirs(directory):
    """Visible sub-directories of directory; none when it cannot be read."""
    try:
        return [e.path for e in os.scandir(directory) if e.is_dir() and not e.name.startswith('.')]
    except OSError:
        return []


def find_om_homes(roots=None):
    """Every Object Manager installation found in roots (default om_search_roots()), newest first, as directories
    that hold plugins/ (on macOS the Contents/<x> folder of the .app bundle; om_generate.find_om accepts them). Each
    root and the folders up to two levels below it are looked at, and OM_PLUGIN_PATTERNS reach one level further
    (up to three levels below a root in all). One directory is listed once."""
    found = {}
    for root in roots if roots is not None else om_search_roots():
        level = [root]
        for _ in range(3):
            for d in level:
                for jar in _om_jars(d):
                    home = os.path.dirname(os.path.dirname(jar))
                    found[home] = max(found.get(home, ()), om_generate.version_key(jar))
            level = [sub for d in level for sub in _subdirs(d)]
    return [home for home, _key in sorted(found.items(), key=lambda kv: kv[1], reverse=True)]


def find_om_home(roots=None):
    """The newest Object Manager installation of find_om_homes, or None when there is none."""
    homes = find_om_homes(roots)
    return homes[0] if homes else None


def java_hint():
    """Install hint for a JDK for the current operating system."""
    if sys.platform == 'darwin':
        return luatools.brew_hint('openjdk') + ' (JDK 11 or newer; found in the keg-only directory without linking)'
    if os.name == 'nt':
        return 'Windows: install a JDK 11 or newer (for example Eclipse Temurin) and put its bin folder on PATH'
    return 'Linux: install a JDK 11 or newer with the package manager (for example apt install default-jdk)'


def _java_to_check(om_home):
    """(java path or None, note): the java om_generate.find_java picks for om_home, or om_generate.path_java()
    without it."""
    if not om_home:
        return om_generate.path_java(), '(outside OM; pass --om-home to check the Java used with Object Manager)'
    try:
        plugins, _conf = om_generate.find_om(om_home)
        return om_generate.find_java(plugins), '(used by om_generate.py with this Object Manager)'
    except RuntimeError as e:
        return None, str(e)


def check_java(om_home=None):
    """(ok, text): the java the generator will use (see _java_to_check) runs and includes the compiler module."""
    java, note = _java_to_check(om_home)
    if java is None or not om_generate._runs(java):
        return False, f'Java not found ({note}). ' + java_hint()
    if not om_generate.has_compiler(java):
        return False, f'Java {java} is a runtime without the compiler (a JDK is needed). ' + java_hint()
    return True, f'{java} {note}'


def check_lua():
    """(ok, text): luac and lua 5.3 (5.4 on macOS) found by luatools; the hint offers --fetch-lua."""
    luac, lua = luatools.find('luac'), luatools.find('lua')
    if luac and lua:
        if luatools.version(lua, luatools.run_env()) == '5.4':
            return True, f'luac={luac} lua={lua} (Lua 5.4; the controllers run 5.3, oml_lint blocks 5.4-only syntax)'
        return True, f'luac={luac} lua={lua}'
    return False, 'Lua not found. ' + luatools.hint() + ' (setup.py --fetch-lua does it)'


# where a newer Python lives when python3 on PATH is older (macOS ships 3.9): Homebrew and python.org installs
PYTHON_DIRS = ('/opt/homebrew/bin', '/usr/local/bin') + tuple(
    f'/Library/Frameworks/Python.framework/Versions/3.{m}/bin' for m in range(20, 9, -1))


def _python_version(path):
    """(major, minor) of the Python at path, or None when it does not run."""
    try:
        r = subprocess.run([path, '-I', '-c', 'import sys; print(*sys.version_info[:2])'],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    parts = r.stdout.split()
    return tuple(int(p) for p in parts) if r.returncode == 0 and len(parts) == 2 else None


def find_python(dirs=PYTHON_DIRS):
    """Path of a Python 3.10+ other than the running one: python3.20 ... python3.10 and python3 on PATH, then in dirs;
    None when there is none."""
    names = [f'python3.{m}' for m in range(20, 9, -1)] + ['python3']
    for d in (None,) + tuple(dirs):
        for name in names:
            p = shutil.which(name, path=d)
            v = _python_version(p) if p else None
            if v and v >= MIN_PYTHON:
                return p
    return None


def check_python(version=None, finder=find_python):
    """(ok, text) for the running Python against MIN_PYTHON. When it is older, a newer interpreter found by finder
    is ok and named: the tools must then be run with that path."""
    v = tuple(version or sys.version_info[:3])
    if v[:2] >= MIN_PYTHON:
        return True, '.'.join(str(n) for n in v)
    have = '.'.join(str(n) for n in v)
    other = finder()
    if other:
        return True, f'{other} (this run used Python {have}: run every tool with {other})'
    need = '.'.join(str(n) for n in MIN_PYTHON)
    return False, f'Python {have} is too old, need {need}+: install it from python.org (or Homebrew on macOS)'


def _om_line(homes):
    """Report line for the Object Manager search: the newest, and every other hit so that Claude can ask the user
    which Object Manager sends the configuration."""
    if not homes:
        return 'object manager: not found (pass --om-home <dir>)'
    line = f'object manager: {homes[0]}'
    if len(homes) > 1:
        line += ' (newest; also found: ' + ', '.join(homes[1:]) + '; ask the user which one sends the configuration)'
    return line


def run(root, check_only, om_home=None, fetch_lua=False):
    """Installs (unless check_only) and checks; returns (lines, missing_count). Without om_home the Object Manager
    is searched (find_om_homes). fetch_lua downloads Lua into the toolset (also with check_only: it writes only
    inside the toolset) and then only checks: the skill copy outside the house folder is never touched."""
    lines = []
    if fetch_lua:
        lines.append(_fetch_lua())
    if not om_home:
        homes = find_om_homes()
        om_home = homes[0] if homes else None
        lines.append(_om_line(homes))
    missing = False
    if not fetch_lua:
        skill = install_skill(root, check_only, om_home=om_home)
        lines.append(f'skill: {skill} ({os.path.join(root, SKILL_NAME)})')
        missing = skill in ('missing', 'outdated')
    for name, (ok, text) in (('python', check_python()), ('java', check_java(om_home)), ('lua', check_lua())):
        lines.append(f'{name}: {"ok" if ok else "MISSING"} {text}')
        missing = missing or not ok
    if sys.platform == 'darwin':
        lines.append(f'brew: {luatools.find_brew() or "not found"}')
    return lines, int(missing)


def _is_toolset(path):
    """True when path looks like a toolset clone (it has tools/setup.py)."""
    return bool(path) and os.path.isfile(os.path.join(path, 'tools', 'setup.py'))


def locate_toolset(house, skill_dir=None, env=None):
    """Toolset directory in the order the skill uses: <house>/cluAiToolset, the path in toolset-path.txt of the
    installed skill (skill_dir; default the installed skill directory), then the CLUAI_HOME environment variable.
    None when none of them holds a toolset."""
    env = os.environ if env is None else env
    skill_dir = skill_dir or os.path.join(skills_dir(), SKILL_NAME)
    recorded = (_read(os.path.join(skill_dir, PATH_FILE)) or '').strip()
    for cand in (os.path.join(house, 'cluAiToolset'), recorded, env.get('CLUAI_HOME')):
        if _is_toolset(cand):
            return cand
    return None


def _fetch_lua():
    """Downloads Lua into <toolset>/.local/lua unless luatools already finds one; returns the report line."""
    if luatools.find('luac') and luatools.find('lua'):
        return 'fetch-lua: not needed, Lua is already found'
    try:
        luatools.fetch()
    except (RuntimeError, subprocess.CalledProcessError, OSError) as e:
        return f'fetch-lua: failed: {e}'
    return f'fetch-lua: downloaded into {luatools.LOCAL_LUA}'


def main(argv):
    """CLI: prints one line per item and a closing summary line."""
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = list(argv[1:])
    check_only = '--check' in args
    if check_only:
        args.remove('--check')
    if '--where' in args:
        i = args.index('--where')
        house = args[i + 1] if i + 1 < len(args) and not args[i + 1].startswith('--') else os.getcwd()
        skill_dir = None
        if '--skills-dir' in args and args.index('--skills-dir') + 1 < len(args):
            skill_dir = os.path.join(args[args.index('--skills-dir') + 1], SKILL_NAME)
        found = locate_toolset(house, skill_dir)
        print(found or 'toolset not found')
        return 0 if found else 1
    fetch_lua = '--fetch-lua' in args
    if fetch_lua:
        args.remove('--fetch-lua')
    root = skills_dir()
    if '--skills-dir' in args:
        i = args.index('--skills-dir')
        root = args[i + 1]
        del args[i:i + 2]
    om_home = os.environ.get('OM_HOME')
    if '--om-home' in args and args.index('--om-home') + 1 < len(args):
        i = args.index('--om-home')
        om_home = args[i + 1]
        del args[i:i + 2]
    if args:
        print(__doc__)
        return 2
    lines, missing = run(root, check_only, om_home, fetch_lua)
    print('\n'.join(lines))
    print(f'setup: {"all in place" if not missing else "something is missing or outdated"}')
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
