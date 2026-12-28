"""Historia de eventos por paciente-ojo-reingreso, para el módulo de seguimiento clínico (apoyo a la consulta).

Una fila por evento, con su fecha real: cada aplicación intravítrea, cada agudeza visual corregida y cada OCT. A diferencia de
la tabla `evolucion` (que resume en semanas objetivo 12/16/20/52/104), aquí están todos los eventos, para ver la trayectoria
completa de un ojo antes de la consulta.

Convenciones (las del documento de la propuesta y las del tablero):
  - línea de base: el primer evento de cada tipo (primera AV, primer OCT), igual que el tablero;
  - semanas desde el inicio: desde la primera aplicación intravítrea (semana 0), igual que el tablero;
  - intervalo: semanas reales desde el evento anterior del mismo tipo, calculadas con la diferencia en días;
  - dos eventos del mismo tipo el mismo día: se ordenan por id_registro (orden en que se registraron en el formulario);
  - hallazgos del OCT: 1 = presente, 0 = ausente, vacío = sin información (no se rellenan).
"""
from __future__ import annotations

from typing import List

import numpy as np
import pandas as pd

from .utils import get_logger

log = get_logger(__name__)

CLAVE = ["pacienteojoreingreso", "pacienteojo", "numero_doc", "ojo", "reingreso"]
HALLAZGOS_OCT = {"oct_irf": "irf", "oct_srf": "srf", "oct_quistes": "quistes", "oct_hrfs": "hrfs", "oct_dep": "dep",
                 "oct_hemorragia": "hemorragia", "oct_atrofia": "atrofia", "oct_fibrosis": "fibrosis"}
# Lo que pide la propuesta y el formulario todavía no trae: se muestra como «no disponible», nunca se inventa.
VARIABLES_NO_DISPONIBLES = {
    "zona_elipsoide": "Integridad de la zona elipsoide (OCT)",
    "hba1c_fecha": "HbA1c con fecha (laboratorios)",
    "presentacion_dosis": "Presentación comercial y dosis (mg) del medicamento",
    "subtipo_ovr": "Subtipo de OVR (central o de rama)",
}
COLUMNAS = (CLAVE + ["evento", "fecha", "consecutivo", "semanas_desde_inicio", "intervalo_sem", "molecula", "con_dosis",
                     "semana_extension", "fecha_programacion", "cambio_molecula", "av_snellen", "av_letras", "oct_grosor"]
            + list(HALLAZGOS_OCT.values()) + ["cambio_vs_lb", "cambio_vs_anterior"])


def _ordenar(df: pd.DataFrame, col_fecha: str) -> pd.DataFrame:
    orden = ["pacienteojoreingreso", col_fecha] + (["id_registro"] if "id_registro" in df.columns else [])
    return df.sort_values(orden, kind="stable").reset_index(drop=True)


def _secuencia(df: pd.DataFrame, valor: str = None) -> pd.DataFrame:
    """Consecutivo, intervalo y cambios dentro de cada paciente-ojo-reingreso (df ya ordenado por fecha)."""
    g = df.groupby("pacienteojoreingreso", sort=False)
    df["consecutivo"] = g.cumcount() + 1
    df["intervalo_sem"] = g["fecha"].diff().dt.days / 7
    if valor:
        df["cambio_vs_lb"] = df[valor] - g[valor].transform("first")
        df["cambio_vs_anterior"] = g[valor].diff()
    return df


def _clave(df: pd.DataFrame) -> pd.DataFrame:
    for c in CLAVE:
        if c not in df.columns:
            df[c] = np.nan
    return df


