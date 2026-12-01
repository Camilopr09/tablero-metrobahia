# app_carga.py - pantalla de carga (Dash): sube un archivo y muestra el reporte
import base64, os, tempfile
from dash import Dash, html, dcc, dash_table, Input, Output, State
import carga

app = Dash(__name__)
ARCHIVOS = {"Rutas": "rutas", "Estaciones": "estaciones", "Validaciones": "validaciones", "Despachos": "despachos"}

app.layout = html.Div(style={"fontFamily": "Arial", "maxWidth": "1000px", "margin": "auto"}, children=[
    html.H2("MetroBahía · Cargar datos"),
    dcc.Upload(id="subir", children=html.Div("Arrastre aquí un archivo .xlsx o .csv"),
               style={"border": "2px dashed #999", "padding": "30px", "textAlign": "center"}),
    html.Div(["Tipo: ", dcc.Dropdown(id="tipo", options=[{"label": k, "value": v} for k, v in ARCHIVOS.items()],
                                      value="validaciones", clearable=False, style={"width": "250px"})]),
    html.Div(id="reporte"),
    html.H4("Archivos aplicados (trazabilidad)"),
    html.Div(id="lista"),
])


def tabla_aplicados():
    conn = carga.conectar()
    cur = conn.cursor()
    cur.execute("""SELECT nombre_archivo, to_char(fecha_carga,'DD/MM/YYYY HH24:MI') f,
                   filas_leidas, filas_cargadas, filas_rechazadas FROM carga_archivo ORDER BY id_carga DESC""")
    datos = [dict(Archivo=a, Cargado=b, Leídas=c, Cargadas=d, Rechazadas=e) for a, b, c, d, e in cur.fetchall()]
    conn.close()
    return dash_table.DataTable(data=datos, columns=[{"name": k, "id": k} for k in
                                ["Archivo", "Cargado", "Leídas", "Cargadas", "Rechazadas"]])


@app.callback(Output("reporte", "children"), Output("lista", "children"),
              Input("subir", "contents"), State("subir", "filename"), State("tipo", "value"))
def al_subir(contenido, nombre, tipo):
    if not contenido:
        return "", tabla_aplicados()
    datos = base64.b64decode(contenido.split(",")[1])
    ext = os.path.splitext(nombre)[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as f:
        f.write(datos)
    try:
        conn = carga.conectar()
        r = carga.cargar(tipo, f.name, conn, nombre=nombre)
        conn.close()
    except Exception as e:
        return html.Div(f"No se pudo cargar: {e}", style={"color": "red"}), tabla_aplicados()
    finally:
        try:
            os.remove(f.name)
        except OSError:
            pass
    motivos = [dict(Motivo=m, Filas=n) for m, n in sorted(r["motivos"].items(), key=lambda x: -x[1])]
    rep = html.Div([
        html.H4(f"Archivo: {nombre}"),
        html.Div([html.B(f"Leídas: {r['leidas']:,}  ·  Cargadas: {r['cargadas']:,}  ·  Rechazadas: {r['rechazadas']:,}")]),
        dash_table.DataTable(data=motivos, columns=[{"name": k, "id": k} for k in ["Motivo", "Filas"]]),
    ])
    return rep, tabla_aplicados()


if __name__ == "__main__":
    app.run(debug=True)