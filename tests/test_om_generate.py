"""Tests of the pure parts of tools/om_generate.py (OM lookup, Java choice, argument file, generator output
evaluation) without Object Manager or Java. Run: python3 -I -m unittest discover -s tests -t ."""
import contextlib
import io
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from tests.support import fixture
import om_generate


def fake_om(base, name, version, with_conf=True):
    """Creates <base>/<name>/plugins/com.grenton.om_<version>.jar (+ configuration/); returns the install dir."""
    root = os.path.join(base, name)
    os.makedirs(os.path.join(root, 'plugins'))
    Path(root, 'plugins', f'com.grenton.om_{version}.jar').write_bytes(b'')
    if with_conf:
        os.makedirs(os.path.join(root, 'configuration'))
    return root


def run_result(stdout='', stderr=''):
    """CompletedProcess stand-in for a generator run."""
    return subprocess.CompletedProcess([], 0, stdout, stderr)


class VersionKeyTest(unittest.TestCase):
    def test_numbers_of_the_jar_name(self):
        self.assertEqual(om_generate._version_key('/x/plugins/com.grenton.om_1.13.1.262202.jar'),
                         (1, 13, 1, 262202))

    def test_compares_numerically_not_as_text(self):
        self.assertGreater(om_generate._version_key('com.grenton.om_1.13.0.jar'),
                           om_generate._version_key('com.grenton.om_1.9.9.jar'))


class FindOmTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)

    def test_picks_highest_version_among_several(self):
        fake_om(self.tmp, 'old', '1.9.2')
        new = fake_om(self.tmp, 'new', '1.13.1')
        fake_om(self.tmp, 'mid', '1.10.0')
        plugins, conf = om_generate.find_om(self.tmp)
        self.assertEqual(plugins, os.path.join(new, 'plugins'))
        self.assertEqual(conf, os.path.join(new, 'configuration'))

    def test_error_without_configuration_directory(self):
        fake_om(self.tmp, 'om', '1.13.1', with_conf=False)
        with self.assertRaisesRegex(RuntimeError, 'no configuration/'):
            om_generate.find_om(self.tmp)

    def test_error_without_plugin_jar(self):
        with self.assertRaisesRegex(RuntimeError, 'no plugins/com.grenton.om_'):
            om_generate.find_om(self.tmp)


class ArgfileTest(unittest.TestCase):
    def test_every_argument_quoted_on_its_own_line_with_forward_slashes(self):
        tmp = fixture.tempdir(self)
        ref = om_generate._argfile(tmp, 'a.args', ['-cp', 'C:\\om\\x.jar;D:\\y z.jar', '-d', '/out dir'])
        self.assertEqual(ref, '@' + os.path.join(tmp, 'a.args'))
        self.assertEqual(Path(tmp, 'a.args').read_text(encoding='utf-8'),
                         '"-cp"\n"C:/om/x.jar;D:/y z.jar"\n"-d"\n"/out dir"\n')


class FindJavaTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.plugins = os.path.join(self.tmp, 'om', 'plugins')
        bundled_dir = os.path.join(self.tmp, 'om', 'jre', 'bin')
        os.makedirs(bundled_dir)
        self.bundled = os.path.join(bundled_dir, 'java.exe' if os.name == 'nt' else 'java')
        Path(self.bundled).write_bytes(b'')

    def test_bundled_java_preferred_when_it_runs(self):
        with mock.patch.object(om_generate, '_runs', return_value=True), \
                mock.patch.object(om_generate, 'has_compiler', return_value=True):
            self.assertEqual(om_generate.find_java(self.plugins), self.bundled)

    def test_bundled_runtime_without_compiler_is_skipped(self):
        with mock.patch.object(om_generate, '_runs', return_value=True), \
                mock.patch.object(om_generate, 'has_compiler', return_value=False), \
                mock.patch.object(om_generate.shutil, 'which', return_value='/usr/bin/java'):
            self.assertEqual(om_generate.find_java(self.plugins), '/usr/bin/java')

    def test_falls_back_to_path_java_when_bundled_does_not_run(self):
        with mock.patch.object(om_generate, '_runs', return_value=False), \
                mock.patch.object(om_generate.shutil, 'which', return_value='/usr/bin/java'):
            self.assertEqual(om_generate.find_java(self.plugins), '/usr/bin/java')

    def test_keg_jdk_used_when_path_java_is_a_stub(self):
        keg = os.path.join(self.tmp, 'keg')
        os.makedirs(keg)
        jk = os.path.join(keg, 'java.exe' if os.name == 'nt' else 'java')
        Path(jk).write_text('', encoding='utf-8')
        os.chmod(jk, 0o755)
        works = lambda j: j == jk  # noqa: E731
        with mock.patch.object(om_generate, '_runs', side_effect=works), \
                mock.patch.object(om_generate, 'has_compiler', side_effect=works), \
                mock.patch.object(om_generate.shutil, 'which',
                                  side_effect=lambda n, path=None: jk if path == keg else '/usr/bin/java'):
            self.assertEqual(om_generate.path_java(keg_dirs=(keg,)), jk)

    def test_error_when_no_java_at_all(self):
        os.remove(self.bundled)
        with mock.patch.object(om_generate.shutil, 'which', return_value=None):
            with self.assertRaisesRegex(RuntimeError, 'java not found'):
                om_generate.find_java(self.plugins)


