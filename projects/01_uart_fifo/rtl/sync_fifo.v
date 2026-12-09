`timescale 1ns/1ps
`default_nettype none
// Single-clock FIFO. A full FIFO refuses a push even if a pop occurs that cycle.
module sync_fifo #(
    parameter integer WIDTH = 8,
    parameter integer DEPTH = 8,
    parameter integer PTR_W = (DEPTH > 1) ? $clog2(DEPTH) : 1,
    parameter integer LEVEL_W = $clog2(DEPTH + 1)
) (
    input wire clk, input wire rst,
    input wire [WIDTH-1:0] in_data,
    input wire in_valid, output wire in_ready,
    output wire [WIDTH-1:0] out_data,
    output wire out_valid, input wire out_ready,
    output reg [LEVEL_W-1:0] level
);
    reg [WIDTH-1:0] memory [0:DEPTH-1];
    reg [PTR_W-1:0] wr_ptr, rd_ptr;
    localparam integer LAST = DEPTH - 1;
    wire push = in_valid && in_ready;
    wire pop = out_valid && out_ready;
    assign in_ready = (level < DEPTH[LEVEL_W-1:0]);
    assign out_valid = (level != 0);
    assign out_data = memory[rd_ptr];
    always @(posedge clk) begin
        if (rst) begin
            wr_ptr <= 0;
            rd_ptr <= 0;
            level <= 0;
        end else begin
            if (push) begin
                memory[wr_ptr] <= in_data;
                wr_ptr <= (wr_ptr == LAST[PTR_W-1:0]) ? 0 : wr_ptr + 1'b1;
            end
            if (pop)
                rd_ptr <= (rd_ptr == LAST[PTR_W-1:0]) ? 0 : rd_ptr + 1'b1;
            case ({push, pop})
                2'b10: level <= level + 1'b1;
                2'b01: level <= level - 1'b1;
                default: ;
            endcase
        end
    end
endmodule
`default_nettype wire
