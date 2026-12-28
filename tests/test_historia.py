"""Historia de eventos por paciente-ojo (módulo de seguimiento clínico)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline import historia as H  # noqa: E402

F = pd.Timestamp
P2 = Path(__file__).resolve().parents[1] / "data" / "processed" / "p2" / "v5.4.0_2026-10-27"


def apl(filas):
    return pd.DataFrame(filas, columns=["pacienteojoreingreso", "id_registro", "fecha_aplicacion", "molecula", "con_dosis"])


class TestAplicaciones(unittest.TestCase):
    def test_orden_intervalos_y_cambio_de_medicamento(self):
        df = apl([("A", 3, F("2026-03-01"), 2, 3), ("A", 1, F("2026-01-01"), 1, 1), ("A", 2, F("2026-02-01"), 1, 2),
                  ("B", 9, F("2026-01-10"), 4, 1)])
        h = H.eventos_aplicacion(df)
        a = h[h["pacienteojoreingreso"] == "A"]
        self.assertEqual(list(a["consecutivo"]), [1, 2, 3])
        self.assertEqual(list(a["intervalo_sem"].round(2).fillna(-1)), [-1, 4.43, 4.0])
        self.assertEqual(list(a["cambio_molecula"]), [False, False, True])

    def test_mismo_dia_se_ordena_por_registro(self):
        df = apl([("A", 7, F("2026-01-01"), 2, None), ("A", 5, F("2026-01-01"), 1, None)])
        self.assertEqual(list(H.eventos_aplicacion(df)["molecula"]), [1, 2])


class TestOct(unittest.TestCase):
    def test_sin_informacion_no_es_ausente_y_cambios(self):
        ay = pd.DataFrame({"pacienteojoreingreso": ["A"] * 3, "id_registro": [1, 2, 3], "tipo_ayuda": ["OCT"] * 3,
                           "fecha_ayuda": [F("2026-01-01"), F("2026-02-01"), F("2026-03-01")], "oct": [400, 300, 320],
                           "oct_srf": [1, 0, np.nan], "oct_irf": [1, np.nan, 0]})
        h = H.eventos_oct(ay)
        self.assertEqual(list(h["cambio_vs_lb"].fillna(-1)), [0, -100, -80])
        self.assertEqual(list(h["cambio_vs_anterior"].fillna(-1)), [-1, -100, 20])
        self.assertTrue(pd.isna(h["srf"].iloc[2]))          # vacío = sin información, no se rellena con 0
        self.assertEqual(h["srf"].iloc[1], 0)               # 0 = ausente
        self.assertTrue(h["quistes"].isna().all())         # columna que no vino: sin información


class TestHistoria(unittest.TestCase):
    def test_semanas_desde_la_primera_inyeccion(self):
        a = apl([("A", 1, F("2026-01-08"), 1, 1)])
        av = pd.DataFrame({"pacienteojoreingreso": ["A", "A"], "id_registro": [1, 2], "fecha_consulta": [F("2026-01-01"), F("2026-01-22")],
                           "AV_letras": [50, 60], "AV_snellen": ["20/100", "20/63"]})
        h = H.construir_historia(a, av, None)
        s = h.set_index(["evento", "consecutivo"])["semanas_desde_inicio"]
        self.assertEqual((s[("AV", 1)], s[("Aplicación", 1)], s[("AV", 2)]), (-1.0, 0.0, 2.0))
        self.assertEqual(h[h["evento"] == "AV"]["cambio_vs_lb"].tolist(), [0, 10])

    @unittest.skipUnless((P2 / "historia_eventos.parquet").is_file(), "sin la corrida sintética regenerada")
    def test_linea_base_coincide_con_el_tablero(self):
        h = pd.read_parquet(P2 / "historia_eventos.parquet")
        m = pd.read_parquet(P2 / "tablero_pteojo.parquet")[["pacienteojoreingreso", "OCT_inicial", "AV_letras_inicial"]]
        lb = (h[h["consecutivo"] == 1].pivot_table(index="pacienteojoreingreso", columns="evento",
                                                    values=["oct_grosor", "av_letras"], aggfunc="first"))
        lb.columns = [f"{v}_{e}" for v, e in lb.columns]
        j = m.merge(lb.reset_index(), on="pacienteojoreingreso")
        oct_ok = (j["OCT_inicial"] == j["oct_grosor_OCT"]) | j["OCT_inicial"].isna()
        av_ok = (j["AV_letras_inicial"] == j["av_letras_AV"]) | j["AV_letras_inicial"].isna()
        # Igual en casi todos los ojos; la diferencia son ojos con dos OCT/AV el mismo día (el tablero toma el primero del archivo)
        self.assertGreater(oct_ok.mean(), 0.9)
        self.assertGreater(av_ok.mean(), 0.97)


if __name__ == "__main__":
    unittest.main()
