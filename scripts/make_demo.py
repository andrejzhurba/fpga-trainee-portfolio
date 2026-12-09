"""Render actual RTL test traces into plots and an explicitly labelled demo."""
import csv
import json
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.animation import FFMpegWriter
from evidence import source_hashes
from tool_env import ROOT, setup

OUT = ROOT / 'artifacts'
COLORS = {'bg': '#0d1726', 'panel': '#152238', 'text': '#ebf1fb',
          'muted': '#a9b8ce', 'blue': '#66bbff', 'green': '#59ddba', 'orange': '#ffb66b'}


def load(name):
    with (OUT / 'data' / name).open() as f:
        return {key: np.array([int(row[key]) for row in rows])
                for rows in [list(csv.DictReader(f))] for key in rows[0]}


def style():
    plt.rcParams.update({'figure.facecolor': COLORS['bg'], 'axes.facecolor': COLORS['panel'],
        'axes.edgecolor': '#3d4b60', 'text.color': COLORS['text'], 'axes.labelcolor': COLORS['muted'],
        'xtick.color': COLORS['muted'], 'ytick.color': COLORS['muted'], 'grid.color': '#3d4b60',
        'font.family': 'DejaVu Sans', 'font.size': 11, 'axes.titlesize': 13})


def canvas(title, subtitle):
    fig, axes = plt.subplots(2, 1, figsize=(12.8, 7.2), dpi=100)
    fig.subplots_adjust(left=.09, right=.97, bottom=.12, top=.77, hspace=.46)
    fig.text(.06, .94, title, fontsize=23, weight='bold')
    fig.text(.06, .885, subtitle, fontsize=12, color=COLORS['muted'])
    fig.text(.06, .835, 'AI-assisted learning project  |  RTL simulation  |  No FPGA hardware used',
             fontsize=10, color=COLORS['green'])
    fig.text(.06, .035, 'Incode Group trainee preparation • reproducible cocotb / Python evidence',
             fontsize=10, color=COLORS['muted'])
    for ax in axes:
        ax.grid(alpha=.35)
    return fig, axes


def figures():
    uart, fir, axi = load('uart_trace.csv'), load('fir_samples.csv'), load('axi_packets.csv')
    assert np.array_equal(fir['rtl_output'], fir['reference'])
    assert np.array_equal(axi['rtl_sum'], axi['reference_sum'])
    result = []
    fig, axes = canvas('01  UART + FIFO', '8N1 frames • synchronized RX • buffered byte echo')
    limit = min(380, len(uart['cycle']))
    t = uart['cycle'][:limit]
    axes[0].step(t, uart['rx'][:limit], where='post', color=COLORS['blue'], label='RX input')
    axes[0].step(t, uart['tx'][:limit] + 1.8, where='post', color=COLORS['green'], label='TX echo + offset')
    axes[0].set(yticks=[0,1,1.8,2.8], yticklabels=['RX 0','RX 1','TX 0','TX 1'], ylim=(-.3,3.1),
                xlabel='Clock cycle (10 ns per cycle)', title='First received byte and its transmitted echo')
    axes[0].legend(loc='upper right', facecolor=COLORS['panel'], edgecolor='#3d4b60')
    axes[1].step(uart['cycle'], uart['received'], where='post', color=COLORS['orange'])
    axes[1].set(xlabel='Clock cycle', ylabel='Accepted UART frames', title='28 test bytes: all echoed in order')
    cursor = axes[0].axvline(0, color='white', alpha=.45)
    fig.savefig(OUT / 'uart.png')
    result.append((fig, cursor, float(t[-1])))
    fig, axes = canvas('02  Fixed-point FIR', 'Q1.15 • [1, 3, 3, 1] / 8 • ready/valid backpressure')
    n = fir['sample']
    axes[0].plot(n, fir['input']/32768, color=COLORS['blue'], alpha=.55, label='Two-tone input')
    axes[0].plot(n, fir['rtl_output']/32768, color=COLORS['green'], linewidth=2, label='Captured RTL output')
    axes[0].set(xlabel='Accepted sample index', ylabel='Q1.15 value', title='256 outputs exactly match the integer reference')
    axes[0].legend(loc='upper right', facecolor=COLORS['panel'], edgecolor='#3d4b60')
    frequency = np.linspace(0, .5, 512)
    response = np.abs(np.exp(-2j*np.pi*frequency[:,None]*np.arange(4)) @ np.array([1,3,3,1])/8)
    axes[1].plot(frequency, 20*np.log10(np.maximum(response, 1e-6)), color=COLORS['orange'])
    axes[1].set(xlabel='Frequency / accepted sample rate', ylabel='Magnitude (dB)', ylim=(-65,3),
                title='Analytical coefficient response (not a hardware measurement)')
    for f in (.025, .35):
        axes[1].axvline(f, color=COLORS['muted'], linestyle=':', alpha=.6)
    cursor = axes[0].axvline(0, color='white', alpha=.45)
    fig.savefig(OUT / 'fir.png')
    result.append((fig, cursor, float(n[-1])))
    fig, axes = canvas('03  AXI packet statistics', 'AXI4-Lite control • AXI4-Stream data • independent AW/W handshakes')
    packet = axi['packet']
    axes[0].bar(packet, axi['rtl_sum'], color=COLORS['green'], alpha=.7, label='RTL packet sum')
    axes[0].plot(packet, axi['reference_sum'], 'o', color=COLORS['blue'], markersize=3, label='Python reference')
    axes[0].set(xlabel='Completed packet', ylabel='Unsigned sum', title='40 randomized packets: exact sum and length checks')
    axes[0].legend(loc='upper right', facecolor=COLORS['panel'], edgecolor='#3d4b60')
    axes[1].bar(packet, axi['samples'], color=COLORS['orange'])
    axes[1].set(xlabel='Completed packet', ylabel='Samples per packet', title='Control tests: WSTRB, stalls, invalid addresses, clear collision, reset')
    cursor = axes[0].axvline(1, color='white', alpha=.45)
    fig.savefig(OUT / 'axi.png')
    result.append((fig, cursor, float(packet[-1])))
    return result


