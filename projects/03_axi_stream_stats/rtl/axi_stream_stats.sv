`timescale 1ns/1ps
`default_nettype none
// AXI4-Lite control + unsigned 16-bit AXI4-Stream packet statistics.
// One outstanding read and write. AW and W are captured independently.
module axi_stream_stats (
    input wire clk, input wire rst,
    input wire [7:0] s_axi_awaddr,
    input wire s_axi_awvalid, output wire s_axi_awready,
    input wire [31:0] s_axi_wdata, input wire [3:0] s_axi_wstrb,
    input wire s_axi_wvalid, output wire s_axi_wready,
    output logic [1:0] s_axi_bresp,
    output logic s_axi_bvalid, input wire s_axi_bready,
    input wire [7:0] s_axi_araddr,
    input wire s_axi_arvalid, output wire s_axi_arready,
    output logic [31:0] s_axi_rdata, output logic [1:0] s_axi_rresp,
    output logic s_axi_rvalid, input wire s_axi_rready,
    input wire [15:0] s_axis_tdata,
    input wire s_axis_tvalid, output wire s_axis_tready,
    input wire s_axis_tlast
);
    logic aw_pending, w_pending, enable;
    logic [7:0] awaddr;
    logic [31:0] wdata;
    logic [3:0] wstrb;
    // Only control bits [1:0] in byte zero are defined; other lanes are reserved.
    wire unused_reserved_write_bits = ^{wdata[31:2], wstrb[3:1]};
    logic [31:0] current_count, current_sum, last_count, last_sum, packet_count;
    wire commit_write = aw_pending && w_pending && !s_axi_bvalid;
    wire clear_cmd = commit_write && (awaddr == 8'h00) && wstrb[0] && wdata[1];
    assign s_axi_awready = !aw_pending && !s_axi_bvalid;
    assign s_axi_wready = !w_pending && !s_axi_bvalid;
    assign s_axi_arready = !s_axi_rvalid;
    assign s_axis_tready = enable && !clear_cmd;
    always_ff @(posedge clk) begin
        if (rst) begin
            aw_pending <= 0; w_pending <= 0; awaddr <= 0; wdata <= 0; wstrb <= 0;
            enable <= 0; s_axi_bvalid <= 0; s_axi_bresp <= 0;
            s_axi_rvalid <= 0; s_axi_rdata <= 0; s_axi_rresp <= 0;
            current_count <= 0; current_sum <= 0; last_count <= 0;
            last_sum <= 0; packet_count <= 0;
        end else begin
            if (s_axi_awvalid && s_axi_awready) begin
                awaddr <= s_axi_awaddr; aw_pending <= 1;
            end
            if (s_axi_wvalid && s_axi_wready) begin
                wdata <= s_axi_wdata; wstrb <= s_axi_wstrb; w_pending <= 1;
            end
            if (s_axi_bvalid && s_axi_bready) s_axi_bvalid <= 0;
            if (commit_write) begin
                aw_pending <= 0; w_pending <= 0; s_axi_bvalid <= 1;
                s_axi_bresp <= (awaddr == 8'h00) ? 2'b00 : 2'b10;
                if (awaddr == 8'h00 && wstrb[0]) enable <= wdata[0];
            end
            if (clear_cmd) begin
                current_count <= 0; current_sum <= 0; last_count <= 0;
                last_sum <= 0; packet_count <= 0;
            end else if (s_axis_tvalid && s_axis_tready) begin
                if (s_axis_tlast) begin
                    last_count <= current_count + 32'd1;
                    last_sum <= current_sum + {16'd0, s_axis_tdata};
                    packet_count <= packet_count + 32'd1;
                    current_count <= 0; current_sum <= 0;
                end else begin
                    current_count <= current_count + 32'd1;
                    current_sum <= current_sum + {16'd0, s_axis_tdata};
                end
            end
            if (s_axi_rvalid && s_axi_rready) s_axi_rvalid <= 0;
            if (s_axi_arvalid && s_axi_arready) begin
                s_axi_rvalid <= 1; s_axi_rresp <= 2'b00;
                case (s_axi_araddr)
                    8'h00: s_axi_rdata <= {31'd0, enable};
                    8'h04: s_axi_rdata <= current_count;
                    8'h08: s_axi_rdata <= current_sum;
                    8'h0c: s_axi_rdata <= last_count;
                    8'h10: s_axi_rdata <= last_sum;
                    8'h14: s_axi_rdata <= packet_count;
                    default: begin s_axi_rdata <= 0; s_axi_rresp <= 2'b10; end
                endcase
            end
        end
    end
endmodule
`default_nettype wire
