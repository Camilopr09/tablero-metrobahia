import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from datetime import datetime, date
import pytest
import carga as c

CTX = {"rutas": {"R1", "R2", "R3"}, "estaciones": {"E01", "E03"}}


def test_fecha_vacia_se_rechaza():
    with pytest.raises(c.Rechazo):
        c.leer_fecha(None)


def test_fecha_en_texto_se_corrige():
    assert c.leer_fecha("18/06/2026") == date(2026, 6, 18)


def test_validacion_con_fecha_sin_hora_se_rechaza():
    with pytest.raises(c.Rechazo):
        c.leer_fecha("18/06/2026", con_hora=True)


def test_numero_con_coma_se_corrige_y_guion_se_rechaza():
    assert c.leer_numero("2.900,0", "valor") == 2900
    with pytest.raises(c.Rechazo):
        c.leer_numero("-", "valor")


def test_numero_negativo_se_rechaza():
    with pytest.raises(c.Rechazo):
        c.leer_numero(-2900, "valor")


def test_franja_escrita_distinto_se_corrige():
    fila = [datetime(2026, 3, 1), "r1", " Pico tárde ", 10, 8]
    valores, motivos = c.revisar_despacho(fila, CTX)
    assert motivos == [] and valores[2] == "Pico tarde" and valores[1] == "R1"


def test_estacion_inexistente_se_rechaza():
    fila = [datetime(2026, 3, 1, 7, 30), "E15", "1234567890", "General", 2900]
    _, motivos = c.revisar_validacion(fila, CTX)
    assert "Estación inexistente" in motivos


def test_realizados_mayor_que_programados_se_rechaza():
    _, motivos = c.revisar_despacho([datetime(2026, 3, 1), "R1", "Valle", 4, 6], CTX)
    assert motivos
