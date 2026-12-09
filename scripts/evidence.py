import hashlib
from tool_env import ROOT


def source_hashes(include_tests=True):
    files = list((ROOT / 'projects').glob('*/rtl/*.*v'))
    if include_tests:
        files.extend((ROOT / 'tests').glob('*.py'))
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(files)}
