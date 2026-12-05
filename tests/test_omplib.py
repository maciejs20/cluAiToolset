"""Tests of tools/omplib.py on the synthetic fixture tests/fixtures/mini_project.
Run: python3 -I -m unittest discover -s tests -t ."""
import os
import re
import unittest
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from tests.support import fixture
import omplib


def _append(path, text):
    """Appends text to a file."""
    with open(path, 'a', encoding='utf-8') as f:
        f.write(text)


class ReadModelTest(unittest.TestCase):
    def test_controllers_kinds_from_hardware_type(self):
        text = omplib.read_model(fixture.FIXTURE)
        got = [(c['name'], c['name_on_clu'], c['kind']) for c in omplib.controllers(text)]
        self.assertEqual(got, [('CLU221000001', 'CLU221000001', 'clu'), ('Gate1', 'CLU521000001', 'gate')])

    def test_controller_identity_is_decimal_serial_and_ip(self):
        text = omplib.read_model(fixture.FIXTURE)
        self.assertEqual(omplib.controller_identity(text),
                         [('CLU221000001', '221000001', '192.0.2.10'), ('Gate1', '', '192.0.2.11')])

    def test_script_names_per_controller(self):
        text = omplib.read_model(fixture.FIXTURE)
        self.assertEqual(omplib.script_names(text, 'CLU221000001'), ['onInit'])
        self.assertEqual(omplib.script_names(text, 'Gate1'), ['restIn'])

    def test_unknown_controller_is_refused(self):
        text = omplib.read_model(fixture.FIXTURE)
        with self.assertRaisesRegex(omplib.OmpError, 'unknown controller X'):
            omplib.controller(text, 'X')

    def test_next_ids_are_above_every_id(self):
        text = omplib.read_model(fixture.FIXTURE)
        self.assertEqual(omplib.next_ids(text), (57, 111))

    def test_fixture_is_clean(self):
        self.assertEqual(omplib.check_project(fixture.FIXTURE), ([], []))


class AddScriptTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.p = fixture.project_copy(self.tmp)
        self.src = os.path.join(self.tmp, 'new.lua')
        Path(self.src).write_text('-- newScript\nlocal FN = "newScript"\n', encoding='utf-8')

    def test_adds_node_list_entry_and_files(self):
        oid = omplib.add_script(self.p, 'CLU221000001', 'newScript', self.src)
        text = omplib.read_model(self.p)
        self.assertEqual(oid, 111)
        self.assertEqual(omplib.script_names(text, 'CLU221000001'), ['onInit', 'newScript'])
        c = omplib.controller(text, 'CLU221000001')
        self.assertIn('<Script reference="59"/>', text[c['start']:c['end']])
        d = os.path.join(self.p, 'scripts', 'CLU221000001')
        self.assertEqual(Path(os.path.join(d, 'newScript.lua')).read_text(encoding='utf-8'),
                         '-- newScript\nlocal FN = "newScript"\n')
        self.assertEqual(Path(os.path.join(d, 'newScript.lua.vd')).read_bytes(), b'VD-EMPTY-DIAGRAM')
        self.assertEqual(omplib.check_project(self.p), ([], []))

    def test_script_with_parameters(self):
        omplib.add_script(self.p, 'Gate1', 'withArgs', self.src,
                          [{'name': 'room', 'type': 'STRING', 'default': 'salon'}, {'name': 'level', 'type': 'NUMBER'}])
        text = omplib.read_model(self.p)
        params = re.findall(r'<ScriptParameter id="\d+">\s*<name>(\w+)</name>.*?<defaultValue>([^<]*)</defaultValue>'
                            r'.*?<paramType>(\w+)</paramType>', text, re.S)
        self.assertEqual(params, [('room', 'salon', 'STRING'), ('level', '0', 'NUMBER')])
        self.assertEqual(omplib.check_project(self.p), ([], []))

    def test_xstream_ids_stay_unique(self):
        omplib.add_script(self.p, 'CLU221000001', 'a1', self.src)
        omplib.add_script(self.p, 'CLU221000001', 'a2', self.src, [{'name': 'x'}])
        ids = re.findall(r' id="(\d+)"', omplib.read_model(self.p))
        self.assertEqual(len(ids), len(set(ids)))

    def test_refuses_reserved_bad_and_duplicate_names(self):
        for bad in ('setVar', '1abc', 'with-dash', 'zażółć', '___'):
            with self.assertRaises(omplib.OmpError, msg=bad):
                omplib.add_script(self.p, 'CLU221000001', bad, self.src)
        with self.assertRaisesRegex(omplib.OmpError, 'already used'):
            omplib.add_script(self.p, 'CLU221000001', 'lamp_kitchen', self.src)

    def test_parameter_rules(self):
        with self.assertRaisesRegex(omplib.OmpError, 'parameter x given twice'):
            omplib.add_script(self.p, 'CLU221000001', 'p1', self.src, [{'name': 'x'}, {'name': 'x'}])
        for bad in ('tempLiving', 'Hour'):
            with self.assertRaisesRegex(omplib.OmpError, f'parameter {bad} has the name of a feature', msg=bad):
                omplib.add_script(self.p, 'CLU221000001', 'p2', self.src, [{'name': bad}])
        omplib.add_script(self.p, 'CLU221000001', 'p3', self.src, [{'name': 'x'}, {'name': 'X'}, {'name': 'hour'}])

    def test_script_name_of_builtin_feature_or_method_is_refused(self):
        for bad in ('localTime', 'setdatetime'):
            with self.assertRaisesRegex(omplib.OmpError, 'feature or method name of CLU221000001', msg=bad):
                omplib.add_script(self.p, 'CLU221000001', bad, self.src)

    def test_refuses_unknown_parameter_type(self):
        with self.assertRaisesRegex(omplib.OmpError, 'parameter type BOOLEAN'):
            omplib.add_script(self.p, 'CLU221000001', 'x1', self.src, [{'name': 'b', 'type': 'BOOLEAN'}])


