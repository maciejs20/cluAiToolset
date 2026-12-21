"""Tests of tools/ompedit.py (renames, new timers) and of the rename support in omplib.pack and omp.py on the synthetic
fixture tests/fixtures/mini_project. Run: python3 -I -m unittest discover -s tests -t ."""
import os
import re
import unittest
import zipfile
from pathlib import Path

from tests.support import fixture
import omplib
import ompedit
import omp

TIMER = '''                      <HardwarePeripheryCLU id="900">
                        <clu reference="21"/>
                        <name>timer_a</name>
                        <nameOnCLU>TIM0001</nameOnCLU>
                        <typeName>Timer</typeName>
                        <existsOnCLU>true</existsOnCLU>
                        <features class="linked-list" id="901">
                          <EmbeddedFeature id="902">
                            <name>Time</name>
                            <initValue>5000</initValue>
                          </EmbeddedFeature>
                          <EmbeddedFeature id="903">
                            <name>Mode</name>
                            <initValue>1</initValue>
                          </EmbeddedFeature>
                        </features>
                        <events id="904">
                          <Event id="905">
                            <name>OnTimer</name>
                            <commands class="linked-list" id="906">
                              <string>CLU221000001-&gt;onInit()</string>
                            </commands>
                          </Event>
                        </events>
                      </HardwarePeripheryCLU>
'''


def _with_table_source(p):
    """Marks the thermostat Source of the project copy p as a TABLE feature, as Object Manager writes it."""
    path = os.path.join(p, 'system.xml')
    text = fixture.read_exact(path)
    text = text.replace('<hint>thermostat_source</hint>',
                        '<hint>thermostat_source</hint>\n<type id="990"><paramType>TABLE</paramType></type>')
    fixture.write_exact(path, text)


def _with_timer(p):
    """Adds the timer template TIMER to the peripheryList of CLU221000001 of the project copy p."""
    path = os.path.join(p, 'system.xml')
    text = fixture.read_exact(path)
    text = text.replace('                    </peripheryList>', TIMER + '                    </peripheryList>', 1)
    fixture.write_exact(path, text)


class OmReplaceTest(unittest.TestCase):
    def test_only_after_non_alphanumeric(self):
        self.assertEqual(ompedit.om_replace('a->x CLU1->x xCLU1->x (CLU1->y', 'CLU1->', 'N->'),
                         'a->x N->x xCLU1->x (N->y')


class RenameControllerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.p = fixture.project_copy(self.tmp)
        _with_table_source(self.p)
        Path(self.p, 'scripts', 'CLU221000001', 'onInit.lua').write_text(
            'CLU221000001->lamp_kitchen->SwitchOn(0)\n', encoding='utf-8')

    def test_renames_definition_node_folder_and_references(self):
        changed = ompedit.rename_controller(self.p, 'CLU221000001', 'CLU_MAIN')
        text = omplib.read_model(self.p)
        self.assertEqual([c['name'] for c in omplib.controllers(text)], ['CLU_MAIN', 'Gate1'])
        self.assertIn('<nameOnCLU>CLU221000001</nameOnCLU>', text)
        self.assertNotIn('CLU221000001-&gt;', text)
        self.assertIn('<string>CLU_MAIN-&gt;onInit()</string>', text)
        self.assertIn('<initValue>CLU_MAIN-&gt;tempLiving-&gt;Value</initValue>', text)
        self.assertEqual(changed, ['scripts/CLU_MAIN/onInit.lua'])
        self.assertEqual(Path(self.p, 'scripts', 'CLU_MAIN', 'onInit.lua').read_text(encoding='utf-8'),
                         'CLU_MAIN->lamp_kitchen->SwitchOn(0)\n')
        self.assertFalse(os.path.exists(os.path.join(self.p, 'scripts', 'CLU221000001')))
        self.assertEqual(omplib.check_project(self.p), ([], []))

    def test_refuses_taken_or_bad_name(self):
        for bad in ('Gate1', 'lamp_kitchen', 'with-dash', 'onInit'):
            with self.assertRaises(omplib.OmpError):
                ompedit.rename_controller(self.p, 'CLU221000001', bad)

    def test_name_ending_in_old_name_is_refused(self):
        script = Path(self.p, 'scripts', 'CLU221000001', 'onInit.lua')
        script.write_text('X_CLU221000001->lamp_kitchen->SwitchOn(0)\n', encoding='utf-8')
        with self.assertRaisesRegex(omplib.OmpError, 'end of another name'):
            ompedit.rename_controller(self.p, 'CLU221000001', 'CLU_MAIN')
        self.assertEqual(script.read_text(encoding='utf-8'), 'X_CLU221000001->lamp_kitchen->SwitchOn(0)\n')

    def test_left_reference_outside_commands_is_refused(self):
        path = os.path.join(self.p, 'system.xml')
        text = fixture.read_exact(path).replace('<initValue>20.0</initValue>',
                                                '<initValue>CLU221000001-&gt;tempLiving</initValue>')
        fixture.write_exact(path, text)
        with self.assertRaisesRegex(omplib.OmpError, 'would stay'):
            ompedit.rename_controller(self.p, 'CLU221000001', 'CLU_MAIN')
        self.assertEqual(fixture.read_exact(path), text)


class RenameObjectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.p = fixture.project_copy(self.tmp)
        _with_table_source(self.p)

    def test_renames_object_and_its_references(self):
        Path(self.p, 'scripts', 'CLU221000001', 'onInit.lua').write_text(
            'CLU221000001->lamp_kitchen->SwitchOn(0)\nlocal lamp_kitchen = 1\n', encoding='utf-8')
        changed = ompedit.rename_object(self.p, 'lamp_kitchen', 'lamp_main')
        text = omplib.read_model(self.p)
        self.assertEqual(text.count('<name>lamp_main</name>'), 2)
        self.assertNotIn('lamp_kitchen', text)
        self.assertEqual(changed, ['scripts/CLU221000001/onInit.lua'])
        self.assertEqual(Path(self.p, 'scripts', 'CLU221000001', 'onInit.lua').read_text(encoding='utf-8'),
                         'CLU221000001->lamp_main->SwitchOn(0)\nlocal lamp_kitchen = 1\n')
        self.assertEqual(omplib.check_project(self.p), ([], []))

    def test_visual_script_needs_convert_visual(self):
        path = os.path.join(self.p, 'system.xml')
        fixture.write_exact(path, fixture.read_exact(path).replace('<isManualEdit>true</isManualEdit>',
                                                                   '<isManualEdit>false</isManualEdit>', 1))
        Path(self.p, 'scripts', 'CLU221000001', 'onInit.lua').write_text(
            'CLU221000001->lamp_kitchen->SwitchOn(0)\n', encoding='utf-8')
        with self.assertRaisesRegex(omplib.OmpError, 'visual script'):
            ompedit.rename_object(self.p, 'lamp_kitchen', 'lamp_main')
        ompedit.rename_object(self.p, 'lamp_kitchen', 'lamp_main', convert_visual=True)
        self.assertNotIn('<isManualEdit>false</isManualEdit>', omplib.read_model(self.p))

    def test_controller_is_not_an_object(self):
        with self.assertRaises(omplib.OmpError):
            ompedit.rename_object(self.p, 'CLU221000001', 'x1')


class AddTimerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.p = fixture.project_copy(self.tmp)

    def test_needs_a_template(self):
        with self.assertRaisesRegex(omplib.OmpError, 'no timer'):
            ompedit.add_timer(self.p, 'CLU221000001', 'timer_b', 60000, 0)

    def test_adds_definition_and_tree_node(self):
        _with_timer(self.p)
        tech = ompedit.add_timer(self.p, 'CLU221000001', 'timer_b', 60000, 0, seed=1)
        text = omplib.read_model(self.p)
        self.assertRegex(tech, r'^TIM\d{4}$')
        self.assertNotEqual(tech, 'TIM0001')
        m = re.search(r'<HardwarePeripheryCLU id="(\d+)">\s*<clu reference="21"/>\s*<name>timer_b</name>', text)
        self.assertIsNotNone(m)
        body = text[m.start():omplib.element_span(text, m.start(), 'HardwarePeripheryCLU')]
        self.assertIn(f'<nameOnCLU>{tech}</nameOnCLU>', body)
        self.assertIn('<existsOnCLU>false</existsOnCLU>', body)
        self.assertNotIn('<string>', body)
        props = omplib.summarize(self.p)['properties']
        self.assertEqual((props['timer_b.Time'], props['timer_b.Mode']), ('60000', '0'))
        self.assertRegex(text, r'<name>timer_b</name>\s*<parent reference="5"/>[\s\S]*?'
                               r'<specificObject class="HardwarePeripheryCLU" reference="' + m.group(1) + '"/>')
        self.assertEqual(omplib.check_project(self.p), ([], []))

    def test_refuses_bad_values_and_names(self):
        _with_timer(self.p)
        for args in (('timer_c', 0, 1), ('timer_c', 1000, 2), ('lamp_kitchen', 1000, 1)):
            with self.assertRaises(omplib.OmpError):
                ompedit.add_timer(self.p, 'CLU221000001', *args)


class RenameSummaryTest(unittest.TestCase):
    def test_summary_follows_renames(self):
        s = {'controllers': {'A': {'scripts': ['x']}}, 'objects': ['A', 'lamp'], 'files': ['scripts/A/x.lua'],
             'hashes': {'scripts/A/x.lua': 'h'}, 'events': {'lamp.OnSwitchOn': ['A->lamp->SwitchOn(0)']},
             'properties': {'lamp.Value': '0'}}
        r = ompedit.rename_summary(s, [{'kind': 'controller', 'old': 'A', 'new': 'B'},
                                       {'kind': 'object', 'old': 'lamp', 'new': 'L', 'controller': 'B'}])
        self.assertEqual(list(r['controllers']), ['B'])
        self.assertEqual(r['objects'], ['B', 'L'])
        self.assertEqual(r['files'], ['scripts/B/x.lua'])
        self.assertEqual(r['events'], {'L.OnSwitchOn': ['B->L->SwitchOn(0)']})
        self.assertEqual(r['properties'], {'L.Value': '0'})


class BuildWithRenamesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        p = fixture.project_copy(self.tmp)
        _with_table_source(p)
        _with_timer(p)
        self.base = fixture.make_omp(p, os.path.join(self.tmp, 'base-1.0.0.omp'))

    def test_draft_build_renames_moves_and_adds_timer(self):
        manifest = os.path.join(self.tmp, 'manifest.json')
        Path(manifest).write_text(
            '{"base": "base-1.0.0.omp", "output": "out-1.0.1.omp", "version": "1.0.1",'
            ' "renames": [{"kind": "controller", "old": "CLU221000001", "new": "CLU_MAIN"},'
            '             {"kind": "object", "old": "lamp_kitchen", "new": "lamp_main"}],'
            ' "timers": [{"controller": "CLU_MAIN", "name": "timer_b", "time_ms": 60000, "mode": 0}],'
            ' "events": [{"object": "timer_b", "event": "OnTimer", "commands": ["CLU_MAIN->onInit()"]}]}',
            encoding='utf-8')
        self.assertEqual(omp.main(['omp', 'build', manifest, '--no-transpile']), 0)
        out = os.path.join(self.tmp, 'out-1.0.1-draft.omp')
        with zipfile.ZipFile(out) as z:
            names = z.namelist()
        self.assertIn('scripts/CLU_MAIN/onInit.lua', names)
        self.assertFalse(any(n.startswith('scripts/CLU221000001') for n in names))
        self.assertEqual(omp.main(['omp', 'diff', self.base, out, '--manifest', manifest]), 0)


class UnsignedJarTest(unittest.TestCase):
    def test_signed_jar_of_stub_package_is_copied_without_signature(self):
        import om_generate
        tmp = fixture.tempdir(self)
        jar = os.path.join(tmp, 'prefs.jar')
        with zipfile.ZipFile(jar, 'w') as z:
            z.writestr('META-INF/MANIFEST.MF', 'Manifest-Version: 1.0\n')
            z.writestr('META-INF/ECLIPSE_.SF', 'x')
            z.writestr('META-INF/ECLIPSE_.RSA', 'x')
            z.writestr(om_generate.STUB_PACKAGE + 'IScopeContext.class', 'x')
        out = om_generate._unsigned_if_stubbed(jar, tmp)
        self.assertNotEqual(out, jar)
        with zipfile.ZipFile(out) as z:
            self.assertEqual(sorted(z.namelist()), ['META-INF/MANIFEST.MF',
                                                    om_generate.STUB_PACKAGE + 'IScopeContext.class'])
        other = os.path.join(tmp, 'other.jar')
        with zipfile.ZipFile(other, 'w') as z:
            z.writestr('META-INF/ECLIPSE_.SF', 'x')
            z.writestr('org/other/A.class', 'x')
        self.assertEqual(om_generate._unsigned_if_stubbed(other, tmp), other)


class ReviewFixesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.p = fixture.project_copy(self.tmp)

    def test_folder_moves_compose_chained_renames(self):
        r = [{'kind': 'controller', 'old': 'A', 'new': 'B'}, {'kind': 'object', 'old': 'x', 'new': 'y'},
             {'kind': 'controller', 'old': 'B', 'new': 'C'}, {'kind': 'controller', 'old': 'D', 'new': 'E'},
             {'kind': 'controller', 'old': 'E', 'new': 'D'}]
        self.assertEqual(omp.folder_moves(r), {'scripts/A/': 'scripts/C/'})

    def test_character_reference_in_renamed_command_is_refused(self):
        path = os.path.join(self.p, 'system.xml')
        fixture.write_exact(path, fixture.read_exact(path).replace(
            '<string>CLU221000001-&gt;onInit()</string>', '<string>CLU221000001-&gt;onInit()&#13;</string>'))
        with self.assertRaisesRegex(omplib.OmpError, 'character reference'):
            ompedit.rename_controller(self.p, 'CLU221000001', 'CLU_MAIN')

    def test_timer_values_must_be_integers(self):
        _with_timer(self.p)
        for args in ((1500.7, 1), ('1000', 1), (1000, 1.0)):
            with self.assertRaises(omplib.OmpError):
                ompedit.add_timer(self.p, 'CLU221000001', 'timer_c', *args)

    def test_send_flag_of_untouched_controller_is_reported(self):
        before = {'controllers': {'A': {'scripts': [], 'features': [], 'dirty': 'false'},
                                  'B': {'scripts': [], 'features': [], 'dirty': 'false'}},
                  'objects': [], 'files': [], 'hashes': {}, 'events': {}, 'properties': {}}
        import copy
        after = copy.deepcopy(before)
        after['controllers']['B']['dirty'] = 'true'
        with self.assertRaisesRegex(omplib.OmpError, 'unexpected change: controller B'):
            omp.verify_diff(before, after, {'_touched': ['A']})

    def test_chained_rename_build(self):
        p = self.p
        _with_table_source(p)
        base = fixture.make_omp(p, os.path.join(self.tmp, 'base-1.0.0.omp'))
        manifest = os.path.join(self.tmp, 'manifest.json')
        Path(manifest).write_text(
            '{"base": "base-1.0.0.omp", "output": "out-1.0.1.omp", "version": "1.0.1",'
            ' "renames": [{"kind": "controller", "old": "CLU221000001", "new": "CLU_B"},'
            '             {"kind": "object", "old": "lamp_kitchen", "new": "lamp_main"},'
            '             {"kind": "controller", "old": "CLU_B", "new": "CLU_C"}]}', encoding='utf-8')
        self.assertEqual(omp.main(['omp', 'build', manifest, '--no-transpile']), 0)
        out = os.path.join(self.tmp, 'out-1.0.1-draft.omp')
        with zipfile.ZipFile(out) as z:
            self.assertIn('scripts/CLU_C/onInit.lua', z.namelist())
        self.assertEqual(omp.main(['omp', 'diff', base, out, '--manifest', manifest]), 0)


class FinalReviewFixesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.p = fixture.project_copy(self.tmp)
        _with_table_source(self.p)

    def test_table_owner_is_touched(self):
        r = [{'kind': 'controller', 'old': 'CLU221000001', 'new': 'CLU_MAIN'}]
        keys = ompedit.renamed_event_keys(omplib.summarize(self.p), r, 'properties')
        self.assertEqual(keys, ['thermo_living.Source'])

    def test_table_user_feature_does_not_reach_next_object(self):
        path = os.path.join(self.p, 'system.xml')
        text = fixture.read_exact(path).replace('<paramType>NUMBER</paramType>', '<paramType>TABLE</paramType>', 1)
        text = text.replace('<initValue>900</initValue>', '<initValue>CLU221000001-&gt;x</initValue>')
        fixture.write_exact(path, text)
        with self.assertRaisesRegex(omplib.OmpError, 'would stay'):
            ompedit.rename_controller(self.p, 'CLU221000001', 'CLU_MAIN')

    def test_renamed_controller_found_in_gm_by_technical_name(self):
        import interfaces
        ctrls = [{'name': 'CLU221000001', 'tech': 'CLU221000001'}]
        self.assertIs(interfaces.controller(ctrls, 'CLU_MAIN', 'CLU221000001'), ctrls[0])
        self.assertIsNone(interfaces.controller(ctrls, 'CLU_MAIN'))

    def test_timer_template_forward_reference_is_refused(self):
        _with_timer(self.p)
        path = os.path.join(self.p, 'system.xml')
        fixture.write_exact(path, fixture.read_exact(path).replace('<name>timer_a</name>',
                                                                   '<name>timer_a</name><x reference="9999"/>'))
        with self.assertRaisesRegex(omplib.OmpError, 'defined later'):
            ompedit.add_timer(self.p, 'CLU221000001', 'timer_b', 1000, 1)

    def test_diff_with_chained_object_renames(self):
        base = fixture.make_omp(self.p, os.path.join(self.tmp, 'base-1.0.0.omp'))
        manifest = os.path.join(self.tmp, 'manifest.json')
        Path(manifest).write_text(
            '{"base": "base-1.0.0.omp", "output": "out-1.0.1.omp", "version": "1.0.1",'
            ' "renames": [{"kind": "object", "old": "lamp_kitchen", "new": "lamp_a"},'
            '             {"kind": "controller", "old": "CLU221000001", "new": "CLU_B"},'
            '             {"kind": "object", "old": "lamp_a", "new": "lamp_b"}]}', encoding='utf-8')
        self.assertEqual(omp.main(['omp', 'build', manifest, '--no-transpile']), 0)
        out = os.path.join(self.tmp, 'out-1.0.1-draft.omp')
        self.assertEqual(omp.main(['omp', 'diff', base, out, '--manifest', manifest]), 0)


def _set_script(p, ctrl, name, src):
    """Writes the Lua text src to script name of controller ctrl in the project copy p."""
    Path(p, 'scripts', ctrl, name + '.lua').write_text(src, encoding='utf-8')


class RenameScriptTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.p = fixture.project_copy(self.tmp)

    def test_renames_node_definition_files_and_calls(self):
        _set_script(self.p, 'Gate1', 'restIn', 'CLU221000001->onInit()\n-- onInit\n')
        changed = ompedit.rename_script(self.p, 'CLU221000001', 'onInit', 'onStart')
        text = omplib.read_model(self.p)
        self.assertEqual(text.count('<name>onStart</name>'), 2)
        self.assertNotIn('onInit', text)
        self.assertIn('<string>CLU221000001-&gt;onStart()</string>', text)
        self.assertEqual(omplib.script_names(text, 'CLU221000001'), ['onStart'])
        self.assertEqual(changed, ['scripts/Gate1/restIn.lua'])
        self.assertEqual(Path(self.p, 'scripts', 'Gate1', 'restIn.lua').read_text(encoding='utf-8'),
                         'CLU221000001->onStart()\n-- onInit\n')
        folder = os.path.join(self.p, 'scripts', 'CLU221000001')
        self.assertEqual(sorted(os.listdir(folder)), ['onStart.lua', 'onStart.lua.vd'])
        self.assertEqual(omplib.check_project(self.p), ([], []))

    def test_own_call_is_changed_in_the_renamed_file(self):
        _set_script(self.p, 'CLU221000001', 'onInit', 'CLU221000001->onInit()\n')
        changed = ompedit.rename_script(self.p, 'CLU221000001', 'onInit', 'onStart')
        self.assertEqual(changed, ['scripts/CLU221000001/onStart.lua'])
        self.assertEqual(Path(self.p, 'scripts', 'CLU221000001', 'onStart.lua').read_text(encoding='utf-8'),
                         'CLU221000001->onStart()\n')

    def test_refuses_taken_bad_or_unknown_names(self):
        for bad in ('restIn', 'tempLiving', 'lamp_kitchen', 'CLU221000001', 'with-dash', 'OnInit'):
            with self.assertRaises(omplib.OmpError):
                ompedit.rename_script(self.p, 'CLU221000001', 'onInit', bad)
        with self.assertRaisesRegex(omplib.OmpError, 'no script'):
            ompedit.rename_script(self.p, 'CLU221000001', 'restIn', 'restOut')
        self.assertTrue(os.path.isfile(os.path.join(self.p, 'scripts', 'CLU221000001', 'onInit.lua')))

    def test_reference_without_call_is_refused(self):
        _set_script(self.p, 'Gate1', 'restIn', 'local f = CLU221000001->onInit\n')
        with self.assertRaisesRegex(omplib.OmpError, 'not followed by'):
            ompedit.rename_script(self.p, 'CLU221000001', 'onInit', 'onStart')
        self.assertIn('<name>onInit</name>', omplib.read_model(self.p))

    def test_table_value_is_not_changed_and_refused(self):
        _with_table_source(self.p)
        path = os.path.join(self.p, 'system.xml')
        fixture.write_exact(path, fixture.read_exact(path).replace(
            'CLU221000001-&gt;tempLiving-&gt;Value', 'CLU221000001-&gt;onInit()'))
        with self.assertRaisesRegex(omplib.OmpError, 'would stay'):
            ompedit.rename_script(self.p, 'CLU221000001', 'onInit', 'onStart')

    def test_visual_caller_needs_convert_visual(self):
        path = os.path.join(self.p, 'system.xml')
        text = fixture.read_exact(path)
        i = text.index('<name>restIn</name>\n                      <parameters')
        fixture.write_exact(path, text[:i] + text[i:].replace('<isManualEdit>true</isManualEdit>',
                                                              '<isManualEdit>false</isManualEdit>', 1))
        _set_script(self.p, 'Gate1', 'restIn', 'CLU221000001->onInit()\n')
        with self.assertRaisesRegex(omplib.OmpError, 'visual script'):
            ompedit.rename_script(self.p, 'CLU221000001', 'onInit', 'onStart')
        ompedit.rename_script(self.p, 'CLU221000001', 'onInit', 'onStart', convert_visual=True)
        self.assertNotIn('<isManualEdit>false</isManualEdit>', omplib.read_model(self.p))

    def test_summary_follows_script_rename(self):
        s = {'controllers': {'A': {'scripts': ['x', 'y']}, 'B': {'scripts': ['x']}}, 'objects': ['A', 'B', 'x', 'y'],
             'name_counts': {'A': 1, 'B': 1, 'x': 2, 'y': 1},
             'files': ['scripts/A/x.lua', 'scripts/A/x.lua.vd', 'scripts/B/x.lua'],
             'hashes': {'scripts/A/x.lua': 'h', 'scripts/A/x.lua.vd': 'v', 'scripts/B/x.lua': 'b'},
             'events': {'x.OnInit': ['A->x()', 'B->x()']}, 'properties': {'t.Source': 'A->x()'}}
        r = ompedit.rename_summary(s, [{'kind': 'script', 'controller': 'A', 'old': 'x', 'new': 'z'}])
        self.assertEqual(r['controllers']['A']['scripts'], ['y', 'z'])
        self.assertEqual(r['objects'], ['A', 'B', 'x', 'y', 'z'])
        self.assertEqual(r['files'], ['scripts/A/z.lua', 'scripts/A/z.lua.vd', 'scripts/B/x.lua'])
        self.assertEqual(r['hashes'], {'scripts/A/z.lua': 'h', 'scripts/A/z.lua.vd': 'v', 'scripts/B/x.lua': 'b'})
        self.assertEqual(r['events'], {'x.OnInit': ['A->z()', 'B->x()']})
        self.assertEqual(r['properties'], {'t.Source': 'A->x()'})

    def test_package_moves_follow_script_and_controller_renames(self):
        r = [{'kind': 'controller', 'old': 'A', 'new': 'B'}, {'kind': 'script', 'controller': 'B', 'old': 'x',
                                                               'new': 'y'},
             {'kind': 'script', 'controller': 'B', 'old': 'y', 'new': 'z'}, {'kind': 'controller', 'old': 'B',
                                                                              'new': 'C'},
             {'kind': 'script', 'controller': 'D', 'old': 'u', 'new': 'u'}]
        self.assertEqual(omp.folder_moves(r), {'scripts/A/x.lua.vd': 'scripts/C/z.lua.vd',
                                               'scripts/A/x.lua': 'scripts/C/z.lua', 'scripts/A/': 'scripts/C/'})

    def test_manifest_needs_controller_for_script(self):
        manifest = os.path.join(self.tmp, 'manifest.json')
        Path(manifest).write_text('{"base": "b-1.0.0.omp", "output": "o-1.0.1.omp", "version": "1.0.1",'
                                  ' "renames": [{"kind": "script", "old": "onInit", "new": "onStart"}]}',
                                  encoding='utf-8')
        with self.assertRaisesRegex(omplib.OmpError, 'script rename needs controller'):
            omp.read_manifest(manifest)

    def test_build_and_diff_with_script_rename(self):
        _set_script(self.p, 'Gate1', 'restIn', 'CLU221000001->onInit()\n')
        _with_table_source(self.p)
        base = fixture.make_omp(self.p, os.path.join(self.tmp, 'base-1.0.0.omp'))
        manifest = os.path.join(self.tmp, 'manifest.json')
        Path(manifest).write_text(
            '{"base": "base-1.0.0.omp", "output": "out-1.0.1.omp", "version": "1.0.1",'
            ' "renames": [{"kind": "script", "controller": "CLU221000001", "old": "onInit", "new": "onStart"},'
            '             {"kind": "controller", "old": "CLU221000001", "new": "CLU_MAIN"}]}', encoding='utf-8')
        self.assertEqual(omp.main(['omp', 'build', manifest, '--no-transpile']), 0)
        out = os.path.join(self.tmp, 'out-1.0.1-draft.omp')
        with zipfile.ZipFile(out) as z:
            names = z.namelist()
            self.assertEqual(z.read('scripts/Gate1/restIn.lua'), b'CLU_MAIN->onStart()\n')
        self.assertIn('scripts/CLU_MAIN/onStart.lua', names)
        self.assertIn('scripts/CLU_MAIN/onStart.lua.vd', names)
        self.assertFalse(any('onInit' in n or 'CLU221000001' in n for n in names))
        self.assertEqual(omp.main(['omp', 'diff', base, out, '--manifest', manifest]), 0)


