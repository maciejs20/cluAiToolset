"""thermostat: reads the thermostats of a project and decodes their weekly schedule (feature `Data`).

Schedule format (docs/05-objects-and-devices.md, "Thermostat schedule"): the text holds 7 days x 96 slots of
15 minutes; each slot is two characters of a 90-character alphabet, a number 0..8099 (first character x 90 + second,
from OM code). The temperature of a slot is Min + number x (Max - Min) / 8100 (confirmed in snapshot against
operator-set values with Min 0, Max 30). After the 1344 slot characters follows a short suffix (for example
`+00:30`) whose meaning is unconfirmed; it is reported as is.
Usage: python3 -I thermostat.py <project dir|file.omp>   (same as `omp.py thermostats`)
"""
import os
import re
import sys
from xml.sax.saxutils import unescape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import omplib  # noqa: E402

ALPHABET = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ !#$()*+,-./:;<=>?@[]^_`{|}~'
LEVELS = len(ALPHABET) ** 2   # 8100 steps between Min and Max
DAYS, SLOTS = 7, 96           # 96 slots of 15 minutes per day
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
    """' (scale unconfirmed for Min/Max other than 0/30)' when Min or Max differ from 0 and 30, else ''."""
    try:
        if float(v.get('Min') or 0) == 0 and float(v.get('Max') or 30) == 30:
            return ''
    except ValueError:
        pass
    return ' (scale unconfirmed for Min/Max other than 0/30)'


def report(text):
    """Report lines: per thermostat the settings and the schedule (one line when the whole week is constant, else
    the periods per day; day 1 is the first day of the stored week, its weekday is unconfirmed)."""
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
        lines.append(f'  schedule (suffix {suffix!r}; weekday of day 1 and slot order unconfirmed){note}:')
        for d, row in enumerate(days, 1):
            lines.append(f'    day {d}: ' + ', '.join(f'{a}-{b} {t}' for a, b, t in day_periods(row)))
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
