"""A PC sends an ASCII message; decode the DUT's serial TX independently."""
import csv
import json
import os
from pathlib import Path
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, Timer
from cocotb.utils import get_sim_time

CLOCK_NS = 20
CLKS_PER_BIT = 434
BIT_NS = CLOCK_NS * CLKS_PER_BIT
MESSAGE = b'Hello FPGA!'


async def send_byte(dut, byte):
    # Start bit, eight data bits LSB first, then stop bit.
    for bit in [0, *[(byte >> i) & 1 for i in range(8)], 1]:
        dut.rx_i.value = bit
        await Timer(BIT_NS, unit='ns')


async def read_tx(dut):
    received = bytearray()
    for _ in MESSAGE:
        await FallingEdge(dut.tx_o)
        # Sample the first data bit 1.5 bit periods after the start edge.
        await Timer(BIT_NS * 1.5, unit='ns')
        byte = 0
        for i in range(8):
            byte |= int(dut.tx_o.value) << i
            await Timer(BIT_NS, unit='ns')
        assert int(dut.tx_o.value) == 1, 'TX stop bit must be high'
        received.append(byte)
    return bytes(received)


async def record(dut, rows):
    while True:
        await RisingEdge(dut.clk)
        await Timer(1, unit='ns')
        rows.append({'time_us': float(get_sim_time(unit='us')),
                     'rx': int(dut.rx_i.value), 'tx': int(dut.tx_o.value),
                     'received': int(dut.rx_count.value)})


@cocotb.test()
async def hello_fpga_roundtrip(dut):
    dut.rx_i.value = 1
    dut.tx_enable.value = 1
    dut.rst.value = 1
    clock = cocotb.start_soon(Clock(dut.clk, CLOCK_NS, unit='ns', impl='py').start())
    await ClockCycles(dut.clk, 5)
    await Timer(1, unit='ns')
    dut.rst.value = 0
    await ClockCycles(dut.clk, 5)
    await Timer(1, unit='ns')
    rows = []
    recorder = cocotb.start_soon(record(dut, rows))
    decoder = cocotb.start_soon(read_tx(dut))
    for byte in MESSAGE:
        await send_byte(dut, byte)
    dut.rx_i.value = 1
    await ClockCycles(dut.clk, CLKS_PER_BIT * 15)
    await Timer(1, unit='ns')
    assert decoder.done(), 'Timed out waiting for the echoed message'
    echoed = decoder.result()
    assert echoed == MESSAGE, f'{echoed!r} != {MESSAGE!r}'
    assert int(dut.rx_count.value) == len(MESSAGE)
    assert int(dut.frame_errors.value) == 0
    assert int(dut.overflows.value) == 0
    recorder.cancel()
    clock.cancel()
    await Timer(1, unit='ns')
    out = Path(os.environ['FPGA_PORTFOLIO_ROOT']) / 'artifacts' / 'uart_example'
    out.mkdir(parents=True, exist_ok=True)
    with (out / 'trace.csv').open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=['time_us', 'rx', 'tx', 'received'])
        writer.writeheader()
        writer.writerows(rows)
    result = {'scope': 'Actual RTL simulation; no physical FPGA board',
              'input': MESSAGE.decode('ascii'), 'output': echoed.decode('ascii'),
              'input_hex': MESSAGE.hex(' '), 'output_hex': echoed.hex(' '),
              'clock_hz': 50_000_000, 'clocks_per_bit': CLKS_PER_BIT,
              'baud': 50_000_000 / CLKS_PER_BIT, 'format': '8N1',
              'received_bytes': int(dut.rx_count.value),
              'frame_errors': int(dut.frame_errors.value),
              'overflows': int(dut.overflows.value), 'status': 'PASS'}
    (out / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
