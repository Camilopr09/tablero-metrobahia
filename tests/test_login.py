# Inicio de sesión: sin sesión no se ve nada, y la clave se compara cifrada
import os
import sys

import bcrypt

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as tablero
import logica


def _cliente():
    return tablero.server.test_client()


def test_sin_sesion_toda_pantalla_lleva_al_login():
    c = _cliente()
    for ruta in ("/", "/carga", "/administracion", "/_dash-layout", "/_dash-dependencies", "/cualquier-cosa"):
        r = c.get(ruta)
        assert r.status_code == 302, ruta
        assert "/login" in r.headers["Location"], ruta


def test_la_pantalla_de_login_abre_sin_sesion():
    r = _cliente().get("/login")
    assert r.status_code == 200
    assert b"Ingresar" in r.data


def _usuario(clave):
    h = bcrypt.hashpw(clave.encode(), bcrypt.gensalt()).decode()
    return [{"id_usuario": 1, "nombre": "Prueba", "correo": "p@x.com", "clave_hash": h, "perfil": "consulta", "activo": True}]


def test_clave_equivocada_no_entra_y_avisa(monkeypatch):
    monkeypatch.setattr(logica, "consultar", lambda *a, **k: _usuario("correcta123"))
    r = _cliente().post("/login", data={"correo": "p@x.com", "clave": "equivocada"})
    assert r.status_code == 200
    assert "incorrectos".encode() in r.data


def test_clave_correcta_entra(monkeypatch):
    monkeypatch.setattr(logica, "consultar", lambda *a, **k: _usuario("correcta123"))
    r = _cliente().post("/login", data={"correo": "P@X.com ", "clave": "correcta123"})   # el celular pone mayúsculas y espacios
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/")


def test_la_clave_se_guarda_cifrada():
    h = _usuario("correcta123")[0]["clave_hash"]
    assert "correcta123" not in h and h.startswith("$2")
