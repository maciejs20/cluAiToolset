"""Tests of tools/thermostat.py: schedule decoding, period merging, reading thermostats from system.xml text.
Run: python3 -I -m unittest discover -s tests -t ."""
import io
import unittest
from contextlib import redirect_stdout

from tests.support import fixture  # noqa: F401  (puts tools/ on sys.path)
import omplib
import thermostat

A = thermostat.ALPHABET


def enc(number):
    """Two schedule characters for a number 0..8099 (test helper, inverse of the decoder)."""
    return A[number // len(A)] + A[number % len(A)]


def week(numbers_per_slot):
    """Schedule text for a function (day, slot) -> number, with the suffix +00:30."""
    return ''.join(enc(numbers_per_slot(d, s)) for d in range(7) for s in range(96)) + '+00:30'


def thermo_xml(name, data, hyst='0.5'):
    """Minimal object definition of a thermostat as it appears in system.xml."""
    feats = [('Source', 'CLU221000001-&gt;tempLiving-&gt;Value'), ('PointValue', '20.0'), ('Hysteresis', hyst),
             ('HolidayModeValue', '17'), ('Data', data), ('Min', '0'), ('Max', '30')]
    body = ''.join(f'<EmbeddedFeature id="{i}"><name>{n}</name><initValue>{v}</initValue></EmbeddedFeature>'
                   for i, (n, v) in enumerate(feats, 10))
    return (f'<HardwarePeripheryCLU id="1"><name>{name}</name><nameOnCLU>THE0001</nameOnCLU>'
            f'<typeName>Thermostat</typeName><features>{body}</features></HardwarePeripheryCLU>')


class DecodeTest(unittest.TestCase):
    def test_known_values(self):
        # operator-set values seen in a project: 22.5 and 22.8 degC with Min 0, Max 30
        days, suffix = thermostat.decode_schedule(week(lambda d, s: 6075))
        self.assertEqual(days[0][0], 22.5)
        days, _ = thermostat.decode_schedule(')J' * 672 + '+00:30')
        self.assertEqual(days[6][95], 22.5)
        days, _ = thermostat.decode_schedule('*A' * 672)
        self.assertEqual(days[3][40], 22.8)
        self.assertEqual(suffix, '+00:30')

    def test_shape_and_range(self):
        days, _ = thermostat.decode_schedule(week(lambda d, s: 0 if s < 48 else 8099), 10, 28)
        self.assertEqual((len(days), len(days[0])), (7, 96))
        self.assertEqual(days[0][0], 10.0)
        self.assertEqual(days[0][95], round(10 + 8099 * 18 / 8100, 2))

    def test_too_short_and_bad_character(self):
        with self.assertRaises(omplib.OmpError):
            thermostat.decode_schedule('*A' * 10)
        with self.assertRaises(omplib.OmpError):
            thermostat.decode_schedule('"A' + '*A' * 671)
        with self.assertRaises(omplib.OmpError):
            thermostat.decode_schedule(None)

    def test_day_periods_merge(self):
        row = [20.0] * 24 + [22.5] * 64 + [20.0] * 8
        self.assertEqual(thermostat.day_periods(row),
                         [('00:00', '06:00', 20.0), ('06:00', '22:00', 22.5), ('22:00', '24:00', 20.0)])


class ReportTest(unittest.TestCase):
    def test_reads_thermostats_and_reports(self):
        varied = week(lambda d, s: 5400 if s < 24 else 6075)
        text = '<root>' + thermo_xml('thermo_a', '*A' * 672 + '+00:30', '0.2') + thermo_xml('thermo_b', varied) \
            + '</root>'
        t = thermostat.thermostats(text)
        self.assertEqual(sorted(t), ['thermo_a', 'thermo_b'])
        self.assertEqual(t['thermo_a']['Hysteresis'], '0.2')
        self.assertEqual(t['thermo_a']['Source'], 'CLU221000001->tempLiving->Value')
        lines = thermostat.report(text)
        self.assertIn("  schedule: 22.8 degC all week (suffix '+00:30')", lines)
        self.assertIn('    Sun: 00:00-06:00 20.0, 06:00-24:00 22.5', lines)
        self.assertIn("  schedule (suffix '+00:30'):", lines)
        self.assertEqual(lines[-1], 'thermostats: 2')

    def test_scale_suffix(self):
        self.assertEqual(thermostat.parse_scale('+00:30'), ('+', 0, ':', 270))
        self.assertEqual(thermostat.parse_scale('+00:~~'), ('+', 0, ':', 8099))
        self.assertIsNone(thermostat.parse_scale('x00:30'))
        self.assertIsNone(thermostat.parse_scale(''))

    def test_scale_mismatch_is_marked(self):
        # Min 5: the editor adds Min, the stored scale (from Max alone) does not
        xml = thermo_xml('thermo_c', '*A' * 672 + '+00:30')
        xml = xml.replace('<name>Min</name><initValue>0', '<name>Min</name><initValue>5')
        lines = thermostat.report('<r>' + xml + '</r>')
        self.assertTrue(any('read as divide gives 22.8 degC at Sun 00:00' in x for x in lines))
        same = thermostat.report('<r>' + thermo_xml('thermo_d', '*A' * 672 + '+00:30') + '</r>')
        self.assertFalse(any('read as divide' in x for x in same))
        self.assertEqual(thermostat.scale_mismatch('*A' * 672, 0, 30), '')

    def test_omp_command_needs_one_argument(self):
        import omp
        buf = io.StringIO()
        with redirect_stdout(buf):
            self.assertEqual(omp.main(['omp', 'thermostats']), 2)
            self.assertEqual(omp.main(['omp', 'thermostats', fixture.FIXTURE]), 0)
        self.assertIn('ERROR usage: omp.py thermostats', buf.getvalue())

    def test_unreadable_schedule_is_reported(self):
        lines = thermostat.report('<r>' + thermo_xml('thermo_x', 'short') + '</r>')
        self.assertTrue(any(x.startswith('  schedule: not readable') for x in lines))

    def test_command_on_fixture_without_thermostats(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = thermostat.main(['thermostat', fixture.FIXTURE])
        self.assertEqual(code, 0)
        self.assertIn('thermostats: 0', buf.getvalue())


if __name__ == '__main__':
    unittest.main()
