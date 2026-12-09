`timescale 1ns/1ps
`default_nettype none
// Four-tap [1,3,3,1]/8 FIR. Signed Q1.15 input/output, elastic one-entry output.
module fir_stream (
    input wire clk, input wire rst,
    input wire signed [15:0] s_data,
    input wire s_valid, output wire s_ready,
    output logic signed [15:0] m_data,
    output logic m_valid, input wire m_ready
);
    logic signed [15:0] z1, z2, z3;
    logic signed [19:0] x0, x1, x2, x3, accumulator;
    logic signed [19:0] scaled;
    // Gain is one, so these four redundant sign bits are intentionally discarded.
    wire unused_sign_extension = ^scaled[19:16];
    assign s_ready = !m_valid || m_ready;
    always_comb begin
        // Explicit sign extension avoids intermediate overflow of 16-bit products.
        x0 = {{4{s_data[15]}}, s_data};
        x1 = {{4{z1[15]}}, z1};
        x2 = {{4{z2[15]}}, z2};
        x3 = {{4{z3[15]}}, z3};
        accumulator = x0 + x1 + (x1 <<< 1) + x2 + (x2 <<< 1) + x3;
        // Arithmetic shift rounds toward negative infinity, including negative values.
        scaled = accumulator >>> 3;
    end
    always_ff @(posedge clk) begin
        if (rst) begin z1 <= 0; z2 <= 0; z3 <= 0; m_data <= 0; m_valid <= 0; end
        else if (s_ready) begin
            m_valid <= s_valid;
            if (s_valid) begin
                m_data <= scaled[15:0];
                z3 <= z2; z2 <= z1; z1 <= s_data;
            end
        end
    end
endmodule
`default_nettype wire
