"""Let the propofol scripts use packages from a separate virtual environment.

Run as `python3 run_propofol.py --venv /path/to/.venv ...`: the venv's
site-packages go first on sys.path before numpy, scipy or mne are imported, so
the machine's own Python is left untouched. The venv must have been created by
the same Python version that runs the script.
"""
import glob
import sys
from pathlib import Path


def activate_from_argv():
    if '--venv' not in sys.argv:
        return None
    i = sys.argv.index('--venv')
    venv = Path(sys.argv[i + 1])
    del sys.argv[i:i + 2]
    ver = f'python{sys.version_info.major}.{sys.version_info.minor}'
    site = venv / 'lib' / ver / 'site-packages'
    if not site.is_dir():
        found = glob.glob(str(venv / 'lib' / 'python*' / 'site-packages'))
        raise SystemExit(f'--venv {venv}: no {site}; this Python is {ver}, the venv has {found or "no site-packages"}')
    sys.path.insert(0, str(site))
    return site
