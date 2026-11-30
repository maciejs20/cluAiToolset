"""setup: one-time preparation of a machine for the toolset; run by Claude, not by the user (Linux, macOS, Windows).

Installs the skill `skills/grenton-clu` into the Claude skills directory (`~/.claude/skills/grenton-clu`, on Windows
`%USERPROFILE%\\.claude\\skills\\grenton-clu`) as a copy (no symlink, so no administrator rights are needed) and writes
the absolute path of this toolset into the installed SKILL.md and into `toolset-path.txt` next to it, so the skill
finds the toolset without CLUAI_HOME. It then checks Python 3.10+, Java (a JDK 11+ with the compiler module) and Lua
5.3 and prints what is missing with an install hint for the current operating system.
Idempotent: a second run changes nothing when the installed copy is current. `--check` changes nothing and exits 1
when anything is missing or outdated.
Usage: python3 -I setup.py [--check] [--skills-dir <dir>]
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
# the SKILL.md line after which the installed copy states the toolset path
ANCHOR = 'Documentation: `<toolset>/docs/`; tools: `<toolset>/tools/`.'


def skills_dir():
    """Default Claude skills directory of the current user."""
    return os.path.join(os.path.expanduser('~'), '.claude', 'skills')


def installed_text(source_text, toolset):
    """SKILL.md text for the installed copy: the source plus a line stating the absolute toolset path."""
    line = f'Installed copy: the toolset is at `{toolset}` (written by tools/setup.py); use that path as `<toolset>`.'
    if ANCHOR in source_text:
        return source_text.replace(ANCHOR, ANCHOR + '\n' + line, 1)
    return source_text.rstrip('\n') + '\n\n' + line + '\n'


def _read(path):
    """Text of a file, or None when it does not exist."""
    try:
        return Path(path).read_text(encoding='utf-8')
    except OSError:
        return None


def install_skill(target_root, check_only=False, toolset=TOOLSET):
    """Copies the skill into target_root/grenton-clu with the toolset path written in. Returns 'installed',
    'updated', 'current' (nothing to do) or, with check_only, 'missing' / 'outdated' (nothing changed)."""
    src = os.path.join(toolset, 'skills', SKILL_NAME)
    dest = os.path.join(target_root, SKILL_NAME)
    want = installed_text(Path(src, 'SKILL.md').read_text(encoding='utf-8'), toolset)
    have = _read(os.path.join(dest, 'SKILL.md'))
    path_ok = _read(os.path.join(dest, PATH_FILE)) == toolset + '\n'
    if have == want and path_ok:
        return 'current'
    if check_only:
        return 'missing' if have is None else 'outdated'
    shutil.copytree(src, dest, dirs_exist_ok=True)
    Path(dest, 'SKILL.md').write_text(want, encoding='utf-8', newline='\n')
    Path(dest, PATH_FILE).write_text(toolset + '\n', encoding='utf-8', newline='\n')
    return 'installed' if have is None else 'updated'


def java_hint():
    """Install hint for a JDK for the current operating system."""
    if sys.platform == 'darwin':
        return 'macOS: brew install openjdk (JDK 11 or newer)'
    if os.name == 'nt':
        return 'Windows: install a JDK 11 or newer (for example Eclipse Temurin) and put its bin folder on PATH'
    return 'Linux: install a JDK 11 or newer with the package manager (for example apt install default-jdk)'


def has_compiler(java):
    """True when this java contains the jdk.compiler module (the source launcher and compiler API of the generator)."""
    try:
        r = subprocess.run([java, '--list-modules'], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and 'jdk.compiler' in r.stdout


def check_java():
    """(ok, text): a runnable `java` on PATH that includes the compiler module. OM's bundled runtime is tried by
    om_generate.find_java first at generation time."""
    java = shutil.which('java')
    if java is None or not om_generate._runs(java):
        return False, 'Java not found. ' + java_hint()
    if not has_compiler(java):
        return False, 'Java found but it is a runtime without the compiler (a JDK is needed). ' + java_hint()
    return True, java


def check_lua():
    """(ok, text): luac and lua 5.3 found by luatools."""
    luac, lua = luatools.find('luac'), luatools.find('lua')
    if luac and lua:
        return True, f'luac={luac} lua={lua}'
    return False, 'Lua 5.3 not found. ' + luatools.hint()


def check_python(version=None):
    """(ok, text) for the running Python against MIN_PYTHON."""
    v = tuple(version or sys.version_info[:3])
    if v[:2] >= MIN_PYTHON:
        return True, '.'.join(str(n) for n in v)
    need = '.'.join(str(n) for n in MIN_PYTHON)
    return False, f'Python {".".join(str(n) for n in v)} is too old, need {need}+: install it from python.org'


def run(root, check_only):
    """Installs (unless check_only) and checks; returns (lines, missing_count)."""
    skill = install_skill(root, check_only)
    lines = [f'skill: {skill} ({os.path.join(root, SKILL_NAME)})']
    missing = skill in ('missing', 'outdated')
    for name, (ok, text) in (('python', check_python()), ('java', check_java()), ('lua', check_lua())):
        lines.append(f'{name}: {"ok" if ok else "MISSING"} {text}')
        missing = missing or not ok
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
    if args:
        print(__doc__)
        return 2
    lines, missing = run(root, check_only)
    print('\n'.join(lines))
    print(f'setup: {"all in place" if not missing else "something is missing or outdated"}')
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
