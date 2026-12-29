"""Módulo «Seguimiento clínico»: lógica del resumen y página completa (streamlit.testing, sin navegador)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dashboard"))
sys.path.insert(0, str(ROOT))
import logic_seguimiento as LS  # noqa: E402

F = pd.Timestamp


def historia():
    filas = [
        ("A", "Aplicación", F("2026-01-01"), 1, np.nan, 1, None, None, None, None, None),
        ("A", "Aplicación", F("2026-02-01"), 2, 4.43, 1, None, None, None, None, None),
        ("A", "Aplicación", F("2026-04-01"), 3, 8.43, 2, None, None, None, None, None),
        ("A", "OCT", F("2026-01-01"), 1, np.nan, None, None, 400, 1, 0, 0),
        ("A", "OCT", F("2026-02-01"), 2, 4.43, None, None, 300, 0, 0, -100),
        ("A", "OCT", F("2026-04-01"), 3, 8.43, None, None, 320, 1, np.nan, -80),
        ("A", "AV", F("2026-01-01"), 1, np.nan, None, 50, None, None, None, 0),
        ("A", "AV", F("2026-04-01"), 2, 12.86, None, 60, None, None, None, 10),
    ]
    h = pd.DataFrame(filas, columns=["pacienteojoreingreso", "evento", "fecha", "consecutivo", "intervalo_sem", "molecula",
                                     "av_letras", "oct_grosor", "srf", "irf", "cambio_vs_lb"])
    h["cambio_vs_anterior"] = h.groupby("evento")["oct_grosor"].diff().where(h["evento"] == "OCT",
                                                                              h.groupby("evento")["av_letras"].diff())
    h["cambio_molecula"] = [False, False, True] + [pd.NA] * 5
    for c in ("quistes", "hrfs", "dep", "hemorragia", "atrofia", "fibrosis", "fecha_programacion", "av_snellen"):
        h[c] = np.nan
    h["semana_extension"] = [8, 8, 6] + [np.nan] * 5
    h["semanas_desde_inicio"] = (h["fecha"] - F("2026-01-01")).dt.days / 7
    return h


class TestResumen(unittest.TestCase):
    def test_tratamiento_oct_y_av(self):
        r = LS.resumen_ojo(historia(), F("2026-04-15"))
        t, o, v = r["tratamiento"], r["oct"], r["av"]
        self.assertEqual((t["dosis"], t["medicamento"], t["cambios_medicamento"]), (3, "MED2", 1))
        self.assertEqual(round(t["semanas_desde_ultima"], 1), 2.0)          # contra la fecha de corte, no contra hoy
        self.assertEqual((o["ultimo"], o["vs_lb"], o["vs_anterior"]), (320, -80, 20))
        self.assertEqual(o["hallazgos"]["Líquido subretiniano (SRF)"], LS.PRESENTE)
        self.assertEqual(o["hallazgos_anterior"]["Líquido subretiniano (SRF)"], LS.AUSENTE)
        self.assertEqual(o["hallazgos"]["Líquido intrarretiniano (IRF)"], LS.SIN_INFO)
        self.assertEqual((v["ultimo"], v["vs_lb"], v["mejor"]), (60, 10, 60))

    def test_ojo_sin_eventos(self):
        r = LS.resumen_ojo(historia().iloc[0:0], None)
        self.assertEqual(r, {"tratamiento": None, "oct": None, "av": None})

    def test_calidad_de_vida_con_una_y_con_tres_encuestas(self):
        e = pd.DataFrame({"numero_doc": [1, 1, 1], "nro_encuesta": [1, 2, 3], "total": [58, 64, 70],
                          "fecha_encuesta": [F("2024-01-12"), F("2025-01-12"), F("2026-01-12")]})
        q = LS.resumen_calidad_vida(e, F("2026-04-01"))
        self.assertEqual((q["n"], q["vs_inicial"], q["vs_anterior"]), (3, 12, 6))
        self.assertEqual(q["proxima"], F("2027-01-12"))
        q1 = LS.resumen_calidad_vida(e.iloc[:1], F("2026-04-01"))
        self.assertIsNone(q1["vs_inicial"])                                 # una sola medición: no se inventa un cambio
        self.assertIsNone(LS.resumen_calidad_vida(None, None))


class TestFases2y3(unittest.TestCase):
    def test_matriz_oct(self):
        m = LS.matriz_oct(historia())
        self.assertEqual(m.shape, (8, 3))                                   # 8 hallazgos x 3 OCT
        self.assertEqual(list(m.loc["Líquido subretiniano (SRF)"]), [LS.PRESENTE, LS.AUSENTE, LS.PRESENTE])
        self.assertEqual(m.loc["Líquido intrarretiniano (IRF)"].iloc[2], LS.SIN_INFO)

    def test_hallazgos_para_revision(self):
        h = historia()
        h.loc[(h["evento"] == "AV") & (h["consecutivo"] == 2), ["av_letras", "cambio_vs_lb", "cambio_vs_anterior"]] = [43, -7, -7]
        r = LS.resumen_ojo(h, F("2026-06-15"))                              # 10,7 semanas desde la última dosis (indicado: 6)
        qol = {"proxima": F("2026-07-01")}
        titulos = [x["titulo"] for x in LS.hallazgos_revision(r, qol, F("2026-06-15"))]
        self.assertIn("Reaparición de líquido subretiniano", titulos)
        self.assertIn("Disminución reciente de la agudeza visual", titulos)
        self.assertIn("Tiempo desde la última aplicación", titulos)
        self.assertIn("Medición de calidad de vida", titulos)
        # los criterios se ajustan sin tocar el código: con un umbral de 10 letras, la pérdida de 7 ya no aparece
        titulos2 = [x["titulo"] for x in LS.hallazgos_revision(r, qol, F("2026-06-15"), {"perdida_letras": 10})]
        self.assertNotIn("Disminución reciente de la agudeza visual", titulos2)

    def test_perfil_por_dimensiones(self):
        e = pd.DataFrame({"numero_doc": [1, 1], "nro_encuesta": [1, 2], "total": [58, 70],
                          "fecha_encuesta": [F("2025-01-12"), F("2026-01-12")],
                          "Vision_General": [40, 60], "Dolor_Ocular": [90, 90], "Conducir": [30, 50]})
        perfil = LS.perfil_dimensiones(LS.resumen_calidad_vida(e, F("2026-04-01")))
        self.assertEqual(list(perfil["dimension"])[:1], ["Conducción"])      # de menor a mayor en la última medición
        self.assertEqual(perfil.set_index("dimension").loc["Visión general", "inicial"], 40)


class TestPagina(unittest.TestCase):
    def abrir(self, **estado):
        at = AppTest.from_file(str(ROOT / "dashboard" / "paginas" / "seguimiento_clinico.py"), default_timeout=240)
        for k, v in estado.items():
            at.session_state[k] = v
        at.run()
        return at

    def test_las_dos_vistas_sin_errores(self):
        for vista in ("1 · Resumen clínico", "2 · Evolución integrada", "3 · Calidad de vida", "4 · Historial detallado"):
            with self.subTest(vista=vista):
                at = self.abrir(**{"sc-vista": vista})
                self.assertEqual([str(e.value)[:300] for e in at.exception] + [str(e.body)[:300] for e in at.error], [])
                self.assertTrue(any("corte" in i.body for i in at.info),
                                f"falta la fecha de corte visible; info={[i.body[:120] for i in at.info]} "
                                f"warning={[w.body[:120] for w in at.warning]} titulo={[t.value for t in at.title]}")

    def test_busqueda_sin_resultados(self):
        at = self.abrir(**{"sc-buscar": "zzzz-no-existe"})
        self.assertEqual(at.exception, [])
        self.assertTrue(any("Ningún paciente" in w.body for w in at.warning))


if __name__ == "__main__":
    unittest.main()
