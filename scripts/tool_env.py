"""Prefer system HDL tools; support this workspace's extracted Ubuntu packages."""
import os
import sys
import hashlib
import tempfile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def setup():
    local = ROOT / '.tools' / 'root' / 'usr'
    wrappers = ROOT / '.tools' / 'bin'
    if local.exists():
        os.environ['PATH'] = str(wrappers) + os.pathsep + str(local / 'bin') + os.pathsep + os.environ['PATH']
        # Verilator 5.032 escapes non-ASCII VERILATOR_ROOT in generated Makefiles.
        alias = Path(tempfile.gettempdir()) / ('fpga-tools-' + hashlib.sha256(str(ROOT).encode()).hexdigest()[:12])
        if alias.is_symlink() and alias.resolve() == local:
            pass
        elif not alias.exists() and not alias.is_symlink():
            alias.symlink_to(local, target_is_directory=True)
        else:
            raise RuntimeError(f'Unexpected file at local tool alias: {alias}')
        os.environ['VERILATOR_ROOT'] = str(alias / 'share' / 'verilator')
    newer = ROOT / '.tools' / 'verilator'
    if (newer / 'bin' / 'verilator').exists():
        # The optional conda-forge binary can use the host compiler and archiver.
        wrappers.mkdir(parents=True, exist_ok=True)
        for name, host in [('x86_64-conda-linux-gnu-c++', 'g++'), ('x86_64-conda-linux-gnu-ar', 'ar')]:
            if not shutil.which(name) and not (wrappers / name).exists():
                executable = shutil.which(host)
                if executable:
                    (wrappers / name).symlink_to(executable)
        alias = Path(tempfile.gettempdir()) / ('fpga-verilator-' + hashlib.sha256(str(ROOT).encode()).hexdigest()[:12])
        if alias.is_symlink() and alias.resolve() == newer:
            pass
        elif not alias.exists() and not alias.is_symlink():
            alias.symlink_to(newer, target_is_directory=True)
        else:
            raise RuntimeError(f'Unexpected file at local tool alias: {alias}')
        os.environ['PATH'] = str(newer / 'bin') + os.pathsep + str(wrappers) + os.pathsep + os.environ['PATH']
        os.environ['VERILATOR_ROOT'] = str(alias / 'share' / 'verilator')
    os.environ['PYTHONPATH'] = os.pathsep.join([str(ROOT / 'tests'), str(ROOT), os.environ.get('PYTHONPATH', '')])
    sys.path.insert(0, str(ROOT / 'tests'))
    sys.path.insert(0, str(ROOT))
    os.environ['FPGA_PORTFOLIO_ROOT'] = str(ROOT)

