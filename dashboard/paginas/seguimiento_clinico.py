"""Página «Seguimiento clínico» (prototipo): apoyo a la consulta de retina.

Responde, para un paciente-ojo-reingreso, antes de la consulta: ¿qué tratamiento ha recibido?, ¿cuál es su estado anatómico
actual?, ¿cómo ha evolucionado su agudeza visual?, ¿qué cambió desde el último control? y ¿cómo percibe el paciente su visión?
Propuesta de la Dra. Claudia y Álvaro López (dic-2026). Datos: tabla historia_eventos y ecv_encuestas del pipeline.
No recomienda tratamientos: organiza la información registrada en el formulario.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

import comun
import logic_seguimiento as LS
from pipeline import config

dec = comun.dec
PESTANAS = ["1 · Resumen clínico", "2 · Historial detallado"]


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
           "cambiar tratamientos. Los criterios se validarán con la Dra. Claudia y los especialistas en retina.", icon="🧪")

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


def etiqueta_paciente(doc) -> str:
    fila = pacientes.loc[pacientes["numero_doc"] == doc]
    base = f"{doc}" if VER_ID else f"Paciente {str(doc)[-4:].rjust(4, '0')}"
    if VER_ID and not fila.empty and "nombres" in fila and pd.notna(fila["nombres"].iloc[0]):
        base += f" · {fila['nombres'].iloc[0]} {fila['apellidos'].iloc[0]}"
    return base


c1, c2 = st.columns([3, 2])
busqueda = c1.text_input("Buscar paciente", placeholder="Documento" + (" o nombre" if VER_ID else ""), key="sc-buscar")
lista = pacientes["numero_doc"].tolist()
if busqueda:
    b = busqueda.strip().lower()
    lista = [d for d in lista if b in etiqueta_paciente(d).lower()]
if not lista:
    st.warning("Ningún paciente coincide con la búsqueda.")
    st.stop()
DOC = c1.selectbox("Paciente", lista, format_func=etiqueta_paciente, key="sc-paciente")
mis_ojos = ojos[ojos["numero_doc"] == DOC].sort_values(["ojo", "reingreso"])
POR = c2.selectbox("Ojo y episodio", mis_ojos["pacienteojoreingreso"].tolist(), key="sc-ojo",
                   format_func=lambda p: LS.etiqueta_ojo(*mis_ojos.loc[mis_ojos["pacienteojoreingreso"] == p, ["ojo", "reingreso"]].iloc[0]))
if not VER_ID and not config.PIN_IDENTIFICACION and not META.get("sintetico"):
    st.caption("Los pacientes se muestran con un código. Para ver nombre y documento hay que configurar la clave de identificación.")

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
            reaparece = [k for k, v in o["hallazgos"].items() if v == LS.PRESENTE and o["hallazgos_anterior"].get(k) == LS.AUSENTE]
            if reaparece:
                st.caption("Para revisar: " + ", ".join(reaparece).lower() + " ausente en el OCT anterior y presente en el último.")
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

# ------------------------------------------------------------------------ 2 · Historial detallado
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
