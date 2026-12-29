"""Cálculos del módulo «Seguimiento clínico» (apoyo a la consulta de retina): resumen de un paciente-ojo-reingreso a la
fecha de corte de los datos. Sin Streamlit, para poder probarlos (tests/test_seguimiento_clinico.py).

Todo «hace N semanas» se mide contra la FECHA DE CORTE de los datos (el evento más reciente de la corrida), no contra hoy:
el formulario llega periódicamente y el especialista debe ver hasta cuándo es válida la información.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, Optional, Tuple

import pandas as pd

from pipeline import config, seguridad
from pipeline.historia import HALLAZGOS_OCT, VARIABLES_NO_DISPONIBLES  # noqa: F401  (la página los muestra)

ETIQUETA_HALLAZGO = {"irf": "Líquido intrarretiniano (IRF)", "srf": "Líquido subretiniano (SRF)", "quistes": "Quistes",
                     "hrfs": "Puntos hiperreflectivos (HRF)", "dep": "Desprendimiento del EPR", "hemorragia": "Hemorragia",
                     "atrofia": "Atrofia", "fibrosis": "Fibrosis"}
PRESENTE, AUSENTE, SIN_INFO = "Presente", "Ausente", "Sin información"
MESES_ENTRE_ENCUESTAS = 12   # la calidad de vida se mide una vez al año


def cargar(directorio: Path, llave: Optional[bytes] = None) -> Tuple[Optional[pd.DataFrame], Optional[pd.DataFrame]]:
    """(historia_eventos, ecv_encuestas). None en la historia si la corrida es anterior al módulo."""
    d = Path(directorio)
    try:
        h = seguridad.leer_parquet(d / "historia_eventos.parquet", llave)
    except (OSError, ValueError):
        return None, None
    try:
        e = seguridad.leer_parquet(d / "ecv_encuestas.parquet", llave)
    except (OSError, ValueError):
        e = None
    h["fecha"] = pd.to_datetime(h["fecha"], errors="coerce")
    if e is not None:
        e["fecha_encuesta"] = pd.to_datetime(e["fecha_encuesta"], errors="coerce")
    return h, e


def fecha_corte(historia: pd.DataFrame) -> Optional[pd.Timestamp]:
    f = historia["fecha"].dropna() if historia is not None else pd.Series(dtype="datetime64[ns]")
    return f.max() if len(f) else None


def semanas(desde, hasta) -> Optional[float]:
    if pd.isna(desde) or pd.isna(hasta):
        return None
    return (pd.Timestamp(hasta) - pd.Timestamp(desde)).days / 7


def etiqueta_medicamento(x) -> str:
    if x is None or (isinstance(x, float) and math.isnan(x)) or pd.isna(x):
        return "Sin dato"
    try:
        return config.MEDICAMENTO_LABEL.format(codigo=int(float(x)))
    except (TypeError, ValueError):
        return str(x)


def estado_hallazgo(v) -> str:
    if v is None or pd.isna(v):
        return SIN_INFO
    return PRESENTE if float(v) >= 1 else AUSENTE


def etiqueta_ojo(ojo, reingreso) -> str:
    nombre = {"OD": "Ojo derecho", "OI": "Ojo izquierdo"}.get(str(ojo), str(ojo))
    rein = 0 if pd.isna(reingreso) else int(reingreso)
    return f"{nombre} · {'ingreso inicial' if rein == 0 else f'reingreso {rein}'}"


def _ultimo(df: pd.DataFrame) -> Optional[pd.Series]:
    return None if df.empty else df.sort_values(["fecha", "consecutivo"]).iloc[-1]


def resumen_ojo(h_ojo: pd.DataFrame, corte: Optional[pd.Timestamp]) -> Dict:
    """Lectura rápida de un paciente-ojo-reingreso: tratamiento, último OCT y última AV, con cambios y vigencia."""
    apl = h_ojo[h_ojo["evento"] == "Aplicación"].sort_values(["fecha", "consecutivo"])
    octs = h_ojo[h_ojo["evento"] == "OCT"].sort_values(["fecha", "consecutivo"])
    avs = h_ojo[h_ojo["evento"] == "AV"].sort_values(["fecha", "consecutivo"])
    r: Dict = {"tratamiento": None, "oct": None, "av": None}
    if not apl.empty:
        ult = apl.iloc[-1]
        intervalos = apl["intervalo_sem"].dropna()
        r["tratamiento"] = {
            "inicio": apl["fecha"].iloc[0], "dosis": int(len(apl)), "ultima": ult["fecha"],
            "medicamento": etiqueta_medicamento(ult["molecula"]),
            "medicamentos": [etiqueta_medicamento(m) for m in pd.unique(apl["molecula"].dropna())],
            "cambios_medicamento": int(apl["cambio_molecula"].astype("boolean").fillna(False).sum()),
            "ultimo_intervalo": None if intervalos.empty else float(intervalos.iloc[-1]),
            "mediana_intervalo": None if intervalos.empty else float(intervalos.median()),
            "intervalo_indicado": None if pd.isna(ult.get("semana_extension")) else float(ult["semana_extension"]),
            "semanas_desde_ultima": semanas(ult["fecha"], corte),
            "proxima_programada": ult.get("fecha_programacion"),
        }
    for clave, df, valor in (("oct", octs, "oct_grosor"), ("av", avs, "av_letras")):
        if df.empty:
            continue
        ult = df.iloc[-1]
        ant = df.iloc[-2] if len(df) > 1 else None
        d = {"lb": df[valor].iloc[0], "fecha_lb": df["fecha"].iloc[0], "ultimo": ult[valor], "fecha": ult["fecha"],
             "anterior": None if ant is None else ant[valor], "fecha_anterior": None if ant is None else ant["fecha"],
             "vs_lb": ult["cambio_vs_lb"], "vs_anterior": None if ant is None else ult["cambio_vs_anterior"],
             "semanas_desde": semanas(ult["fecha"], corte), "n": int(len(df)),
             "intervalo": None if ant is None else ult["intervalo_sem"]}
        if clave == "oct":
            d["hallazgos"] = {ETIQUETA_HALLAZGO[c]: estado_hallazgo(ult[c]) for c in ETIQUETA_HALLAZGO}
            d["hallazgos_anterior"] = ({ETIQUETA_HALLAZGO[c]: estado_hallazgo(ant[c]) for c in ETIQUETA_HALLAZGO}
                                       if ant is not None else {})
        else:
            d["snellen"] = ult.get("av_snellen")
            d["mejor"] = df[valor].max()
        r[clave] = d
    return r


def resumen_calidad_vida(ecv_paciente: Optional[pd.DataFrame], corte: Optional[pd.Timestamp]) -> Optional[Dict]:
    """Calidad de vida del PACIENTE (no del ojo): total inicial y última, cambios y próxima medición anual prevista."""
    if ecv_paciente is None or ecv_paciente.empty or ecv_paciente["total"].notna().sum() == 0:
        return None
    e = ecv_paciente.dropna(subset=["total"]).sort_values("nro_encuesta")
    ini, ult = e.iloc[0], e.iloc[-1]
    ant = e.iloc[-2] if len(e) > 1 else None
    proxima = None if pd.isna(ult["fecha_encuesta"]) else ult["fecha_encuesta"] + pd.DateOffset(months=MESES_ENTRE_ENCUESTAS)
    dims = [k for k, _, _ in config.ECV_DIMENSIONES]
    return {"n": int(len(e)), "inicial": float(ini["total"]), "fecha_inicial": ini["fecha_encuesta"],
            "ultimo": float(ult["total"]), "fecha_ultima": ult["fecha_encuesta"],
            "vs_inicial": None if len(e) == 1 else float(ult["total"] - ini["total"]),
            "vs_anterior": None if ant is None else float(ult["total"] - ant["total"]),
            "semanas_desde": semanas(ult["fecha_encuesta"], corte), "proxima": proxima,
            "dimensiones_ultima": {k: ult[k] for k in dims if k in e.columns and pd.notna(ult[k])},
            "dimensiones_inicial": {k: ini[k] for k in dims if k in e.columns and pd.notna(ini[k])},
            "encuestas": e}


# ============================================================================ fase 2: matriz de hallazgos del OCT
def matriz_oct(h_ojo: pd.DataFrame) -> pd.DataFrame:
    """Filas = hallazgos; columnas = cada OCT (consecutivo, fecha y semana desde la primera inyección); valor = estado."""
    octs = h_ojo[h_ojo["evento"] == "OCT"].sort_values(["fecha", "consecutivo"])
    if octs.empty:
        return pd.DataFrame()
    cols = {}
    for _, r in octs.iterrows():
        sem = "" if pd.isna(r["semanas_desde_inicio"]) else f" · sem. {round(r['semanas_desde_inicio'])}"
        etiqueta = f"OCT {int(r['consecutivo'])}<br>{pd.Timestamp(r['fecha']).strftime('%d/%m/%Y')}{sem}"
        cols[etiqueta] = {ETIQUETA_HALLAZGO[c]: estado_hallazgo(r[c]) for c in ETIQUETA_HALLAZGO}
    return pd.DataFrame(cols)


# ============================================================================ fase 3: hallazgos para revisión
# PROVISIONALES: llaman la atención del especialista, no recomiendan tratamientos. Umbrales por validar con los
# especialistas en retina; se ajustan aquí (o desde la página, solo para la sesión).
REGLAS = {
    "perdida_letras": 5,              # pérdida de AV frente a la medición anterior, en letras ETDRS
    "ganancia_letras": 10,            # ganancia acumulada frente a la línea de base que se destaca como buena noticia
    "aumento_grosor_um": 50,          # aumento del grosor central frente al OCT anterior, en µm
    "margen_intervalo_sem": 2,        # semanas por encima del intervalo indicado sin nueva aplicación
    "aviso_encuesta_sem": 8,          # semanas antes de la próxima encuesta anual para avisar
}
REAPARICION = ("Líquido intrarretiniano (IRF)", "Líquido subretiniano (SRF)")


def hallazgos_revision(r: Dict, qol: Optional[Dict], corte: Optional[pd.Timestamp], reglas: Optional[Dict] = None) -> list:
    """Lista de hallazgos para revisar en la consulta: dicts {tipo, titulo, detalle}. tipo: alerta | seguimiento | favorable."""
    g = {**REGLAS, **(reglas or {})}
    out = []
    o, v, t = r.get("oct"), r.get("av"), r.get("tratamiento")
    if o:
        for h in REAPARICION:
            if o["hallazgos"].get(h) == PRESENTE and o.get("hallazgos_anterior", {}).get(h) == AUSENTE:
                out.append({"tipo": "alerta", "titulo": f"Reaparición de {h.split(' (')[0].lower()}",
                            "detalle": f"Ausente en el OCT anterior ({_f(o['fecha_anterior'])}) y presente en el último ({_f(o['fecha'])})."})
        if o.get("vs_anterior") is not None and pd.notna(o["vs_anterior"]) and o["vs_anterior"] >= g["aumento_grosor_um"]:
            out.append({"tipo": "alerta", "titulo": "Aumento del grosor central",
                        "detalle": f"+{o['vs_anterior']:.0f} µm frente al OCT anterior."})
    if v:
        if v.get("vs_anterior") is not None and pd.notna(v["vs_anterior"]) and v["vs_anterior"] <= -g["perdida_letras"]:
            out.append({"tipo": "alerta", "titulo": "Disminución reciente de la agudeza visual",
                        "detalle": f"Pérdida de {abs(v['vs_anterior']):.0f} letras frente a la medición anterior."})
        if pd.notna(v.get("vs_lb")) and v["vs_lb"] >= g["ganancia_letras"]:
            out.append({"tipo": "favorable", "titulo": "Ganancia funcional acumulada",
                        "detalle": f"{v['vs_lb']:.0f} letras más que en la línea de base."})
    if t and t.get("semanas_desde_ultima") is not None:
        indicado = t.get("intervalo_indicado")
        if indicado and t["semanas_desde_ultima"] > indicado + g["margen_intervalo_sem"]:
            out.append({"tipo": "seguimiento", "titulo": "Tiempo desde la última aplicación",
                        "detalle": f"Han pasado {t['semanas_desde_ultima']:.0f} semanas desde la última dosis; el intervalo indicado era de {indicado:.0f}."})
    if qol and qol.get("proxima") is not None and corte is not None:
        faltan = (qol["proxima"] - pd.Timestamp(corte)).days / 7
        if faltan <= g["aviso_encuesta_sem"]:
            out.append({"tipo": "seguimiento", "titulo": "Medición de calidad de vida",
                        "detalle": ("La medición anual está vencida desde el " if faltan < 0 else "Se acerca la medición anual prevista para el ")
                        + _f(qol["proxima"]) + "."})
    return out


def _f(x) -> str:
    return "—" if x is None or pd.isna(x) else pd.Timestamp(x).strftime("%d/%m/%Y")


def perfil_dimensiones(qol: Optional[Dict]) -> pd.DataFrame:
    """Dimensiones del NEI VFQ-25: inicial y última medición, ordenadas de menor a mayor puntaje en la última."""
    if not qol or not qol.get("dimensiones_ultima"):
        return pd.DataFrame(columns=["dimension", "inicial", "ultima"])
    nombres = {k: n for k, n, _ in config.ECV_DIMENSIONES}
    filas = [{"dimension": nombres.get(k, k), "inicial": qol["dimensiones_inicial"].get(k) if qol["n"] > 1 else None, "ultima": val}
             for k, val in qol["dimensiones_ultima"].items()]
    return pd.DataFrame(filas).sort_values("ultima").reset_index(drop=True)
