"""Independent Verilator lint and Yosys generic synthesis (no FPGA timing claim)."""
import argparse
import json
import shutil
import subprocess
from tool_env import ROOT, setup
from evidence import source_hashes

TARGETS = [('01_uart_fifo', 'uart_echo'), ('02_fir_stream', 'fir_stream'),
           ('03_axi_stream_stats', 'axi_stream_stats')]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['lint', 'synth'])
    args = parser.parse_args()
    setup()
    report_dir = ROOT / 'artifacts' / 'reports'
    report_dir.mkdir(parents=True, exist_ok=True)
    report = {'action': args.action, 'source_sha256': source_hashes(False), 'passed': []}
    for project, top in TARGETS:
        sources = sorted((ROOT / 'projects' / project / 'rtl').glob('*.*v'))
        work = ROOT / 'build' / args.action / top
        work.mkdir(parents=True, exist_ok=True)
        if args.action == 'lint':
            cmd = ['verilator', '--lint-only', '-Wall', '--top-module', top, *map(str, sources)]
            result = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
        else:
            # Yosys filenames are quoted because this workspace may include spaces.
            source_list = ' '.join(str(s.relative_to(ROOT)) for s in sources)
            script = (f'read_verilog -sv {source_list}; hierarchy -check -top {top}; '
                      f'synth -top {top}; check -assert; '
                      f'tee -o {work.relative_to(ROOT) / "stats.json"} stat -json; '
                      f'write_json {work.relative_to(ROOT) / "netlist.json"}')
            cmd = ['yosys', '-Q', '-T', '-p', script]
            result = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
        (work / 'run.log').write_text(result.stdout + result.stderr)
        if result.returncode:
            print(result.stdout[-2000:] + result.stderr)
            raise SystemExit(f'{args.action} failed: {top}; see {work / "run.log"}')
        if args.action == 'synth':
            shutil.copyfile(work / 'stats.json', report_dir / f'synth_{top}.json')
        print(f'PASS {args.action}: {top}', flush=True)
        report['passed'].append(top)
    if args.action == 'lint':
        report.update(tool='Verilator', warnings=0)
    (report_dir / f'{args.action}.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
