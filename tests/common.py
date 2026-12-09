import csv
import os
from pathlib import Path
from cocotb.triggers import Timer


async def tick(dut):
    dut.clk.value = 0
    await Timer(5, unit='ns')
    dut.clk.value = 1
    await Timer(5, unit='ns')
    dut.clk.value = 0


async def settle():
    await Timer(1, unit='ns')


async def reset(dut):
    dut.rst.value = 1
    for _ in range(4):
        await tick(dut)
    dut.rst.value = 0
    await tick(dut)


def evidence_csv(name, fieldnames, rows):
    root = Path(os.environ['FPGA_PORTFOLIO_ROOT'])
    path = root / 'artifacts' / 'data' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def signed16(value):
    return value - 65536 if value & 32768 else value
