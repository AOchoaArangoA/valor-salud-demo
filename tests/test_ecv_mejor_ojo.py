"""Calidad de vida vs AV: la AV del paciente es la de su «mejor ojo» (más letras a la semana 52).

Ejecutar:  python -m unittest tests.test_ecv_mejor_ojo -v
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))
import logic as L  # noqa: E402


def fila(doc, ojo, rein, av52, dav, decv=3.0):
    return dict(numero_doc=doc, ojo=ojo, reingreso=rein, AV_letras_sem52=av52, dif_lts_sem52=dav, delta_ecv=decv)


class TestMejorOjo(unittest.TestCase):
    def test_elige_el_ojo_que_ve_mas_no_el_que_mas_cambia(self):
        E = pd.DataFrame([fila(1, "OD", 0, 40, 20), fila(1, "OI", 0, 70, 2)])
        o = L.mejor_ojo_por_paciente(E)
        self.assertEqual(o.loc[1, "ojo"], "OI")
        self.assertEqual(o.loc[1, "dav"], 2)
        self.assertEqual(o.loc[1, "n_registros"], 2)

    def test_reingreso_y_empate(self):
        E = pd.DataFrame([fila(2, "OD", 0, 60, 1), fila(2, "OD", 1, 60, 8), fila(3, "OI", 0, 55, -4)])
        o = L.mejor_ojo_por_paciente(E)
        self.assertEqual(o.loc[2, "dav"], 8)          # empate en letras: el de mayor cambio
        self.assertEqual(o.loc[2, "reingreso"], 1)
        self.assertEqual(o.loc[3, "dav"], -4)         # un solo ojo: ese mismo
        self.assertEqual(len(o), 2)

    def test_sin_dato_a_s52_no_entra(self):
        E = pd.DataFrame([fila(4, "OD", 0, np.nan, np.nan), fila(4, "OI", 0, 50, 5), fila(5, "OD", 0, np.nan, np.nan)])
        o = L.mejor_ojo_por_paciente(E)
        self.assertEqual(list(o.index), [4])
        self.assertEqual(o.loc[4, "ojo"], "OI")
        self.assertEqual(o.loc[4, "n_registros"], 1)


if __name__ == "__main__":
    unittest.main()
