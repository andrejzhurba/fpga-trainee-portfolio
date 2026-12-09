`timescale 1ns/1ps
`default_nettype none
module uart_echo #(
    parameter integer CLKS_PER_BIT = 434,
    parameter integer FIFO_DEPTH = 8
) (
    input wire clk, input wire rst, input wire rx_i, output wire tx_o,
    // tx_enable allows the testbench to exercise queue saturation explicitly.
    input wire tx_enable,
    output reg [31:0] rx_count, output reg [31:0] frame_errors,
    output reg [31:0] overflows
);
    wire [7:0] rx_data, fifo_data;
    wire rx_valid, rx_error, fifo_ready, fifo_valid, tx_ready;
    wire [$clog2(FIFO_DEPTH+1)-1:0] unused_level;
    uart_rx #(.CLKS_PER_BIT(CLKS_PER_BIT)) receiver (
        .clk(clk), .rst(rst), .rx_i(rx_i), .data_o(rx_data),
        .valid_o(rx_valid), .frame_error_o(rx_error));
    sync_fifo #(.DEPTH(FIFO_DEPTH)) queue (
        .clk(clk), .rst(rst), .in_data(rx_data), .in_valid(rx_valid),
        .in_ready(fifo_ready), .out_data(fifo_data), .out_valid(fifo_valid),
        .out_ready(tx_ready && tx_enable), .level(unused_level));
    uart_tx #(.CLKS_PER_BIT(CLKS_PER_BIT)) transmitter (
        .clk(clk), .rst(rst), .data_i(fifo_data),
        .valid_i(fifo_valid && tx_enable), .ready_o(tx_ready), .tx_o(tx_o));
    always @(posedge clk) begin
        if (rst) begin rx_count <= 0; frame_errors <= 0; overflows <= 0; end
        else begin
            if (rx_valid) rx_count <= rx_count + 1'b1;
            if (rx_error) frame_errors <= frame_errors + 1'b1;
            if (rx_valid && !fifo_ready) overflows <= overflows + 1'b1;
        end
    end
endmodule
`default_nettype wire
