"""Tests of `omp.py modules` and `omp.py refs` and of omplib.modules/object_mentions on the synthetic fixture
tests/fixtures/module_project (mini project plus three IO objects on two module entries with one moduleID).
Run: python3 -I -m unittest discover -s tests -t ."""
import contextlib
import io
import os
import unittest

from tests.support import fixture
import omp
import omplib

PROJECT = os.path.join(fixture.ROOT, 'tests', 'fixtures', 'module_project')


def run_cmd(*args):
    """(exit code, stdout) of omp.main with args."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = omp.main(['omp.py'] + list(args))
    return code, out.getvalue()


class ModulesTest(unittest.TestCase):
    def test_modules_lists_each_entry_with_its_io_objects(self):
        code, text = run_cmd('modules', PROJECT)
        self.assertEqual(code, 0, text)
        self.assertEqual(text, 'module: CLU221000001 serial=100001 class=IO8 fw=5.12 active=true io=DIN:1 DOUT:1\n'
                               '  O_IO1_O1_lamp (DOU2000, DOUT)\n'
                               '  I_IO1_I1_switch (DIN2000, DIN)\n'
                               'module: CLU221000001 serial=100001 class=IO8B fw=3.1 active=false io=DIN:1\n'
                               '  I_IO2_I1_door (DIN2001, DIN)\n'
                               'modules: 2\n')

    def test_controller_filter(self):
        code, text = run_cmd('modules', PROJECT, 'CLU221000001')
        self.assertEqual((code, text.splitlines()[-1]), (0, 'modules: 2'))

    def test_unknown_controller_is_an_error(self):
        self.assertEqual(run_cmd('modules', PROJECT, 'Gate1')[0], 2)

    def test_project_without_modules(self):
        self.assertEqual(run_cmd('modules', fixture.FIXTURE), (0, 'modules: 0\n'))

    def test_package_input_and_usage_error(self):
        tmp = fixture.tempdir(self)
        omp_file = fixture.make_omp(PROJECT, os.path.join(tmp, 'p.omp'))
        self.assertEqual(run_cmd('modules', omp_file)[1].splitlines()[-1], 'modules: 2')
        self.assertEqual(run_cmd('modules')[0], 2)
        self.assertEqual(run_cmd('modules', os.path.join(tmp, 'missing.omp'))[0], 2)

    def test_module_reference_counts_for_the_referencing_object(self):
        mods = omplib.modules(omplib.read_model(PROJECT))['CLU221000001']
        self.assertEqual([len(m['ios']) for m in mods], [2, 1])


class RefsTest(unittest.TestCase):
    def test_refs_lists_scripts_events_calls_and_properties(self):
        code, text = run_cmd('refs', PROJECT, 'O_IO1_O1_lamp')
        self.assertEqual(code, 0, text)
        self.assertEqual(text, 'script: CLU221000001/onInit.lua:5: CLU221000001->O_IO1_O1_lamp->SwitchOn(0)\n'
                               'event: O_IO1_O1_lamp.OnSwitchOn: CLU221000001->onInit()\n'
                               'event-call: I_IO1_I1_switch.OnValueChange: CLU221000001->O_IO1_O1_lamp->SwitchOn(0)\n'
                               'property: I_IO1_I1_switch.Source=CLU221000001->O_IO1_O1_lamp->State\n'
                               'refs: 4\n')

    def test_name_is_bounded_so_a_prefix_does_not_match(self):
        text = omplib.read_model(PROJECT)
        self.assertEqual(omp.script_refs(PROJECT, text, 'O_IO1_O1'), [])
        self.assertEqual(omplib.object_mentions(text, 'O_IO1_O1'), ([], [], []))
        self.assertEqual(len(omp.script_refs(PROJECT, text, 'O_IO1_O10_other')), 1)

    def test_object_without_references(self):
        self.assertEqual(run_cmd('refs', PROJECT, 'I_IO2_I1_door'), (0, 'refs: 0\n'))

    def test_controller_event_and_script_object(self):
        code, text = run_cmd('refs', fixture.FIXTURE, 'onInit')
        self.assertEqual(code, 0, text)
        self.assertIn('event-call: lamp_kitchen.OnSwitchOn: CLU221000001->onInit()', text)

    def test_missing_object_exits_1(self):
        self.assertEqual(run_cmd('refs', PROJECT, 'nosuch'), (1, 'ERROR object nosuch not found\n'))

    def test_usage_error_and_missing_package(self):
        self.assertEqual(run_cmd('refs', PROJECT)[0], 2)
        self.assertEqual(run_cmd('refs', '/nonexistent.omp', 'x')[0], 2)


if __name__ == '__main__':
    unittest.main()
