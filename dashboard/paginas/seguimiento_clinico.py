"""Página «Seguimiento clínico» (prototipo): apoyo a la consulta de retina.

Responde, para un paciente-ojo-reingreso, antes de la consulta: ¿qué tratamiento ha recibido?, ¿cuál es su estado anatómico
actual?, ¿cómo ha evolucionado su agudeza visual?, ¿qué cambió desde el último control? y ¿cómo percibe el paciente su visión?
Propuesta de los especialistas en retina del proyecto (dic-2026). Datos: tabla historia_eventos y ecv_encuestas del pipeline.
No recomienda tratamientos: organiza la información registrada en el formulario.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import comun
import logic_seguimiento as LS
from pipeline import config

dec = comun.dec
PESTANAS = ["1 · Resumen clínico", "2 · Evolución integrada", "3 · Calidad de vida", "4 · Historial detallado"]
CAT, GRIS = comun.CAT, comun.GRIS
CONFIG = {"displaylogo": False, "toImageButtonOptions": {"format": "png", "scale": 2}}
COLOR_ESTADO = {LS.PRESENTE: "#E0A100", LS.AUSENTE: "#8CC5A6", LS.SIN_INFO: "#D5D9DF"}
ICONO = {"alerta": "⚠️", "seguimiento": "🗓️", "favorable": "✅"}


def fecha(x) -> str:
    return "—" if x is None or pd.isna(x) else pd.Timestamp(x).strftime("%d/%m/%Y")


def num(v, d: int = 0, signo: bool = False, unidad: str = "") -> str:
    if v is None or pd.isna(v):
        return "—"
    t = dec(v, d)
    if signo and float(v) > 0:
        t = "+" + t
    return f"{t}{unidad}"


def hace(sem) -> str:
    if sem is None or pd.isna(sem):
        return ""
    return "hace menos de 1 semana" if sem < 1 else f"hace {dec(sem, 0)} sem."


@st.cache_data(show_spinner="Preparando el seguimiento clínico…")
def _datos(ruta: str, marca: float, llave: bytes | None = None):
    h, e = LS.cargar(Path(ruta), llave)
    return h, e


@st.cache_data(show_spinner=False)
def _identificacion(ruta: str, marca: float, llave: bytes | None = None) -> pd.DataFrame | None:
    from pipeline import seguridad
    try:
        p = seguridad.leer_parquet(Path(ruta) / "pacientes.parquet", llave)
    except (OSError, ValueError):
        return None
    cols = [c for c in ("numero_doc", "nombres", "apellidos") if c in p.columns]
    return p[cols].drop_duplicates("numero_doc") if "numero_doc" in cols else None


CORRIDA, MART, META, LLAVE = comun.elegir_corrida()
MARCA = (CORRIDA["ruta"] / "metadata.json").stat().st_mtime
HIST, ECV = _datos(str(CORRIDA["ruta"]), MARCA, LLAVE)
st.sidebar.markdown("---")
VER_ID = comun.identificacion_visible(META)
st.sidebar.caption(f"Prestador: **{str(META.get('prestador', '')).upper()}** · corrida {comun.fecha(META.get('generado'))}")

st.title("Seguimiento clínico")
st.caption("Apoyo a la consulta de retina: estado y evolución de cada ojo tratado con anti-VEGF, antes de iniciar la consulta.")
st.warning("**Prototipo en validación.** Organiza la información registrada en el formulario; no recomienda aplicar, suspender ni "
           "cambiar tratamientos. Los criterios se validarán con los especialistas en retina.", icon="🧪")

if HIST is None:
    st.info("Esta corrida no trae la historia de eventos del seguimiento clínico. Vuelva a procesar el formulario desde "
            "«Pipeline de datos» para generarla.")
    st.stop()

CORTE = LS.fecha_corte(HIST)
st.info(f"**Información con corte al {fecha(CORTE)}** (último evento registrado en el formulario cargado el "
        f"{comun.fecha(META.get('generado'))}). Lo ocurrido después no aparece hasta la próxima carga.", icon="📅")

# ------------------------------------------------------------------------ selección del paciente y del ojo
ojos = MART[["pacienteojoreingreso", "numero_doc", "ojo", "reingreso", "diagnostico", "dx_fecha"]].copy()
ident = _identificacion(str(CORRIDA["ruta"]), MARCA, LLAVE) if VER_ID else None
pacientes = ojos.groupby("numero_doc", as_index=False).agg(ojos=("pacienteojoreingreso", "nunique"))
if ident is not None and {"nombres", "apellidos"}.issubset(ident.columns):
    pacientes = pacientes.merge(ident, on="numero_doc", how="left")


def doc_str(doc) -> str:
    try:
        return str(int(float(doc)))
    except (TypeError, ValueError):
        return str(doc)


def etiqueta_paciente(doc) -> str:
    """Igual que en el resto de la aplicación: el documento siempre; nombre y apellidos solo con la clave de identificación."""
    base = doc_str(doc)
    fila = pacientes.loc[pacientes["numero_doc"] == doc]
    if VER_ID and not fila.empty and "nombres" in fila and pd.notna(fila["nombres"].iloc[0]):
        base += f" · {fila['nombres'].iloc[0]} {fila['apellidos'].iloc[0]}"
    return base


ACTIVO_DOC, ACTIVO_POR = comun.paciente_activo()
c1, c2 = st.columns([3, 2])
busqueda = c1.text_input("1 · Buscar paciente: documento o código paciente-ojo", key="sc-buscar",
                         placeholder="Ej.: 9000017 o 9000017OD1" + (" (o nombre)" if VER_ID else "")).strip()
lista = pacientes["numero_doc"].tolist()
if busqueda:
    b = busqueda.lower()
    por_codigo = set(ojos.loc[ojos["pacienteojoreingreso"].astype(str).str.lower().str.startswith(b), "numero_doc"])
    lista = [d for d in lista if b in etiqueta_paciente(d).lower() or d in por_codigo]
if not lista:
    st.warning("Ningún paciente coincide con la búsqueda.")
    st.stop()
inicio = next((k for k, d in enumerate(lista) if doc_str(d) == ACTIVO_DOC), 0)
DOC = c1.selectbox(f"Paciente · {comun.miles(len(lista))} encontrados", lista, index=inicio, format_func=etiqueta_paciente,
                   key=f"sc-paciente-{busqueda}")
mis_ojos = ojos[ojos["numero_doc"] == DOC].sort_values(["ojo", "reingreso"])
codigos = mis_ojos["pacienteojoreingreso"].astype(str).tolist()
exacto = next((k for k, c in enumerate(codigos) if c.lower() == busqueda.lower()), None)
ojo_ini = exacto if exacto is not None else next((k for k, c in enumerate(codigos) if c == ACTIVO_POR), 0)
POR = c2.selectbox("2 · Ojo y episodio", mis_ojos["pacienteojoreingreso"].tolist(), index=ojo_ini, key=f"sc-ojo-{doc_str(DOC)}",
                   format_func=lambda p: f"{LS.etiqueta_ojo(*mis_ojos.loc[mis_ojos['pacienteojoreingreso'] == p, ['ojo', 'reingreso']].iloc[0])} ({p})")
comun.fijar_paciente_activo(DOC, POR)
e1, e2 = st.columns(2)
with e1:
    comun.enlace_pagina("aplicaciones", "Ver sus aplicaciones y citas (Visor de pacientes)", ":material/event_available:")
with e2:
    comun.enlace_pagina("tablero", "Ver su ficha en el Tablero (4 · Paciente-ojo)", ":material/dashboard:")

FILA = mis_ojos[mis_ojos["pacienteojoreingreso"] == POR].iloc[0]
H_OJO = HIST[HIST["pacienteojoreingreso"].astype(str) == str(POR)]
R = LS.resumen_ojo(H_OJO, CORTE)
QOL = LS.resumen_calidad_vida(None if ECV is None else ECV[ECV["numero_doc"] == DOC], CORTE)

VISTA = st.segmented_control("Vista", PESTANAS, default=PESTANAS[0], key="sc-vista", label_visibility="collapsed") or PESTANAS[0]


def tarjeta(col, titulo: str, valor: str, lineas: list) -> None:
    with col.container(border=True):
        st.caption(titulo)
        st.markdown(f"### {valor}")
        for l in lineas:
            if l:
                st.caption(l)


# ------------------------------------------------------------------------ 1 · Resumen clínico
if VISTA == PESTANAS[0]:
    t = R["tratamiento"]
    st.markdown(f"#### {FILA['diagnostico']} · {LS.etiqueta_ojo(FILA['ojo'], FILA['reingreso'])}")
    st.caption(f"Diagnóstico: {fecha(FILA['dx_fecha'])}"
               + (f" · Inicio del tratamiento: {fecha(t['inicio'])} · Medicamento actual: **{t['medicamento']}**" if t else ""))

    hallazgos = LS.hallazgos_revision(R, QOL, CORTE, st.session_state.get("sc-reglas"))
    with st.container(border=True):
        st.markdown("**Hallazgos para revisar en la consulta**")
        if not hallazgos:
            st.caption("Sin hallazgos con los criterios provisionales actuales.")
        for hz in hallazgos:
            st.markdown(f"{ICONO[hz['tipo']]} **{hz['titulo']}** — {hz['detalle']}")
        st.caption("Criterios provisionales para llamar la atención, pendientes de validar con los especialistas en retina. "
                   "No son recomendaciones terapéuticas.")

    st.markdown("**Tratamiento recibido** — ¿qué ha recibido este ojo y cuándo fue la última aplicación?")
    if t is None:
        st.caption("Sin aplicaciones intravítreas registradas.")
    else:
        a, b, c, d = st.columns(4)
        tarjeta(a, "Dosis acumuladas", num(t["dosis"]), [f"Desde {fecha(t['inicio'])}"])
        tarjeta(b, "Última aplicación", fecha(t["ultima"]), [hace(t["semanas_desde_ultima"]) + " a la fecha de corte"])
        tarjeta(c, "Último intervalo real", num(t["ultimo_intervalo"], 0, unidad=" sem."),
                [f"Mediana: {num(t['mediana_intervalo'], 0, unidad=' sem.')}" if t["mediana_intervalo"] else ""])
        tarjeta(d, "Intervalo indicado", num(t["intervalo_indicado"], 0, unidad=" sem."),
                [f"Próxima cita programada: {fecha(t['proxima_programada'])}" if pd.notna(t["proxima_programada"]) else ""])
        if t["cambios_medicamento"]:
            st.caption(f"Cambios de medicamento: {t['cambios_medicamento']} ({' → '.join(t['medicamentos'])}).")

    izq, der = st.columns(2)
    with izq:
        st.markdown("**Estado anatómico (OCT)** — ¿cuál es su estado actual y cómo ha evolucionado?")
        o = R["oct"]
        if o is None:
            st.caption("Sin OCT registrados.")
        else:
            a, b = st.columns(2)
            tarjeta(a, "Grosor central — último OCT", num(o["ultimo"], 0, unidad=" µm"),
                    [f"{fecha(o['fecha'])} · {hace(o['semanas_desde'])}"])
            tarjeta(b, "Cambio vs. línea de base", num(o['vs_lb'], 0, True, ' µm'),
                    [f"{num(o['vs_anterior'], 0, True, ' µm')} vs. OCT anterior ({fecha(o['fecha_anterior'])})" if o["anterior"] is not None else "Primer OCT registrado",
                     f"Línea de base: {num(o['lb'], 0, unidad=' µm')} ({fecha(o['fecha_lb'])})"])
            filas = [{"Hallazgo": k, "Último OCT": v, "OCT anterior": o["hallazgos_anterior"].get(k, "—")} for k, v in o["hallazgos"].items()]
            tabla = pd.DataFrame(filas)
            st.dataframe(tabla, hide_index=True, width="stretch")
    with der:
        st.markdown("**Estado funcional (agudeza visual)** — ¿cómo ha cambiado su visión?")
        v = R["av"]
        if v is None:
            st.caption("Sin agudeza visual corregida registrada.")
        else:
            a, b = st.columns(2)
            tarjeta(a, "Última AV (letras ETDRS)", num(v["ultimo"], 0, unidad=" letras"),
                    [f"Snellen {v['snellen']}" if isinstance(v.get("snellen"), str) else "", f"{fecha(v['fecha'])} · {hace(v['semanas_desde'])}"])
            tarjeta(b, "Cambio vs. línea de base", num(v['vs_lb'], 0, True, ' letras'),
                    [f"{num(v['vs_anterior'], 0, True, ' letras')} vs. AV anterior ({fecha(v['fecha_anterior'])})" if v["anterior"] is not None else "Primera AV registrada",
                     f"Línea de base: {num(v['lb'], 0, unidad=' letras')} ({fecha(v['fecha_lb'])}) · mejor AV: {num(v['mejor'], 0)}"])

    st.markdown("**Calidad de vida (NEI VFQ-25)** — ¿cómo percibe el paciente su visión?")
    if QOL is None:
        st.caption("Sin encuestas de calidad de vida para este paciente.")
    else:
        a, b, c = st.columns(3)
        tarjeta(a, "Último puntaje global", f"{num(QOL['ultimo'], 0)}/100", [f"{fecha(QOL['fecha_ultima'])} · encuesta {QOL['n']}"])
        tarjeta(b, "Cambio vs. inicial", num(QOL["vs_inicial"], 0, True) if QOL["vs_inicial"] is not None else "—",
                [f"Inicial: {num(QOL['inicial'], 0)} ({fecha(QOL['fecha_inicial'])})" if QOL["n"] > 1 else "Una sola medición: aún no hay cambio"])
        tarjeta(c, "Próxima medición anual prevista", fecha(QOL["proxima"]), [hace(QOL["semanas_desde"]) + " desde la última"])
        st.caption("La calidad de vida se mide por paciente, no por ojo: si se tratan los dos ojos, no se atribuye a uno solo.")

    with st.expander("Información que la propuesta pide y el formulario todavía no trae"):
        for _, texto in LS.VARIABLES_NO_DISPONIBLES.items():
            st.markdown(f"- {texto}: **no disponible en el formulario**")

    with st.expander("Criterios provisionales de los hallazgos (ajustables en esta sesión)"):
        actuales = {**LS.REGLAS, **st.session_state.get("sc-reglas", {})}
        c1, c2, c3 = st.columns(3)
        nuevos = {
            "perdida_letras": c1.number_input("Pérdida de AV vs. anterior (letras)", 1, 30, int(actuales["perdida_letras"])),
            "ganancia_letras": c1.number_input("Ganancia vs. línea de base (letras)", 1, 50, int(actuales["ganancia_letras"])),
            "aumento_grosor_um": c2.number_input("Aumento de grosor vs. anterior (µm)", 10, 300, int(actuales["aumento_grosor_um"])),
            "margen_intervalo_sem": c2.number_input("Semanas sobre el intervalo indicado", 0, 12, int(actuales["margen_intervalo_sem"])),
            "aviso_encuesta_sem": c3.number_input("Aviso de encuesta anual (semanas antes)", 0, 26, int(actuales["aviso_encuesta_sem"])),
        }
        if nuevos != actuales:
            st.session_state["sc-reglas"] = nuevos
            st.rerun()
        st.caption("Los cambios solo aplican a esta sesión; los criterios definitivos se fijan en el código tras validarlos.")

# ------------------------------------------------------------------------ 2 · Evolución integrada
elif VISTA == PESTANAS[1]:
    st.markdown("**Trayectoria clínica y terapéutica** — agudeza visual, grosor central y aplicaciones en un mismo eje de tiempo")
    eje = st.radio("Eje de tiempo", ["Fechas", "Semanas desde la primera inyección"], horizontal=True, key="sc-eje")
    xcol = "fecha" if eje == "Fechas" else "semanas_desde_inicio"
    av, oc, ap = (H_OJO[H_OJO["evento"] == e].sort_values("fecha") for e in ("AV", "OCT", "Aplicación"))
    if av.empty and oc.empty and ap.empty:
        st.caption("Sin eventos registrados para este ojo.")
    else:
        fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.4, 0.4, 0.2],
                            subplot_titles=("Agudeza visual (letras ETDRS)", "Grosor retiniano central (µm)", "Aplicaciones intravítreas"))

        def hover(df: pd.DataFrame, col: str, nombre: str, unidad: str) -> list:
            textos = []
            for _, r in df.iterrows():
                s = 0 if pd.isna(r["semanas_desde_inicio"]) else r["semanas_desde_inicio"]
                txt = (f"<b>{r['evento']} {int(r['consecutivo'])}</b><br>{pd.Timestamp(r['fecha']).strftime('%d/%m/%Y')} · semana {s:.0f}"
                       f"<br>{nombre}: {r[col]:.0f} {unidad}")
                if pd.notna(r["cambio_vs_anterior"]):
                    txt += f"<br>Δ vs. base {r['cambio_vs_lb']:+.0f} · Δ vs. anterior {r['cambio_vs_anterior']:+.0f}"
                textos.append(txt)
            return textos

        if not av.empty:
            fig.add_trace(go.Scatter(x=av[xcol], y=av["av_letras"], mode="lines+markers", name="AV", line=dict(color=CAT[0], width=2),
                                     marker=dict(size=7), hovertext=hover(av, "av_letras", "AV", "letras"), hoverinfo="text"), row=1, col=1)
        if not oc.empty:
            fig.add_trace(go.Scatter(x=oc[xcol], y=oc["oct_grosor"], mode="lines+markers", name="Grosor", line=dict(color=CAT[2], width=2),
                                     marker=dict(size=7), hovertext=hover(oc, "oct_grosor", "Grosor", "µm"), hoverinfo="text"), row=2, col=1)
        if not ap.empty:
            meds = ap["molecula"].map(LS.etiqueta_medicamento)
            for i, med in enumerate(pd.unique(meds)):
                d = ap[meds == med]
                fig.add_trace(go.Scatter(
                    x=d[xcol], y=[1] * len(d), mode="markers", name=med, marker=dict(size=11, color=CAT[(3 + i) % len(CAT)], symbol="diamond"),
                    hovertext=[f"<b>Aplicación {int(c)}</b><br>{pd.Timestamp(f).strftime('%d/%m/%Y')} · semana {s:.0f}<br>{med}"
                               + (f"<br>Intervalo: {iv:.0f} sem." if pd.notna(iv) else "") + (f" · indicado {ind:.0f} sem." if pd.notna(ind) else "")
                               for c, f, s, iv, ind in zip(d["consecutivo"], d["fecha"], d["semanas_desde_inicio"].fillna(0),
                                                           d["intervalo_sem"], d["semana_extension"])],
                    hoverinfo="text"), row=3, col=1)
        fig.update_yaxes(visible=False, row=3, col=1)
        fig.update_xaxes(title_text="" if xcol == "fecha" else "Semanas desde la primera inyección", row=3, col=1)
        if xcol == "fecha":
            fig.update_xaxes(tickformat="%d/%m/%Y")
        fig.update_layout(height=620, margin=dict(l=10, r=10, t=40, b=10), hovermode="closest", template="plotly_white",
                          legend=dict(orientation="h", y=-0.08), paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch", config=CONFIG)
        st.caption("Al pasar el cursor sobre cada punto aparece el detalle del evento. Los tres paneles comparten el eje de tiempo.")

    st.markdown("**Evolución de los hallazgos anatómicos** — aparición, persistencia o resolución en cada OCT")
    M = LS.matriz_oct(H_OJO)
    if M.empty:
        st.caption("Sin OCT registrados.")
    else:
        if M.shape[1] > 12 and not st.checkbox(f"Ver los {M.shape[1]} OCT (se muestran los últimos 12)", key="sc-todos-oct"):
            M = M.iloc[:, -12:]
        codigo = {LS.AUSENTE: 0, LS.SIN_INFO: 1, LS.PRESENTE: 2}
        z = M.apply(lambda col: col.map(codigo)).astype(float).values
        texto = M.replace({LS.PRESENTE: "P", LS.AUSENTE: "A", LS.SIN_INFO: "—"}).values
        escala = [[0, COLOR_ESTADO[LS.AUSENTE]], [0.33, COLOR_ESTADO[LS.AUSENTE]], [0.34, COLOR_ESTADO[LS.SIN_INFO]],
                  [0.66, COLOR_ESTADO[LS.SIN_INFO]], [0.67, COLOR_ESTADO[LS.PRESENTE]], [1, COLOR_ESTADO[LS.PRESENTE]]]
        hm = go.Figure(go.Heatmap(z=z, x=list(M.columns), y=list(M.index), text=texto, texttemplate="%{text}", zmin=0, zmax=2,
                                  colorscale=escala, showscale=False, xgap=3, ygap=3,
                                  customdata=M.values, hovertemplate="%{y}<br>%{x}<br><b>%{customdata}</b><extra></extra>"))
        hm.update_layout(height=60 + 34 * len(M), margin=dict(l=10, r=10, t=10, b=10), template="plotly_white",
                         yaxis=dict(autorange="reversed"), xaxis=dict(side="top", tickfont=dict(size=10)), paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(hm, width="stretch", config=CONFIG)
        st.caption("P = presente · A = ausente · — = sin información en el formulario (no es lo mismo que ausente).")

# ------------------------------------------------------------------------ 3 · Calidad de vida
elif VISTA == PESTANAS[2]:
    st.markdown("**¿Cómo está percibiendo el paciente su función visual y su capacidad para las actividades cotidianas?**")
    st.caption("NEI VFQ-25, escala de 0 a 100. Se mide por paciente, no por ojo, una vez al año.")
    if QOL is None:
        st.info("Sin encuestas de calidad de vida para este paciente.")
    else:
        e = QOL["encuestas"]
        fig = go.Figure(go.Scatter(x=e["fecha_encuesta"], y=e["total"], mode="lines+markers+text", text=[f"{v:.0f}" for v in e["total"]],
                                   textposition="top center", line=dict(color=CAT[1], width=2), marker=dict(size=10),
                                   hovertemplate="Encuesta %{customdata}<br>%{x|%d/%m/%Y}<br>Puntaje global: %{y:.0f}<extra></extra>",
                                   customdata=e["nro_encuesta"]))
        if QOL["proxima"] is not None:
            fig.add_vline(x=QOL["proxima"], line_dash="dash", line_color=GRIS)
            fig.add_annotation(x=QOL["proxima"], y=97, text=f"Próxima prevista: {fecha(QOL['proxima'])}", showarrow=False,
                               xanchor="right", xshift=-6, font=dict(color=GRIS, size=11))
        fig.update_layout(height=320, yaxis=dict(range=[0, 105], title="Puntaje global"), margin=dict(l=10, r=10, t=20, b=10),
                          template="plotly_white", xaxis=dict(tickformat="%d/%m/%Y"), paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch", config=CONFIG)
        if QOL["n"] == 1:
            st.caption("Una sola medición: se muestra el puntaje inicial y la fecha prevista para la siguiente; no se calcula un cambio.")
        else:
            st.caption(f"Cambio acumulado: {num(QOL['vs_inicial'], 0, True)} puntos · frente a la medición anterior: {num(QOL['vs_anterior'], 0, True)}.")

        perfil = LS.perfil_dimensiones(QOL)
        if not perfil.empty:
            st.markdown("**Perfil por dimensiones** — el puntaje global puede ocultar dificultades específicas")
            fp = go.Figure()
            for _, r in perfil.iterrows():
                if pd.notna(r["inicial"]):
                    fp.add_trace(go.Scatter(x=[r["inicial"], r["ultima"]], y=[r["dimension"]] * 2, mode="lines",
                                            line=dict(color="#C9CED6", width=4), showlegend=False, hoverinfo="skip"))
            if perfil["inicial"].notna().any():
                fp.add_trace(go.Scatter(x=perfil["inicial"], y=perfil["dimension"], mode="markers", name="Primera medición",
                                        marker=dict(size=11, color=GRIS), hovertemplate="%{y}<br>Primera: %{x:.0f}<extra></extra>"))
            fp.add_trace(go.Scatter(x=perfil["ultima"], y=perfil["dimension"], mode="markers+text", name="Última medición",
                                    text=[f"{v:.0f}" for v in perfil["ultima"]], textposition="middle right",
                                    marker=dict(size=12, color=CAT[1]), hovertemplate="%{y}<br>Última: %{x:.0f}<extra></extra>"))
            fp.update_layout(height=60 + 34 * len(perfil), xaxis=dict(range=[0, 108], title="Puntaje (0 a 100)"),
                             yaxis=dict(autorange="reversed"),
                             margin=dict(l=10, r=10, t=10, b=10), template="plotly_white", legend=dict(orientation="h", y=-0.15),
                             paper_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fp, width="stretch", config=CONFIG)
            bajas = perfil.head(3)
            with st.container(border=True):
                st.markdown("**Dimensiones con menor puntaje**")
                for _, r in bajas.iterrows():
                    st.markdown(f"- {r['dimension']}: **{r['ultima']:.0f}/100**")
                st.caption("Pregunta sugerida para la consulta: ¿qué dificultades relacionadas con su visión siguen afectando sus "
                           "actividades cotidianas?")

# ------------------------------------------------------------------------ 4 · Historial detallado
else:
    st.markdown("**Historial de aplicaciones, agudeza visual y OCT** (fechas reales; semanas desde la primera inyección)")
    h = H_OJO.copy()
    es_oct, es_apl = h["evento"] == "OCT", h["evento"] == "Aplicación"

    def txt(serie: pd.Series, d: int = 0, signo: bool = False) -> pd.Series:
        return serie.map(lambda v: "" if pd.isna(v) else num(v, d, signo))

    tabla = pd.DataFrame({
        "Fecha": h["fecha"].dt.strftime("%d/%m/%Y"), "Semana": txt(h["semanas_desde_inicio"]),
        "Evento": h["evento"] + " " + h["consecutivo"].astype(int).astype(str),
        "Intervalo (sem.)": txt(h["intervalo_sem"], 1),
        "Medicamento": h["molecula"].map(lambda x: LS.etiqueta_medicamento(x) if pd.notna(x) else "").where(es_apl, ""),
        "AV (letras)": txt(h["av_letras"]), "Grosor (µm)": txt(h["oct_grosor"]),
        "IRF": h["irf"].map(LS.estado_hallazgo).where(es_oct, ""),
        "SRF": h["srf"].map(LS.estado_hallazgo).where(es_oct, ""),
        "Δ vs. base": txt(h["cambio_vs_lb"], 0, True).where(~es_apl, ""),
        "Δ vs. anterior": txt(h["cambio_vs_anterior"], 0, True).where(~es_apl, ""),
    })
    st.dataframe(tabla, hide_index=True, width="stretch", height=min(560, 38 + 35 * len(tabla)))
    st.caption("En los OCT, «Sin información» = el formulario no trae ese dato; es distinto de «Ausente».")
