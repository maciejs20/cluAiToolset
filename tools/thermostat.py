"""thermostat: reads the thermostats of a project and decodes their weekly schedule (feature `Data`).

Schedule format (docs/05-objects-and-devices.md, "Thermostat schedule"): the text holds 7 days x 96 slots of
15 minutes, Sunday first (from OM code; OM's editor lists Monday first); each slot is two characters of a 90-character alphabet, a number 0..8099
(first character x 90 + second, from OM code). OM's editor shows a slot as Min + number x (Max - Min) / 8100 (from OM
code; confirmed in snapshot against operator-set values with Min 0, Max 30). After the 1344 slot characters OM writes
a suffix `<sign><two characters><':' or '*'><two characters>` computed from Max alone (from OM code); read as offset 0
and divide by the factor (`+00:30`: 270) it matches the confirmed values, but how the controller uses it is
unconfirmed. When that reading gives another temperature than the editor formula, the report says so.
Usage: python3 -I thermostat.py <project dir|file.omp>   (same as `omp.py thermostats`)
"""
import os
import re
import sys
from xml.sax.saxutils import unescape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyver  # noqa: E402
pyver.require('thermostat.py')
import omplib  # noqa: E402

ALPHABET = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ !#$()*+,-./:;<=>?@[]^_`{|}~'
LEVELS = len(ALPHABET) ** 2   # 8100 steps between Min and Max
DAYS, SLOTS = 7, 96           # 96 slots of 15 minutes per day
WEEKDAYS = ('Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat')   # order of the stored days (from OM code)
FEATURES = ('Source', 'Control', 'PointValue', 'HolidayModeValue', 'Hysteresis', 'Min', 'Max', 'Data')


def decode_schedule(data, t_min=0.0, t_max=30.0):
    """(days, suffix) for a `Data` text: days is a list of 7 lists of 96 temperatures (rounded to 0.01 degC),
    suffix the text after the slots. Raises omplib.OmpError when the text is too short or holds a character outside
    the alphabet."""
    n = DAYS * SLOTS * 2
    if data is None or len(data) < n:
        raise omplib.OmpError(f'schedule text too short: {0 if data is None else len(data)} < {n} characters')
    step = (float(t_max) - float(t_min)) / LEVELS
    days = []
    for d in range(DAYS):
        row = []
        for s in range(SLOTS):
            i = (d * SLOTS + s) * 2
            a, b = ALPHABET.find(data[i]), ALPHABET.find(data[i + 1])
            if a < 0 or b < 0:
                raise omplib.OmpError(f'schedule character outside the alphabet at position {i}')
            row.append(round(float(t_min) + (a * len(ALPHABET) + b) * step, 2))
        days.append(row)
    return days, data[n:]


def parse_scale(suffix):
    """(sign, offset, op, factor) of the scale suffix ('+', 0, ':', 270 for '+00:30'), or None when it is not
    sign, two characters, ':' or '*', two characters."""
    if len(suffix) != 6 or suffix[0] not in '+-' or suffix[3] not in ':*':
        return None
    num = [ALPHABET.find(c) for c in suffix[1:3] + suffix[4:6]]
    if min(num) < 0:
        return None
    return suffix[0], num[0] * len(ALPHABET) + num[1], suffix[3], num[2] * len(ALPHABET) + num[3]


def scale_mismatch(data, t_min, t_max):
    """Text naming the first slot where the suffix read as offset 0 and divide (unconfirmed reading) and the editor
    formula differ by more than 0.05 degC; '' when they agree, when there is no suffix or when the suffix has another
    form (Max below 1 or above 8100)."""
    days, suffix = decode_schedule(data, t_min, t_max)
    sc = parse_scale(suffix)
    if sc is None or sc[0] != '+' or sc[1] != 0 or sc[2] != ':' or sc[3] == 0:
        return ''
    raw, _ = decode_schedule(data, 0, LEVELS)
    for d in range(DAYS):
        for s in range(SLOTS):
            stored = raw[d][s] / sc[3]
            if abs(stored - days[d][s]) > 0.05:
                return (f'OM editor shows {days[d][s]} degC, the suffix read as divide gives {round(stored, 2)} degC '
                        f'at {WEEKDAYS[d]} {_clock(s)}; which one the controller uses is unconfirmed')
    return ''


