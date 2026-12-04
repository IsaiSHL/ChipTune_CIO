# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0

# SPDX-FileCopyrightText: © 2024 Tiny Tapeout
# SPDX-License-Identifier: Apache-2.0

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, ReadOnly


def get_audio_bit(dut):
    """Devuelve el valor booleano/entero de uo_out[0] si está resuelto."""
    val = dut.uo_out.value
    if not val.is_resolvable:
        return None
    return val.to_unsigned() & 1


def get_step_idx(dut):
    """Devuelve step_idx (uo_out[4:1])."""
    val = dut.uo_out.value
    if not val.is_resolvable:
        return None
    return (val.to_unsigned() >> 1) & 0xF


async def contar_flancos_subida(dut, ciclos):
    """Cuenta cuántos flancos de subida ocurren en uo_out[0] durante `ciclos` relojes."""
    prev_bit = get_audio_bit(dut)
    assert prev_bit is not None, "uo_out[0] tiene valores no resueltos (x/z)"

    flancos = 0
    for _ in range(ciclos):
        await ClockCycles(dut.clk, 1)
        await ReadOnly()
        curr_bit = get_audio_bit(dut)
        assert curr_bit is not None, "uo_out[0] tiene valores no resueltos (x/z)"
        if prev_bit == 0 and curr_bit == 1:
            flancos += 1
        prev_bit = curr_bit

    return flancos


async def avanzar_hasta_paso(dut, paso_objetivo, max_ciclos=2_200_000):
    """Avanza el reloj hasta alcanzar `paso_objetivo` en uo_out[4:1]."""
    for _ in range(max_ciclos):
        await ReadOnly()
        if get_step_idx(dut) == paso_objetivo:
            return
        await ClockCycles(dut.clk, 1)

    raise AssertionError(f"No se alcanzó el paso {paso_objetivo} en {max_ciclos} ciclos de reloj")


@cocotb.test()
async def test_chiptune_notas_silencios_y_tono(dut):
    dut._log.info("Iniciando pruebas de tt_um_chiptune_8bit")

    # Reloj de 50 MHz (periodo de 20 ns)
    clock = Clock(dut.clk, 20, unit="ns")
    cocotb.start_soon(clock.start())

    # 1. Reset inicial
    dut._log.info("Aplicando reset")
    dut.ena.value = 1
    dut.uio_in.value = 0
    # TEMPO_1:TEMPO_0 = 2'b11 (máscara más rápida: 18'h07FFF = 32,767 ciclos por paso)
    # DUTY_1:DUTY_0   = 2'b10 (50% duty cycle)
    # PITCH_3:PITCH_0 = 4'd0
    dut.ui_in.value = (0b11 << 6) | (0b10 << 4) | 0x0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 2)

    await ReadOnly()
    assert dut.uio_oe.value.to_unsigned() == 0, "uio_oe debe mantenerse en 0"
    assert dut.uio_out.value.to_unsigned() == 0, "uio_out debe mantenerse en 0"
    assert get_step_idx(dut) == 0, "Tras el reset debe iniciar en el paso 0"

    # 2. Comprobar que en el paso 0 (nota C) hay actividad de audio
    flancos_paso0 = await contar_flancos_subida(dut, 4000)
    dut._log.info(f"Paso 0 (PITCH=0): {flancos_paso0} flancos de subida en 4000 ciclos")
    assert flancos_paso0 > 0, "Se esperaba señal de audio activa en el paso 0"

    # 3. Comprobar silencios en los pasos 7 y 15
    for paso_silencio in [7, 15]:
        await avanzar_hasta_paso(dut, paso_silencio)
        # Esperamos un par de ciclos para que note_inc=0 surta efecto en audio_out
        await ClockCycles(dut.clk, 2)

        muestras_no_cero = 0
        for _ in range(200):
            await ReadOnly()
            if get_audio_bit(dut) != 0:
                muestras_no_cero += 1
            await ClockCycles(dut.clk, 1)

        dut._log.info(f"Paso {paso_silencio} (silencio): muestras en alto = {muestras_no_cero}")
        assert muestras_no_cero == 0, (
            f"En el paso de silencio {paso_silencio} uo_out[0] debería permanecer en 0"
        )

    # 4. Comprobar cambio de tono (PITCH_3:PITCH_0) en un paso activo (paso 0)
    await avanzar_hasta_paso(dut, 0)
    dut.ui_in.value = (0b11 << 6) | (0b10 << 4) | 0x0
    await ClockCycles(dut.clk, 2)
    flancos_pitch_bajo = await contar_flancos_subida(dut, 4000)

    await avanzar_hasta_paso(dut, 0)
    dut.ui_in.value = (0b11 << 6) | (0b10 << 4) | 0xF
    await ClockCycles(dut.clk, 2)
    flancos_pitch_alto = await contar_flancos_subida(dut, 4000)

    dut._log.info(
        f"Comparación de tono en paso 0: PITCH=0 -> {flancos_pitch_bajo} flancos, "
        f"PITCH=15 -> {flancos_pitch_alto} flancos"
    )
    assert flancos_pitch_alto > flancos_pitch_bajo, (
        "Al aumentar PITCH (ui_in[3:0]) debe aumentar la frecuencia de salida en uo_out[0]"
    )

    dut._log.info("Pruebas de notas, silencios y tono completadas correctamente.")

    # Keep testing the module by changing the input values, waiting for
    # one or more clock cycles, and asserting the expected output values.
