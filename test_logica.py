# test_logica.py - ejecutar con: pytest -q
import logica


def test_semaforo_cumplimiento():
    assert logica.semaforo("cumplimiento", 97) == "verde"
    assert logica.semaforo("cumplimiento", 95.6) == "amarillo"   # octubre 2026 calculado a mano
    assert logica.semaforo("cumplimiento", 93.9) == "rojo"


def test_semaforo_menor_es_mejor():
    assert logica.semaforo("val_despacho", 3) == "verde"
    assert logica.semaforo("val_despacho", 4.5) == "amarillo"
    assert logica.semaforo("val_despacho", 4.6) == "rojo"


def test_semaforo_sin_dato():
    assert logica.semaforo("cumplimiento", None) == "gris"


def test_variacion_ingresos():
    assert logica.semaforo("ingresos_var", 0) == "verde"
    assert logica.semaforo("ingresos_var", -3) == "amarillo"
    assert logica.semaforo("ingresos_var", -3.1) == "rojo"


def test_dias_habiles_octubre_2026():
    assert logica.dias_habiles("2026-10") == 22   # lunes a viernes, sin festivos


def test_mes_anterior():
    assert logica.mes_anterior("2026-01") == "2025-12"
