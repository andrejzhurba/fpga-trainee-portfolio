# FPGA RTL learning portfolio

[![RTL verification](https://github.com/andrejzhurba/fpga-trainee-portfolio/actions/workflows/verify.yml/badge.svg)](https://github.com/andrejzhurba/fpga-trainee-portfolio/actions/workflows/verify.yml)

Three small, synthesizable RTL projects with Python reference models and automated
verification, aligned with the [Incode Group Trainee / Junior FPGA vacancy](https://djinni.co/jobs/861270-trainee-junior-fpga-engineer/).

**Status:** Educational, AI-assisted implementations prepared on 9 December 2026.
Results are validated in RTL simulation, lint and generic synthesis. Hardware
bring-up and vendor timing analysis are future work.

| Project | Implementation | What it demonstrates |
| --- | --- | --- |
| [UART + FIFO](projects/01_uart_fifo/README.md) | Verilog, 8N1 RX/TX, single-clock FIFO | FSMs, counters, synchronization, byte ordering and error handling |
| [Streaming FIR](projects/02_fir_stream/README.md) | SystemVerilog, signed Q1.15 FIR | DSP basics, width/sign handling, Python integer model, backpressure |
| [AXI packet statistics](projects/03_axi_stream_stats/README.md) | SystemVerilog, AXI4-Lite + AXI4-Stream | Independent bus channels, byte strobes, stable responses, register mapping |

For learning, start with UART, then FIR, then the AXI peripheral.

For the job application, the primary case study is a **sensor-signal FIR**:
the captured RTL output preserves a modeled 100 Hz signal and attenuates a
1400 Hz interferer. Run `make verify` and `make sensor-example`, then read the
[vacancy mapping and personal work checklist](docs/application_project_ru.md).
This uses a synthetic sensor model rather than a physical ADC.

Measured on the captured RTL trace: the 1400 Hz interferer is attenuated by
**20.58 dB**, while the 100 Hz component changes by **0.08 dB**. All 256 output
samples exactly match the integer reference. These figures apply to this test signal.

![Sensor-model input and captured RTL output](artifacts/fir_sensor/comparison.png)

For one concrete executable example, run `make uart-example`: the UART RTL at
50 MHz receives and echoes **Hello FPGA!**. See the
[example walkthrough](examples/uart_ascii/README_RU.md) and its
[captured result](artifacts/uart_example/result.txt).

```mermaid
flowchart LR
    A[Python stimulus and reference models] --> B[cocotb testbench]
    B --> C[RTL simulator]
    C --> D[Assertions and CSV traces]
    D --> E[Plots and simulation video]
    F[Verilator lint] --> G[RTL checks]
    H[Yosys generic synthesis] --> G
```

## Run locally

On Ubuntu/Linux with Python 3.11+ (validated here with Python 3.13):

```bash
bash scripts/setup.sh
make verify
```

The setup creates an isolated `.venv`. If system HDL tools are unavailable, it
downloads and extracts the Ubuntu/Debian packages into `.tools`, without sudo.
This fallback needs matching host runtime libraries. Alternatively install
`iverilog`, `verilator`, `yosys` and `ffmpeg` with your package manager.

```bash
make test                         # Icarus Verilog + cocotb
make lint                         # Verilator -Wall, warnings treated as errors
make synth                        # Yosys + ABC generic synthesis
make demo                         # Plots and a 24-second simulation-results video
make test SIM=verilator           # Additional simulator check
.venv/bin/python scripts/run_tests.py --case uart
```

Use Verilator 5.036 or newer for the additional cocotb simulation. This workspace
was also checked with 5.054; Ubuntu's 5.032 binary crashed while finishing UART
event callbacks, so it is suitable here for lint rather than this optional run.
If Conda is installed, an optional pinned binary can be added without changing
the system installation:

```bash
conda create -y --prefix .tools/verilator --no-deps https://conda.anaconda.org/conda-forge/linux-64/verilator-5.054-py313pl5321h6885913_0.conda
make test SIM=verilator
```

That binary is for Linux x86-64 and requires compatible host libraries. The
scripts use the host G++/ar through local aliases; this is not a general Conda
environment with all dependencies installed.

Generated simulator logs and waves live in `build/`. For Icarus, open
`build/icarus/uart/waveform.vcd` in GTKWave. GTKWave is optional. Shared result
data, portable synthesis summaries and media are in `artifacts/`.

The suite contains **10 test scenarios across 6 configurations**, including a
FIFO of depth 1 and depth 5, even and odd UART baud dividers, randomized traffic,
signed arithmetic boundaries and AXI response stalls. Fixed seeds make inputs
reproducible. Test counts describe scenarios, not code coverage or a formal proof.

## Inspect the results

- [UART trace](artifacts/uart.png)
- [FIR signal and frequency response](artifacts/fir.png)
- [AXI packet scoreboard](artifacts/axi.png)
- [Simulation demonstration video](artifacts/portfolio_demo.mp4)
- [Verification report](artifacts/verification.md)
- [Raw CSV evidence](artifacts/data)

These plots use data captured during passing RTL tests. The FIR frequency curve
is an analytical response of the documented coefficients, separately labelled.
The video shows simulation results and does not depict a physical FPGA board.

## Learning material

- [Начать здесь: учебный маршрут и задания](docs/learning_path_ru.md)
- [Вопросы для технического собеседования](docs/interview_ru.md)
- [Что подтверждено и чего пока нет](docs/evidence.md)
- [Как опубликовать на GitHub и записать личную демонстрацию](docs/publish_ru.md)

GitHub Actions runs the RTL tests, lint, generic synthesis and both practical
examples. Open the status badge above for the current hosted result.

## Engineering limits

The UART has an integer baud divider, one sample per bit and no flow control.
The FIFO is synchronous and uses a combinational read. FIR coefficients are
fixed, and history advances only on input transfers. AXI statistics wrap modulo
2^32 and register reads are individual snapshots. There is no DMA, CPU software,
cross-clock FIFO, vendor IP or physical SoC integration.

Yosys summaries count generic gates and registers. They are not vendor LUT/DSP
utilization, Fmax, static timing analysis or a board-ready bitstream. Vivado and
Quartus have not been used or validated in this workspace.
