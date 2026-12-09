# UART receiver/transmitter with a buffered echo path

The design receives 8N1 UART bytes, buffers them and transmits them in the same
order. It demonstrates a complete, small RTL data path rather than just blinking
an LED.

```mermaid
flowchart LR
    RX[Asynchronous RX pin] --> SYNC[Two-register synchronizer]
    SYNC --> R[RX FSM]
    R --> Q[Synchronous FIFO]
    Q --> T[TX FSM]
    T --> TX[TX pin]
    R --> E[Receive and framing-error counters]
    Q --> O[Overflow counter]
```

`uart_rx.v` synchronizes the input, rejects a short false start, samples the eight
data bits LSB first and validates the stop bit. `uart_tx.v` holds each start,
data and stop bit for `CLKS_PER_BIT` clocks. `sync_fifo.v` supports non-power-of-two
depths through explicit pointer wrap. `uart_echo.v` connects the blocks and
counts received frames, bad stop bits and dropped bytes.

All resets are synchronous, active high. The parameter contract is
`CLKS_PER_BIT >= 8`, `FIFO_DEPTH >= 1`, with internal width parameters left at
their derived defaults. `WIDTH >= 1` for standalone FIFO use. Tests use dividers
16 and 17, and FIFOs of depth 1, 4 and 5; that is not exhaustive parameter testing.

At 50 MHz, a divider of 434 gives approximately 115207 baud. This is a calculation,
not a measured board result. `tx_enable=0` stops accepting new bytes into the TX
FSM; a frame already transmitting finishes. It lets tests intentionally fill the
FIFO. On an eventual board, it can be tied high.

A FIFO transfer requires `valid && ready`. When full, it refuses input even if a
simultaneous output transfer occurs. The upstream UART cannot pause, so a received
byte is dropped and counted if the FIFO is full. Unread memory after reset is
undefined; `out_valid=0` prevents it from being treated as data.

Verification checks 28 bytes with back-to-back frames and simulated transmitter
baud offsets of +/-2%, both divider parities, a false start, an invalid stop bit,
six received bytes into a four-entry paused queue, FIFO ordering and reset.
The generic FIFO has a separate 3000-cycle randomized scoreboard.

![Actual UART simulation trace](../../artifacts/uart.png)

```bash
.venv/bin/python scripts/run_tests.py --case uart
.venv/bin/python scripts/run_tests.py --case fifo
```

Limitations: no parity, break detection, RTS/CTS, oversampling or asynchronous
FIFO. A long low RX line can produce multiple frame errors; the design does not
claim one event per break. A two-register synchronizer is a design technique;
digital simulation does not model metastability or verify an MTBF.

Before claiming this skill, explain why the RX needs synchronization, why a FIFO
does not cure sustained rate mismatch, and why the stop bit has to be validated.