def day_periods(row):
    """[(start 'HH:MM', end 'HH:MM', temperature)] for one day of 96 slots, equal neighbours merged."""
    out, start = [], 0
    for s in range(1, SLOTS + 1):
        if s == SLOTS or row[s] != row[start]:
            out.append((_clock(start), _clock(s), row[start]))
            start = s
    return out


def _clock(slot):
    """'HH:MM' for a slot index 0..96."""
    return f'{slot * 15 // 60:02d}:{slot * 15 % 60:02d}'


def thermostats(text):
    """{name: {feature: initValue}} for every Thermostat object in system.xml text (features from FEATURES)."""
    out = {}
    head = re.compile(r'<name>(\w+)</name>\s*<nameOnCLU>[^<]*</nameOnCLU>\s*<typeName>Thermostat</typeName>')
    for m in head.finditer(text):
        end = text.find('</features>', m.end())
        block = text[m.end():end if end >= 0 else len(text)]
        vals = {}
        for f in re.finditer(r'<EmbeddedFeature id="\d+">\s*<name>(\w+)</name>(?:(?!<name>).)*?'
                             r'<initValue>([^<]*)</initValue>', block, re.S):
            if f.group(1) in FEATURES:
                vals[f.group(1)] = unescape(f.group(2), {'&quot;': '"'})
        out[m.group(1)] = vals
    return out


def _scale_note(v):
    """' (<mismatch>)' when the stored scale and the editor formula disagree (scale_mismatch), else ''."""
    try:
        text = scale_mismatch(v.get('Data'), v.get('Min') or 0, v.get('Max') or 30)
    except (omplib.OmpError, ValueError):
        return ''
    return f' ({text})' if text else ''


def report(text):
    """Report lines: per thermostat the settings and the schedule (one line when the whole week is constant, else
    the periods per weekday)."""
    lines = []
    found = thermostats(text)
    for name, v in sorted(found.items()):
        lines.append(f'{name}: hysteresis={v.get("Hysteresis")} holiday={v.get("HolidayModeValue")} '
                     f'point={v.get("PointValue")} min={v.get("Min")} max={v.get("Max")}')
        lines.append(f'  source={v.get("Source")} control={v.get("Control")}')
        try:
            days, suffix = decode_schedule(v.get('Data'), v.get('Min') or 0, v.get('Max') or 30)
        except (omplib.OmpError, ValueError) as e:
            lines.append(f'  schedule: not readable ({e})')
            continue
        flat = {t for row in days for t in row}
        note = _scale_note(v)
        if len(flat) == 1:
            lines.append(f'  schedule: {flat.pop()} degC all week (suffix {suffix!r}){note}')
            continue
        lines.append(f'  schedule (suffix {suffix!r}){note}:')
        for d, row in enumerate(days):
            lines.append(f'    {WEEKDAYS[d]}: ' + ', '.join(f'{a}-{b} {t}' for a, b, t in day_periods(row)))
    lines.append(f'thermostats: {len(found)}')
    return lines


def main(argv):
    """Prints the report for a project directory or package; exit 2 on errors."""
    if len(argv) != 2:
        print(__doc__)
        return 2
    import omp
    try:
        d, tmp = omp.load_project(argv[1])
        try:
            print('\n'.join(report(omplib.read_model(d))))
        finally:
            if tmp:
                import shutil
                shutil.rmtree(tmp, ignore_errors=True)
    except omplib.OmpError as e:
        print('ERROR', e)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
