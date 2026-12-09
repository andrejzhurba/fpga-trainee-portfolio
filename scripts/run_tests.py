"""Run independent cocotb suites and write machine-readable evidence."""
import argparse
import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from tool_env import ROOT, setup
from evidence import source_hashes

CASES = [
    ('fifo', 'sync_fifo', 'test_fifo', '01_uart_fifo', {'DEPTH': 5}),
    ('fifo_depth1', 'sync_fifo', 'test_fifo', '01_uart_fifo', {'DEPTH': 1}),
    ('uart', 'uart_echo', 'test_uart', '01_uart_fifo', {'CLKS_PER_BIT': 16, 'FIFO_DEPTH': 4}),
    ('uart_odd_divider', 'uart_echo', 'test_uart', '01_uart_fifo', {'CLKS_PER_BIT': 17, 'FIFO_DEPTH': 4}),
    ('fir', 'fir_stream', 'test_fir', '02_fir_stream', {}),
    ('axi', 'axi_stream_stats', 'test_axi', '03_axi_stream_stats', {}),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--sim', choices=['icarus', 'verilator'], default='icarus')
    parser.add_argument('--case', choices=[c[0] for c in CASES])
    args = parser.parse_args()
    setup()
    from cocotb_tools.runner import Icarus, get_runner
    class IcarusVCD(Icarus):
        def _test_command(self):
            # cocotb 2.0.1 otherwise adds -none or -fst, overriding our VCD dump.
            return [[('-vcd' if arg in ('-none', '-fst') else arg) for arg in cmd]
                    for cmd in super()._test_command()]
    report = {'simulator': args.sim, 'source_sha256': source_hashes(), 'cases': []}
    for name, top, test, project, parameters in CASES:
        if args.case and name != args.case:
            continue
        work = ROOT / 'build' / args.sim / name
        work.mkdir(parents=True, exist_ok=True)
        runner = IcarusVCD() if args.sim == 'icarus' else get_runner(args.sim)
        sources = sorted((ROOT / 'projects' / project / 'rtl').glob('*.*v'))
        # A relative dump name avoids Icarus issues with non-ASCII absolute filenames.
        if args.sim == 'icarus':
            dump = work / 'wave_dump.v'
            dump.write_text(f'`timescale 1ns/1ps\nmodule wave_dump; initial begin '
                            f'$dumpfile("waveform.vcd"); $dumpvars(0, {top}); end endmodule\n')
            sources.append(dump)
        runner.build(sources=sources, hdl_toplevel=top, parameters=parameters,
                     build_dir=work, always=True, clean=args.sim == 'verilator', waves=args.sim == 'verilator',
                     build_args=['-g2012', '-s', 'wave_dump'] if args.sim == 'icarus' else [],
                     timescale=('1ns', '1ps'), log_file=work / 'build.log')
        result = work / 'results.xml'
        # Keep UART edge-trigger lifetimes isolated in separate simulator processes.
        # Use Verilator >=5.036: 5.032 can still crash during callback cleanup.
        testcases = ['echo_random_bytes_and_baud_tolerance', 'false_start_bad_stop_and_overflow'] if args.sim == 'verilator' and test == 'test_uart' else [None]
        combined = ET.Element('testsuites')
        logs = []
        for i, testcase in enumerate(testcases):
            part_result = work / f'results_{i}.xml'
            part_log = work / f'test_{i}.log'
            runner.test(hdl_toplevel=top, test_module=test, test_filter=(testcase+'$') if testcase else None, test_dir=work,
                        results_xml=str(part_result), waves=args.sim == 'verilator', seed=20261209,
                        extra_env={'TEST_DEPTH': str(parameters.get('DEPTH', 5)),
                                   'TEST_CLKS_PER_BIT': str(parameters.get('CLKS_PER_BIT', 16)),
                                   'TEST_CASE_NAME': name},
                        log_file=part_log)
            assert part_result.exists(), f'Simulator produced no results; see {part_log}'
            for suite in ET.parse(part_result).getroot():
                combined.append(suite)
            logs.append(part_log.read_text())
        ET.ElementTree(combined).write(result)
        (work / 'test.log').write_text('\n'.join(logs))
        tests = [t for t in ET.parse(result).getroot().iter('testcase') if t.find('skipped') is None]
        failed = [t.attrib['name'] for t in tests if t.find('failure') is not None or t.find('error') is not None]
        assert tests and not failed, f'{name}: failed tests {failed}; inspect {work / "test.log"}'
        report['cases'].append({'name': name, 'tests': len(tests), 'failed': failed})
        print(f'PASS {name}: {len(tests)} tests', flush=True)
    report['passed'] = sum(c['tests'] for c in report['cases'])
    report_dir = ROOT / 'artifacts' / 'reports'
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / f'tests_{args.sim}.json').write_text(json.dumps(report, indent=2) + '\n')
    print(f'TOTAL: {report["passed"]} tests passed on {args.sim}')


if __name__ == '__main__':
    main()
