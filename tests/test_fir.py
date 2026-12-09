from collections import deque
import math
import random
import cocotb
from common import evidence_csv, reset, settle, signed16, tick


async def exercise(dut, values, seed, evidence=False):
    rng = random.Random(seed)
    dut.s_data.value = 0; dut.s_valid.value = 0; dut.m_ready.value = 0
    await reset(dut)
    history = deque([0, 0, 0], maxlen=3)
    expected = deque()
    rows = []
    index = output_index = 0
    held = False
    previous_stalled = None
    for cycle in range(len(values) * 8 + 100):
        # Keep input VALID and DATA stable until a transfer occurs.
        if not held and index < len(values) and rng.random() < .8:
            held = True
        dut.s_valid.value = held
        dut.s_data.value = values[index] & 0xffff if held else 0
        dut.m_ready.value = rng.random() < .65
        await settle()
        output_valid = int(dut.m_valid.value)
        output = signed16(int(dut.m_data.value))
        if previous_stalled is not None:
            assert output_valid and output == previous_stalled, 'Changed output under backpressure'
        take_output = output_valid and int(dut.m_ready.value)
        take_input = held and int(dut.s_ready.value)
        previous_stalled = output if output_valid and not int(dut.m_ready.value) else None
        if take_output:
            assert expected, 'Unexpected output'
            want = expected.popleft()
            assert output == want, f'{output_index}: {output} != {want}'
            rows.append({'sample': output_index, 'input': values[output_index],
                         'rtl_output': output, 'reference': want, 'cycle': cycle})
            output_index += 1
        if take_input:
            x = values[index]
            expected.append((x + 3 * history[0] + 3 * history[1] + history[2]) // 8)
            history.appendleft(x)
            index += 1
            held = False
        await tick(dut)
        if output_index == len(values):
            break
    assert index == output_index == len(values) and not expected
    if evidence:
        evidence_csv('fir_samples.csv', ['sample', 'input', 'rtl_output', 'reference', 'cycle'], rows)


@cocotb.test()
async def impulse_extremes_and_random_backpressure(dut):
    rng = random.Random(20261209)
    values = [32767, 0, 0, 0, 0, *([32767] * 16), *([-32768] * 16),
              *([32767, -32768] * 12), *[rng.randrange(-32768, 32768) for _ in range(1000)]]
    await exercise(dut, values, 1)
    # Reset with a stalled output discards the previous response and delay history.
    dut.m_ready.value = 0; dut.s_valid.value = 1; dut.s_data.value = 1000
    await tick(dut)
    dut.rst.value = 1
    await tick(dut)
    assert int(dut.m_valid.value) == 0
    dut.s_valid.value = 0
    await exercise(dut, [0] * 8, 2)


@cocotb.test()
async def noisy_signal_matches_integer_reference(dut):
    values = [round(10000 * math.sin(2 * math.pi * .025 * n) +
                    6000 * math.sin(2 * math.pi * .35 * n)) for n in range(256)]
    await exercise(dut, values, 861270, evidence=True)