def report():
    reports = OUT / 'reports'
    test = json.loads((reports / 'tests_icarus.json').read_text())
    assert len(test['cases']) == 6 and test['passed'] == 10, 'Run the complete make test first'
    assert test['source_sha256'] == source_hashes(), 'RTL/tests changed: run make test again'
    for action in ('lint', 'synth'):
        data = json.loads((reports / f'{action}.json').read_text())
        assert len(data['passed']) == 3 and data['source_sha256'] == source_hashes(False), f'Run make {action} again'
    versions = {}
    for name, cmd in {'iverilog':['iverilog','-V'], 'verilator':['verilator','--version'], 'yosys':['yosys','-V']}.items():
        process = subprocess.run(cmd, text=True, capture_output=True, check=True)
        versions[name] = process.stdout.splitlines()[0]
    versions['python'] = sys.version.split()[0]
    import cocotb
    versions['cocotb'] = cocotb.__version__
    payload = {'generated': datetime.now(ZoneInfo('Europe/Kyiv')).isoformat(),
               'scope':'RTL simulation, static lint and generic synthesis; no FPGA hardware',
               'versions':versions, 'source_sha256':source_hashes()}
    (reports / 'manifest.json').write_text(json.dumps(payload, indent=2) + '\n')
    text = '# Verification results\n\n' + f'Generated: {payload["generated"]}\n\n'
    text += 'AI-assisted learning examples. No hardware bring-up or personal learner competence is established by this report.\n\n'
    text += '| Check | Result |\n| --- | --- |\n| Icarus/cocotb | 10 tests across 6 configurations passed |\n'
    extra = reports / 'tests_verilator.json'
    if extra.exists():
        data = json.loads(extra.read_text())
        if data.get('source_sha256') == source_hashes() and len(data['cases']) == 6 and data['passed'] == 10:
            text += '| Verilator/cocotb | Same 10 tests passed; UART tests run in separate simulator processes |\n'
    text += '| Verilator lint | 3 top modules, zero warnings |\n| Yosys + ABC | 3 designs synthesized; check -assert passed |\n\n'
    text += '| Design | Generic cells (including hierarchy) |\n| --- | ---: |\n'
    for top in ('uart_echo', 'fir_stream', 'axi_stream_stats'):
        stats = json.loads((reports / f'synth_{top}.json').read_text())
        text += f'| {top} | {stats["design"]["num_cells"]} |\n'
    text += '\nCell counts are generic gate/register counts, not FPGA LUT/DSP usage or clock-frequency results.\n\n'
    text += 'Tool versions:\n\n' + '\n'.join('- ' + v for v in versions.values()) + '\n\n'
    text += 'Raw trace data: 28 UART frames, 256 FIR samples and 40 completed AXI packets.\n'
    text += 'FIR output and packet sums exactly match their independent integer models.\n\n'
    text += 'Source hashes are in [manifest.json](reports/manifest.json). No coverage percentage or formal proof is claimed.\n'
    (OUT / 'verification.md').write_text(text)


def main():
    setup()
    OUT.mkdir(exist_ok=True)
    report()
    style()
    scenes = figures()
    writer = FFMpegWriter(fps=8, codec='libx264', extra_args=['-pix_fmt','yuv420p','-movflags','+faststart'])
    with writer.saving(scenes[0][0], str(OUT / 'portfolio_demo.mp4'), dpi=100):
        for fig, cursor, end in scenes:
            writer.fig = fig
            progress = fig.text(.96,.035,'', ha='right', fontsize=10, color=COLORS['green'])
            for frame in range(64):
                x = end * frame / 63
                cursor.set_xdata([x,x])
                progress.set_text(f'{frame+1:02d}/64')
                writer.grab_frame()
    for fig, _, _ in scenes:
        plt.close(fig)
    print('Created 3 PNG plots, a verification manifest and a 24-second MP4 from RTL traces.')


if __name__ == '__main__':
    main()
