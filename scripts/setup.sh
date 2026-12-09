#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if ! command -v iverilog >/dev/null || ! command -v verilator >/dev/null || ! command -v yosys >/dev/null; then
    if ! command -v apt-get >/dev/null || ! command -v dpkg-deb >/dev/null; then
        echo 'Install Icarus Verilog, Verilator and Yosys using your package manager, then retry.' >&2
        exit 1
    fi
    # Download/extract user-local tools; do not change system packages or use sudo.
    mkdir -p .tools/debs .tools/root .tools/bin
    (
        cd .tools/debs
        abc_package=berkeley-abc
        if apt-cache show yosys-abc >/dev/null 2>&1; then abc_package=yosys-abc; fi
        apt-get download iverilog verilator yosys "$abc_package"
        for package in ./*.deb; do dpkg-deb -x "$package" ../root; done
    )
    .venv/bin/python - <<'PY'
from pathlib import Path
import shlex
root = Path.cwd()
ivl = next((root / '.tools/root/usr/lib').glob('*/ivl'))
wrapper = root / '.tools/bin/iverilog'
wrapper.write_text('#!/bin/sh\nexec ' + shlex.quote(str(root / '.tools/root/usr/bin/iverilog')) +
                   ' -B ' + shlex.quote(str(ivl)) + ' "$@"\n')
wrapper.chmod(0o755)
PY
fi
echo 'Ready. Run: make verify'