class AddFeatureTest(unittest.TestCase):
    def setUp(self):
        self.p = fixture.project_copy(fixture.tempdir(self))

    def test_adds_to_existing_list(self):
        omplib.add_feature(self.p, 'CLU221000001', 'tempHall', 'NUMBER', '0', persist=True)
        s = omplib.summarize(self.p)['controllers']['CLU221000001']['features']
        self.assertEqual(s, [['tempHall', 'NUMBER', '0', 'true'], ['tempLiving', 'NUMBER', '0', 'false']])

    def test_expands_self_closing_list(self):
        omplib.add_feature(self.p, 'Gate1', 'lastText', 'STRING', '')
        text = omplib.read_model(self.p)
        ET.fromstring(text)
        self.assertNotIn('<definedFeaturesList id="44"/>', text)
        s = omplib.summarize(self.p)['controllers']['Gate1']['features']
        self.assertEqual(s, [['lastText', 'STRING', '', 'false']])

    def test_refuses_unknown_type_and_duplicates(self):
        with self.assertRaisesRegex(omplib.OmpError, 'not supported'):
            omplib.add_feature(self.p, 'Gate1', 'flag', 'TABLE', '')
        with self.assertRaisesRegex(omplib.OmpError, 'already used on CLU221000001'):
            omplib.add_feature(self.p, 'CLU221000001', 'TempLiving')

    def test_boolean_and_other_types(self):
        omplib.add_feature(self.p, 'Gate1', 'flag', 'BOOLEAN', 'false')
        omplib.add_feature(self.p, 'Gate1', 'blob', 'OTHER', 'x')
        self.assertEqual(omplib.summarize(self.p)['controllers']['Gate1']['features'],
                         [['blob', 'OTHER', 'x', 'false'], ['flag', 'BOOLEAN', 'false', 'false']])

    def test_initial_values_follow_om_rules(self):
        for ftype, value in (('NUMBER', ''), ('NUMBER', '1e3'), ('NUMBER', ' 1'), ('NUMBER', '-'), ('NUMBER', '1..2'),
                             ('BOOLEAN', 'True'), ('BOOLEAN', '1')):
            with self.assertRaisesRegex(omplib.OmpError, 'initial value', msg=(ftype, value)):
                omplib.add_feature(self.p, 'CLU221000001', 'f1', ftype, value)
        for i, value in enumerate(('0', '-1.5', '21.', '.5')):
            omplib.add_feature(self.p, 'CLU221000001', f'n{i}', 'NUMBER', value)

    def test_persistent_string_limit(self):
        omplib.add_feature(self.p, 'CLU221000001', 'atLimit', 'STRING', 'x' * 1000, persist=True)
        omplib.add_feature(self.p, 'CLU221000001', 'longPlain', 'STRING', 'x' * 1001)
        with self.assertRaisesRegex(omplib.OmpError, 'at most 1000 characters'):
            omplib.add_feature(self.p, 'CLU221000001', 'tooLong', 'STRING', 'x' * 1001, persist=True)

    def test_persist_refused_for_other_type(self):
        with self.assertRaisesRegex(omplib.OmpError, 'does not persist features of type OTHER'):
            omplib.add_feature(self.p, 'CLU221000001', 'blob', 'OTHER', 'x', persist=True)

    def test_persist_only_on_clu_zwave_with_interface_1ff(self):
        with self.assertRaisesRegex(omplib.OmpError, 'Gate1 has no persistent features'):
            omplib.add_feature(self.p, 'Gate1', 'kept', 'NUMBER', '0', persist=True)
        text = fixture.read_exact(Path(self.p, 'system.xml'))
        fixture.write_exact(Path(self.p, 'system.xml'), text.replace('00000203', '000001fe'))
        with self.assertRaisesRegex(omplib.OmpError, 'CLU221000001 has no persistent features'):
            omplib.add_feature(self.p, 'CLU221000001', 'kept', 'NUMBER', '0', persist=True)
        fixture.write_exact(Path(self.p, 'system.xml'), text.replace('00000203', '000001ff'))
        omplib.add_feature(self.p, 'CLU221000001', 'kept', 'NUMBER', '0', persist=True)

    def test_persistence_supported(self):
        for hw, fw, want in (('00000013', '000001ff', True), ('00000013', '00000203', True),
                             ('00000013', '000001f6', False), ('00000012', '00000578', False),
                             ('00000023', '0000044c', False), ('00000013', '', False)):
            self.assertEqual(omplib.persistence_supported({'hw_type': hw, 'fw': fw}), want, (hw, fw))

    def test_feature_name_length_limit(self):
        omplib.add_feature(self.p, 'CLU221000001', 'a' * 100)
        with self.assertRaisesRegex(omplib.OmpError, 'longer than 100'):
            omplib.add_feature(self.p, 'CLU221000001', 'b' * 101)

    def test_feature_name_of_builtin_feature_or_parameter_is_refused(self):
        with self.assertRaisesRegex(omplib.OmpError, 'already used on CLU221000001'):
            omplib.add_feature(self.p, 'CLU221000001', 'localtime')
        src = os.path.join(self.p, 'scripts', 'Gate1', 'restIn.lua')
        omplib.add_script(self.p, 'CLU221000001', 'withArg', src, [{'name': 'room', 'type': 'STRING'}])
        with self.assertRaisesRegex(omplib.OmpError, 'already used on CLU221000001'):
            omplib.add_feature(self.p, 'CLU221000001', 'Room')
        omplib.add_feature(self.p, 'Gate1', 'room')

    def test_same_feature_name_on_another_controller_is_allowed(self):
        omplib.add_feature(self.p, 'Gate1', 'tempLiving', 'NUMBER', '0')
        s = omplib.summarize(self.p)['controllers']
        self.assertEqual(s['Gate1']['features'], [['tempLiving', 'NUMBER', '0', 'false']])
        self.assertEqual(s['CLU221000001']['features'], [['tempLiving', 'NUMBER', '0', 'false']])
        with self.assertRaisesRegex(omplib.OmpError, 'already used on Gate1'):
            omplib.add_feature(self.p, 'Gate1', 'templiving')

    def test_feature_name_of_object_or_script_elsewhere_is_refused(self):
        for ctrl, bad in (('Gate1', 'lamp_kitchen'), ('Gate1', 'thermo_living'), ('CLU221000001', 'listener_in'),
                          ('CLU221000001', 'restIn')):
            with self.assertRaisesRegex(omplib.OmpError, 'already used', msg=bad):
                omplib.add_feature(self.p, ctrl, bad)

    def test_script_name_of_a_feature_on_another_controller_is_refused(self):
        with self.assertRaisesRegex(omplib.OmpError, 'already used'):
            omplib.add_script(self.p, 'Gate1', 'tempLiving', os.path.join(self.p, 'scripts', 'Gate1', 'restIn.lua'))


