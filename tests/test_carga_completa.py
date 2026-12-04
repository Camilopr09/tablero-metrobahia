# Carga completa de un archivo pequeño hecho a mano: leídas = cargadas + rechazadas
import datetime
import os
import sys

import openpyxl
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import carga


class CursorFalso:
    """Imita lo mínimo de psycopg2 para probar la carga sin base de datos."""
    ultimo = ""

    def execute(self, sql, params=None):
        self.ultimo = " ".join(sql.split())

    def fetchall(self):
        if "FROM ruta" in self.ultimo:
            return [("R1",), ("R2",), ("R3",)]
        if "FROM estacion" in self.ultimo:
            return [("E01",), ("E02",), ("E03",)]
        return []   # la tabla de destino está vacía

    def fetchone(self):
        return (1, datetime.datetime(2026, 12, 2, 10, 0))


class ConexionFalsa:
    def cursor(self):
        return CursorFalso()

    def commit(self):
        pass


@pytest.fixture
def archivo(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["METROBAHÍA - VALIDACIONES DE TARJETA"])           # filas antes del encabezado
    ws.append([])
    ws.append(["fecha_hora", "cod_estacion", "id_tarjeta", "tipo_tarjeta", "valor_pasaje"])
    buena = (datetime.datetime(2026, 11, 2, 8, 0, 0), "E01", "111", "General", 2900)
    ws.append(buena)                                                                           # cargada
    ws.append(buena)                                                                           # duplicada
    ws.append((None, "E01", "222", "General", 2900))                                           # sin fecha
    ws.append((datetime.datetime(2026, 11, 2, 9, 0, 0), "e02", "333", "Estudiánte", "2.000,0"))  # se corrige
    ws.append((datetime.datetime(2026, 11, 2, 9, 5, 0), "E15", "444", "General", 2900))        # estación inexistente
    ws.append((datetime.datetime(2026, 11, 2, 9, 6, 0), "E03", "555", "General", "-"))         # valor "-"
    ws.append(("03/11/2026", "E01", "666", "General", 2900))                                   # fecha sin hora
    ws.append((datetime.datetime(2026, 11, 3, 7, 0, 0), "E02", "777", "Adulto mayor", 1500))   # cargada
    ruta = tmp_path / "validaciones_prueba.xlsx"
    wb.save(ruta)
    return str(ruta)


def test_leidas_son_cargadas_mas_rechazadas(archivo, monkeypatch):
    monkeypatch.setattr(carga, "execute_values", lambda *a, **k: None)
    r = carga.cargar("validaciones", archivo, ConexionFalsa())
    assert r["leidas"] == 8
    assert r["cargadas"] == 3
    assert r["rechazadas"] == 5
    assert r["leidas"] == r["cargadas"] + r["rechazadas"]


def test_cada_rechazo_queda_con_su_motivo(archivo, monkeypatch):
    monkeypatch.setattr(carga, "execute_values", lambda *a, **k: None)
    motivos = carga.cargar("validaciones", archivo, ConexionFalsa())["motivos"]
    assert motivos["Fila duplicada"] == 1
    assert motivos["Fecha vacía"] == 1
    assert motivos["Fecha sin hora"] == 1
    assert motivos["Estación inexistente"] == 1
    assert motivos["valor_pasaje no es un número"] == 1