class ContainerReferenceTest(unittest.TestCase):
    def test_object_reference_through_a_container_is_refused(self):
        tmp = fixture.tempdir(self)
        p = fixture.project_copy(tmp)
        _set_script(p, 'CLU221000001', 'onInit', 'System->lamp_kitchen->SwitchOn(0)\n')
        with self.assertRaisesRegex(omplib.OmpError, 'container System'):
            ompedit.rename_object(p, 'lamp_kitchen', 'lamp_main')
        self.assertIn('<name>lamp_kitchen</name>', omplib.read_model(p))


class ScriptRenameReviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.p = fixture.project_copy(self.tmp)

    def test_plain_lua_reference_on_same_controller_is_refused(self):
        for src in ('onInit()\n', 'local ok = pcall(DIM0001.add_event, DIM0001, 0, onInit)\n'):
            _set_script(self.p, 'CLU221000001', 'onInit', src)
            with self.assertRaisesRegex(omplib.OmpError, 'plain Lua'):
                ompedit.rename_script(self.p, 'CLU221000001', 'onInit', 'onStart')

    def test_name_in_comment_string_or_other_controller_is_allowed(self):
        _set_script(self.p, 'CLU221000001', 'onInit', '-- onInit()\nlocal FN = "onInit"\nx.onInit = 1\n')
        _set_script(self.p, 'Gate1', 'restIn', 'local onInit = 1\n')
        ompedit.rename_script(self.p, 'CLU221000001', 'onInit', 'onStart')

    def test_case_only_rename_is_allowed(self):
        changed = ompedit.rename_script(self.p, 'Gate1', 'restIn', 'RestIn')
        self.assertEqual(changed, [])
        self.assertEqual(sorted(os.listdir(os.path.join(self.p, 'scripts', 'Gate1'))), ['RestIn.lua', 'RestIn.lua.vd'])
        self.assertEqual(omplib.script_names(omplib.read_model(self.p), 'Gate1'), ['RestIn'])

    def test_moves_match_only_the_script_files(self):
        moves = omp.folder_moves([{'kind': 'script', 'controller': 'A', 'old': 'x', 'new': 'y'}])
        self.assertEqual(omplib._moved('scripts/A/x.lua.bak', moves), 'scripts/A/x.lua.bak')
        self.assertEqual(omplib._moved('scripts/A/x.lua', moves), 'scripts/A/y.lua')
        self.assertEqual(omplib._moved('scripts/A/x.lua.vd', moves), 'scripts/A/y.lua.vd')
        self.assertEqual(omplib._moved('scripts/A/z.lua', {'scripts/A/': 'scripts/B/'}), 'scripts/B/z.lua')

    def test_script_named_like_an_object_of_another_controller(self):
        path = os.path.join(self.p, 'system.xml')
        fixture.write_exact(path, fixture.read_exact(path).replace('<name>listener_in</name>', '<name>onInit</name>'))
        _set_script(self.p, 'Gate1', 'restIn', 'local body = Gate1->onInit->RequestBody\n')
        base = fixture.make_omp(self.p, os.path.join(self.tmp, 'base-1.0.0.omp'))
        manifest = os.path.join(self.tmp, 'manifest.json')
        Path(manifest).write_text(
            '{"base": "base-1.0.0.omp", "output": "out-1.0.1.omp", "version": "1.0.1",'
            ' "renames": [{"kind": "script", "controller": "CLU221000001", "old": "onInit", "new": "onStart"}]}',
            encoding='utf-8')
        self.assertEqual(omp.main(['omp', 'build', manifest, '--no-transpile']), 0)
        out = os.path.join(self.tmp, 'out-1.0.1-draft.omp')
        self.assertEqual(omp.main(['omp', 'diff', base, out, '--manifest', manifest]), 0)