class SetPropertyTest(unittest.TestCase):
    def setUp(self):
        self.p = fixture.project_copy(fixture.tempdir(self))

    def test_changes_exactly_one_value(self):
        omplib.set_property(self.p, 'thermo_living', 'Source', 'CLU221000001->tempLiving->Value',
                            'CLU221000001->tempHall->Value')
        props = omplib.summarize(self.p)['properties']
        self.assertEqual(props, {'thermo_living.Source': 'CLU221000001->tempHall->Value',
                                 'thermo_living.PointValue': '20.0', 'win_hall.Timeout': '900'})
        self.assertIn('CLU221000001-&gt;tempHall-&gt;Value', omplib.read_model(self.p))

    def test_property_of_object_nested_in_another_definition(self):
        # win_hall is defined inside the controller definition, which sits inside lamp_kitchen's definition
        omplib.set_property(self.p, 'win_hall', 'Timeout', '900', '1')
        props = omplib.summarize(self.p)['properties']
        self.assertEqual(props['win_hall.Timeout'], '1')
        self.assertNotIn('lamp_kitchen.Timeout', props)
        with self.assertRaisesRegex(omplib.OmpError, '0 matches'):
            omplib.set_property(self.p, 'lamp_kitchen', 'Timeout', '1', '2')

    def test_wrong_old_value_or_object_is_refused(self):
        with self.assertRaisesRegex(omplib.OmpError, '0 matches'):
            omplib.set_property(self.p, 'thermo_living', 'Source', 'X->y->Value', 'Z')
        with self.assertRaisesRegex(omplib.OmpError, '0 matches'):
            omplib.set_property(self.p, 'lamp_kitchen', 'Source', 'CLU221000001->tempLiving->Value', 'Z')


