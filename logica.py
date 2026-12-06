# logica.py - semáforo único, indicadores y datos de gráficas (SQL sobre PostgreSQL)
# Filtros: mes ('YYYY-MM' o 'todo'), ruta, franja y estación (None = todas).
# Los despachos no tienen estación: si se elige una estación, se usa la ruta de esa estación.
import time
from datetime import date, timedelta
import carga

# nombre: (meta, limite_amarillo, mayor_es_mejor)
REGLAS = {
    "cumplimiento": (97, 94, True),
    "val_dia_habil": (200, 170, True),
    "ingresos_var": (0, -3, True),      # indicadores 3 y 5: variación % contra el mes anterior
    "no_realizados": (3, 6, False),
    "val_despacho": (3, 4.5, False),
}


def semaforo(nombre, valor):
    """Única función de color: 'verde', 'amarillo', 'rojo' o 'gris' si no hay dato."""
    if valor is None:
        return "gris"
    meta, limite, mayor = REGLAS[nombre]
    if mayor:
        return "verde" if valor >= meta else "amarillo" if valor >= limite else "rojo"
    return "verde" if valor <= meta else "amarillo" if valor <= limite else "rojo"


def rango_mes(mes):
    a = date(int(mes[:4]), int(mes[5:7]), 1)
    b = date(a.year + (a.month == 12), a.month % 12 + 1, 1)
    return a, b


def mes_anterior(mes):
    p = rango_mes(mes)[0] - timedelta(days=1)
    return f"{p.year}-{p.month:02d}"


_cache = {"t": 0.0, "meses": []}


def limpiar_cache():
    _cache["t"] = 0.0


def meses_disponibles():
    """Meses ('YYYY-MM') que tienen validaciones o despachos cargados. Se guarda 30 s para no repetir la consulta."""
    if time.time() - _cache["t"] > 30:
        try:
            r = consultar("""SELECT m FROM (SELECT to_char(fecha_hora,'YYYY-MM') m FROM validacion
                             UNION SELECT to_char(fecha,'YYYY-MM') FROM despacho) t ORDER BY m""")
            _cache["meses"] = [x["m"] for x in r]
        except Exception:
            _cache["meses"] = []
        _cache["t"] = time.time()
    return list(_cache["meses"])


_nombres = {}


def tabla(clave):
    """Nombre real de la tabla de cargas ('cargas') o de rechazos ('rechazos') en esta base de datos."""
    if clave not in _nombres:
        cands = {"cargas": ("carga_archivo", "archivo_carga"), "rechazos": ("rechazo_carga", "fila_rechazada")}[clave]
        try:
            ex = {x["table_name"] for x in consultar("SELECT table_name FROM information_schema.tables WHERE table_schema='public'")}
        except Exception:
            return cands[0]
        _nombres[clave] = next((t for t in cands if t in ex), cands[0])
    return _nombres[clave]


def mes_por_defecto():
    """Último mes con despachos (el que tiene los seis indicadores completos); 'todo' si no hay datos."""
    try:
        r = consultar("SELECT to_char(MAX(fecha),'YYYY-MM') m FROM despacho")
        return r[0]["m"] or "todo"
    except Exception:
        return "todo"


def periodo(mes):
    if mes != "todo":
        return rango_mes(mes)
    ms = meses_disponibles()
    if not ms:
        return date(2025, 11, 1), date(2026, 11, 1)
    return rango_mes(ms[0])[0], rango_mes(ms[-1])[1]


def _habiles(a, b):
    return sum(1 for i in range((b - a).days) if (a + timedelta(i)).weekday() < 5)  # lunes a viernes


def dias_habiles(mes):
    return _habiles(*periodo(mes))


FRANJA_SQL = """CASE WHEN EXTRACT(HOUR FROM v.fecha_hora) BETWEEN 5 AND 7 THEN 'Pico mañana'
  WHEN EXTRACT(HOUR FROM v.fecha_hora) BETWEEN 8 AND 16 THEN 'Valle'
  WHEN EXTRACT(HOUR FROM v.fecha_hora) BETWEEN 17 AND 18 THEN 'Pico tarde' ELSE 'Noche' END"""
VAL_FROM = "FROM validacion v JOIN estacion e USING (cod_estacion)"


def consultar(sql, params=()):
    conn = carga.conectar()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        conn.close()


def _wv(a, b, ruta, franja, est):
    w, p = ["v.fecha_hora >= %s", "v.fecha_hora < %s"], [a, b]
    if ruta: w.append("e.cod_ruta = %s"); p.append(ruta)
    if est: w.append("v.cod_estacion = %s"); p.append(est)
    if franja: w.append(f"({FRANJA_SQL}) = %s"); p.append(franja)
    return " AND ".join(w), p


def _wd(a, b, ruta, franja, est):
    w, p = ["d.fecha >= %s", "d.fecha < %s"], [a, b]
    if ruta: w.append("d.cod_ruta = %s"); p.append(ruta)
    if est: w.append("d.cod_ruta = (SELECT cod_ruta FROM estacion WHERE cod_estacion = %s)"); p.append(est)
    if franja: w.append("d.franja = %s"); p.append(franja)
    return " AND ".join(w), p


