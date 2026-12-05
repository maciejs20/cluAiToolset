"""setup: one-time preparation of a machine for the toolset; run by Claude, not by the user (Linux, macOS, Windows).

Installs the skill `skills/grenton-clu` into the Claude skills directory (`~/.claude/skills/grenton-clu`, on Windows
`%USERPROFILE%\\.claude\\skills\\grenton-clu`) as a copy (no symlink, so no administrator rights are needed) and writes
the absolute path of this toolset into the installed SKILL.md and into `toolset-path.txt` next to it, so the skill
finds the toolset without CLUAI_HOME. The full path of a Python 3.10+ interpreter (the running one, else the one
find_python finds) goes into the "Installed copy:" line and into `python-path.txt`, so tools never run with the
older `python3` of PATH (macOS ships 3.9). It then checks Python 3.10+ (when the running Python is older,
find_python names a newer interpreter on PATH, from Homebrew or python.org), Java (a JDK 11+ with the compiler
module) and Lua 5.3 (5.4 from Homebrew on macOS) and prints what is missing with an install hint for the current operating system. With --om-home (or the
OM_HOME environment variable) the Java check takes the java that om_generate.py will use for that Object Manager
(its bundled Java when that runs here and has the compiler, else java on PATH); without it, java on PATH.
Idempotent: a second run changes nothing when the installed copy is current. `--check` changes nothing and exits 1
when anything is missing or outdated.
Usage: python3 -I setup.py [--check] [--skills-dir <dir>] [--om-home <Object Manager dir>]
Exit code: 0 when the skill is current and Python, Java and Lua are present, 1 otherwise.
"""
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
_AUTO = object()  # install_skill: pick the interpreter with python_path()
# the SKILL.md line after which the installed copy states the toolset path
ANCHOR = 'Documentation: `<toolset>/docs/`; tools: `<toolset>/tools/`.'


def skills_dir():
    """Default Claude skills directory of the current user."""
    return os.path.join(os.path.expanduser('~'), '.claude', 'skills')


def installed_text(source_text, toolset, python=None):
    """SKILL.md text for the installed copy: the source plus a line stating the absolute toolset path and, when
    python is given, the full path of the Python 3.10+ interpreter to run every tool with."""
    line = f'Installed copy: the toolset is at `{toolset}` (written by tools/setup.py); use that path as `<toolset>`.'
    if python:
        line += f' Python: {python}; run every tool with it.'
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


def install_skill(target_root, check_only=False, toolset=TOOLSET, python=_AUTO):
    """Copies the skill into target_root/grenton-clu with the toolset path and the Python 3.10+ path (python;
    default python_path(); None writes none) written in. Returns 'installed', 'updated', 'current' (nothing to do)
    or, with check_only, 'missing' / 'outdated' (nothing changed)."""
    if python is _AUTO:
        python = python_path()
    src = os.path.join(toolset, 'skills', SKILL_NAME)
    dest = os.path.join(target_root, SKILL_NAME)
    want = installed_text(Path(src, 'SKILL.md').read_text(encoding='utf-8'), toolset, python)
    have = _read(os.path.join(dest, 'SKILL.md'))
    path_ok = _read(os.path.join(dest, PATH_FILE)) == toolset + '\n'
    path_ok = path_ok and (not python or _read(os.path.join(dest, PYTHON_FILE)) == python + '\n')
    if have == want and path_ok:
        return 'current'
    if check_only:
        return 'missing' if have is None else 'outdated'
    shutil.copytree(src, dest, dirs_exist_ok=True)
    Path(dest, 'SKILL.md').write_text(want, encoding='utf-8', newline='\n')
    Path(dest, PATH_FILE).write_text(toolset + '\n', encoding='utf-8', newline='\n')
    if python:
        Path(dest, PYTHON_FILE).write_text(python + '\n', encoding='utf-8', newline='\n')
    return 'installed' if have is None else 'updated'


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
    """(ok, text): luac and lua 5.3 (5.4 on macOS) found by luatools."""
    luac, lua = luatools.find('luac'), luatools.find('lua')
    if luac and lua:
        if luatools.version(lua, luatools.run_env()) == '5.4':
            return True, f'luac={luac} lua={lua} (Lua 5.4; the controllers run 5.3, oml_lint blocks 5.4-only syntax)'
        return True, f'luac={luac} lua={lua}'
    return False, 'Lua not found. ' + luatools.hint()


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


def run(root, check_only, om_home=None):
    """Installs (unless check_only) and checks; returns (lines, missing_count)."""
    skill = install_skill(root, check_only)
    lines = [f'skill: {skill} ({os.path.join(root, SKILL_NAME)})']
    missing = skill in ('missing', 'outdated')
    for name, (ok, text) in (('python', check_python()), ('java', check_java(om_home)), ('lua', check_lua())):
        lines.append(f'{name}: {"ok" if ok else "MISSING"} {text}')
        missing = missing or not ok
    if sys.platform == 'darwin':
        lines.append(f'brew: {luatools.find_brew() or "not found"}')
    return lines, int(missing)


def main(argv):
    """CLI: prints one line per item and a closing summary line."""
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = list(argv[1:])
    check_only = '--check' in args
    if check_only:
        args.remove('--check')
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
    lines, missing = run(root, check_only, om_home)
    print('\n'.join(lines))
    print(f'setup: {"all in place" if not missing else "something is missing or outdated"}')
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