class EditSpanTest(unittest.TestCase):
    OLD = 'a\nb\nc\nd\n'

    def test_change_inside_edit_passes(self):
        omplib.check_edit_spans(self.OLD, 'a\nB\nc\nd\n', [(2, 3, 2, 3)])

    def test_change_outside_edit_fails_and_names_the_line(self):
        with self.assertRaisesRegex(omplib.OmpError, r"outside the parts it reports \(2 changed lines\): \['d', 'D'\]"):
            omplib.check_edit_spans(self.OLD, 'a\nB\nc\nD\n', [(2, 3, 2, 3)])

    def test_insertion_must_be_covered_completely(self):
        omplib.check_edit_spans(self.OLD, 'a\nb\nx\ny\nc\nd\n', [(4, 4, 4, 8)])
        with self.assertRaises(omplib.OmpError):
            omplib.check_edit_spans(self.OLD, 'a\nb\nx\ny\nc\nd\n', [(4, 4, 4, 6)])

    def test_deletion_must_be_reported(self):
        omplib.check_edit_spans(self.OLD, 'a\nc\nd\n', [(2, 4, 2, 2)])
        with self.assertRaises(omplib.OmpError):
            omplib.check_edit_spans(self.OLD, 'a\nc\nd\n', [(0, 1, 0, 1)])

    def test_edits_in_two_places(self):
        omplib.check_edit_spans(self.OLD, 'A\nb\nc\nD\n', [(0, 1, 0, 1), (6, 7, 6, 7)])

    def test_write_model_refuses_unreported_change_and_keeps_file(self):
        p = fixture.project_copy(fixture.tempdir(self))
        text = omplib.read_model(p)
        with self.assertRaisesRegex(omplib.OmpError, '192.0.2.77'):
            omplib.write_model(p, text.replace('192.0.2.10', '192.0.2.77'), [(0, 1, 0, 1)])
        self.assertEqual(omplib.read_model(p), text)

    def test_every_edit_function_passes_its_own_check(self):
        p = fixture.project_copy(fixture.tempdir(self))
        src = os.path.join(p, 'new.lua')
        Path(src).write_text('-- n\n', encoding='utf-8')
        omplib.add_feature(p, 'Gate1', 'featX')
        omplib.add_script(p, 'Gate1', 'scrX', src, [{'name': 'p1'}])
        omplib.mark_dirty(p, 'Gate1')
        omplib.set_event_commands(p, 'lamp_kitchen', 'OnSwitchOn', [])
        self.assertEqual(omplib.check_project(p, lint=False)[0], [])


class SendFlagTest(unittest.TestCase):
    def setUp(self):
        self.p = fixture.project_copy(fixture.tempdir(self))
        path = Path(self.p, 'system.xml')
        text = fixture.read_exact(path).replace('<isDirty>true</isDirty>', '<isDirty>false</isDirty>')
        fixture.write_exact(path, text)

    def test_mark_dirty_sets_only_the_controller_node(self):
        omplib.mark_dirty(self.p, 'Gate1')
        self.assertEqual((omplib.is_dirty(self.p, 'Gate1'), omplib.is_dirty(self.p, 'CLU221000001')), (True, False))
        self.assertEqual(omplib.read_model(self.p).count('<isDirty>true</isDirty>'), 1)

    def test_summary_diff_reports_the_flag(self):
        old = omplib.summarize(self.p)
        omplib.mark_dirty(self.p, 'CLU221000001')
        d = omplib.diff_summaries(old, omplib.summarize(self.p))
        self.assertEqual(d['changed'], ['controller CLU221000001 send flag: false -> true', 'content system.xml'])

    def test_object_controller(self):
        self.assertEqual(omplib.object_controller(self.p, 'thermo_living'), 'CLU221000001')
        with self.assertRaisesRegex(omplib.OmpError, 'not found'):
            omplib.object_controller(self.p, 'ghost')


