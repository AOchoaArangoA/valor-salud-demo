"""Piezas de la instalación que se pueden probar sin Windows: el comando de carga (tools/cargar_formulario.py).

Ejecutar:  python -m unittest tests.test_instalacion -v
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import cargar_formulario as C  # noqa: E402


class TestCargarFormulario(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_carpeta_toma_el_libro_mas_reciente(self):
        viejo, nuevo = self.tmp / "Formulario_oct.xlsm", self.tmp / "Formulario_nov.xlsx"
        viejo.write_bytes(b"PK1")
        nuevo.write_bytes(b"PK2")
        (self.tmp / "~$Formulario_nov.xlsx").write_bytes(b"temporal de Excel")
        (self.tmp / "notas.txt").write_text("no es un libro")
        os.utime(viejo, (time.time() - 3600, time.time() - 3600))
        self.assertEqual(C.elegir_libro(self.tmp), nuevo)

    def test_rechaza_lo_que_no_es_libro(self):
        (self.tmp / "datos.csv").write_text("a,b")
        with self.assertRaises(SystemExit):
            C.elegir_libro(self.tmp / "datos.csv")
        with self.assertRaises(SystemExit):
            C.elegir_libro(self.tmp / "no_existe.xlsm")
        vacia = self.tmp / "vacia"
        vacia.mkdir()
        with self.assertRaises(SystemExit):
            C.elegir_libro(vacia)

    def test_detecta_un_archivo_ya_cargado(self):
        import hashlib
        libro = self.tmp / "Formulario.xlsm"
        libro.write_bytes(b"PK contenido del libro")
        entrega = self.tmp / "datos" / "raw" / "imevi" / "v5.4.0_2026-12-09"
        entrega.mkdir(parents=True)
        (entrega / "manifest.json").write_text(json.dumps(
            {"archivos": {"Formulario.xlsm": {"sha256": hashlib.sha256(libro.read_bytes()).hexdigest()}}}), encoding="utf-8")
        self.assertEqual(C.ya_cargado(self.tmp / "datos", "imevi", libro), "v5.4.0_2026-12-09")
        libro.write_bytes(b"PK otro contenido")
        self.assertIsNone(C.ya_cargado(self.tmp / "datos", "imevi", libro))
        self.assertIsNone(C.ya_cargado(self.tmp / "datos", "otro", libro))


if __name__ == "__main__":
    unittest.main()
