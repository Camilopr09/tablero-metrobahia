# app.py - tablero MetroBahía (Dash + Flask-Login + bcrypt). Variables privadas en .env
import base64, os, tempfile
import bcrypt
import plotly.graph_objects as go
from dash import Dash, html, dcc, dash_table, Input, Output, State, callback_context, no_update
from dash.exceptions import PreventUpdate
from flask import Flask, redirect, request, has_request_context
from flask_login import LoginManager, UserMixin, login_user, logout_user, current_user
import carga
import logica

server = Flask(__name__)
server.secret_key = os.getenv("SECRET_KEY", "cambiar-en-env")
server.config.update(SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True)
lm = LoginManager(server)
COLOR = {"verde": "#2e8b57", "amarillo": "#d4a017", "rojo": "#c0392b", "gris": "#9aa5b1"}
NAVY, TEAL = "#082b4d", "#00898f"
MESES = [(2025, 11), (2025, 12)] + [(2026, i) for i in range(1, 11)]
NOM = ["", "Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
FRANJAS = ["Pico mañana", "Valle", "Pico tarde", "Noche"]
ROJO, VERDE = {"color": "#c0392b"}, {"color": "#2e8b57"}


def ejecutar(sql, params=()):
    conn = carga.conectar()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()


try:   # ajuste al diseño: permite desactivar usuarios sin borrarlos (anotar en el registro de decisiones)
    ejecutar("ALTER TABLE usuario ADD COLUMN IF NOT EXISTS activo BOOLEAN NOT NULL DEFAULT TRUE")
except Exception as e:
    print("No se pudo preparar la tabla usuario:", e)


class User(UserMixin):
    def __init__(self, id, nombre, perfil):
        self.id, self.nombre, self.perfil = str(id), nombre, perfil


@lm.user_loader
def cargar_usuario(uid):
    r = logica.consultar("SELECT id_usuario, nombre, perfil FROM usuario WHERE id_usuario=%s AND activo", (uid,))
    return User(r[0]["id_usuario"], r[0]["nombre"], r[0]["perfil"]) if r else None


def es_admin():
    return bool(has_request_context() and current_user and current_user.is_authenticated
                and current_user.perfil == "administrador")


FORM = """<meta name=viewport content="width=device-width,initial-scale=1">
<body style="font-family:Arial;max-width:340px;margin:12vh auto;padding:0 16px"><h3>MetroBahía · Ingresar</h3>{msg}
<form method=post action="/login">
<input name=correo type=text inputmode=email autocapitalize=off autocorrect=off spellcheck=false autocomplete=username placeholder="Usuario o correo" required style="width:100%;box-sizing:border-box;margin:4px 0;padding:12px;font-size:16px">
<input name=clave type=password autocomplete=current-password placeholder=Contraseña required style="width:100%;box-sizing:border-box;margin:4px 0;padding:12px;font-size:16px">
<button type=submit style="padding:12px 20px;font-size:16px;margin-top:6px">Entrar</button></form></body>"""


@server.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        correo = request.form.get("correo", "").strip().lower()   # el celular suele poner mayúscula o espacio
        r = logica.consultar("SELECT * FROM usuario WHERE lower(correo)=%s AND activo", (correo,))
        ok = bool(r) and bcrypt.checkpw(request.form.get("clave", "").strip().encode(), r[0]["clave_hash"].encode())
        print(f"[login] correo={correo!r} usuario_activo={bool(r)} clave_ok={ok} desde={request.remote_addr}", flush=True)
        if ok:
            login_user(User(r[0]["id_usuario"], r[0]["nombre"], r[0]["perfil"]))
            return redirect("/")
        return FORM.format(msg="<p style=color:#c0392b>Usuario o contraseña incorrectos</p>")
    return FORM.format(msg="")


@server.route("/logout")
def logout():
    logout_user()
    return redirect("/login")


@server.before_request
def proteger():
    if not current_user.is_authenticated and request.path != "/login":
        return redirect("/login")


app = Dash(__name__, server=server, suppress_callback_exceptions=True,
           meta_tags=[{"name": "viewport", "content": "width=device-width, initial-scale=1"}])
app.title = "MetroBahía"
app.index_string = """<!DOCTYPE html><html><head>{%metas%}<title>{%title%}</title>{%favicon%}{%css%}<style>
body{margin:0;font-family:Arial,sans-serif;background:#eef3fa;color:#082b4d}
.wrap{display:flex;min-height:100vh}.side{width:210px;flex:none;background:#082b4d;color:#fff;padding:18px 12px;box-sizing:border-box}
.side button{display:block;width:100%;text-align:left;background:none;border:0;color:#fff;padding:10px;border-radius:8px;font-size:14px;cursor:pointer;margin:2px 0}
.side button.act{background:#00898f}.main{flex:1;min-width:0;padding:16px;box-sizing:border-box}
.fila{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px;margin:12px 0}
.card{background:#fff;border-radius:10px;padding:12px 14px;box-shadow:0 1px 3px #0001;min-width:0}
.filtros{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.campo{width:100%;box-sizing:border-box;padding:9px;margin:4px 0;border:1px solid #ccd;border-radius:6px;font-size:14px}
.boton{background:#00898f;color:#fff;border:0;border-radius:6px;padding:9px 14px;cursor:pointer;font-size:14px;margin:4px 6px 4px 0}
.small{font-size:12px;color:#667}
@media(max-width:800px){.wrap{flex-direction:column}.side{width:100%;display:flex;flex-wrap:wrap;gap:4px;align-items:center}.side button{width:auto}}
</style></head><body>{%app_entry%}<footer>{%config%}{%scripts%}{%renderer%}</footer></body></html>"""


def filtro(titulo, id, opciones, valor):
    return html.Div(className="card", style={"padding": 0, "overflow": "visible"}, children=[
        html.Div(titulo, style={"background": NAVY, "color": "white", "padding": "9px 12px", "fontSize": "13px",
                                "fontWeight": "bold", "borderRadius": "10px 10px 0 0"}),
        html.Div(dcc.Dropdown(opciones, valor, id=id, clearable=False), style={"padding": "8px"})])


def contenido_carga():
    return [html.H3("Carga de datos", style={"marginTop": 0}),
            html.P("Suba un archivo del cliente (.xlsx o .csv). Cada fila se revisa: las buenas se guardan y las malas se rechazan con su motivo. "
                   "Un archivo ya cargado se rechaza como duplicado.", className="small"),
            html.Div(className="card", children=[
                html.Div("Tipo de archivo", className="small"),
                dcc.Dropdown([{"label": "Detectar por el nombre", "value": "auto"}, {"label": "Rutas", "value": "rutas"},
                              {"label": "Estaciones", "value": "estaciones"}, {"label": "Validaciones", "value": "validaciones"},
                              {"label": "Despachos", "value": "despachos"}], "auto", id="car-tipo", clearable=False),
                dcc.Upload(id="car-subir", children=html.Div("Arrastre aquí el archivo o toque para elegirlo"),
                           style={"border": "2px dashed #00898f", "borderRadius": "10px", "padding": "28px",
                                  "textAlign": "center", "marginTop": "10px", "cursor": "pointer"}),
                html.Div("Orden recomendado: rutas, estaciones, validaciones y despachos.", className="small")]),
            dcc.Loading(html.Div(id="car-reporte", style={"marginTop": "12px"}), type="circle")]


def contenido_admin():
    return [html.H3("Administración de usuarios", style={"marginTop": 0}),
            html.Div(className="fila", children=[
                html.Div(className="card", children=[
                    html.B("Crear usuario"),
                    dcc.Input(id="adm-nombre", placeholder="Nombre", className="campo"),
                    dcc.Input(id="adm-correo", placeholder="Correo", type="email", className="campo"),
                    dcc.Input(id="adm-clave", placeholder="Contraseña (mínimo 8)", type="password", className="campo"),
                    dcc.Dropdown(["consulta", "administrador"], "consulta", id="adm-perfil", clearable=False),
                    html.Button("Crear usuario", id="adm-crear", n_clicks=0, className="boton")]),
                html.Div(className="card", children=[
                    html.B("Cambiar clave o activar / desactivar"),
                    dcc.Dropdown(id="adm-usuario", placeholder="Elija un usuario"),
                    dcc.Input(id="adm-clave2", placeholder="Nueva contraseña (mínimo 8)", type="password", className="campo"),
                    html.Button("Cambiar clave", id="adm-cambiar", n_clicks=0, className="boton"),
                    html.Button("Activar / desactivar", id="adm-estado", n_clicks=0, className="boton",
                                style={"background": "#8b0000"})])]),
            html.Div(id="adm-msg", style={"margin": "6px 0", "fontWeight": "bold"}),
            html.Div(id="adm-tabla", className="card", style={"overflowX": "auto"})]


def layout():
    activo = bool(has_request_context() and current_user and current_user.is_authenticated)
    admin = es_admin()
    try:
        ests = [{"label": r["estacion"], "value": r["cod_estacion"]}
                for r in logica.consultar("SELECT cod_estacion, estacion FROM estacion ORDER BY 1")]
        rutas = [{"label": f"{r['cod_ruta']} · {r['nombre']}", "value": r["cod_ruta"]}
                 for r in logica.consultar("SELECT cod_ruta, nombre FROM ruta ORDER BY 1")]
    except Exception:
        ests, rutas = [], []
    meses = [{"label": "Todo el periodo", "value": "todo"}] + \
            [{"label": f"{NOM[int(m[5:])]} {m[:4]}", "value": m} for m in logica.meses_disponibles()]
    oculto = {} if admin else {"display": "none"}
    return html.Div(className="wrap", children=[
        html.Div(className="side", children=[
            html.Div([html.B("MetroBahía", style={"fontSize": "20px"}), html.Div("Inteligencia de negocios", style={"fontSize": "11px"})],
                     style={"marginBottom": "14px"}),
            html.Button("Resumen", id="btn-res", n_clicks=0, className="act"),
            html.Button("Carga de datos", id="btn-car", n_clicks=0, style=oculto),
            html.Button("Historial de cargas", id="btn-his", n_clicks=0, style=oculto),
            html.Button("Administración", id="btn-adm", n_clicks=0, style=oculto),
            html.Div("Solo administrador", className="small", style={"color": "#9fb3c8", "padding": "10px", **oculto}),
            html.A("Cerrar sesión", href="/logout", style={"color": "#fff", "fontSize": "13px", "padding": "10px", "display": "block"})]),
        html.Div(className="main", children=[
            html.Div(style={"display": "flex", "justifyContent": "space-between", "flexWrap": "wrap"}, children=[
                html.Div([html.H2("Tablero de operaciones", style={"margin": 0}),
                          html.Div(f"Director de operaciones · Datos cargados al {logica.ultima_carga() or 's/d'}", className="small")]),
                html.B(f"{current_user.nombre} · {'Administrador' if admin else 'Consulta'}" if activo else "")]),
            html.Div(id="vista-res", children=[
                html.Div(className="filtros", style={"marginTop": "12px"}, children=[
                    filtro("Seleccionar periodo", "mes", meses, logica.mes_por_defecto()),
                    filtro("Seleccionar ruta", "ruta", [{"label": "Todas las rutas", "value": "todas"}] + rutas, "todas"),
                    filtro("Seleccionar franja horaria", "franja", [{"label": "Todas las franjas", "value": "todas"}] + FRANJAS, "todas"),
                    filtro("Seleccionar estación", "estacion", [{"label": "Todas las estaciones", "value": "todas"}] + ests, "todas")]),
                html.Div(id="aviso", style={"color": "#a15c00", "fontSize": "13px", "marginTop": "8px"}),
                html.Div(id="tarjetas", className="fila"),
                html.Div(className="fila", children=[html.Div(dcc.Graph(id="g-mapa"), className="card"),
                                                     html.Div(id="hallazgos", className="card")]),
                html.Div(className="fila", children=[html.Div(dcc.Graph(id="g-desp"), className="card"),
                                                     html.Div(dcc.Graph(id="g-est"), className="card")]),
                html.Div(className="fila", children=[html.Div(dcc.Graph(id="g-fr"), className="card"),
                                                     html.Div(dcc.Graph(id="g-ing"), className="card")]),
                html.Div(id="detalle", className="card", style={"overflowX": "auto"})]),
            html.Div(id="vista-car", style={"display": "none"}, children=contenido_carga() if admin else []),
            html.Div(id="vista-his", style={"display": "none"}),
            html.Div(id="vista-adm", style={"display": "none"}, children=contenido_admin() if admin else []),
            html.Div("MetroBahía · Proyecto de Inteligencia de Negocios · UAC · Grupo 4", className="small",
                     style={"marginTop": "20px", "textAlign": "center"})])])


app.layout = layout


def num(v, d=1):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def nz(v):
    return None if v in (None, "todas") else v


def fig(f, titulo):
    f.update_layout(title=dict(text=titulo, font=dict(size=14)), margin=dict(l=10, r=10, t=40, b=30), height=300,
                    paper_bgcolor="white", plot_bgcolor="white", legend=dict(orientation="h", y=-0.2))
    return f


# ---------------- Resumen ----------------
@app.callback(Output("tarjetas", "children"), Output("aviso", "children"), Output("g-mapa", "figure"),
              Output("hallazgos", "children"), Output("g-desp", "figure"), Output("g-est", "figure"),
              Output("g-fr", "figure"), Output("g-ing", "figure"),
              Input("mes", "value"), Input("ruta", "value"), Input("franja", "value"), Input("estacion", "value"))
def actualizar(mes, ruta, franja, est):
    ruta, franja, est = nz(ruta), nz(franja), nz(est)
    tarjetas = []
    for i in logica.indicadores(mes, ruta, franja, est):
        v = i["valor"]
        txt = "—" if v is None else ("$ " + num(v, 0) if i["unidad"] == "$" else num(v) + (" %" if i["unidad"] == "%" else ""))
        tarjetas.append(html.Div(className="card", style={"borderTop": f"5px solid {COLOR[i['color']]}"}, children=[
            html.B(i["nombre"], style={"fontSize": "14px"}),
            html.Div([html.Span(txt, style={"fontSize": "26px", "fontWeight": "bold"}),
                      html.Span(" ●", style={"color": COLOR[i["color"]], "fontSize": "26px"})]),
            html.Div(i["meta"], className="small")]))
    d = logica.datos_graficas(mes, ruta, franja, est)
    f1 = go.Figure([go.Bar(name="Programados", x=[r["cod_ruta"] for r in d["desp"]], y=[float(r["programados"]) for r in d["desp"]], marker_color=NAVY),
                    go.Bar(name="Realizados", x=[r["cod_ruta"] for r in d["desp"]], y=[float(r["realizados"]) for r in d["desp"]], marker_color=TEAL)])
    f1.update_layout(barmode="group")
    nom = {r["cod_estacion"]: r["estacion"] for r in logica.consultar("SELECT cod_estacion, estacion FROM estacion")}
    f2 = go.Figure(go.Bar(x=[r["n"] for r in d["est"]], y=[f"{r['cod_estacion']} · {nom.get(r['cod_estacion'], '')}" for r in d["est"]],
                          orientation="h", marker_color=TEAL))
    f2.update_layout(yaxis=dict(autorange="reversed"))
    f3 = go.Figure(go.Bar(x=[r["franja"] for r in d["fr"]], y=[r["n"] for r in d["fr"]], marker_color=TEAL))
    f3.update_xaxes(categoryorder="array", categoryarray=FRANJAS)
    f4 = go.Figure(go.Bar(x=[r["mes"] for r in d["ing"]], y=[float(r["ingresos"]) for r in d["ing"]], marker_color=TEAL))
    aviso = ("R3 (expreso) no tiene estaciones en el catálogo: no hay validaciones ni ingresos para esta ruta."
             if ruta == "R3" else "")
    m = {(x["cod_ruta"], x["franja"]): (float(x["p"]), float(x["r"])) for x in logica.matriz(mes, ruta, franja, est)}
    rutas = sorted({k[0] for k in m})
    z = [[round(100 * (m[(r, f)][0] - m[(r, f)][1]) / m[(r, f)][0], 1) if (r, f) in m and m[(r, f)][0] else None
          for f in FRANJAS] for r in rutas]
    fm = go.Figure(go.Heatmap(z=z, x=FRANJAS, y=rutas, zmin=0, zmax=10, texttemplate="%{z} %", xgap=3, ygap=3, showscale=False,
                              colorscale=[[0, "#2e8b57"], [0.3, "#2e8b57"], [0.31, "#d4a017"], [0.6, "#d4a017"], [0.61, "#c0392b"], [1, "#c0392b"]]))
    fm.update_yaxes(autorange="reversed")
    hs = logica.hallazgos(mes, ruta, franja, est)
    if hs:
        pct, r0, f0, nr, p0, _c = hs[0]
        hall = [html.B("Dónde está el problema", style={"fontSize": "14px"}),
                html.P(f"Mayor pérdida: {r0} · {f0}, con {num(pct)} % de despachos no realizados ({nr} de {p0}). "
                       f"Es la combinación donde conviene reforzar buses o conductores primero.", style={"fontSize": "13px"}),
                html.Ol([html.Li([html.Span("● ", style={"color": COLOR[c]}), f"{r} · {f}: {num(pc)} % ({n} sin realizar)"])
                         for pc, r, f, n, _p, c in hs[:5]], style={"fontSize": "13px", "paddingLeft": "20px"})]
    else:
        hall = [html.B("Dónde está el problema"), html.P("Sin despachos para estos filtros.")]
    return (tarjetas, aviso, fig(fm, "% de despachos no realizados · ruta × franja (clic = detalle)"), hall,
            fig(f1, "Despachos programados vs. realizados (clic = detalle)"),
            fig(f2, "Validaciones por estación (clic = detalle)"), fig(f3, "Demanda por franja horaria (clic = detalle)"),
            fig(f4, "Evolución mensual de ingresos (clic = detalle)"))


@app.callback(Output("detalle", "children"),
              Input("g-mapa", "clickData"), Input("g-desp", "clickData"), Input("g-est", "clickData"),
              Input("g-fr", "clickData"), Input("g-ing", "clickData"),
              Input("mes", "value"), Input("ruta", "value"), Input("franja", "value"), Input("estacion", "value"))
def detalle(cm, cd, ce, cf, ci, mes, ruta, franja, est):
    ruta, franja, est = nz(ruta), nz(franja), nz(est)
    quien = callback_context.triggered_id
    click = {"g-mapa": cm, "g-desp": cd, "g-est": ce, "g-fr": cf, "g-ing": ci}.get(quien)
    if not click:
        return [html.H4("Detalle · seleccione una barra o una celda", style={"margin": "0 0 6px"}),
                html.I("Haga clic en una gráfica para ver las filas de la base de datos que la forman.")]
    p = click["points"][0]
    a, b = logica.periodo(mes)
    if quien == "g-mapa":
        filas, t = logica.detalle_despachos(mes, p["y"], p["x"], None), f"Despachos {p['y']} · {p['x']}"
    elif quien == "g-desp":
        filas, t = logica.detalle_despachos(mes, p["x"], franja, None), f"Despachos de la ruta {p['x']}"
    elif quien == "g-est":
        filas, t = logica.detalle_validaciones(a, b, ruta, franja, p["y"].split(" ·")[0]), f"Validaciones de la estación {p['y']} (primeras 500)"
    elif quien == "g-fr":
        filas, t = logica.detalle_validaciones(a, b, ruta, p["x"], est), f"Validaciones en franja {p['x']} (primeras 500)"
    else:
        ma, mb = logica.rango_mes(p["x"])
        filas, t = logica.detalle_validaciones(ma, mb, ruta, franja, est), f"Validaciones de {p['x']} (primeras 500)"
    filas = [{k: str(v) for k, v in r.items()} for r in filas]
    return [html.H4(t, style={"margin": "0 0 6px"}),
            dash_table.DataTable(data=filas, columns=[{"name": k, "id": k} for k in (filas[0] if filas else {})],
                                 page_size=15, sort_action="native", export_format="csv",
                                 style_table={"overflowX": "auto"}, style_header={"fontWeight": "bold"})]


# ---------------- Navegación ----------------
def tabla_historial():
    t = logica.tabla("cargas")
    cols = """c.id_carga AS id, c.nombre_archivo AS archivo, to_char(c.fecha_carga,'DD/MM/YYYY HH24:MI') AS cargado,
              c.filas_leidas AS leidas, c.filas_cargadas AS cargadas, c.filas_rechazadas AS rechazadas"""
    try:
        f = logica.consultar(f"SELECT {cols}, COALESCE(u.nombre,'—') AS usuario FROM public.{t} c "
                             f"LEFT JOIN usuario u USING (id_usuario) ORDER BY c.id_carga DESC")
    except Exception:   # si la tabla no guarda el usuario que cargó
        f = logica.consultar(f"SELECT {cols}, '—' AS usuario FROM public.{t} c ORDER BY c.id_carga DESC")
    return [html.H3("Historial de cargas", style={"marginTop": 0}),
            html.P("Cada archivo aplicado con su fecha. Toque una fila para ver sus filas rechazadas y el motivo.", className="small"),
            html.Div(className="card", style={"overflowX": "auto"}, children=dash_table.DataTable(
                id="tab-his", data=f, columns=[{"name": k.capitalize(), "id": k} for k in ["archivo", "cargado", "leidas", "cargadas", "rechazadas", "usuario"]],
                style_header={"fontWeight": "bold"}, page_size=20)),
            html.Div(id="his-rech", style={"marginTop": "12px"})]


@app.callback(Output("vista-res", "style"), Output("vista-car", "style"), Output("vista-his", "style"), Output("vista-adm", "style"),
              Output("btn-res", "className"), Output("btn-car", "className"), Output("btn-his", "className"), Output("btn-adm", "className"),
              Output("vista-his", "children"),
              Input("btn-res", "n_clicks"), Input("btn-car", "n_clicks"), Input("btn-his", "n_clicks"), Input("btn-adm", "n_clicks"))
def vista(*_):
    orden = ["btn-res", "btn-car", "btn-his", "btn-adm"]
    quien = callback_context.triggered_id
    if quien not in orden or (quien != "btn-res" and not es_admin()):   # el servidor también valida el perfil
        quien = "btn-res"
    estilos = [{"display": "block"} if b == quien else {"display": "none"} for b in orden]
    clases = ["act" if b == quien else "" for b in orden]
    return (*estilos, *clases, tabla_historial() if quien == "btn-his" else no_update)


@app.callback(Output("his-rech", "children"), Input("tab-his", "active_cell"), prevent_initial_call=True)
def rechazos(celda):
    if not es_admin() or not celda or celda.get("row_id") is None:
        raise PreventUpdate
    f = [{k: str(v) for k, v in x.items()} for x in leer_rechazos(celda["row_id"], 200)]
    if not f:
        return html.I("Este archivo no tiene filas rechazadas.")
    return [html.B(f"Filas rechazadas (primeras {len(f)})"),
            dash_table.DataTable(data=f, columns=[{"name": k.capitalize(), "id": k} for k in f[0]],
                                 page_size=10, style_table={"overflowX": "auto"}, export_format="csv",
                                 style_cell={"maxWidth": "420px", "overflow": "hidden", "textOverflow": "ellipsis"})]


# ---------------- Carga de datos (solo administrador) ----------------
def leer_rechazos(id_carga, limite):
    t = logica.tabla("rechazos")
    try:
        return logica.consultar(f"SELECT num_fila AS fila, motivo, contenido FROM public.{t} WHERE id_carga=%s ORDER BY 1 LIMIT {int(limite)}",
                                (id_carga,))
    except Exception:   # otro nombre de columnas: se muestra la tabla tal como está
        return logica.consultar(f"SELECT * FROM public.{t} WHERE id_carga=%s LIMIT {int(limite)}", (id_carga,))


def borrar(ruta):
    try:
        os.remove(ruta)
    except OSError:
        pass


def detectar(nombre):
    n = nombre.lower()
    return next((t for t in carga.TIPOS if t[:5] in n), None)


@app.callback(Output("car-reporte", "children"), Input("car-subir", "contents"),
              State("car-subir", "filename"), State("car-tipo", "value"), prevent_initial_call=True)
def al_subir(contenido, nombre, tipo):
    if not es_admin():
        return html.Div("Solo el administrador puede cargar datos.", style=ROJO)
    if not contenido:
        raise PreventUpdate
    tipo = detectar(nombre) if tipo == "auto" else tipo
    ext = os.path.splitext(nombre)[1].lower()
    if not tipo or ext not in (".xlsx", ".csv"):
        return html.Div("No se reconoce el archivo. Use .xlsx o .csv y elija el tipo en la lista.", style=ROJO)
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as f:
        f.write(base64.b64decode(contenido.split(",")[1]))
    try:
        conn = carga.conectar()
        try:
            r = carga.cargar(tipo, f.name, conn, nombre=nombre)
        finally:
            conn.close()
    except Exception as e:
        borrar(f.name)
        return html.Div(f"No se pudo cargar: {e}", style=ROJO)
    borrar(f.name)
    # La carga ya quedó guardada. Lo que sigue es secundario y no debe tumbar el reporte.
    logica.limpiar_cache()   # que el filtro de periodo muestre los meses nuevos
    aviso = None
    try:
        ejecutar(f"UPDATE public.{logica.tabla('cargas')} SET id_usuario=%s WHERE id_carga=%s", (int(current_user.id), r["id_carga"]))
    except Exception as e:
        aviso = f"La carga se guardó, pero no se pudo anotar quién la hizo: {e}"
    try:
        rech = [{k: str(v) for k, v in x.items()} for x in leer_rechazos(r["id_carga"], 50)]
    except Exception:
        rech = []
    cuadra = r["leidas"] == r["cargadas"] + r["rechazadas"]
    motivos = [dict(Motivo=m, Filas=n) for m, n in sorted(r["motivos"].items(), key=lambda x: -x[1])]
    return html.Div(className="card", children=[
        html.H4(f"Archivo: {nombre} ({tipo})", style={"marginTop": 0}),
        html.Div(style={"display": "flex", "gap": "24px", "flexWrap": "wrap"}, children=[
            html.Div([html.Div("Leídas", className="small"), html.B(num(r["leidas"], 0), style={"fontSize": "24px"})]),
            html.Div([html.Div("Cargadas", className="small"), html.B(num(r["cargadas"], 0), style={"fontSize": "24px", **VERDE})]),
            html.Div([html.Div("Rechazadas", className="small"), html.B(num(r["rechazadas"], 0), style={"fontSize": "24px", **ROJO})])]),
        html.P("✔ Cuadra: leídas = cargadas + rechazadas." if cuadra else "✖ No cuadra: revise la carga.", style=VERDE if cuadra else ROJO),
        html.P(aviso, style=ROJO) if aviso else None,
        dash_table.DataTable(data=motivos, columns=[{"name": k, "id": k} for k in ["Motivo", "Filas"]]) if motivos else html.I("Sin rechazos."),
        html.B("Primeras filas rechazadas", style={"display": "block", "marginTop": "10px"}) if rech else None,
        dash_table.DataTable(data=rech, columns=[{"name": k.capitalize(), "id": k} for k in (rech[0] if rech else [])],
                             page_size=8, style_table={"overflowX": "auto"},
                             style_cell={"maxWidth": "420px", "overflow": "hidden", "textOverflow": "ellipsis"}) if rech else None])


# ---------------- Administración de usuarios (solo administrador) ----------------
@app.callback(Output("adm-msg", "children"), Output("adm-tabla", "children"), Output("adm-usuario", "options"),
              Input("btn-adm", "n_clicks"), Input("adm-crear", "n_clicks"), Input("adm-cambiar", "n_clicks"), Input("adm-estado", "n_clicks"),
              State("adm-nombre", "value"), State("adm-correo", "value"), State("adm-clave", "value"), State("adm-perfil", "value"),
              State("adm-usuario", "value"), State("adm-clave2", "value"), prevent_initial_call=True)
def administrar(_n, _c, _k, _e, nombre, correo, clave, perfil, uid, clave2):
    if not es_admin():
        raise PreventUpdate
    quien, msg = callback_context.triggered_id, ""
    try:
        if quien == "adm-crear":
            if not (nombre and correo and clave and len(clave.strip()) >= 8):
                msg = html.Span("Complete nombre, correo y una contraseña de mínimo 8 caracteres.", style=ROJO)
            else:
                h = bcrypt.hashpw(clave.strip().encode(), bcrypt.gensalt()).decode()
                ejecutar("INSERT INTO usuario(nombre,correo,clave_hash,perfil) VALUES (%s,%s,%s,%s)",
                         (nombre.strip(), correo.strip().lower(), h, perfil))
                msg = html.Span(f"Usuario {correo} creado.", style=VERDE)
        elif quien == "adm-cambiar":
            if not uid or not (clave2 and len(clave2.strip()) >= 8):
                msg = html.Span("Elija un usuario y una contraseña de mínimo 8 caracteres.", style=ROJO)
            else:
                ejecutar("UPDATE usuario SET clave_hash=%s WHERE id_usuario=%s",
                         (bcrypt.hashpw(clave2.strip().encode(), bcrypt.gensalt()).decode(), uid))
                msg = html.Span("Clave cambiada.", style=VERDE)
        elif quien == "adm-estado":
            if not uid:
                msg = html.Span("Elija un usuario.", style=ROJO)
            elif str(uid) == current_user.id:
                msg = html.Span("No puede desactivar su propio usuario.", style=ROJO)
            else:
                ejecutar("UPDATE usuario SET activo = NOT activo WHERE id_usuario=%s", (uid,))
                msg = html.Span("Estado del usuario actualizado.", style=VERDE)
    except Exception as e:
        msg = html.Span(f"No se pudo: {'ese correo ya existe' if 'unique' in str(e).lower() or 'duplicate' in str(e).lower() else e}", style=ROJO)
    u = logica.consultar("SELECT id_usuario, nombre, correo, perfil, activo FROM usuario ORDER BY id_usuario")
    tabla = dash_table.DataTable(data=[dict(Nombre=x["nombre"], Correo=x["correo"], Perfil=x["perfil"],
                                            Estado="Activo" if x["activo"] else "Inactivo") for x in u],
                                 columns=[{"name": k, "id": k} for k in ["Nombre", "Correo", "Perfil", "Estado"]],
                                 style_header={"fontWeight": "bold"})
    return msg, tabla, [{"label": f"{x['nombre']} ({x['correo']})", "value": x["id_usuario"]} for x in u]


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=int(os.getenv("PORT", 8050)))
