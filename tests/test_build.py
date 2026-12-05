"""Tests of `omp.py build` (manifest-driven package build) on the fixture, without Object Manager.
Run: python3 -I -m unittest discover -s tests -t ."""
import contextlib
import io
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from tests.support import fixture
import omp
import omplib


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.base = fixture.make_omp(fixture.FIXTURE, os.path.join(self.tmp, 'projekt-1.0.0.omp'))
        src = Path(self.tmp, 'src')
        src.mkdir()
        Path(src, 'onInit.lua').write_text('-- onInit\nlocal PROJECT_VERSION = "1.1.0"\nlogInfo("start")\n',
                                           encoding='utf-8')
        Path(src, 'calc.lua').write_text('-- calc\nCLU221000001->tempHall = 20\n', encoding='utf-8')
        self.manifest = {
            'base': 'projekt-1.0.0.omp', 'output': 'projekt-1.1.0.omp', 'version': '1.1.0',
            'features': [{'controller': 'CLU221000001', 'name': 'tempHall', 'type': 'NUMBER', 'default': '0'}],
            'scripts': [{'controller': 'CLU221000001', 'name': 'calc', 'source': 'src/calc.lua', 'new': True},
                        {'controller': 'CLU221000001', 'name': 'onInit', 'source': 'src/onInit.lua'}],
            'properties': [{'object': 'thermo_living', 'property': 'Source',
                            'old': 'CLU221000001->tempLiving->Value', 'new': 'CLU221000001->tempHall->Value'}],
            'version_check': [{'controller': 'CLU221000001', 'script': 'onInit'}],
        }

    def run_build(self, *extra):
        """Writes the manifest, runs the build, returns (exit code, printed text)."""
        path = os.path.join(self.tmp, 'manifest.json')
        Path(path).write_text(json.dumps(self.manifest), encoding='utf-8')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = omp.main(['omp.py', 'build', path] + list(extra or ['--no-transpile']))
        return code, out.getvalue()

    def test_build_contains_exactly_the_manifest_changes(self):
        code, text = self.run_build()
        self.assertEqual(code, 0, text)
        self.assertIn('DRAFT package', text)
        out = os.path.join(self.tmp, 'projekt-1.1.0-draft.omp')
        self.assertEqual(text.strip().split('\n')[-1], 'build: DRAFT ' + out)
        self.assertNotIn('build: OK', text)
        old, t1 = omp.load_project(self.base)
        new, t2 = omp.load_project(out)
        self.addCleanup(lambda: [__import__('shutil').rmtree(t) for t in (t1, t2)])
        d = omplib.diff_summaries(omplib.summarize(old), omplib.summarize(new))
        self.assertEqual(d['removed'], [])
        self.assertEqual(sorted(d['added']), sorted([
            'CLU221000001 script calc', 'CLU221000001 feature tempHall', 'object calc',
            'file scripts/CLU221000001/calc.lua', 'file scripts/CLU221000001/calc.lua.vd']))
        self.assertEqual(d['changed'], [
            'content scripts/CLU221000001/onInit.lua', 'content system.xml',
            'property thermo_living.Source: CLU221000001->tempLiving->Value -> CLU221000001->tempHall->Value'])

    def test_build_lists_controller_serials_and_addresses(self):
        code, text = self.run_build()
        self.assertEqual(code, 0, text)
        self.assertIn('controller: CLU221000001 serial=221000001 ip=192.0.2.10 persist=yes\n', text)
        self.assertIn('controller: Gate1 serial=- ip=192.0.2.11 persist=no\n', text)

    def test_build_sets_send_flag_of_touched_controllers_only(self):
        work = os.path.join(self.tmp, 'flags')
        omplib.unpack(self.base, work)
        text = fixture.read_exact(Path(work, 'system.xml'))
        fixture.write_exact(Path(work, 'system.xml'),
                            text.replace('<isDirty>true</isDirty>', '<isDirty>false</isDirty>'))
        os.remove(self.base)
        fixture.make_omp(work, self.base)
        self.manifest['features'] = []
        self.manifest['properties'] = []
        self.manifest['scripts'] = [self.manifest['scripts'][1]]
        code, text = self.run_build()
        self.assertEqual(code, 0, text)
        self.assertIn('send flag: set on CLU221000001', text)
        new, tmp = omp.load_project(os.path.join(self.tmp, 'projekt-1.1.0-draft.omp'))
        self.addCleanup(__import__('shutil').rmtree, tmp)
        self.assertEqual((omplib.is_dirty(new, 'CLU221000001'), omplib.is_dirty(new, 'Gate1')), (True, False))

    def test_property_change_marks_the_object_controller(self):
        self.assertEqual(omp.touched_controllers({'properties': [{'object': 'thermo_living'}]}, fixture.FIXTURE),
                         ['CLU221000001'])

    def test_event_commands_in_manifest(self):
        self.manifest['events'] = [{'object': 'lamp_kitchen', 'event': 'OnSwitchOn',
                                    'commands': ['CLU221000001->calc()', 'CLU221000001->onInit()']}]
        code, text = self.run_build()
        self.assertEqual(code, 0, text)
        new, tmp = omp.load_project(os.path.join(self.tmp, 'projekt-1.1.0-draft.omp'))
        self.addCleanup(__import__('shutil').rmtree, tmp)
        self.assertEqual(omplib.summarize(new)['events']['lamp_kitchen.OnSwitchOn'],
                         ['CLU221000001->calc()', 'CLU221000001->onInit()'])

    def test_event_command_to_unknown_script_stops_build(self):
        self.manifest['events'] = [{'object': 'lamp_kitchen', 'event': 'OnSwitchOn', 'commands': ['CLU221000001->x()']}]
        code, text = self.run_build()
        self.assertEqual(code, 1, text)
        self.assertIn('call to unknown script CLU221000001->x()', text)

    def test_version_must_be_higher_than_existing_packages(self):
        Path(self.tmp, 'projekt-1.2.0.omp').write_bytes(b'x')
        code, text = self.run_build()
        self.assertEqual((code, 'not higher than projekt-1.2.0.omp' in text), (2, True), text)

    def test_lint_error_in_untouched_script_does_not_block(self):
        work = os.path.join(self.tmp, 'lint')
        omplib.unpack(self.base, work)
        with open(os.path.join(work, 'scripts', 'Gate1', 'restIn.lua'), 'a', encoding='utf-8') as f:
            f.write('-- zażółć\n')
        os.remove(self.base)
        fixture.make_omp(work, self.base)
        code, text = self.run_build()
        self.assertEqual(code, 0, text)

    def test_empty_manifest_is_refused(self):
        self.manifest = {'base': 'projekt-1.0.0.omp', 'output': 'projekt-1.1.0.omp', 'version': '1.1.0'}
        code, text = self.run_build()
        self.assertEqual((code, 'nothing to change' in text), (2, True), text)

    def test_transpile_choice_is_required(self):
        code, text = self.run_build('--keep-work', os.path.join(self.tmp, 'w'))
        self.assertEqual(code, 2)
        self.assertIn('pass --om-home', text)

    def test_keep_work_also_keeps_generated_lua_of_every_controller(self):
        def fake_generate(om_home, project, out):
            os.makedirs(os.path.join(out, 'CLU221000001'))
            Path(out, 'CLU221000001', 'calc.lua').write_text('-- generated\n', encoding='utf-8')
            return 0, 'ok=1 fail=0', []
        keep = os.path.join(self.tmp, 'w')
        with mock.patch('om_generate.generate', fake_generate), \
                mock.patch('luatools.find', return_value='luac'), \
                mock.patch('luatools.run_env', return_value={}), \
                mock.patch('check_generated.main', return_value=0):
            code, text = self.run_build('--om-home', 'OM', '--keep-work', keep)
        self.assertEqual(code, 0, text)
        self.assertEqual(Path(keep, 'generated', 'CLU221000001', 'calc.lua').read_text(encoding='utf-8'),
                         '-- generated\n')
        # the generated tree must not enter the package
        _, t = omp.load_project(os.path.join(self.tmp, 'projekt-1.1.0.omp'))
        self.addCleanup(__import__('shutil').rmtree, t)
        self.assertFalse(os.path.exists(os.path.join(t, 'generated')))

    def test_refuses_existing_output(self):
        Path(self.tmp, 'projekt-1.1.0.omp').write_bytes(b'x')
        code, text = self.run_build()
        self.assertEqual((code, 'refusing to overwrite' in text), (2, True), text)

    def test_output_name_must_carry_version(self):
        self.manifest['output'] = 'projekt-new.omp'
        code, text = self.run_build()
        self.assertEqual((code, 'must end with -<version>.omp' in text), (2, True), text)

    def test_version_constant_must_match(self):
        Path(self.tmp, 'src', 'onInit.lua').write_text('local PROJECT_VERSION = "1.0.9"\n', encoding='utf-8')
        code, text = self.run_build()
        self.assertEqual((code, 'PROJECT_VERSION is not "1.1.0"' in text), (2, True), text)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'projekt-1.1.0-draft.omp')))

    def test_edit_touching_other_lines_stops_build(self):
        real = omplib.set_property

        def sloppy(project_dir, obj, prop, old, new):
            real(project_dir, obj, prop, old, new)
            path = Path(project_dir, 'system.xml')
            text = fixture.read_exact(path)
            omplib.write_model(project_dir, text.replace('192.0.2.10', '192.0.2.99'), [(0, 1, 0, 1)])

        omplib.set_property = sloppy
        self.addCleanup(setattr, omplib, 'set_property', real)
        code, text = self.run_build()
        self.assertEqual(code, 2, text)
        self.assertIn('outside the parts it reports', text)
        self.assertIn('192.0.2.99', text)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'projekt-1.1.0-draft.omp')))

    def test_changed_script_must_exist(self):
        self.manifest['scripts'][0]['new'] = False
        code, text = self.run_build()
        self.assertEqual((code, 'does not exist; set "new": true' in text), (2, True), text)

    def test_wrong_old_property_value_stops_build(self):
        self.manifest['properties'][0]['old'] = 'X->y->Value'
        code, text = self.run_build()
        self.assertEqual((code, '0 matches' in text), (2, True), text)

    def test_check_errors_stop_build(self):
        Path(self.tmp, 'src', 'calc.lua').write_text('-- calc\nCLU221000001->ghost->SwitchOn(0)\n', encoding='utf-8')
        code, text = self.run_build()
        self.assertEqual(code, 1, text)
        self.assertIn('unknown object CLU221000001->ghost', text)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'projekt-1.1.0-draft.omp')))


    def test_raw_allowed_script_with_wrong_index_stops_build(self):
        Path(self.tmp, 'src', 'calc.lua').write_text('-- calc\n-- RAW-ALLOWED: op. 2026-11-30 test\n'
                                                     'DOU1234:execute(3, 0)\n', encoding='utf-8')
        code, text = self.run_build()
        self.assertEqual(code, 1, text)
        self.assertIn('ERROR CLU221000001/calc.lua:3 execute(3): DOU1234 (DOUT) has no execute index 3 in its '
                      'interface', text)
        self.assertIn('raw index: scripts=1 resolved=0 dynamic=0 errors=1', text)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, 'projekt-1.1.0-draft.omp')))

    def test_raw_allowed_script_with_dynamic_object_warns_and_builds(self):
        Path(self.tmp, 'src', 'calc.lua').write_text('-- calc\n-- RAW-ALLOWED: op. 2026-11-30 test\n'
                                                     'local function off(o)\n  o:execute(2, 0)\nend\n',
                                                     encoding='utf-8')
        code, text = self.run_build()
        self.assertEqual(code, 0, text)
        self.assertIn('WARN  CLU221000001/calc.lua:4 execute(2) on a run-time object o', text)
        self.assertIn('raw index: scripts=1 resolved=0 dynamic=1 errors=0', text)

    def test_raw_command_on_a_package(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = omp.main(['omp.py', 'raw', self.base])
        self.assertEqual((code, out.getvalue()), (0, 'raw index: scripts=0 resolved=0 dynamic=0 errors=0\n'))


class TempCleanupTest(unittest.TestCase):
    """Commands that unpack packages leave no temporary copy behind, also on input errors."""

    def setUp(self):
        import tempfile
        self.tmp = fixture.tempdir(self)
        self.base = fixture.make_omp(fixture.FIXTURE, os.path.join(self.tmp, 'projekt-1.0.0.omp'))
        self.root = tempfile.gettempdir()

    def leftovers(self):
        return {d for d in os.listdir(self.root) if d.startswith('omp_')}

    def run_cmd(self, *args):
        before = self.leftovers()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = omp.main(['omp.py'] + list(args))
        return code, out.getvalue(), self.leftovers() - before

    def test_controllers_of_a_package(self):
        code, text, left = self.run_cmd('controllers', self.base)
        self.assertEqual((code, left), (0, set()), text)
        self.assertEqual(text, 'controller: CLU221000001 serial=221000001 ip=192.0.2.10 persist=yes\n'
                               'controller: Gate1 serial=- ip=192.0.2.11 persist=no\n')

    def test_features_of_a_package(self):
        code, text, left = self.run_cmd('features', self.base)
        self.assertEqual((code, left), (0, set()), text)
        self.assertEqual(text, 'feature: CLU221000001 tempLiving type=NUMBER default=0 persist=no\n'
                               'features: 1\n')

    def test_features_without_argument_is_a_usage_error(self):
        code, text, left = self.run_cmd('features')
        self.assertEqual((code, left), (2, set()), text)

    def test_features_of_a_missing_package(self):
        code, text, left = self.run_cmd('features', os.path.join(self.tmp, 'missing.omp'))
        self.assertEqual((code, left), (2, set()), text)

    def test_scripts_of_a_package(self):
        code, text, left = self.run_cmd('scripts', self.base)
        self.assertEqual((code, left), (0, set()), text)
        self.assertEqual(text, 'script: CLU221000001 onInit() start of the fixture controller.\n'
                               'script: Gate1 restIn()\n'
                               'scripts: 2\n')

    def test_scripts_with_parameters_and_purpose_variants(self):
        project = fixture.project_copy(self.tmp + '/x')
        long_text = 'x' * 130
        for name, body, params in (
                ('calc', '-- calc\n--\n-- Purpose: Sum the values.\n-- later\nx = 1\n',
                 [{'name': 'a', 'type': 'NUMBER'}, {'name': 'b', 'type': 'STRING'}]),
                ('late', 'x = 1\n-- not a header\n', []),
                ('long', f'-- {long_text}\n', [])):
            Path(self.tmp, name + '.lua').write_text(body, encoding='utf-8')
            omplib.add_script(project, 'CLU221000001', name, os.path.join(self.tmp, name + '.lua'), params)
        code, text, left = self.run_cmd('scripts', project)
        self.assertEqual((code, left), (0, set()), text)
        self.assertEqual(text.splitlines(), [
            'script: CLU221000001 calc(a NUMBER, b STRING) Sum the values.',
            'script: CLU221000001 late()',
            'script: CLU221000001 long() ' + 'x' * 100,
            'script: CLU221000001 onInit() start of the fixture controller.',
            'script: Gate1 restIn()',
            'scripts: 5'])

    def test_script_without_a_file_has_an_empty_purpose(self):
        self.assertEqual(omp.script_purpose(fixture.FIXTURE, 'CLU221000001', 'nosuch'), '')

    def test_scripts_without_argument_is_a_usage_error(self):
        code, text, left = self.run_cmd('scripts')
        self.assertEqual((code, left), (2, set()), text)

    def test_scripts_of_a_missing_package(self):
        code, text, left = self.run_cmd('scripts', os.path.join(self.tmp, 'missing.omp'))
        self.assertEqual((code, left), (2, set()), text)

    def test_controllers_of_a_missing_package(self):
        code, text, left = self.run_cmd('controllers', os.path.join(self.tmp, 'missing.omp'))
        self.assertEqual((code, left), (2, set()), text)

    def test_diff_with_missing_second_package(self):
        code, text, left = self.run_cmd('diff', self.base, os.path.join(self.tmp, 'missing.omp'))
        self.assertEqual((code, left), (2, set()), text)
        self.assertIn('no such package or project directory', text)

    def test_diff_with_a_file_that_is_not_a_package(self):
        bad = Path(self.tmp, 'bad.omp')
        bad.write_bytes(b'not a zip')
        code, text, left = self.run_cmd('diff', self.base, str(bad))
        self.assertEqual((code, left), (2, set()), text)
        self.assertIn('cannot unpack', text)

    def test_summary_with_a_file_that_is_not_a_package(self):
        bad = Path(self.tmp, 'bad.omp')
        bad.write_bytes(b'not a zip')
        code, text, left = self.run_cmd('summary', str(bad))
        self.assertEqual((code, left), (2, set()), text)


if __name__ == '__main__':
    unittest.main()
