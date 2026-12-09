import random
import cocotb
from common import evidence_csv, reset, settle, tick


async def initialize(dut):
    for name in ('s_axi_awvalid', 's_axi_wvalid', 's_axi_bready',
                 's_axi_arvalid', 's_axi_rready', 's_axis_tvalid', 's_axis_tlast',
                 's_axi_awaddr', 's_axi_wdata', 's_axi_wstrb', 's_axi_araddr', 's_axis_tdata'):
        getattr(dut, name).value = 0
    await reset(dut)


async def channel(dut, prefix):
    valid = getattr(dut, prefix + 'valid')
    ready = getattr(dut, prefix + 'ready')
    valid.value = 1
    for _ in range(100):
        await settle()
        accepted = int(ready.value)
        await tick(dut)
        if accepted:
            valid.value = 0
            return
    raise AssertionError('Channel timeout: ' + prefix)


async def write(dut, addr, data, strobe=15, order='aw', stall=3):
    dut.s_axi_awaddr.value = addr
    dut.s_axi_wdata.value = data
    dut.s_axi_wstrb.value = strobe
    if order == 'both':
        dut.s_axi_awvalid.value = 1; dut.s_axi_wvalid.value = 1
        await settle()
        assert int(dut.s_axi_awready.value) and int(dut.s_axi_wready.value)
        await tick(dut)
        dut.s_axi_awvalid.value = 0; dut.s_axi_wvalid.value = 0
    else:
        first, second = ('s_axi_aw', 's_axi_w') if order == 'aw' else ('s_axi_w', 's_axi_aw')
        await channel(dut, first)
        for _ in range(4):
            await tick(dut)
            assert int(dut.s_axi_bvalid.value) == 0, 'Response before both AW and W'
        await channel(dut, second)
    for _ in range(100):
        await settle()
        if int(dut.s_axi_bvalid.value):
            break
        await tick(dut)
    else:
        raise AssertionError('Write response timeout')
    resp = int(dut.s_axi_bresp.value)
    for _ in range(stall):
        await tick(dut)
        assert int(dut.s_axi_bvalid.value) and int(dut.s_axi_bresp.value) == resp
        assert not int(dut.s_axi_awready.value) and not int(dut.s_axi_wready.value)
    dut.s_axi_bready.value = 1
    await tick(dut)
    dut.s_axi_bready.value = 0
    return resp


async def read(dut, addr, stall=3):
    dut.s_axi_araddr.value = addr
    await channel(dut, 's_axi_ar')
    await settle()
    assert int(dut.s_axi_rvalid.value)
    result = int(dut.s_axi_rdata.value), int(dut.s_axi_rresp.value)
    for _ in range(stall):
        await tick(dut)
        assert int(dut.s_axi_rvalid.value)
        assert (int(dut.s_axi_rdata.value), int(dut.s_axi_rresp.value)) == result
        assert not int(dut.s_axi_arready.value)
    dut.s_axi_rready.value = 1
    await tick(dut)
    dut.s_axi_rready.value = 0
    return result


async def sample(dut, value, last=False):
    dut.s_axis_tdata.value = value
    dut.s_axis_tlast.value = last
    dut.s_axis_tvalid.value = 1
    for _ in range(100):
        await settle()
        accepted = int(dut.s_axis_tready.value)
        await tick(dut)
        if accepted:
            dut.s_axis_tvalid.value = 0
            return
    raise AssertionError('Stream timeout')


