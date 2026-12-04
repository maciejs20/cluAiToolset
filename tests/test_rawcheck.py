"""Tests of tools/rawcheck.py and tools/interfaces.py on the mini project fixture (synthetic system-gm.json).
Run: python3 -I -m unittest discover -s tests -t ."""
import json
import os
import unittest
from pathlib import Path

from tests.support import fixture
import interfaces
import rawcheck

HEADER = '-- autoOff\n-- RAW-ALLOWED: op. 2026-11-30 dynamic light scan\n'


class InterfacesTest(unittest.TestCase):
    def test_load_reads_indexes_per_kind(self):
        ctrls = interfaces.load(fixture.FIXTURE)
        clu = interfaces.controller(ctrls, 'CLU221000001')
        dim = [o for o in clu['objects'] if o['tech'] == 'DIM1000'][0]
        self.assertEqual(dim['type'], 'DIMM')
        self.assertEqual(dim['indexes'], {'get': {0: 'Value', 3: 'MaxValue'}, 'set': {0: 'Value', 3: 'MaxValue'},
                                          'execute': {0: 'HoldValue', 1: 'Switch', 2: 'SwitchOn', 3: 'SwitchOff'},
                                          'add_event': {0: 'OnValueChange'}})
        self.assertEqual(clu['builtin_features'], ['Uptime', 'LocalTime', 'Hour'])
        self.assertEqual(clu['indexes']['set'], {})

    def test_read_only_feature_is_not_settable(self):
        clu = interfaces.controller(interfaces.load(fixture.FIXTURE), 'CLU221000001')
        dout = [o for o in clu['objects'] if o['tech'] == 'DOU1234'][0]
        self.assertEqual((dout['indexes']['get'].get(1), dout['indexes']['set'].get(1)), ('Load', None))

    def test_technical_name_wins_over_stale_name(self):
        ctrls = [{'name': 'A', 'tech': 'CLU1'}, {'name': 'B', 'tech': 'CLU2'}]
        self.assertEqual(interfaces.controller(ctrls, 'A', 'CLU2')['tech'], 'CLU2')
        self.assertEqual(interfaces.controller(ctrls, 'A', 'CLU9')['tech'], 'CLU1')
        self.assertEqual(interfaces.controller(ctrls, 'A')['tech'], 'CLU1')

    def test_missing_or_keyless_file_gives_none(self):
        d = fixture.tempdir(self)
        self.assertIsNone(interfaces.load(d))
        Path(d, 'system-gm.json').write_text('{"note": "x"}', encoding='utf-8')
        self.assertIsNone(interfaces.load(d))
        self.assertIsNone(interfaces.controller(None, 'x'))

    def test_project_key_is_not_returned(self):
        d = fixture.tempdir(self)
        data = json.loads(Path(fixture.FIXTURE, 'system-gm.json').read_text(encoding='utf-8'))
        data['projectKey'] = 'SECRET-KEY-VALUE'
        Path(d, 'system-gm.json').write_text(json.dumps(data), encoding='utf-8')
        self.assertNotIn('SECRET-KEY-VALUE', repr(interfaces.load(d)))


