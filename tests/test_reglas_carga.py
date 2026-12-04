# Una prueba por cada regla de la carga (no necesitan base de datos)
import datetime
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import carga


def test_fecha_vacia_se_rechaza():
    with pytest.raises(carga.Rechazo, match="Fecha vacía"):
        carga.leer_fecha(None)


def test_fecha_en_texto_de_despachos_se_corrige():
    assert carga.leer_fecha("15/03/2026") == datetime.date(2026, 3, 15)


def test_fecha_sin_hora_en_validaciones_se_rechaza():
    with pytest.raises(carga.Rechazo, match="sin hora"):
        carga.leer_fecha("15/03/2026", con_hora=True)


def test_fila_subtotal_se_rechaza():
    with pytest.raises(carga.Rechazo, match="subtotal"):
        carga.leer_fecha("SUBTOTAL")


def test_numero_con_coma_decimal_se_corrige():
    assert carga.leer_numero("2.900,0", "valor_pasaje") == 2900
    assert carga.leer_numero("6,0", "despachos_realizados") == 6


@pytest.mark.parametrize("valor", ["-", "N/A", "", None])
def test_numero_invalido_se_rechaza(valor):
    with pytest.raises(carga.Rechazo):
        carga.leer_numero(valor, "valor_pasaje")


def test_numero_negativo_se_rechaza():
    with pytest.raises(carga.Rechazo, match="negativo"):
        carga.leer_numero(-2900, "valor_pasaje")


def test_estacion_en_minuscula_se_corrige_e_inexistente_se_rechaza():
    assert carga.leer_codigo("e03", {"E03"}, "Estación") == "E03"
    with pytest.raises(carga.Rechazo, match="inexistente"):
        carga.leer_codigo("E15", {"E03"}, "Estación")


def test_tipo_de_tarjeta_se_unifica():
    for escrito in ("GENERAL", "general ", " Generál"):
        assert carga.leer_opcion(escrito, carga.TARJETAS, "Tipo de tarjeta") == "General"
    assert carga.leer_opcion("Estudiánte", carga.TARJETAS, "Tipo de tarjeta") == "Estudiante"


def test_franja_se_unifica():
    for escrito in ("NOCHE", "noche ", "Noche"):
        assert carga.leer_opcion(escrito, carga.FRANJAS, "Franja") == "Noche"
    assert carga.leer_opcion("Pico tárde", carga.FRANJAS, "Franja") == "Pico tarde"