class EventCommandsTest(unittest.TestCase):
    def setUp(self):
        self.p = fixture.project_copy(fixture.tempdir(self))

    def test_replace_existing_commands(self):
        two = ['CLU221000001->onInit()', 'CLU221000001->onInit()']
        omplib.set_event_commands(self.p, 'lamp_kitchen', 'OnSwitchOn', two)
        ev = omplib.summarize(self.p)['events']
        self.assertEqual(ev, {'lamp_kitchen.OnSwitchOn': ['CLU221000001->onInit()', 'CLU221000001->onInit()']})
        self.assertEqual(omplib.check_project(self.p), ([], []))

    def test_remove_all_commands(self):
        omplib.set_event_commands(self.p, 'lamp_kitchen', 'OnSwitchOn', [])
        self.assertEqual(omplib.summarize(self.p)['events'], {})

    def test_controller_event(self):
        before = omplib.summarize(self.p)['events']
        omplib.set_event_commands(self.p, 'CLU221000001', 'OnBusVoltageChange', ['CLU221000001->onInit()'])
        self.assertEqual(omplib.summarize(self.p)['events'],
                         {**before, 'CLU221000001.OnBusVoltageChange': ['CLU221000001->onInit()']})
        self.assertEqual(omplib.object_controller(self.p, 'CLU221000001'), 'CLU221000001')

    def test_quotes_are_escaped(self):
        omplib.set_event_commands(self.p, 'lamp_kitchen', 'OnSwitchOn', ['CLU221000001->onInit("a")'])
        self.assertIn('CLU221000001-&gt;onInit(&quot;a&quot;)', omplib.read_model(self.p))
        self.assertEqual(omplib.summarize(self.p)['events']['lamp_kitchen.OnSwitchOn'], ['CLU221000001->onInit("a")'])

    def test_limits_and_unknown_event(self):
        with self.assertRaisesRegex(omplib.OmpError, 'allows 4'):
            omplib.set_event_commands(self.p, 'lamp_kitchen', 'OnSwitchOn', ['CLU221000001->onInit()'] * 5)
        with self.assertRaisesRegex(omplib.OmpError, 'no event OnFoo'):
            omplib.set_event_commands(self.p, 'lamp_kitchen', 'OnFoo', [])


class CheckProjectTest(unittest.TestCase):
    def setUp(self):
        self.p = fixture.project_copy(fixture.tempdir(self))

    def edit(self, old, new):
        path = os.path.join(self.p, 'system.xml')
        text = fixture.read_exact(Path(path))
        self.assertIn(old, text)
        fixture.write_exact(Path(path), text.replace(old, new, 1))

    def test_unknown_script_in_event(self):
        self.edit('CLU221000001-&gt;onInit()', 'CLU221000001-&gt;missingScript()')
        errors, _ = omplib.check_project(self.p)
        self.assertEqual(errors, ['event command: call to unknown script CLU221000001->missingScript()'])

    def test_unknown_object_in_script(self):
        _append(os.path.join(self.p, 'scripts', 'CLU221000001', 'onInit.lua'), 
            'CLU221000001->ghost->SwitchOn(0)\n')
        errors, _ = omplib.check_project(self.p)
        self.assertEqual(errors, ['CLU221000001/onInit.lua:5: unknown object CLU221000001->ghost'])

    def test_missing_script_file(self):
        os.remove(os.path.join(self.p, 'scripts', 'Gate1', 'restIn.lua'))
        errors, _ = omplib.check_project(self.p)
        self.assertEqual(errors, ['Gate1/restIn: script node without scripts/Gate1/restIn.lua'])

    def test_dangling_reference_and_duplicate_id(self):
        self.edit('<Script reference="38"/>', '<Script reference="999"/>')
        self.edit('<children id="41"/>', '<children id="40"/>')
        errors, _ = omplib.check_project(self.p)
        self.assertIn('reference to missing XStream id 999', errors)
        self.assertIn('duplicate XStream id 40', errors)
        self.assertNotIn('Gate1/restIn: script not in the controller scripts list', ' '.join(errors))

    def test_script_missing_from_scripts_list_is_warning(self):
        self.edit('<Script reference="38"/>', '')
        errors, warns = omplib.check_project(self.p)
        self.assertEqual(errors, [])
        self.assertIn('Gate1/restIn: script not in the controller scripts list (Object Manager adds it when it opens '
                      'the project)', warns)

    def test_builtin_method_is_warning_and_foreign_script_is_error(self):
        with open(os.path.join(self.p, 'scripts', 'CLU221000001', 'onInit.lua'), 'a', encoding='utf-8') as f:
            f.write('CLU221000001->SetDateTime(1)\nCLU221000001->restIn()\n')
        errors, warns = omplib.check_project(self.p)
        self.assertEqual(errors, ['CLU221000001/onInit.lua:6: script restIn is on Gate1, not on CLU221000001'])
        self.assertIn('CLU221000001/onInit.lua:5: CLU221000001->SetDateTime() taken as a built-in method of the '
                      'controller (not checked)', warns)

    def test_file_without_node_is_warning(self):
        Path(os.path.join(self.p, 'scripts', 'Gate1', 'orphan.lua')).write_text('-- orphan\n', encoding='utf-8')
        errors, warns = omplib.check_project(self.p)
        self.assertEqual(errors, [])
        self.assertIn('Gate1/orphan.lua: file without script node (OM ignores it)', warns)

    def test_lint_errors_are_project_errors(self):
        _append(os.path.join(self.p, 'scripts', 'CLU221000001', 'onInit.lua'), '-- see A->b\n')
        errors, _ = omplib.check_project(self.p)
        import oml_lint
        self.assertEqual(errors, ['CLU221000001/onInit.lua:5: ' + oml_lint.ARROW_IN_COMMENT])

    def test_event_with_more_than_four_commands_is_warning(self):
        omplib.set_event_commands(self.p, 'lamp_kitchen', 'OnSwitchOn', ['CLU221000001->onInit()'] * 4)
        self.assertEqual(omplib.check_project(self.p), ([], []))
        self.edit('<string>CLU221000001-&gt;onInit()</string>',
                  '<string>CLU221000001-&gt;onInit()</string>\n<string>CLU221000001-&gt;onInit()</string>')
        errors, warns = omplib.check_project(self.p)
        self.assertEqual(errors, [])
        self.assertEqual(warns, ['lamp_kitchen.OnSwitchOn: 5 commands, the Object Manager editor allows 4; move the '
                                 'commands into a script'])