class RawCheckTest(unittest.TestCase):
    def setUp(self):
        self.p = fixture.project_copy(fixture.tempdir(self))

    def script(self, body, header=HEADER, clu='CLU221000001'):
        Path(self.p, 'scripts', clu, 'onInit.lua').write_text(header + body, encoding='utf-8')
        return rawcheck.check(self.p)

    def test_no_raw_allowed_script_nothing_to_check(self):
        self.assertEqual(self.script('local v = DIM1000:get(0)\n', header='-- onInit\n'), ([], [], []))

    def test_static_calls_resolve_to_interface_names(self):
        body = ('local VALUE_IDX = 0 -- Value\nlocal v = DIM1000:get(VALUE_IDX)\nDIM1000:execute(3, 0, 500)\n'
                'local ok = pcall(DOU1234.execute, DOU1234, 2, 0)\nrawget(_G, "DIM1000"):set(3, 1)\n'
                'DIM1000:add_event(0, onChange)\n')
        self.assertEqual(self.script(body), ([], [], [
            'CLU221000001/onInit.lua:4 get(VALUE_IDX) on DIM1000 (DIMM) = Value',
            'CLU221000001/onInit.lua:5 execute(3) on DIM1000 (DIMM) = SwitchOff',
            'CLU221000001/onInit.lua:6 execute(2) on DOU1234 (DOUT) = SwitchOff',
            'CLU221000001/onInit.lua:7 set(3) on DIM1000 (DIMM) = MaxValue',
            'CLU221000001/onInit.lua:8 add_event(0) on DIM1000 (DIMM) = OnValueChange']))

    def test_index_missing_from_interface_is_error(self):
        errors, _w, _o = self.script('DOU1234:execute(3, 0)\nlocal ok = pcall(DOU1234.set, DOU1234, 1, 0)\n')
        self.assertEqual(errors, [
            'CLU221000001/onInit.lua:3 execute(3): DOU1234 (DOUT) has no execute index 3 in its interface',
            'CLU221000001/onInit.lua:4 set(1): DOU1234 (DOUT) has no set index 1 in its interface'])

    def test_remote_call_form_on_a_controller_is_accepted(self):
        _e, _w, oks = self.script('CLU521000001:execute(0, "x")\n')
        self.assertEqual(oks, ['CLU221000001/onInit.lua:3 execute(0) on CLU521000001: remote call form'])

    def test_dynamic_object_lists_meanings_on_named_classes(self):
        body = ('-- lights: DIMM and DOUT objects\nlocal WL = { DOU1234 = true }\n'
                'local function off(obj)\n  local ok = pcall(obj.execute, obj, 3, 0)\nend\n')
        errors, warns, _o = self.script(body)
        self.assertEqual(errors, [])
        self.assertEqual(warns, ['CLU221000001/onInit.lua:6 execute(3) on a run-time object obj: classes named in '
                                 'the script: DIMM execute 3=SwitchOff, DOUT execute 3=undefined'])

    def test_alias_of_a_raw_method_is_followed(self):
        body = 'local add = obj.add_event\nlocal ok = pcall(add, obj, 0, onChange)\n'
        _e, warns, _o = self.script(body)
        self.assertEqual(warns, ['CLU221000001/onInit.lua:4 add_event(0) on a run-time object obj: classes named in '
                                 'the script: none'])

    def test_index_not_static_is_warning(self):
        _e, warns, _o = self.script('local v = DIM1000:get(idx)\n')
        self.assertEqual(warns, ['CLU221000001/onInit.lua:3 get(idx): index not static; check it by hand against the '
                                 'interface'])

    def test_user_feature_names_of_getvar_setvar(self):
        errors, _w, _o = self.script('local t = getVar("tempLiving")\nsetVar("ghost", 1)\n')
        self.assertEqual(errors, ['CLU221000001/onInit.lua:4 setVar("ghost"): no user feature ghost on this '
                                  'controller'])

    def test_comments_and_strings_are_not_calls(self):
        self.assertEqual(self.script('-- DIM1000:get(7)\nlocal s = "DOU1234:execute(9)"\n'), ([], [], []))

    def test_missing_interfaces_stop_the_check(self):
        Path(self.p, 'system-gm.json').write_text('{"note": "no controllers"}', encoding='utf-8')
        errors, _w, _o = self.script('local v = DIM1000:get(0)\n')
        self.assertEqual(errors, ['system-gm.json lists no controllers: the indexes of RAW-ALLOWED scripts cannot be '
                                  'checked'])
        Path(self.p, 'system-gm.json').write_text('{', encoding='utf-8')
        self.assertTrue(rawcheck.check(self.p)[0][0].startswith('system-gm.json does not parse'))

    def test_controller_missing_from_interfaces(self):
        os.makedirs(os.path.join(self.p, 'scripts', 'Other'))
        Path(self.p, 'scripts', 'Other', 'x.lua').write_text(HEADER + 'v = A:get(0)\n', encoding='utf-8')
        self.assertEqual(rawcheck.check(self.p)[0], ['Other/x: controller not in system-gm.json; indexes cannot be '
                                                     'checked'])


if __name__ == '__main__':
    unittest.main()
