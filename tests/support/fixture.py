"""Test helpers: paths, a temporary copy of the mini project fixture and an .omp built from it."""
import os
import shutil
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOLS = os.path.join(ROOT, 'tools')
FIXTURE = os.path.join(ROOT, 'tests', 'fixtures', 'mini_project')
sys.path.insert(0, TOOLS)


def project_copy(tmp):
    """Copy of the mini project in tmp/project; returns its path."""
    d = os.path.join(tmp, 'project')
    shutil.copytree(FIXTURE, d)
    return d


def make_omp(src_dir, out_path):
    """Zips src_dir into out_path with directory entries, like an Object Manager package."""
    with zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as z:
        for dirpath, dirs, files in os.walk(src_dir):
            dirs.sort()
            rel_dir = os.path.relpath(dirpath, src_dir)
            if rel_dir != '.':
                z.writestr(rel_dir.replace(os.sep, '/') + '/', b'')
            for f in sorted(files):
                full = os.path.join(dirpath, f)
                z.write(full, os.path.relpath(full, src_dir).replace(os.sep, '/'))
    return out_path


def tempdir(test):
    """Temporary directory removed after the test."""
    d = tempfile.mkdtemp(prefix='cluai_')
    test.addCleanup(shutil.rmtree, d, True)
    return d


def read_exact(path):
    """UTF-8 text of path with line ends untouched (Path.read_text has no newline argument before Python 3.13)."""
    with open(path, encoding='utf-8', newline='') as f:
        return f.read()


def write_exact(path, text):
    """Writes text as UTF-8 with line ends untouched."""
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
