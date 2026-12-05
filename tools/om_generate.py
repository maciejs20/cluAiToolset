"""om_generate: runs the Object Manager OML-to-Lua generator without its GUI (Linux, macOS, Windows).

Writes <out_dir>/<controller>/<script>.lua for every script of an unpacked project and prints "ok=<n> fail=<n>".
Needs: an Object Manager installation and a Java Development Kit 11 or newer (the source launcher and the compiler
API are used; a runtime without the compiler is not enough). The Java bundled with OM (<OM>/jre, Windows builds) is
preferred, then `java` on PATH (tested with JDK 25). --om-home (or the environment variable OM_HOME) is the OM
installation directory or any directory above its plugins/ folder (on macOS the .app bundle works).
A visual (diagram) script has no Lua text: it is reported as VISUAL and is not a failure.
Usage: python3 -I om_generate.py --om-home <OM dir> <unpacked_project_dir> <out_dir>
"""
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
GEN_TIMEOUT_S = 600   # whole generator run; a real project of about 60 scripts takes about 5 s
HEADLESS = os.path.join(HERE, 'om_headless')
NOISE = ('WARNING', 'DEBUG', 'duplicated', 'name: CLU_GATE', 'Error during interfaces', 'VisualPageDiagram')


def _version_key(path):
    """Sort key: the numbers in the jar file name (com.grenton.om_1.13.1.262202.jar gives (1, 13, 1, 262202))."""
    return tuple(int(n) for n in re.findall(r'\d+', os.path.basename(path)))


def find_om(om_home):
    """(plugins_dir, configuration_dir) of the newest OM installation at or below om_home, or RuntimeError."""
    hits = glob.glob(os.path.join(om_home, '**', 'plugins', 'com.grenton.om_*.jar'), recursive=True)
    if not hits:
        raise RuntimeError(f'no plugins/com.grenton.om_*.jar below {om_home}')
    plugins = os.path.dirname(max(hits, key=_version_key))
    conf = os.path.join(os.path.dirname(plugins), 'configuration')
    if not os.path.isdir(conf):
        raise RuntimeError(f'no configuration/ next to {plugins}')
    return plugins, conf


def classpath(plugins, work):
    """Class path: the OM plugin jar itself, its nested lib/*.jar files extracted into work/lib (not the -mac/-win
    ones), then every readable plugin jar. The main jar is not extracted: it holds class files that differ only in
    case (T.class and t.class), which a case-insensitive file system (macOS default) would merge; the JVM reads
    them from the jar case-sensitively."""
    main_jar = max(glob.glob(os.path.join(plugins, 'com.grenton.om_*.jar')), key=_version_key)
    parts = [_unsigned_if_stubbed(main_jar, work)]
    with zipfile.ZipFile(main_jar) as z:
        for name in sorted(z.namelist()):
            if name.startswith('lib/') and name.endswith('.jar') and name.count('/') == 1 \
                    and not name.endswith(('-mac.jar', '-win.jar')):
                parts.append(z.extract(name, os.path.join(work, 'jar')))
    for j in sorted(glob.glob(os.path.join(plugins, '*.jar'))):
        if '.nl_' in os.path.basename(j) or j == main_jar:
            continue
        try:
            parts.append(_unsigned_if_stubbed(j, work))
        except (zipfile.BadZipFile, OSError):
            continue
    return parts


STUB_PACKAGE = 'org/eclipse/core/runtime/preferences/'   # package of the stub class in om_headless/stubsrc
SIGNATURE_RE = re.compile(r'^META-INF/[^/]+\.(SF|RSA|DSA|EC)$')


def _unsigned_if_stubbed(jar, work):
    """jar itself, or, when it is signed and holds classes of the stub's package, a copy without its signature files
    in work: the JVM refuses a package whose classes come from differently signed sources (OM 1.14 ships a signed
    org.eclipse.equinox.preferences: SecurityException "signer information does not match"). Raises BadZipFile or
    OSError for an unreadable jar."""
    with zipfile.ZipFile(jar) as z:
        names = z.namelist()
        if not any(n.startswith(STUB_PACKAGE) for n in names) or not any(SIGNATURE_RE.match(n) for n in names):
            return jar
        out = os.path.join(work, 'unsigned-' + os.path.basename(jar))
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as w:
            for info in z.infolist():
                if not SIGNATURE_RE.match(info.filename):
                    w.writestr(info, z.read(info))
    return out


def find_java(plugins):
    """java executable: the one bundled with OM (<OM>/jre/bin) when it runs on this system and has the compiler
    module, else path_java(); RuntimeError when none."""
    root = os.path.dirname(plugins)
    p = os.path.join(root, 'jre', 'bin', 'java.exe' if os.name == 'nt' else 'java')
    if os.path.isfile(p) and _runs(p) and has_compiler(p):
        return p
    java = path_java()
    if java is None:
        raise RuntimeError('java not found: install a JDK 11 or newer')
    return java


# Homebrew installs openjdk keg-only: its java is not linked into the PATH (Apple silicon and Intel prefixes)
JDK_KEG_DIRS = ('/opt/homebrew/opt/openjdk/bin', '/usr/local/opt/openjdk/bin')


