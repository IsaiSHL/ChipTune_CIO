/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module tt_um_chiptune_8bit (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

    // Controles desde ui_in:
    // ui_in[3:0] : multiplicador/desplazamiento de tono (pitch)
    // ui_in[5:4] : ancho de pulso (duty: 00=12.5%, 01=25%, 10=50%, 11=75%)
    // ui_in[7:6] : selector de velocidad de secuencia (tempo)
    wire [3:0] pitch_ctrl = ui_in[3:0];
    wire [1:0] duty_ctrl  = ui_in[5:4];
    wire [1:0] tempo_ctrl = ui_in[7:6];

    // Divisor de tempo (ajustable para simulación o reloj real)
    // Con reloj de 10 MHz - 50 MHz, usar un contador más ancho en silicio;
    // aquí usamos 18 bits para simular rápido y ver cambios en pocos miles de ciclos.
    reg [17:0] tempo_cnt;
    reg [3:0]  step_idx;

    wire [17:0] tempo_mask = (tempo_ctrl == 2'd0) ? 18'h3FFFF :
                             (tempo_ctrl == 2'd1) ? 18'h1FFFF :
                             (tempo_ctrl == 2'd2) ? 18'h0FFFF :
                                                    18'h07FFF;

    wire beat_tick = (tempo_cnt == 18'd0);

    always @(posedge clk) begin
        if (!rst_n) begin
            tempo_cnt <= 18'd0;
            step_idx  <= 4'd0;
        end else begin
            if ((tempo_cnt & tempo_mask) == 18'd0) begin
                tempo_cnt <= 18'd1;
                step_idx  <= step_idx + 4'd1;
            end else begin
                tempo_cnt <= tempo_cnt + 18'd1;
            end
        end
    end

    // Tabla de frecuencias (pasos de fase de 16 bits por ciclo de clk)
    // Secuencia de 16 pasos con silencios (0) y notas ascendentes/arpegio
    reg [15:0] note_inc;
    always @(*) begin
        case (step_idx)
            4'd0:  note_inc = 16'd262; // C
            4'd1:  note_inc = 16'd294; // D
            4'd2:  note_inc = 16'd330; // E
            4'd3:  note_inc = 16'd392; // G
            4'd4:  note_inc = 16'd440; // A
            4'd5:  note_inc = 16'd392; // G
            4'd6:  note_inc = 16'd330; // E
            4'd7:  note_inc = 16'd0;   // Silencio breve
            4'd8:  note_inc = 16'd349; // F
            4'd9:  note_inc = 16'd392; // G
            4'd10: note_inc = 16'd440; // A
            4'd11: note_inc = 16'd523; // C5
            4'd12: note_inc = 16'd440; // A
            4'd13: note_inc = 16'd392; // G
            4'd14: note_inc = 16'd330; // E
            4'd15: note_inc = 16'd0;   // Silencio de cierre
            default: note_inc = 16'd0;
        endcase
    end

    // Ajuste de tono mediante ui_in[3:0]
    wire [15:0] active_inc = (note_inc == 16'd0) ? 16'd0 :
                             (note_inc + {8'd0, pitch_ctrl, 4'd0});

    // Acumulador de fase DDS de 16 bits
    reg [15:0] phase_acc;
    always @(posedge clk) begin
        if (!rst_n) begin
            phase_acc <= 16'd0;
        end else begin
            phase_acc <= phase_acc + active_inc;
        end
    end

    // Generación de onda cuadrada con duty cycle variable según phase_acc[15:14]
    reg audio_out;
    always @(*) begin
        if (active_inc == 16'd0) begin
            audio_out = 1'b0;
        end else begin
            case (duty_ctrl)
                2'd0:    audio_out = (phase_acc[15:13] == 3'd0); // ~12.5%
                2'd1:    audio_out = (phase_acc[15:14] == 2'd0); // ~25%
                2'd2:    audio_out = phase_acc[15];              // 50%
                2'd3:    audio_out = ~(&phase_acc[15:14]);       // ~75%
                default: audio_out = phase_acc[15];
            endcase
        end
    end

    // Salidas dedicadas:
    // uo_out[0]   : señal Chiptune (audio / pulso)
    // uo_out[4:1] : paso actual de la melodía (step_idx)
    // uo_out[6:5] : duty_ctrl
    // uo_out[7]   : pulso de beat
    assign uo_out  = {beat_tick, duty_ctrl, step_idx, audio_out};

    // Pines bidireccionales sin usar: entradas (0)
    assign uio_out = 8'b00000000;
    assign uio_oe  = 8'b00000000;

    // Evita advertencias por señales no utilizadas
    wire _unused = &{ena, uio_in, beat_tick, 1'b0};

endmodule
