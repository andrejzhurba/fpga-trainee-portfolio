# Verification results

Generated: 2026-12-09T17:02:45.509895+02:00

AI-assisted learning examples. No hardware bring-up or personal learner competence is established by this report.

| Check | Result |
| --- | --- |
| Icarus/cocotb | 10 tests across 6 configurations passed |
| Verilator/cocotb | Same 10 tests passed; UART tests run in separate simulator processes |
| Verilator lint | 3 top modules, zero warnings |
| Yosys + ABC | 3 designs synthesized; check -assert passed |

| Design | Generic cells (including hierarchy) |
| --- | ---: |
| uart_echo | 886 |
| fir_stream | 508 |
| axi_stream_stats | 1030 |

Cell counts are generic gate/register counts, not FPGA LUT/DSP usage or clock-frequency results.

Tool versions:

- Icarus Verilog version 12.0 (stable) ()
- Verilator 5.054 2026-11-01 rev conda-forge build 
- Yosys 0.52 (git sha1 fee39a3284c90249e1d9684cf6944ffbbcbb8f90)
- 3.13.13
- 2.0.1

Raw trace data: 28 UART frames, 256 FIR samples and 40 completed AXI packets.
FIR output and packet sums exactly match their independent integer models.

Source hashes are in [manifest.json](reports/manifest.json). No coverage percentage or formal proof is claimed.
