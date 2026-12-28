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


class _RestaurarDatos(unittest.TestCase):
    """cargar_formulario --datos fija VLM_DATA_ROOT y relee la configuración (bien en su propio proceso). Aquí corre dentro de
    las pruebas: al terminar se restaura la carpeta de datos y se descartan los módulos leídos con la temporal, para no
    contaminar las pruebas siguientes."""
    def setUp(self):
        self._datos_antes = os.environ.get("VLM_DATA_ROOT")

    def tearDown(self):
        if self._datos_antes is None:
            os.environ.pop("VLM_DATA_ROOT", None)
        else:
            os.environ["VLM_DATA_ROOT"] = self._datos_antes
        for m in [m for m in sys.modules if m == "pipeline" or m.startswith("pipeline.") or m in ("logic", "comun")]:
            del sys.modules[m]


class TestCargarFormulario(_RestaurarDatos):
    def setUp(self):
        super().setUp()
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


class TestAnclar(_RestaurarDatos):
    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp())
        self.datos = self.tmp / "datos"
        self.ruta = self.datos / C.ARCHIVO_FUENTE
        self.valores = {"prestador": "prestador1", "version": "5.4.0", "usuario": "Ana"}

    def test_ruta_inexistente_no_se_ancla(self):
        self.assertEqual(C.anclar(self.datos, self.ruta, {**self.valores, "fuente": str(self.tmp / "no_existe")}), 1)
        self.assertFalse(self.ruta.exists())

    def test_carpeta_vacia_se_ancla(self):
        carpeta = self.tmp / "Formularios"
        carpeta.mkdir()
        self.assertEqual(C.anclar(self.datos, self.ruta, {**self.valores, "fuente": str(carpeta)}), 0)
        guardado = json.loads(self.ruta.read_text(encoding="utf-8"))
        self.assertEqual((guardado["fuente"], guardado["prestador"]), (str(carpeta), "prestador1"))

    def test_faltan_datos_del_prestador(self):
        carpeta = self.tmp / "F"
        carpeta.mkdir()
        self.assertEqual(C.anclar(self.datos, self.ruta, {"fuente": str(carpeta), "prestador": "", "version": "5.4.0", "usuario": "Ana"}), 1)

    def test_carga_programada_con_carpeta_vacia_no_falla(self):
        carpeta = self.tmp / "F"
        carpeta.mkdir()
        C.anclar(self.datos, self.ruta, {**self.valores, "fuente": str(carpeta)})
        self.assertEqual(C.main(["--datos", str(self.datos), "--sin-preguntas"]), 0)


if __name__ == "__main__":
    unittest.main()


class TestInstaladorLinux:
    def test_sintaxis_bash(self):
        import shutil, subprocess
        bash = shutil.which("bash")
        if not bash:
            import pytest; pytest.skip("sin bash")
        script = Path(__file__).resolve().parents[1] / "instalacion" / "instalar_linux.sh"
        assert subprocess.run([bash, "-n", str(script)]).returncode == 0
        assert b"\r\n" not in script.read_bytes()