@cocotb.test()
async def register_protocol_and_packet_scoreboard(dut):
    await initialize(dut)
    rng = random.Random(20261209)
    assert await read(dut, 0) == (0, 0)
    assert not int(dut.s_axis_tready.value)
    # Upper byte writes and zero strobe have no effect on the control bits.
    assert await write(dut, 0, 1, strobe=8, order='w') == 0
    assert await read(dut, 0) == (0, 0)
    assert await write(dut, 0, 1, strobe=0, order='aw') == 0
    assert await read(dut, 0) == (0, 0)
    assert await write(dut, 0, 1, strobe=1, order='both') == 0
    assert await read(dut, 0) == (1, 0)
    for addr in (1, 4, 0x80):
        assert await write(dut, addr, 3, order=rng.choice(['aw', 'w', 'both'])) == 2
    assert await read(dut, 1) == (0, 2)
    assert await read(dut, 0x80) == (0, 2)
    assert await read(dut, 0) == (1, 0)
    rows = []
    for packet in range(40):
        values = [rng.randrange(65536) for _ in range(rng.randrange(1, 33))]
        total = 0
        for n, value in enumerate(values):
            for _ in range(rng.randrange(3)):
                await tick(dut)
            await sample(dut, value, last=n == len(values)-1)
            total += value
            if n < len(values)-1 and n % 7 == 0:
                assert await read(dut, 4) == (n+1, 0)
                assert await read(dut, 8) == (total, 0)
        assert await read(dut, 4) == (0, 0)
        assert await read(dut, 8) == (0, 0)
        count, resp = await read(dut, 0x0c)
        actual_sum, sum_resp = await read(dut, 0x10)
        assert resp == sum_resp == 0 and count == len(values) and actual_sum == sum(values)
        assert await read(dut, 0x14) == (packet+1, 0)
        rows.append({'packet': packet+1, 'samples': count, 'rtl_sum': actual_sum, 'reference_sum': sum(values)})
    evidence_csv('axi_packets.csv', ['packet', 'samples', 'rtl_sum', 'reference_sum'], rows)
    # Disabling preserves partial packet state, and creates stream backpressure.
    await sample(dut, 7)
    assert await write(dut, 0, 0, order='w') == 0
    dut.s_axis_tvalid.value = 1; dut.s_axis_tdata.value = 99
    for _ in range(5):
        await tick(dut)
        assert not int(dut.s_axis_tready.value)
    dut.s_axis_tvalid.value = 0
    assert await read(dut, 4) == (1, 0) and await read(dut, 8) == (7, 0)
    assert await write(dut, 0, 3, order='aw') == 0
    for addr in (4, 8, 0x0c, 0x10, 0x14):
        assert await read(dut, addr) == (0, 0)


@cocotb.test()
async def clear_collision_snapshot_and_reset_pending(dut):
    await initialize(dut)
    await write(dut, 0, 1)
    await sample(dut, 17)
    # Read response must remain a snapshot while the underlying counter changes.
    dut.s_axi_araddr.value = 8
    await channel(dut, 's_axi_ar')
    await sample(dut, 23)
    assert int(dut.s_axi_rdata.value) == 17 and int(dut.s_axi_rvalid.value)
    dut.s_axi_rready.value = 1; await tick(dut); dut.s_axi_rready.value = 0
    assert await read(dut, 8) == (40, 0)
    # Capture AW/W, then present a sample on the exact clear-commit cycle.
    dut.s_axi_awaddr.value = 0; dut.s_axi_awvalid.value = 1
    dut.s_axi_wdata.value = 3; dut.s_axi_wstrb.value = 1; dut.s_axi_wvalid.value = 1
    await tick(dut)
    dut.s_axi_awvalid.value = 0; dut.s_axi_wvalid.value = 0
    dut.s_axis_tvalid.value = 1; dut.s_axis_tdata.value = 99
    await settle()
    assert not int(dut.s_axis_tready.value), 'Clear must stall incoming data'
    await tick(dut)
    await settle()
    assert int(dut.s_axis_tready.value)
    await tick(dut)  # Held sample is accepted after clear, exactly once.
    dut.s_axis_tvalid.value = 0; dut.s_axi_bready.value = 1
    await tick(dut); dut.s_axi_bready.value = 0
    assert await read(dut, 4) == (1, 0) and await read(dut, 8) == (99, 0)
    # Reset when only the write address has been accepted: no stale response later.
    dut.s_axi_awaddr.value = 0; await channel(dut, 's_axi_aw')
    await reset(dut)
    assert not int(dut.s_axi_bvalid.value) and not int(dut.s_axi_rvalid.value)
    assert await read(dut, 0) == (0, 0)
    assert await write(dut, 0, 1, order='w') == 0
