from collections import deque
import os
import random
import cocotb
from common import reset, settle, tick


@cocotb.test()
async def full_empty_wrap_and_random(dut):
    depth = int(os.environ['TEST_DEPTH'])
    rng = random.Random(20261209)
    dut.in_valid.value = 0
    dut.in_data.value = 0
    dut.out_ready.value = 0
    await reset(dut)
    queue = deque()
    pushed = popped = full_cycles = 0
    # Directed fill/drain, then randomized simultaneous traffic including full refusal.
    for n in range(3000):
        valid = n < depth + 4 or (n >= 2 * depth + 8 and rng.random() < .72)
        ready = n >= depth + 4 and (n < 2 * depth + 8 or rng.random() < .65)
        data = rng.randrange(256)
        dut.in_valid.value = valid
        dut.in_data.value = data
        dut.out_ready.value = ready
        await settle()
        assert int(dut.level.value) == len(queue)
        assert int(dut.in_ready.value) == (len(queue) < depth)
        assert int(dut.out_valid.value) == bool(queue)
        pop = ready and bool(queue)
        push = valid and len(queue) < depth
        if len(queue) == depth:
            full_cycles += 1
        if queue:
            assert int(dut.out_data.value) == queue[0]
        if pop:
            queue.popleft(); popped += 1
        if push:
            queue.append(data); pushed += 1
        await tick(dut)
    assert pushed > 100 and popped > 100 and full_cycles > 0
    # Reset discards buffered data.
    dut.in_valid.value = 0
    await reset(dut)
    assert int(dut.level.value) == 0 and int(dut.out_valid.value) == 0