def eventos_aplicacion(df_apl: pd.DataFrame) -> pd.DataFrame:
    """df_apl: aplicaciones ya filtradas a intravítreas y con con_dosis completo (salida de transform_bev)."""
    if df_apl is None or df_apl.empty:
        return pd.DataFrame(columns=COLUMNAS)
    d = _ordenar(_clave(df_apl.copy()), "fecha_aplicacion").rename(columns={"fecha_aplicacion": "fecha"})
    d = d[d["fecha"].notna()].reset_index(drop=True)
    d["evento"] = "Aplicación"
    d = _secuencia(d)
    d["cambio_molecula"] = d.groupby("pacienteojoreingreso", sort=False)["molecula"].transform(
        lambda s: (s != s.shift()) & s.shift().notna())
    for c in ("semana_extension", "fecha_programacion", "con_dosis"):
        if c not in d.columns:
            d[c] = np.nan
    return d


def eventos_av(consultas_av: pd.DataFrame) -> pd.DataFrame:
    """consultas_av: consultas con AV corregida y AV_letras / AV_snellen ya calculados (preparar_consultas + solo_av_corregida)."""
    if consultas_av is None or consultas_av.empty:
        return pd.DataFrame(columns=COLUMNAS)
    d = _clave(consultas_av.copy())
    d = d[d["fecha_consulta"].notna() & d["AV_letras"].notna()]
    d = _ordenar(d, "fecha_consulta").rename(columns={"fecha_consulta": "fecha", "AV_letras": "av_letras", "AV_snellen": "av_snellen"})
    d["evento"] = "AV"
    return _secuencia(d, "av_letras")


def eventos_oct(df_ayudas: pd.DataFrame) -> pd.DataFrame:
    if df_ayudas is None or df_ayudas.empty:
        return pd.DataFrame(columns=COLUMNAS)
    d = _clave(df_ayudas.copy())
    if "tipo_ayuda" in d.columns:
        d = d[d["tipo_ayuda"].astype(str).str.strip().str.upper().eq("OCT") | d["tipo_ayuda"].isna()]
    d = d[d["fecha_ayuda"].notna()]
    d = _ordenar(d, "fecha_ayuda").rename(columns={"fecha_ayuda": "fecha", "oct": "oct_grosor", **HALLAZGOS_OCT})
    for c in HALLAZGOS_OCT.values():
        d[c] = pd.to_numeric(d[c], errors="coerce") if c in d.columns else np.nan
    d["oct_grosor"] = pd.to_numeric(d["oct_grosor"], errors="coerce")
    d["evento"] = "OCT"
    return _secuencia(d, "oct_grosor")


def construir_historia(df_apl: pd.DataFrame, consultas_av: pd.DataFrame, df_ayudas: pd.DataFrame) -> pd.DataFrame:
    partes: List[pd.DataFrame] = [eventos_aplicacion(df_apl), eventos_av(consultas_av), eventos_oct(df_ayudas)]
    partes = [p.reindex(columns=COLUMNAS) for p in partes if not p.empty]
    if not partes:
        return pd.DataFrame(columns=COLUMNAS)
    h = pd.concat(partes, ignore_index=True)
    h["fecha"] = pd.to_datetime(h["fecha"], errors="coerce")
    inicio = h[h["evento"] == "Aplicación"].groupby("pacienteojoreingreso")["fecha"].min()
    inicio = h["pacienteojoreingreso"].map(inicio).fillna(h.groupby("pacienteojoreingreso")["fecha"].transform("min"))
    h["semanas_desde_inicio"] = (h["fecha"] - inicio).dt.days / 7
    h["cambio_molecula"] = h["cambio_molecula"].astype("boolean")
    orden_evento = {"Aplicación": 0, "OCT": 1, "AV": 2}
    h = h.sort_values(["pacienteojoreingreso", "fecha", "evento"], key=lambda s: s.map(orden_evento) if s.name == "evento" else s,
                      kind="stable").reset_index(drop=True)
    log.info("historia de eventos: %d eventos (%d aplicaciones, %d AV, %d OCT) en %d paciente-ojo reingreso", len(h),
             int((h["evento"] == "Aplicación").sum()), int((h["evento"] == "AV").sum()), int((h["evento"] == "OCT").sum()),
             h["pacienteojoreingreso"].nunique())
    return h