if __name__ == '__main__':
    unittest.main()


def _with_interface(p, entries):
    """Writes a myGrenton interface file nodes/1/data.json holding the given widget entries to the project copy p."""
    import json
    os.makedirs(os.path.join(p, 'nodes', '1'), exist_ok=True)
    text = json.dumps({'pages': [{'widgets': entries}]}, indent=4)
    fixture.write_exact(os.path.join(p, 'nodes', '1', 'data.json'), text.replace('\n', '\r\n'))


def _widget(feature, serial='CLU221000001'):
    """A bistable button entry that reads and writes user feature feature of the controller with technical name
    serial, as myGrenton stores it."""
    ref = {'cluId': serial, 'objectName': serial, 'index': feature}
    return {'type': 'BUTTON_BISTABLE', 'state': {**ref, 'callType': 'VARIABLE'},
            'actionOn': {**ref, 'type': 'ON', 'value': '1'}, 'actionOff': {**ref, 'type': 'OFF', 'value': '0'}}


class RenameFeatureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.p = fixture.project_copy(self.tmp)

    def test_renames_definition_scripts_tables_and_interfaces(self):
        _with_table_source(self.p)
        _set_script(self.p, 'Gate1', 'restIn',
                    'local t = CLU221000001->tempLiving\nCLU221000001->tempLiving = 1\n-- tempLiving stays here\n')
        _with_interface(self.p, [_widget('tempLiving')])
        files, nodes = ompedit.rename_feature(self.p, 'CLU221000001', 'tempLiving', 'temp_living')
        text = omplib.read_model(self.p)
        self.assertNotIn('<name>tempLiving</name>', text)
        self.assertIn('<name>temp_living</name>', text)
        self.assertIn('CLU221000001-&gt;temp_living-&gt;Value', text)
        self.assertEqual(files, ['scripts/Gate1/restIn.lua'])
        self.assertEqual(Path(self.p, 'scripts', 'Gate1', 'restIn.lua').read_text(encoding='utf-8'),
                         'local t = CLU221000001->temp_living\nCLU221000001->temp_living = 1\n'
                         '-- tempLiving stays here\n')
        self.assertEqual(nodes, ['nodes/1/data.json'])
        iface = fixture.read_exact(os.path.join(self.p, 'nodes', '1', 'data.json'))
        self.assertEqual(iface.count('"index": "temp_living"'), 3)
        self.assertNotIn('tempLiving', iface)
        self.assertIn('\r\n', iface)
        self.assertEqual(omplib.check_project(self.p), ([], []))

    def test_refuses_unknown_taken_or_bad_names(self):
        with self.assertRaisesRegex(omplib.OmpError, 'no user feature'):
            ompedit.rename_feature(self.p, 'CLU221000001', 'nothing', 'something')
        for bad in ('lamp_kitchen', 'onInit', 'with-dash', 'x' * 101):
            with self.assertRaises(omplib.OmpError):
                ompedit.rename_feature(self.p, 'CLU221000001', 'tempLiving', bad)
        self.assertIn('<name>tempLiving</name>', omplib.read_model(self.p))

    def test_case_only_rename_is_allowed(self):
        _with_table_source(self.p)
        ompedit.rename_feature(self.p, 'CLU221000001', 'tempLiving', 'TempLiving')
        self.assertIn('<name>TempLiving</name>', omplib.read_model(self.p))

    def test_use_by_string_or_longer_name_is_refused(self):
        for src, msg in (('local v = CLU221000001->getVar("tempLiving")\n', 'other than as'),
                         ('local v = CLU221000001->getVar([[tempLiving]])\n', 'other than as'),
                         ('local v = [[\ntempLiving\n]]\n', 'other than as'),
                         ('local v = CLU221000001->tempLivingRoom\n', 'longer name')):
            _set_script(self.p, 'Gate1', 'restIn', src)
            with self.assertRaisesRegex(omplib.OmpError, msg):
                ompedit.rename_feature(self.p, 'CLU221000001', 'tempLiving', 'temp_living')
        self.assertIn('<name>tempLiving</name>', omplib.read_model(self.p))

    def test_interface_of_another_controller_is_refused(self):
        _with_interface(self.p, [_widget('tempLiving', serial='CLU521000001')])
        with self.assertRaisesRegex(omplib.OmpError, 'nodes/1/data.json'):
            ompedit.rename_feature(self.p, 'CLU221000001', 'tempLiving', 'temp_living')
        self.assertIn('<name>tempLiving</name>', omplib.read_model(self.p))

    def test_summary_follows_feature_rename(self):
        s = {'controllers': {'A': {'scripts': [], 'features': [['f', 'NUMBER', '0', 'false'], ['g', 'STRING', '',
                                                                                                'false']]}},
             'objects': ['A'], 'name_counts': {'A': 1}, 'files': [], 'hashes': {},
             'events': {'x.OnInit': ['A->f=1', 'A->fx=2', 'B->f=3']}, 'properties': {'t.Source': 'A->f'}}
        r = ompedit.rename_summary(s, [{'kind': 'feature', 'controller': 'A', 'old': 'f', 'new': 'h'}])
        self.assertEqual(r['controllers']['A']['features'], [['g', 'STRING', '', 'false'], ['h', 'NUMBER', '0',
                                                                                              'false']])
        self.assertEqual(r['events'], {'x.OnInit': ['A->h=1', 'A->hx=2', 'B->f=3']})
        self.assertEqual(r['properties'], {'t.Source': 'A->h'})
        self.assertEqual(r['objects'], ['A'])

    def test_manifest_needs_controller_for_feature(self):
        manifest = os.path.join(self.tmp, 'manifest.json')
        Path(manifest).write_text('{"base": "b-1.0.0.omp", "output": "o-1.0.1.omp", "version": "1.0.1",'
                                  ' "renames": [{"kind": "feature", "old": "tempLiving", "new": "t"}]}',
                                  encoding='utf-8')
        with self.assertRaisesRegex(omplib.OmpError, 'feature rename needs controller'):
            omp.read_manifest(manifest)

    def test_build_and_diff_with_feature_rename(self):
        _set_script(self.p, 'Gate1', 'restIn', 'local t = CLU221000001->tempLiving\n')
        _with_table_source(self.p)
        _with_interface(self.p, [_widget('tempLiving')])
        base = fixture.make_omp(self.p, os.path.join(self.tmp, 'base-1.0.0.omp'))
        manifest = os.path.join(self.tmp, 'manifest.json')
        Path(manifest).write_text(
            '{"base": "base-1.0.0.omp", "output": "out-1.0.1.omp", "version": "1.0.1",'
            ' "renames": [{"kind": "feature", "controller": "CLU221000001", "old": "tempLiving",'
            ' "new": "temp_living"}, {"kind": "controller", "old": "CLU221000001", "new": "CLU_MAIN"}]}',
            encoding='utf-8')
        self.assertEqual(omp.main(['omp', 'build', manifest, '--no-transpile']), 0)
        out = os.path.join(self.tmp, 'out-1.0.1-draft.omp')
        with zipfile.ZipFile(out) as z:
            self.assertEqual(z.read('scripts/Gate1/restIn.lua'), b'local t = CLU_MAIN->temp_living\n')
            self.assertIn(b'"index": "temp_living"', z.read('nodes/1/data.json'))
            self.assertNotIn(b'tempLiving', z.read('system.xml'))
        self.assertEqual(omp.main(['omp', 'diff', base, out, '--manifest', manifest]), 0)

    def test_same_name_on_another_controller_is_allowed(self):
        _with_table_source(self.p)
        _set_script(self.p, 'Gate1', 'restIn', 'Gate1->tempLiving = 2\n')
        files, _nodes = ompedit.rename_feature(self.p, 'CLU221000001', 'tempLiving', 'temp_living')
        self.assertEqual(files, [])
        self.assertEqual(Path(self.p, 'scripts', 'Gate1', 'restIn.lua').read_text(encoding='utf-8'),
                         'Gate1->tempLiving = 2\n')

    def test_longer_name_in_a_comment_is_refused(self):
        _set_script(self.p, 'Gate1', 'restIn', '-- CLU221000001->tempLivingOld\n')
        with self.assertRaisesRegex(omplib.OmpError, 'longer name'):
            ompedit.rename_feature(self.p, 'CLU221000001', 'tempLiving', 'temp_living')

    def test_unreadable_interface_is_an_omp_error(self):
        os.makedirs(os.path.join(self.p, 'nodes', '1'))
        for data in (b'\xef\xbb\xbf{"index": "tempLiving"}', b'{"index": "tempLiving"', b'"tempLiving" \xff'):
            Path(self.p, 'nodes', '1', 'data.json').write_bytes(data)
            with self.assertRaisesRegex(omplib.OmpError, 'nodes/1/data.json'):
                ompedit.rename_feature(self.p, 'CLU221000001', 'tempLiving', 'temp_living')
