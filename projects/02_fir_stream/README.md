# Signed fixed-point streaming FIR

This four-tap low-pass FIR demonstrates a minimal DSP processing block with a
ready/valid interface:

```text
y[n] = floor((x[n] + 3*x[n-1] + 3*x[n-2] + x[n-3]) / 8)
```

The input and output are signed 16-bit Q1.15 values: an integer `v` represents
`v / 32768`. The exact coefficients are `[1,3,3,1]/8`. Shift-and-add operations
implement multiplication by 3. The 20-bit accumulator contains all intermediate
sums; its range is [-262144, 262136]. After division the result lies within
[-32768, 32767], so saturation is unnecessary for these coefficients.

An arithmetic right shift rounds toward negative infinity: `-1 >>> 3` is `-1`,
not `0`. Python's integer `// 8` models the same behavior. There is no floating
point comparison tolerance: every RTL output must exactly equal the integer
reference.

The delay history advances only when `s_valid && s_ready`. A single output
register holds the result. If the consumer stalls, `m_valid` and `m_data` remain
stable. With uninterrupted input and output readiness, the block accepts one
sample per clock. The first result is placed in the output register at its input
acceptance edge and is available for a downstream transfer on the next edge.
Reset clears history and discards pending output. There is no TLAST or automatic
end-of-stream flush: feed three explicit zeros to obtain a finite signal's tail.

Tests cover impulse response, full-scale positive and negative values, alternating
extremes, 1000 random samples, reset under stall and a 256-sample two-tone signal.
The same input sequence with random stalls must produce the same output sequence.

![RTL signal output and analytical FIR response](../../artifacts/fir.png)

The smooth frequency curve is calculated from the coefficients; the time-domain
output is captured from the RTL test. Frequencies are normalized to the **accepted
sample rate**, not the clock rate when traffic has gaps.

```bash
.venv/bin/python scripts/run_tests.py --case fir
```

Limitations: fixed coefficients, four taps, one clock domain, no vendor DSP
primitive mapping, saturation mode, configurable sample rate or CDC. Generic
synthesis cannot establish a hardware clock frequency.

Before claiming this skill, derive the accumulator range, predict the first four
outputs for a 16384 impulse (`2048, 6144, 6144, 2048`) and explain backpressure.
