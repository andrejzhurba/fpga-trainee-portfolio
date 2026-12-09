"""Run the existing UART RTL at 50 MHz / ~115200 baud and show its output."""
import csv
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

EXAMPLE = Path(__file__).resolve().parent
ROOT = EXAMPLE.parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(EXAMPLE))
from tool_env import setup


def plot(out, result):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    with (out / 'trace.csv').open() as file:
        rows = list(csv.DictReader(file))
    t = [float(row['time_us']) for row in rows]
    rx = [int(row['rx']) for row in rows]
    tx = [int(row['tx']) for row in rows]
    first_rx = t[next(i for i, value in enumerate(rx) if value == 0)]
    first_tx = t[next(i for i, value in enumerate(tx) if value == 0)]
    bit_us = result['clocks_per_bit'] * 1e6 / result['clock_hz']
    fig, axes = plt.subplots(2, 1, figsize=(12.8, 7.2), dpi=100, sharex=True)
    fig.subplots_adjust(left=.09, right=.97, top=.71, bottom=.17, hspace=.65)
    fig.suptitle(f'Working example: UART echoes "{result["input"]}"', fontsize=21, weight='bold', y=.96)
    fig.text(.09, .87, '50 MHz clock  |  115207 baud  |  8N1  |  FIFO depth 8', fontsize=13)
    fig.text(.09, .81, f'Input: {result["input"]}     Output: {result["output"]}     Result: PASS',
             fontsize=13, fontfamily='monospace', color='#087655')
    first_byte = result['input'].encode('ascii')[0]
    byte_label = f'{result["input"][0]!r} (0x{first_byte:02X})'
    bits = [0, *[(first_byte >> i) & 1 for i in range(8)], 1]
    for ax, values, start, title, color in zip(axes, [rx,tx], [first_rx,first_tx],
                    [f'PC -> RTL RX: first byte {byte_label}', f'RTL TX -> PC: decoded echo {byte_label}'],
                    ['#286bc3','#087655']):
        ax.step(t, values, where='post', color=color, linewidth=1.8)
        ax.set_title(title, loc='left', fontsize=12)
        ax.set(ylim=(-.25,1.75), yticks=[0,1], ylabel='Logic level')
        ax.grid(alpha=.25)
        for i, bit in enumerate(bits):
            begin = start + i * bit_us
            ax.axvline(begin, color='#999999', linestyle=':', alpha=.45)
            label = f'D{i-1}: {bit}' if 0 < i < 9 else ('start: 0' if i == 0 else 'stop: 1')
            ax.text(begin + bit_us/2, 1.28, label, ha='center', fontsize=8)
    axes[1].set_xlim(max(0,first_rx-2), first_tx + 10*bit_us + 2)
    axes[1].set_xlabel('Simulation time (microseconds)')
    fig.text(.09, .075, 'Verified: 11 bytes echoed exactly, 0 framing errors, 0 FIFO overflows.', fontsize=12)
    fig.text(.09, .035, 'Captured from the RTL simulator. This is not a physical FPGA demonstration.', fontsize=10, color='#666666')
    fig.savefig(out / 'waveform.png')
    plt.close(fig)


def main():
    setup()
    from cocotb_tools.runner import Icarus
    class IcarusVCD(Icarus):
        def _test_command(self):
            return [[('-vcd' if arg in ('-none','-fst') else arg) for arg in cmd]
                    for cmd in super()._test_command()]
    work = ROOT / 'build' / 'uart_ascii'
    out = ROOT / 'artifacts' / 'uart_example'
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    sources = sorted((ROOT / 'projects' / '01_uart_fifo' / 'rtl').glob('*.v'))
    dump = work / 'wave_dump.v'
    dump.write_text('`timescale 1ns/1ps\nmodule wave_dump; initial begin '
                    '$dumpfile("uart_ascii.vcd"); $dumpvars(0, uart_echo); end endmodule\n')
    runner = IcarusVCD()
    runner.build(sources=[*sources,dump], hdl_toplevel='uart_echo',
                 parameters={'CLKS_PER_BIT':434, 'FIFO_DEPTH':8}, build_dir=work,
                 always=True, build_args=['-g2012','-s','wave_dump'],
                 timescale=('1ns','1ps'), log_file=out / 'build.log')
    xml = work / 'results.xml'
    runner.test(hdl_toplevel='uart_echo', test_module='test_ascii', test_dir=work,
                results_xml=str(xml), seed=20261209, log_file=out / 'test.log')
    assert xml.exists(), 'Simulator produced no test results; inspect artifacts/uart_example/test.log'
    tests = list(ET.parse(xml).getroot().iter('testcase'))
    assert len(tests) == 1 and tests[0].find('failure') is None and tests[0].find('error') is None
    result = json.loads((out / 'result.json').read_text())
    result['source_sha256'] = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
                               for p in [*sources, EXAMPLE / 'test_ascii.py']}
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    plot(out, result)
    text = ('UART example — actual RTL simulation\n'
            f'Clock: {result["clock_hz"]/1e6:g} MHz; baud: {result["baud"]:.2f}; format: 8N1\n'
            f'PC -> RTL: {result["input"]}\n'
            f'RTL -> PC: {result["output"]}\n'
            f'Bytes: {result["received_bytes"]}; framing errors: {result["frame_errors"]}; '
            f'FIFO overflows: {result["overflows"]}\n'
            'PASS: transmitted and independently decoded byte streams match.\n')
    (out / 'result.txt').write_text(text)
    print(text)


if __name__ == '__main__':
    main()
