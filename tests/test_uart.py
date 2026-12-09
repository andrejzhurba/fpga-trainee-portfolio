import os
import random
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, Timer
from common import evidence_csv

CPB = int(os.environ['TEST_CLKS_PER_BIT'])
PERIOD = 10


async def clocks(dut, count):
    await ClockCycles(dut.clk, count)
    await Timer(1, unit='ns')


async def start(dut, tx_enable=1):
    dut.rx_i.value = 1
    dut.tx_enable.value = tx_enable
    dut.rst.value = 1
    # Python clock implementation also works across test resets in Verilator 5.032.
    clock_task = cocotb.start_soon(Clock(dut.clk, PERIOD, unit='ns', impl='py').start())
    await clocks(dut, 5)
    dut.rst.value = 0
    await clocks(dut, 5)
    return clock_task


async def send(dut, byte, stop=1, bit_ns=None):
    duration = bit_ns or CPB * PERIOD
    for bit in [0, *[(byte >> i) & 1 for i in range(8)], stop]:
        dut.rx_i.value = bit
        await Timer(duration, unit='ns')
    dut.rx_i.value = 1


async def receive(dut, count):
    result = []
    for _ in range(count):
        await FallingEdge(dut.tx_o)
        await Timer(CPB * PERIOD * 1.5, unit='ns')
        byte = 0
        for bit in range(8):
            byte |= int(dut.tx_o.value) << bit
            await Timer(CPB * PERIOD, unit='ns')
        assert int(dut.tx_o.value) == 1, 'TX stop bit is low'
        result.append(byte)
    return result


async def capture(dut, rows):
    n = 0
    while True:
        await RisingEdge(dut.clk)
        await Timer(1, unit='ns')
        rows.append({'cycle': n, 'rx': int(dut.rx_i.value), 'tx': int(dut.tx_o.value),
                     'received': int(dut.rx_count.value)})
        n += 1


@cocotb.test()
async def echo_random_bytes_and_baud_tolerance(dut):
    clock_task = await start(dut)
    rng = random.Random(861270)
    values = [0, 255, 85, 170, *[rng.randrange(256) for _ in range(24)]]
    rows = []
    capture_task = cocotb.start_soon(capture(dut, rows))
    receiver = cocotb.start_soon(receive(dut, len(values)))
    # Back-to-back frames; +/- 2% transmitter clock mismatch and arbitrary phase.
    for i, byte in enumerate(values):
        await send(dut, byte, bit_ns=CPB * PERIOD * [1, 1.02, .98][i % 3])
    await clocks(dut, CPB * 25)
    assert receiver.done(), 'Missing echoed bytes'
    assert receiver.result() == values
    assert int(dut.rx_count.value) == len(values)
    assert int(dut.frame_errors.value) == 0 and int(dut.overflows.value) == 0
    capture_task.cancel()
    if CPB == 16:
        evidence_csv('uart_trace.csv', ['cycle', 'rx', 'tx', 'received'], rows)
    clock_task.cancel()
    await Timer(1, unit='ns')


@cocotb.test()
async def false_start_bad_stop_and_overflow(dut):
    clock_task = await start(dut, tx_enable=0)
    # Glitch shorter than half a bit must not become a byte.
    dut.rx_i.value = 0
    await clocks(dut, 2)
    dut.rx_i.value = 1
    await clocks(dut, CPB * 12)
    assert int(dut.rx_count.value) == 0
    await send(dut, 0x55, stop=0)
    await clocks(dut, CPB * 12)
    assert int(dut.frame_errors.value) == 1 and int(dut.rx_count.value) == 0
    values = [17, 34, 51, 68, 85, 102]
    for byte in values:
        await send(dut, byte)
        await clocks(dut, CPB)
    await clocks(dut, CPB * 2)
    assert int(dut.rx_count.value) == 6 and int(dut.overflows.value) == 2
    receiver = cocotb.start_soon(receive(dut, 4))
    dut.tx_enable.value = 1
    await clocks(dut, CPB * 50)
    assert receiver.done() and receiver.result() == values[:4]
    dut.rst.value = 1
    await clocks(dut, 4)
    assert int(dut.tx_o.value) == 1
    assert int(dut.rx_count.value) == 0 and int(dut.overflows.value) == 0
    clock_task.cancel()
    await Timer(1, unit='ns')

