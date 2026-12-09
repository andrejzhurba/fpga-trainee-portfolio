# Evidence and scope

Prepared on 9 December 2026 from the supplied correspondence and the public
[vacancy](https://djinni.co/jobs/861270-trainee-junior-fpga-engineer/), retrieved on
the same date. The vacancy explicitly accepts learning projects and does not
require commercial experience. It asks for small HDL modules, testbenches, Python
models, timing diagrams and willingness to learn board tools.

| Claim | Evidence | Limit |
| --- | --- | --- |
| RTL examples exist | `projects/*/rtl/` | Initial implementation was AI-assisted; learner ownership/understanding is not established. |
| Icarus simulation passes | `artifacts/reports/tests_icarus.json`, generated XML/logs in `build/icarus/` | Finite directed and randomized tests; not formal verification. |
| Verilator lint passes | `artifacts/reports/lint.json` | Static RTL checks; no vendor timing result. |
| RTL synthesizes | `artifacts/reports/synth_*.json` and generated Yosys logs | Generic synthesis only; not physical implementation. |
| FIR RTL matches integer model | `artifacts/data/fir_samples.csv` and FIR asserts | Fixed coefficients and tested traffic. |
| Packet statistics match model | `artifacts/data/axi_packets.csv` and AXI asserts | Peripheral exercise; no SoC integration. |
| Demo is reproducible | `scripts/make_demo.py`, CSV inputs | Simulation-results video; not a board video or a personal oral demonstration. |
| Extra Verilator simulation | `artifacts/reports/tests_verilator.json` only if produced by a successful run | A missing report must not be described as success. |
| GitHub CI configuration exists | `.github/workflows/verify.yml` and the README status badge | Hosted status applies to the selected commit and run. |

The generated verification report records tool versions and hashes of RTL/tests.
After changing code, rerun checks before citing the report. Traces describe the
tested design revision, not arbitrary later edits.

**Outside the validated scope:** formal verification, hardware bring-up,
Vivado/Quartus implementation, a physical FPGA board, timing closure, DMA and C
firmware. The initial implementations and tests are AI-assisted educational work.