def path_java(keg_dirs=JDK_KEG_DIRS):
    """java outside Object Manager: java on PATH when it runs and has the compiler, else the first such java in
    keg_dirs, else java on PATH as it is (the caller reports a java that does not run or lacks the compiler, for
    example the macOS /usr/bin/java stub without a JDK), else None."""
    first = shutil.which('java')
    cands = [first] + [shutil.which('java', path=d) for d in keg_dirs]
    for c in cands:
        if c and _runs(c) and has_compiler(c):
            return c
    return first


def has_compiler(java):
    """True when this java contains the jdk.compiler module (the source launcher and compiler API of the generator)."""
    try:
        r = subprocess.run([java, '--list-modules'], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and 'jdk.compiler' in r.stdout


def _runs(java):
    """True when java -version starts on this system (a bundled JRE can be for another operating system)."""
    try:
        return subprocess.run([java, '-version'], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _argfile(work, name, args):
    """Writes args (one per line, quoted) into a Java argument file; returns '@<file>'. Keeps long class paths off the
    command line (Windows limits it to 32767 characters)."""
    path = os.path.join(work, name)
    with open(path, 'w', encoding='utf-8') as f:
        for a in args:
            f.write('"' + a.replace('\\', '/') + '"\n')
    return '@' + path


def visual_scripts(project):
    """Names of scripts that are visual diagrams (isManualEdit false): they have no Lua text to generate."""
    import xml.etree.ElementTree as ET
    names = set()
    for so in ET.parse(os.path.join(project, 'system.xml')).getroot().iter('specificObject'):
        if so.get('class') == 'Script' and so.findtext('isManualEdit') == 'false':
            names.add(so.findtext('name'))
    return names


def generate(om_home, project, out):
    """Runs the generator; returns (exit_code, summary_line, problem_lines). Visual scripts are reported as VISUAL
    lines and do not count as problems. RuntimeError on a missing project, OM or Java, or a timeout."""
    if not os.path.isfile(os.path.join(project, 'system.xml')):
        raise RuntimeError(f'no system.xml in {project}')
    plugins, conf = find_om(om_home)
    java = find_java(plugins)
    work = tempfile.mkdtemp(prefix='om_gen_')
    try:
        cp = classpath(plugins, work)
        stub_out = os.path.join(work, 'stubcls')
        stub = os.path.join(HEADLESS, 'stubsrc', 'org', 'eclipse', 'core', 'runtime', 'preferences',
                            'ConfigurationScope.java')
        javac_args = _argfile(work, 'javac.args', ['-cp', os.pathsep.join(cp), '-d', stub_out, stub])
        r1 = subprocess.run([java, os.path.join(HEADLESS, 'Compile.java'), javac_args], capture_output=True,
                            text=True, timeout=GEN_TIMEOUT_S)
        if r1.returncode:
            raise RuntimeError('Java could not compile the helper (a JDK 11+ is needed): ' + _first_lines(r1))
        os.makedirs(out, exist_ok=True)
        run_args = _argfile(work, 'run.args', ['-cp', os.pathsep.join([stub_out] + cp)])
        r = subprocess.run([java, f'-Dom.config={conf}', run_args,
                            os.path.join(HEADLESS, 'OmGenUser.java'), os.path.join(project, 'system.xml'), out],
                           capture_output=True, text=True, timeout=GEN_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f'generator did not finish within {GEN_TIMEOUT_S} s')
    except OSError as e:
        raise RuntimeError(f'cannot run Java ({java}): {e}')
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return _evaluate(r, visual_scripts(project))


def _first_lines(r):
    """First meaningful lines of a Java run (no stack frames, no warnings), for error messages."""
    lines = [ln for ln in (r.stdout + r.stderr).splitlines()
             if ln.strip() and not ln.strip().startswith('at ') and not any(n in ln for n in NOISE)]
    return ' | '.join(lines[:5])


def _evaluate(r, visual):
    """(exit code, summary line, problem lines) from a generator run; FAIL lines of visual scripts become VISUAL."""
    lines = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip() and not any(n in ln for n in NOISE)]
    summary = next((ln for ln in reversed(lines) if ln.startswith('ok=')), '')
    problems = []
    for ln in lines:
        if ln.startswith(('FAIL', 'NOSRC')):
            name = ln.split(':')[0].split('/')[-1].replace('.lua', '').strip()
            if name in visual:
                print('VISUAL', ln.split(':')[0][5:])
            else:
                problems.append(ln)
    if not summary:
        problems.append('generator did not run: ' + _first_lines(r))
    return (0 if summary and not problems else 1), summary, problems


def main(argv):
    """CLI wrapper around generate()."""
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    args = list(argv[1:])
    om_home = os.environ.get('OM_HOME')
    if '--om-home' in args:
        i = args.index('--om-home')
        om_home = args[i + 1]
        del args[i:i + 2]
    if not om_home or len(args) != 2:
        print(__doc__)
        return 2
    try:
        code, summary, problems = generate(om_home, args[0], args[1])
    except RuntimeError as e:
        print('ERROR', e)
        return 2
    for p in problems:
        print(p)
    print(summary or 'generator produced no summary line')
    return code


if __name__ == '__main__':
    # not at the top: setup.py imports this module on any Python and must reach its own version report
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import pyver
    pyver.require('om_generate.py')
    sys.exit(main(sys.argv))
