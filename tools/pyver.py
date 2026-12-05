"""pyver: stops a tool early and clearly when it runs on a Python older than the toolset needs (3.10).

Imported first by every command line tool, before any module that uses 3.10 syntax, so an old interpreter (the
macOS system Python is 3.9) prints one line instead of a SyntaxError from a later import. This file must stay valid
on Python 3.6 and newer: no 3.8+ syntax.
Usage: import pyver; pyver.require('<tool>.py')
Exit code of a refused run: 2.
"""
import sys

MINIMUM = (3, 10)


def require(tool, version=None, minimum=MINIMUM):
    """Does nothing when version (default: the running interpreter's major.minor) is at least minimum. Otherwise
    prints '<tool>: needs Python 3.10 or newer, this is <x.y>; run it with the interpreter named by setup.py' to
    stderr and raises SystemExit(2)."""
    have = tuple(version or sys.version_info[:2])[:2]
    if have >= tuple(minimum):
        return
    sys.stderr.write('{}: needs Python {} or newer, this is {}; run it with the interpreter named by setup.py\n'.format(
        tool, '.'.join(str(n) for n in minimum), '.'.join(str(n) for n in have)))
    raise SystemExit(2)