class EvaluateTest(unittest.TestCase):
    def evaluate(self, r, visual=()):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            result = om_generate._evaluate(r, set(visual))
        return result, out.getvalue()

    def test_clean_run(self):
        (code, summary, problems), out = self.evaluate(run_result('WARNING x\nok=3 fail=0\n'))
        self.assertEqual((code, summary, problems, out), (0, 'ok=3 fail=0', [], ''))

    def test_fail_line_is_a_problem(self):
        (code, summary, problems), _ = self.evaluate(
            run_result('FAIL CLU221000001/calc.lua: bad line\nok=2 fail=1\n'))
        self.assertEqual((code, summary), (1, 'ok=2 fail=1'))
        self.assertEqual(problems, ['FAIL CLU221000001/calc.lua: bad line'])

    def test_fail_of_visual_script_is_reported_as_visual_not_problem(self):
        (code, _, problems), out = self.evaluate(
            run_result('FAIL CLU221000001/page.lua: no text\nok=2 fail=1\n'), visual={'page'})
        self.assertEqual((code, problems), (0, []))
        self.assertEqual(out, 'VISUAL CLU221000001/page.lua\n')

    def test_missing_summary_is_a_problem_with_first_lines(self):
        (code, summary, problems), _ = self.evaluate(
            run_result(stderr='Exception in thread main\n\tat a.b.C(x)\nCaused by: boom\nWARNING noise\n'))
        self.assertEqual((code, summary), (1, ''))
        self.assertEqual(problems, ['generator did not run: Exception in thread main | Caused by: boom'])

    def test_noise_lines_are_ignored(self):
        (code, _, problems), _ = self.evaluate(run_result('DEBUG a\nduplicated b\nok=1 fail=0\n'))
        self.assertEqual((code, problems), (0, []))


if __name__ == '__main__':
    unittest.main()


class ClasspathTest(unittest.TestCase):
    """classpath(): the main jar goes on the class path as it is (case-insensitive file systems), libs are extracted."""

    def test_main_jar_on_path_and_no_class_files_extracted(self):
        # a jar with entries that differ only in case must not be extracted (macOS would merge them)
        with tempfile.TemporaryDirectory() as tmp:
            plugins = os.path.join(tmp, 'plugins')
            os.makedirs(plugins)
            main = os.path.join(plugins, 'com.grenton.om_1.0.0.jar')
            with zipfile.ZipFile(main, 'w') as z:
                z.writestr('com/grenton/om/utils/T.class', b'a')
                z.writestr('com/grenton/om/utils/t.class', b'b')
                z.writestr('lib/dep.jar', b'dep')
                z.writestr('lib/dep-mac.jar', b'mac')
                z.writestr('lib/dep-win.jar', b'win')
            work = os.path.join(tmp, 'work')
            os.makedirs(work)
            cp = om_generate.classpath(plugins, work)
            self.assertEqual(cp[0], main)
            self.assertEqual([os.path.basename(p) for p in cp[1:]], ['dep.jar'])
            self.assertFalse(os.path.exists(os.path.join(work, 'jar', 'com')))
