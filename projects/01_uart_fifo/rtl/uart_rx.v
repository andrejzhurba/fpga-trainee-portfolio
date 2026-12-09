`timescale 1ns/1ps
`default_nettype none
// 8N1 receiver: synchronize RX, validate start, then sample each bit at its center.
module uart_rx #(
    parameter integer CLKS_PER_BIT = 434,
    parameter integer COUNT_W = $clog2(CLKS_PER_BIT)
) (
    input wire clk, input wire rst, input wire rx_i,
    output reg [7:0] data_o, output reg valid_o, output reg frame_error_o
);
    (* ASYNC_REG = "TRUE" *) reg rx_meta, rx_sync;
    reg [1:0] state;
    reg [COUNT_W-1:0] tick;
    reg [2:0] bit_index;
    reg [7:0] shift_data;
    localparam [1:0] IDLE=0, START=1, DATA=2, STOP=3;
    localparam integer BIT_LAST = CLKS_PER_BIT - 1;
    localparam integer START_MIDDLE = CLKS_PER_BIT / 2 - 1;
    always @(posedge clk) begin
        if (rst) begin rx_meta <= 1; rx_sync <= 1; end
        else begin rx_meta <= rx_i; rx_sync <= rx_meta; end
    end
    always @(posedge clk) begin
        if (rst) begin
            state <= IDLE; tick <= 0; bit_index <= 0;
            shift_data <= 0; data_o <= 0; valid_o <= 0; frame_error_o <= 0;
        end else begin
            valid_o <= 0; frame_error_o <= 0;
            case (state)
                IDLE: begin
                    tick <= 0;
                    if (!rx_sync) state <= START;
                end
                START: begin
                    if (tick == START_MIDDLE[COUNT_W-1:0]) begin
                        tick <= 0;
                        if (!rx_sync) begin bit_index <= 0; state <= DATA; end
                        else state <= IDLE;
                    end else tick <= tick + 1'b1;
                end
                DATA: begin
                    if (tick == BIT_LAST[COUNT_W-1:0]) begin
                        tick <= 0; shift_data[bit_index] <= rx_sync;
                        if (bit_index == 7) state <= STOP;
                        else bit_index <= bit_index + 1'b1;
                    end else tick <= tick + 1'b1;
                end
                STOP: begin
                    if (tick == BIT_LAST[COUNT_W-1:0]) begin
                        tick <= 0; state <= IDLE;
                        if (rx_sync) begin data_o <= shift_data; valid_o <= 1; end
                        else frame_error_o <= 1;
                    end else tick <= tick + 1'b1;
                end
                default: state <= IDLE;
            endcase
        end
    end
endmodule
`default_nettype wire
