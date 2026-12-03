# carga.py - lee los archivos del cliente, revisa cada fila y la guarda en PostgreSQL
import csv, os, unicodedata
from datetime import datetime
import openpyxl
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

load_dotenv()

TIPOS = ["rutas", "estaciones", "validaciones", "despachos"]


def conectar():
    return psycopg2.connect(host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT"),
                            dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
                            password=os.getenv("DB_PASSWORD"))


# ---------- reglas (cada una devuelve el valor bueno o lanza Rechazo) ----------
class Rechazo(Exception):
    pass


def limpiar_texto(t):
    # sin mayusculas, tildes ni espacios de los lados
    t = unicodedata.normalize("NFD", str(t).strip().lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def leer_numero(valor, nombre, entero=True):
    if valor is None or (isinstance(valor, str) and valor.strip() in ("", "N/A", "-")):
        raise Rechazo(f"{nombre} no es un número")
    if isinstance(valor, (int, float)):
        n = float(valor)
    else:
        try:
            n = float(str(valor).strip().replace(".", "").replace(",", "."))  # «2.900,0» se corrige
        except ValueError:
            raise Rechazo(f"{nombre} no es un número")
    if n != n:
        raise Rechazo(f"{nombre} no es un número")
    if n < 0:
        raise Rechazo(f"{nombre} negativo")
    if not entero:
        return n
    if n != int(n):
        raise Rechazo(f"{nombre} no es entero")
    return int(n)


def leer_fecha(valor, con_hora=False):
    if valor is None or (isinstance(valor, float) and valor != valor) or str(valor).strip() == "":
        raise Rechazo("Fecha vacía")
    if isinstance(valor, datetime):
        return valor if con_hora else valor.date()
    t = str(valor).strip()
    if t.upper() == "SUBTOTAL":
        raise Rechazo("Fila de subtotal")
    try:
        f = datetime.strptime(t, "%d/%m/%Y")
    except ValueError:
        raise Rechazo("Fecha no válida")
    if con_hora:
        # la fecha viene sin hora: ponerle una seria inventar el dato
        raise Rechazo("Fecha sin hora")
    return f.date()


def leer_codigo(valor, validos, nombre):
    c = str(valor or "").strip().upper()
    if c not in validos:
        raise Rechazo(f"{nombre} inexistente")
    return c


def leer_opcion(valor, opciones, nombre):
    # opciones: dict {texto limpio: texto oficial}
    t = limpiar_texto(valor or "")
    if t not in opciones:
        raise Rechazo(f"{nombre} no válido")
    return opciones[t]


TARJETAS = {limpiar_texto(t): t for t in ["General", "Estudiante", "Adulto mayor"]}
FRANJAS = {limpiar_texto(t): t for t in ["Pico mañana", "Valle", "Pico tarde", "Noche"]}


# ---------- revisión de una fila por tipo de archivo ----------
# cada función devuelve (valores, motivos): si motivos no está vacío, la fila se rechaza
def _probar(motivos, f, *args):
    try:
        return f(*args)
    except Rechazo as e:
        motivos.append(str(e))


def revisar_ruta(fila, ctx):
    m = []
    cod = str(fila[0] or "").strip().upper()
    if not cod:
        m.append("Código de ruta vacío")
    km = _probar(m, leer_numero, fila[2], "km_recorrido", False)
    buses = _probar(m, leer_numero, fila[3], "buses_asignados")
    return (cod, str(fila[1]).strip(), km, buses), m


def revisar_estacion(fila, ctx):
    m = []
    cod = str(fila[0] or "").strip().upper()
    if not cod:
        m.append("Código de estación vacío")
    ruta = _probar(m, leer_codigo, fila[2], ctx["rutas"], "Ruta")
    cajero = limpiar_texto(fila[3] or "")
    if cajero not in ("si", "no"):
        m.append("tiene_cajero no válido")
    return (cod, str(fila[1]).strip(), ruta, cajero == "si"), m


def revisar_validacion(fila, ctx):
    m = []
    fh = _probar(m, leer_fecha, fila[0], True)
    est = _probar(m, leer_codigo, fila[1], ctx["estaciones"], "Estación")
    tarjeta = str(fila[2] or "").strip()
    if not tarjeta:
        m.append("Tarjeta vacía")
    tipo = _probar(m, leer_opcion, fila[3], TARJETAS, "Tipo de tarjeta")
    valor = _probar(m, leer_numero, fila[4], "valor_pasaje")
    if valor == 0:
        m.append("valor_pasaje en cero")
    return (fh, est, tarjeta, tipo, valor), m


def revisar_despacho(fila, ctx):
    m = []
    fecha = _probar(m, leer_fecha, fila[0], False)
    ruta = _probar(m, leer_codigo, fila[1], ctx["rutas"], "Ruta")
    franja = _probar(m, leer_opcion, fila[2], FRANJAS, "Franja")
    prog = _probar(m, leer_numero, fila[3], "despachos_programados")
    real = _probar(m, leer_numero, fila[4], "despachos_realizados")
    if prog is not None and real is not None and real > prog:
        m.append("Realizados mayor que programados")
    return (fecha, ruta, franja, prog, real), m


# ---------- lectura de archivos ----------
def leer_archivo(ruta_archivo, columna_clave):
    """Devuelve [(numero_de_fila_en_el_archivo, [valores])]. Busca el encabezado."""
    if ruta_archivo.lower().endswith(".csv"):
        with open(ruta_archivo, encoding="utf-8-sig", newline="") as f:
            filas = list(csv.reader(f, delimiter=";"))
    else:
        wb = openpyxl.load_workbook(ruta_archivo, read_only=True, data_only=True)
        filas = [list(r) for r in wb.active.iter_rows(values_only=True)]
        wb.close()
    for i, f in enumerate(filas):
        if f and f[0] == columna_clave:      # el encabezado no siempre está en la fila 1
            return [(i + 2 + k, f2) for k, f2 in enumerate(filas[i + 1:])]
    raise ValueError(f"No se encontró el encabezado «{columna_clave}»")


CONFIG = {
    "rutas": dict(col="cod_ruta", revisar=revisar_ruta, tabla="ruta", clave=(0,),
                  campos="cod_ruta,nombre,km_recorrido,buses_asignados"),
    "estaciones": dict(col="cod_estacion", revisar=revisar_estacion, tabla="estacion", clave=(0,),
                       campos="cod_estacion,estacion,cod_ruta,tiene_cajero"),
    "validaciones": dict(col="fecha_hora", revisar=revisar_validacion, tabla="validacion", clave=(0, 1, 2),
                         campos="fecha_hora,cod_estacion,id_tarjeta,tipo_tarjeta,valor_pasaje"),
    "despachos": dict(col="fecha", revisar=revisar_despacho, tabla="despacho", clave=(0, 1, 2),
                      campos="fecha,cod_ruta,franja,despachos_programados,despachos_realizados"),
}


def catalogo(cur, tabla, col):
    cur.execute(f"SELECT {col} FROM {tabla}")
    return {r[0] for r in cur.fetchall()}


def cargar(tipo, ruta_archivo, conn, nombre=None):
    """Carga un archivo. Devuelve dict con leídas, cargadas, rechazadas, motivos."""
    cfg = CONFIG[tipo]
    nombre = nombre or os.path.basename(ruta_archivo)
    cur = conn.cursor()
    ctx = {"rutas": catalogo(cur, "ruta", "cod_ruta"), "estaciones": catalogo(cur, "estacion", "cod_estacion")}
    cur.execute(f"SELECT {cfg['campos']} FROM {cfg['tabla']}")
    vistas = {tuple(r[i] for i in cfg["clave"]) for r in cur.fetchall()}  # lo que ya está en la base

    filas = leer_archivo(ruta_archivo, cfg["col"])
    buenas, rechazos, motivos_todos = [], [], {}
    for num, fila in filas:
        fila = (list(fila) + [None] * 5)[:5]
        valores, motivos = cfg["revisar"](fila, ctx)
        if not motivos:
            k = tuple(valores[i] for i in cfg["clave"])
            if k in vistas:
                motivos = ["Fila duplicada"]
            else:
                vistas.add(k)
        for mo in set(motivos):
            motivos_todos[mo] = motivos_todos.get(mo, 0) + 1
        if motivos:
            rechazos.append((num, motivos[0], "; ".join(str(x) for x in fila)))   # el primer motivo es el principal
        else:
            buenas.append(valores)

    cur.execute("""INSERT INTO archivo_carga(nombre_archivo, filas_leidas, filas_cargadas, filas_rechazadas)
                   VALUES (%s,%s,%s,%s) RETURNING id_carga, fecha_carga""",
                (nombre, len(filas), len(buenas), len(rechazos)))
    id_carga, fecha = cur.fetchone()
    if buenas:
        execute_values(cur, f"INSERT INTO {cfg['tabla']} ({cfg['campos']}, id_carga) VALUES %s",
                       [v + (id_carga,) for v in buenas], page_size=5000)
    if rechazos:
        execute_values(cur, "INSERT INTO fila_rechazada(id_carga, num_fila, motivo, contenido) VALUES %s",
                       [(id_carga, n, m, c) for n, m, c in rechazos], page_size=5000)
    conn.commit()
    principales = {}
    for _, m, _c in rechazos:
        principales[m] = principales.get(m, 0) + 1
    return dict(id_carga=id_carga, archivo=nombre, fecha=fecha, leidas=len(filas),
                cargadas=len(buenas), rechazadas=len(rechazos), motivos=principales, problemas=motivos_todos)


def cargar_todo(carpeta="datos_cliente"):
    conn = conectar()
    for tipo in TIPOS:   # primero los catálogos, porque los demás dependen de ellos
        ext = "csv" if tipo == "estaciones" else "xlsx"
        r = cargar(tipo, os.path.join(carpeta, f"{tipo}.{ext}"), conn)
        print(r["archivo"], r["leidas"], r["cargadas"], r["rechazadas"], r["motivos"])
    conn.close()


if __name__ == "__main__":
    cargar_todo()
