`timescale 1ns/1ps
`default_nettype none
module uart_tx #(
    parameter integer CLKS_PER_BIT = 434,
    parameter integer COUNT_W = $clog2(CLKS_PER_BIT)
) (
    input wire clk, input wire rst,
    input wire [7:0] data_i, input wire valid_i,
    output wire ready_o, output reg tx_o
);
    localparam [1:0] IDLE=0, START=1, DATA=2, STOP=3;
    localparam integer BIT_LAST = CLKS_PER_BIT - 1;
    reg [1:0] state;
    reg [COUNT_W-1:0] tick;
    reg [2:0] bit_index;
    reg [7:0] shift_data;
    assign ready_o = (state == IDLE);
    always @(posedge clk) begin
        if (rst) begin
            state <= IDLE; tick <= 0; bit_index <= 0;
            shift_data <= 0; tx_o <= 1;
        end else begin
            case (state)
                IDLE: begin
                    tx_o <= 1; tick <= 0;
                    if (valid_i) begin
                        shift_data <= data_i; tx_o <= 0; state <= START;
                    end
                end
                START: begin
                    if (tick == BIT_LAST[COUNT_W-1:0]) begin
                        tick <= 0; bit_index <= 0; tx_o <= shift_data[0]; state <= DATA;
                    end else tick <= tick + 1'b1;
                end
                DATA: begin
                    if (tick == BIT_LAST[COUNT_W-1:0]) begin
                        tick <= 0;
                        if (bit_index == 7) begin tx_o <= 1; state <= STOP; end
                        else begin
                            bit_index <= bit_index + 1'b1;
                            tx_o <= shift_data[bit_index + 3'd1];
                        end
                    end else tick <= tick + 1'b1;
                end
                STOP: begin
                    if (tick == BIT_LAST[COUNT_W-1:0]) begin tick <= 0; state <= IDLE; end
                    else tick <= tick + 1'b1;
                end
                default: begin state <= IDLE; tx_o <= 1; end
            endcase
        end
    end
endmodule
`default_nettype wire