class PackDiffTest(unittest.TestCase):
    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.base = fixture.make_omp(fixture.FIXTURE, os.path.join(self.tmp, 'base.omp'))
        self.work = os.path.join(self.tmp, 'work')
        omplib.unpack(self.base, self.work)

    def test_unchanged_round_trip_keeps_entries_and_order(self):
        out = os.path.join(self.tmp, 'out.omp')
        res = omplib.pack(self.base, self.work, out)
        self.assertEqual(res, {'changed': [], 'added': [], 'removed': []})
        names = lambda p: [i.filename for i in zipfile.ZipFile(p).infolist()]  # noqa: E731
        self.assertEqual(names(out), names(self.base))

    def test_pack_reports_changed_added_removed(self):
        # removal is allowed only explicitly
        _append(os.path.join(self.work, 'scripts', 'Gate1', 'restIn.lua'), '-- x\n')
        Path(os.path.join(self.work, 'scripts', 'Gate1', 'new.lua')).write_text('-- new\n', encoding='utf-8')
        os.remove(os.path.join(self.work, 'system-gm.json'))
        res = omplib.pack(self.base, self.work, os.path.join(self.tmp, 'out.omp'), allow_remove=True)
        self.assertEqual(res, {'changed': ['scripts/Gate1/restIn.lua'], 'added': ['scripts/Gate1/new.lua'],
                               'removed': ['system-gm.json']})

    def test_pack_refuses_overwrite(self):
        with self.assertRaisesRegex(omplib.OmpError, 'refusing to overwrite'):
            omplib.pack(self.base, self.work, self.base)

    def test_unpack_refuses_non_empty_and_unsafe_paths(self):
        with self.assertRaisesRegex(omplib.OmpError, 'not empty'):
            omplib.unpack(self.base, self.work)
        evil = os.path.join(self.tmp, 'evil.omp')
        with zipfile.ZipFile(evil, 'w') as z:
            z.writestr('../escape.txt', b'x')
        with self.assertRaisesRegex(omplib.OmpError, 'unsafe path'):
            omplib.unpack(evil, os.path.join(self.tmp, 'e'))

    def test_diff_reports_lost_script_feature_and_property_change(self):
        old = omplib.summarize(self.work)
        new_dir = fixture.project_copy(os.path.join(self.tmp, 'n'))
        path = os.path.join(new_dir, 'system.xml')
        text = fixture.read_exact(Path(path))
        text = re.sub(r'<DefinedFeature id="23">.*?</DefinedFeature>\s*', '', text, flags=re.S)
        text = text.replace('<initValue>20.0</initValue>', '<initValue>21.0</initValue>')
        fixture.write_exact(Path(path), text)
        d = omplib.diff_summaries(old, omplib.summarize(new_dir))
        self.assertEqual(d['removed'], ['CLU221000001 feature tempLiving'])
        self.assertEqual(d['changed'], ['content system.xml', 'property thermo_living.PointValue: 20.0 -> 21.0'])


