"""check: runs every test of the toolset on Linux, macOS and Windows; prints only failures and a summary.

Steps: Python unit tests (tests/, run with ResourceWarning as error), Lua harness example (tests/lua/, needs
Lua 5.3). A step that cannot run is reported as NOT RUN and fails the check.
The full output goes to work/check.log (created on demand, ignored by git).
Usage: python3 -I scripts/check.py
"""
import datetime
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import luatools  # noqa: E402


def run(cmd, log, env=None):
    """Runs cmd in ROOT, appends its output to log; returns (exit code, last non-empty output line)."""
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env)
    out = (r.stdout + r.stderr).strip()
    log.write(f'$ {" ".join(cmd)}\n{out}\n\n')
    last = out.split('\n')[-1] if out else ''
    return r.returncode, last


def main():
    """Runs the steps; exit code 0 only when every step passed."""
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    os.makedirs(os.path.join(ROOT, 'work'), exist_ok=True)
    log_path = os.path.join(ROOT, 'work', 'check.log')
    results = []
    with open(log_path, 'w', encoding='utf-8') as log:
        tests = [sys.executable, '-I', '-W', 'error::ResourceWarning', '-m', 'unittest', 'discover', '-s', 'tests',
                 '-t', '.']
        code, last = run(tests, log)
        results.append(('python unit tests', code, last))
        lua = luatools.find('lua')
        if lua is None:
            results.append(('lua harness example', 1, 'NOT RUN: Lua 5.3 not found (tools/luatools.py)'))
        else:
            code, last = run([lua, 'tests/lua/test_harness_example.lua'], log, env=luatools.run_env())
            results.append(('lua harness example', code, last))
    failed = 0
    for name, code, last in results:
        status = 'OK  ' if code == 0 else 'FAIL'
        failed += code != 0
        print(f'{status} {name}: {last}')
    stamp = datetime.datetime.now().isoformat(timespec='seconds')
    print(f'check: {"passed" if failed == 0 else "FAILED"} steps={len(results)} failed={failed} at {stamp} '
          f'(log: work/check.log)')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
