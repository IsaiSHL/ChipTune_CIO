<!---

This file is used to generate your project datasheet. Please fill in the information below and delete any unused
sections.

You can also include images in this folder and reference them in the markdown. Each image must be less than
512 kb in size, and the combined size of all images must be less than 1 MB.
-->

## How it works

`Chiptune_8bit` (`tt_um_chiptune_8bit`) is an 8-bit chiptune waveform and melody sequencer designed for a single `1x1` tile on Tiny Tapeout (`gf180mcu`).
The design combines three main digital blocks:
- **Tempo divider and step sequencer:** A synchronous counter (`tempo_cnt`) advances a 4-bit sequence index (`step_idx`, 16 steps from `0` to `15`) at a rate selected by `ui_in[7:6]` (`TEMPO_1:TEMPO_0`), generating a beat indicator pulse on `uo_out[7]` (`BEAT_TICK`).
- **16-bit DDS phase accumulator:** Each step selects a base frequency increment (`note_inc`) from a 16-entry note table (including silent steps when `note_inc` is `0`). The 4-bit pitch control on `ui_in[3:0]` (`PITCH_3:PITCH_0`) shifts the frequency when a note is active, adding to a 16-bit `phase_acc` register on every rising edge of `clk`.
- **Variable duty-cycle square wave generator:** The upper bits of `phase_acc` (`phase_acc[15:13]`) are decoded according to `ui_in[5:4]` (`DUTY_1:DUTY_0`) to produce a square/pulse waveform on `uo_out[0]` (`AUDIO_OUT`) with approximately 12.5%, 25%, 50%, or 75% duty cycle, while `uo_out[4:1]` and `uo_out[6:5]` expose the current `step_idx` and `duty_ctrl` values.
## How to test

1. **Reset the design:** Assert `rst_n = 0` for several clock cycles with `ena = 1`, then set `rst_n = 1` to start from step `0` with `phase_acc = 0`.
2. **Apply a clock signal:** Drive `clk` with a digital clock source (for example, a few megahertz or tens of megahertz depending on your board/setup; slower clocks make `BEAT_TICK` and `STEP_3:STEP_0` easier to observe directly).
3. **Adjust controls via `ui_in`:**
   - `ui_in[3:0]` (`PITCH_3:PITCH_0`): Change the binary value (`0`–`15`) to transpose active notes higher in pitch.
   - `ui_in[5:4]` (`DUTY_1:DUTY_0`): Switch between `2'b00` (~12.5%), `2'b01` (~25%), `2'b10` (50%), and `2'b11` (~75%) duty cycle.
   - `ui_in[7:6]` (`TEMPO_1:TEMPO_0`): Select faster or slower step progression through the 16-step sequence.
4. **Observe the outputs:** Monitor `uo_out[0]` (`AUDIO_OUT`) on an oscilloscope, logic analyzer, or filtered speaker/buzzer, and observe `uo_out[7:1]` on the Tiny Tapeout demo board outputs.

## External hardware

No strictly required external hardware is needed to verify basic digital operation on the Tiny Tapeout demo board, as the outputs can be observed on `uo_out[7:0]`. For audible sound playback, you can optionally connect:
A small speaker or piezo buzzer (ideally through a simple RC low-pass filter and/or audio amplifier stage) to `uo_out[0]` (`AUDIO_OUT`). A logic analyzer or oscilloscope probe to `uo_out[0]` and `uo_out[7]` to inspect the pulse waveform and beat timing.