if __name__ == '__main__':
    unittest.main()


class ReviewFixesTest(unittest.TestCase):
    """Regression tests for the review findings of 2026-11-30 (names, atomic pack, line ends, send flag)."""

    def setUp(self):
        self.tmp = fixture.tempdir(self)
        self.p = fixture.project_copy(self.tmp)
        self.src = os.path.join(self.tmp, 'x.lua')
        Path(self.src).write_text('-- x\n', encoding='utf-8')

    def test_names_colliding_with_technical_names_or_globals_are_refused(self):
        for bad in ('DOU1234', 'dou1234', 'CLU521000001', 'THE1000', 't', 'assert', 'Print', 'LOAD', 'TEMPLIVING',
                    'Scripts'):
            with self.assertRaises(omplib.OmpError, msg=bad):
                omplib.add_feature(self.p, 'CLU221000001', bad)

    def test_script_differing_only_in_case_is_refused(self):
        with self.assertRaisesRegex(omplib.OmpError, 'already used'):
            omplib.add_script(self.p, 'Gate1', 'RESTIN', self.src)
        self.assertEqual(Path(self.p, 'scripts', 'Gate1', 'restIn.lua').read_text(encoding='utf-8')[:9], '-- restIn')

    def test_failed_pack_leaves_no_package(self):
        base = fixture.make_omp(fixture.FIXTURE, os.path.join(self.tmp, 'base.omp'))
        out = os.path.join(self.tmp, 'out.omp')
        with self.assertRaisesRegex(omplib.OmpError, 'no system.xml'):
            omplib.pack(base, os.path.join(self.tmp, 'missing'), out)
        work = os.path.join(self.tmp, 'w')
        omplib.unpack(base, work)
        os.remove(os.path.join(work, 'system-gm.json'))
        with self.assertRaisesRegex(omplib.OmpError, 'would drop entries'):
            omplib.pack(base, work, out)
        self.assertEqual([f for f in os.listdir(self.tmp) if f.startswith('out.omp')], [])

    def test_crlf_and_bom_are_kept(self):
        path = os.path.join(self.p, 'system.xml')
        raw = Path(path).read_bytes().replace(b'\n', b'\r\n')
        Path(path).write_bytes(b'\xef\xbb\xbf' + raw)
        omplib.add_feature(self.p, 'CLU221000001', 'tempHall')
        data = Path(path).read_bytes()
        self.assertTrue(data.startswith(b'\xef\xbb\xbf'))
        self.assertEqual(data.count(b'\n'), data.count(b'\r\n'))
        self.assertIn(b'tempHall', data)

    def test_send_flag_of_controller_without_script_folder(self):
        path = os.path.join(self.p, 'system.xml')
        text = fixture.read_exact(Path(path))
        start = text.index('              <TreeObject id="34">')
        end = text.index('              <TreeObject id="40">')
        fixture.write_exact(Path(path), text[:start] + text[end:])
        omplib.mark_dirty(self.p, 'Gate1')
        self.assertTrue(omplib.is_dirty(self.p, 'Gate1'))
