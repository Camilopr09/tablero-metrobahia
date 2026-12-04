# Indicadores con datos pequeños hechos a mano (sin base de datos)
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import logica


def _indicadores(monkeypatch):
    # Octubre 2026: 200 despachos programados, 190 realizados; 600 validaciones por $ 1.500.000.
    # Septiembre 2026: 500 validaciones por $ 1.000.000.
    monkeypatch.setattr(logica, "_despachos", lambda a, b, ruta, franja, est: (200, 190))
    monkeypatch.setattr(logica, "_validaciones",
                        lambda a, b, ruta, franja, est: (600, 1500000.0) if a.month == 10 else (500, 1000000.0))
    return {i["nombre"]: i for i in logica.indicadores("2026-10")}


def test_cumplimiento_de_despachos(monkeypatch):
    i = _indicadores(monkeypatch)["Cumplimiento de despachos"]
    assert round(i["valor"], 2) == 95.0          # 190 / 200, calculado a mano
    assert i["color"] == "amarillo"


def test_despachos_no_realizados(monkeypatch):
    i = _indicadores(monkeypatch)["Despachos no realizados"]
    assert round(i["valor"], 2) == 5.0           # 10 / 200
    assert i["color"] == "amarillo"


def test_variacion_mensual_de_ingresos(monkeypatch):
    i = _indicadores(monkeypatch)["Variación mensual de ingresos"]
    assert round(i["valor"], 2) == 50.0          # (1.500.000 - 1.000.000) / 1.000.000
    assert i["color"] == "verde"


def test_validaciones_por_dia_habil(monkeypatch):
    i = _indicadores(monkeypatch)["Validaciones por día hábil"]
    assert round(i["valor"], 2) == round(600 / 22, 2)   # octubre de 2026 tiene 22 días hábiles
    assert i["color"] == "rojo"


def test_validaciones_por_despacho(monkeypatch):
    i = _indicadores(monkeypatch)["Validaciones por despacho"]
    assert round(i["valor"], 2) == round(600 / 190, 2)
    assert i["color"] == "amarillo"


def test_sin_despachos_el_indicador_queda_sin_dato(monkeypatch):
    monkeypatch.setattr(logica, "_despachos", lambda *a: (0, 0))
    monkeypatch.setattr(logica, "_validaciones", lambda *a: (10, 29000.0))
    ind = {i["nombre"]: i for i in logica.indicadores("2026-11")}   # noviembre: solo hay validaciones
    assert ind["Cumplimiento de despachos"]["valor"] is None
    assert ind["Cumplimiento de despachos"]["color"] == "gris"