def _despachos(a, b, ruta, franja, est):
    w, p = _wd(a, b, ruta, franja, est)
    r = consultar(f"SELECT COALESCE(SUM(despachos_programados),0) p, COALESCE(SUM(despachos_realizados),0) r "
                  f"FROM despacho d WHERE {w}", p)[0]
    return int(r["p"]), int(r["r"])


def _validaciones(a, b, ruta, franja, est):
    w, p = _wv(a, b, ruta, franja, est)
    r = consultar(f"SELECT COUNT(*) n, COALESCE(SUM(v.valor_pasaje),0) ing {VAL_FROM} WHERE {w}", p)[0]
    return int(r["n"]), float(r["ing"])


def indicadores(mes, ruta=None, franja=None, est=None):
    a, b = periodo(mes)
    prog, real = _despachos(a, b, ruta, franja, est)
    n, ing = _validaciones(a, b, ruta, franja, est)
    var = None
    if mes != "todo":   # la variación compara contra el mes anterior; en todo el periodo no aplica
        pa, pb = rango_mes(mes_anterior(mes))
        ant = _validaciones(pa, pb, ruta, franja, est)[1]
        var = 100 * (ing - ant) / ant if ant else None
    cump = 100 * real / prog if prog else None
    nor = 100 * (prog - real) / prog if prog else None
    vdh = n / _habiles(a, b)
    vpd = n / real if real else None
    return [
        dict(nombre="Cumplimiento de despachos", valor=cump, unidad="%", meta="Meta ≥ 97 %", color=semaforo("cumplimiento", cump)),
        dict(nombre="Validaciones por día hábil", valor=vdh, unidad="", meta="Meta ≥ 200", color=semaforo("val_dia_habil", vdh)),
        dict(nombre="Ingresos por pasajes", valor=ing, unidad="$", meta="Crecimiento mensual", color=semaforo("ingresos_var", var)),
        dict(nombre="Despachos no realizados", valor=nor, unidad="%", meta="Menor es mejor (≤ 3 %)", color=semaforo("no_realizados", nor)),
        dict(nombre="Variación mensual de ingresos", valor=var, unidad="%", meta="Vs. mes anterior", color=semaforo("ingresos_var", var)),
        dict(nombre="Validaciones por despacho", valor=vpd, unidad="", meta="Promedio (≤ 3)", color=semaforo("val_despacho", vpd)),
    ]


def datos_graficas(mes, ruta=None, franja=None, est=None):
    a, b = periodo(mes)
    wd, pd = _wd(a, b, ruta, franja, est)
    wv, pv = _wv(a, b, ruta, franja, est)
    fa, fb = periodo("todo")
    wt, pt = _wv(fa, fb, ruta, franja, est)
    return dict(
        desp=consultar(f"SELECT d.cod_ruta, SUM(despachos_programados) programados, SUM(despachos_realizados) realizados "
                       f"FROM despacho d WHERE {wd} GROUP BY 1 ORDER BY 1", pd),
        est=consultar(f"SELECT v.cod_estacion, COUNT(*) n {VAL_FROM} WHERE {wv} GROUP BY 1 ORDER BY n DESC", pv),
        fr=consultar(f"SELECT {FRANJA_SQL} franja, COUNT(*) n {VAL_FROM} WHERE {wv} GROUP BY 1", pv),
        ing=consultar(f"SELECT to_char(v.fecha_hora,'YYYY-MM') mes, SUM(v.valor_pasaje) ingresos {VAL_FROM} "
                      f"WHERE {wt} GROUP BY 1 ORDER BY 1", pt))


def detalle_despachos(mes, ruta, franja, est):
    a, b = periodo(mes)
    w, p = _wd(a, b, ruta, franja, est)
    return consultar(f"SELECT d.fecha, d.cod_ruta, d.franja, d.despachos_programados, d.despachos_realizados "
                     f"FROM despacho d WHERE {w} ORDER BY d.fecha LIMIT 500", p)


def detalle_validaciones(a, b, ruta, franja, est):
    w, p = _wv(a, b, ruta, franja, est)
    return consultar(f"SELECT v.fecha_hora, v.cod_estacion, e.cod_ruta, v.tipo_tarjeta, v.valor_pasaje "
                     f"{VAL_FROM} WHERE {w} ORDER BY v.fecha_hora LIMIT 500", p)


def matriz(mes, ruta=None, franja=None, est=None):
    """Despachos programados y realizados por ruta y franja (mapa de calor)."""
    a, b = periodo(mes)
    w, p = _wd(a, b, ruta, franja, est)
    return consultar(f"SELECT d.cod_ruta, d.franja, SUM(despachos_programados) p, SUM(despachos_realizados) r "
                     f"FROM despacho d WHERE {w} GROUP BY 1,2", p)


def hallazgos(mes, ruta=None, franja=None, est=None):
    """Combinaciones ruta·franja ordenadas de mayor a menor % de despachos no realizados."""
    out = []
    for x in matriz(mes, ruta, franja, est):
        p, r = float(x["p"]), float(x["r"])
        if p:
            pct = 100 * (p - r) / p
            out.append((pct, x["cod_ruta"], x["franja"], int(p - r), int(p), semaforo("no_realizados", pct)))
    return sorted(out, reverse=True)


def ultima_carga():
    try:
        r = consultar(f"SELECT to_char(max(fecha_carga),'DD/MM/YYYY HH24:MI') f FROM public.{tabla('cargas')}")
        return r[0]["f"] if r else None
    except Exception:
        return None
