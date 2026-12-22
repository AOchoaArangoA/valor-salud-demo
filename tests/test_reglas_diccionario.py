"""Reglas del diccionario de variables (revisión del experto, 3-dic-2026):
  - solo la «Aplicación intravítrea» cuenta como inyección;
  - el consecutivo de dosis se calcula con el orden de las fechas cuando el formulario no lo trae;
  - para los cálculos de agudeza visual solo se usa la AV «Corregido».

Ejecutar:  python -m unittest tests.test_reglas_diccionario -v
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import transform_bev as T  # noqa: E402

F = pd.Timestamp


def apl(filas):
    return pd.DataFrame(filas, columns=["pacienteojoreingreso", "fecha_aplicacion", "tipo_tto", "con_dosis"])


class TestSoloInyecciones(unittest.TestCase):
    def test_excluye_otros_tratamientos_sin_importar_tildes_ni_mayusculas(self):
        df = apl([("A", F("2026-01-01"), "Aplicación intravítrea", 1), ("A", F("2026-02-01"), "Fotocoagulación", 2),
                  ("A", F("2026-03-01"), "APLICACION INTRAVITREA ", 3), ("B", F("2026-01-05"), "Capsulotomía", 1)])
        out, excluidas = T.solo_inyecciones(df)
        self.assertEqual(excluidas, 2)
        self.assertEqual(list(out["fecha_aplicacion"]), [F("2026-01-01"), F("2026-03-01")])

    def test_sin_tipo_de_tratamiento_usa_todas(self):
        df = apl([("A", F("2026-01-01"), None, 1), ("A", F("2026-02-01"), None, 2)])
        out, excluidas = T.solo_inyecciones(df)
        self.assertEqual((len(out), excluidas), (2, 0))


class TestConsecutivo(unittest.TestCase):
    def test_se_calcula_si_no_viene(self):
        df = apl([("A", F("2026-03-01"), "x", None), ("A", F("2026-01-01"), "x", None), ("B", F("2026-02-01"), "x", None),
                  ("A", F("2026-02-01"), "x", None)]).drop(columns="con_dosis")
        out, n = T.completar_consecutivo(df)
        self.assertEqual(n, 4)
        self.assertEqual(list(out["con_dosis"]), [3, 1, 1, 2])

    def test_respeta_el_del_formulario_y_completa_vacios(self):
        df = apl([("A", F("2026-01-01"), "x", 1), ("A", F("2026-02-01"), "x", np.nan), ("A", F("2026-03-01"), "x", 3)])
        out, n = T.completar_consecutivo(df)
        self.assertEqual(n, 1)
        self.assertEqual(list(out["con_dosis"]), [1, 2, 3])

    def test_libro_desordenado_con_columna_con_dosis(self):
        # Caso real (prestador SO, 22-dic-2026): con_dosis viene y las filas no están ordenadas por paciente y fecha.
        # Antes fallaba con «Can only compare identically-labeled Series objects».
        df = apl([("B", F("2026-02-01"), "x", 1), ("A", F("2026-03-01"), "x", 3), ("A", F("2026-01-01"), "x", np.nan),
                  ("A", F("2026-02-01"), "x", 5), ("B", F("2026-01-01"), "x", np.nan)])
        out, n = T.completar_consecutivo(df)
        self.assertEqual(n, 2)
        self.assertEqual(list(out["con_dosis"]), [1, 3, 1, 5, 1])   # respeta el del formulario; completa por orden de fecha

    def test_cuenta_solo_inyecciones_despues_del_filtro(self):
        df = apl([("A", F("2026-01-01"), "Aplicación intravítrea", None), ("A", F("2026-01-15"), "Fotocoagulación", None),
                  ("A", F("2026-02-01"), "Aplicación intravítrea", None)]).drop(columns="con_dosis")
        out, _ = T.completar_consecutivo(T.solo_inyecciones(df)[0])
        self.assertEqual(list(out["con_dosis"]), [1, 2])


class TestAvCorregida(unittest.TestCase):
    def cons(self, tipos):
        return pd.DataFrame({"pacienteojoreingreso": ["A"] * len(tipos), "AV_letras": range(len(tipos)), "av_tipo": tipos})

    def test_solo_corregida(self):
        out, excluidas = T.solo_av_corregida(self.cons(["Corregido", "Sin corrección", "Sin información", None, "corregido "]))
        self.assertEqual(excluidas, 3)
        self.assertEqual(list(out["AV_letras"]), [0, 4])

    def test_sin_columna_o_vacia_usa_todas(self):
        self.assertEqual(len(T.solo_av_corregida(self.cons([None, None]))[0]), 2)
        self.assertEqual(len(T.solo_av_corregida(self.cons(["Corregido"]).drop(columns="av_tipo"))[0]), 1)


if __name__ == "__main__":
    unittest.main()
