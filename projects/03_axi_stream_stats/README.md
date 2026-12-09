# AXI4-Lite-controlled AXI4-Stream packet statistics

This peripheral accumulates unsigned 16-bit samples. `TLAST` completes a packet,
publishes its sample count and sum, and clears the current packet's accumulators.
It is a peripheral-level bus exercise, not a Zynq/SoC or DMA integration project.

| Byte offset | Register | Access | Meaning |
| --- | --- | --- | --- |
| `0x00` | CONTROL | RW | bit 0: enable; writing bit 1: clear all statistics |
| `0x04` | CURRENT_COUNT | RO | Samples since the previous TLAST |
| `0x08` | CURRENT_SUM | RO | Sum of current packet samples |
| `0x0C` | LAST_COUNT | RO | Sample count of most recent completed packet |
| `0x10` | LAST_SUM | RO | Sum of most recent completed packet |
| `0x14` | PACKET_COUNT | RO | Completed packet count |

All registers and packet sums wrap modulo 2^32. Reset disables collection and
zeros the registers. Clearing requires `WSTRB[0]`; it is a command, not a stored
bit. Writing control value 3 both enables and clears, whereas value 2 clears and
disables. Upper bytes and reserved bits are ignored. Unsupported or misaligned
addresses and writes to read-only registers return `SLVERR`; legal accesses return
`OKAY`. A zero-strobe write to a legal control address succeeds without changes.

AW and W channels are independent: their handshakes may occur in either order.
The peripheral retains each payload until both have arrived, then issues a
single B response. Only one outstanding write and one outstanding read are
supported; it does not accept a replacement response in the same cycle that an
old response is consumed. B and R responses remain stable while their READY is
low.

`TREADY=enable`, except during the clear command's commit cycle. On that cycle
the stream is stalled so an acknowledged sample is never silently lost during
clear. A simultaneous disabling write and stream transfer uses the old enable
state: an accepted sample still counts. TLAST matters only on an accepted sample.
Separate register reads are individual snapshots, not an atomic multi-register
snapshot. Software should disable collection if it needs a coherent group of
register values across multiple reads.

The cocotb bus driver checks AW-first, W-first and simultaneous writes, WSTRB,
invalid addresses, stalled B/R responses, disabled stream traffic, partial packet
preservation, a clear/sample collision, reset with a pending write address and
40 randomized packets against a Python sum/count scoreboard.

![Packet statistics from the actual RTL simulation](../../artifacts/axi.png)

```bash
.venv/bin/python scripts/run_tests.py --case axi
```

Limitations: one clock, no AXI bursts, IDs, DMA, TKEEP or TUSER, no CPU firmware,
no vendor interconnect validation or formal AXI protocol proof. The address port
is 8 bits; an integrating interconnect must decode and pass the local offset.

Before claiming this skill, explain why assuming AWVALID and WVALID arrive
together is incorrect and why a response has to be held until READY.
