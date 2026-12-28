"""Verifica una instalación de Valor en Salud · Retina. Lo ejecuta instalar.ps1 al final, y se puede correr en cualquier momento.

Revisa, en este orden:
  1. versión de Python (3.11 o 3.12);
  2. librerías instaladas frente a las versiones fijas de requirements.txt;
  3. carpeta de datos (VLM_DATA_ROOT) existente y con permiso de escritura;
  4. puerto de la aplicación libre;
  5. prueba de punta a punta en una carpeta temporal: procesa un formulario de prueba (datos sintéticos) y abre las
     páginas de la aplicación buscando errores. La carpeta temporal se borra al terminar: no toca los datos reales.

Uso:  python instalacion/verificar_instalacion.py [--prueba CARPETA_O_LIBRO] [--puerto 8501] [--sin-prueba]
"""
from __future__ import annotations

import argparse
import contextlib
import os
import re
import shutil
import socket
import sys
import tempfile
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTADOS: list = []
BREVE = False


def informe(ok: bool | None, texto: str) -> None:
    """Una línea por revisión. En modo breve solo se muestran los avisos y las fallas."""
    marca = {True: "OK   ", False: "FALLA", None: "AVISO"}[ok]
    RESULTADOS.append(ok)
    if not (BREVE and ok):
        print(f"[{marca}] {texto}", flush=True)


def revisar_python() -> None:
    v = sys.version_info
    informe((v.major, v.minor) in ((3, 11), (3, 12)), f"Python {v.major}.{v.minor}.{v.micro} ({sys.executable}); se requiere 3.11 o 3.12")


def revisar_librerias() -> None:
    for linea in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*([A-Za-z0-9_.-]+)==([^\s#]+)", linea)
        if not m:
            continue
        nombre, esperada = m.groups()
        try:
            instalada = metadata.version(nombre)
        except metadata.PackageNotFoundError:
            informe(False, f"{nombre} no está instalada (se requiere {esperada})")
            continue
        informe(instalada == esperada, f"{nombre} {instalada}" + ("" if instalada == esperada else f" (se requiere {esperada})"))


def revisar_datos() -> None:
    sys.path.insert(0, str(ROOT))
    from pipeline import config
    datos = config.DATA_ROOT
    try:
        datos.mkdir(parents=True, exist_ok=True)
        prueba = datos / ".prueba_escritura"
        prueba.write_text("ok", encoding="utf-8")
        prueba.unlink()
        informe(True, f"Carpeta de datos con escritura: {datos}")
    except OSError as e:
        informe(False, f"No se puede escribir en la carpeta de datos {datos}: {e}")
    if datos.resolve() == (ROOT / "data").resolve():
        informe(None, "La carpeta de datos es la del proyecto (data/). Para datos reales conviene una carpeta aparte: VLM_DATA_ROOT en el archivo .env")


def revisar_puerto(puerto: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        libre = s.connect_ex(("127.0.0.1", puerto)) != 0
    informe(True if libre else None, f"Puerto {puerto} " + ("libre" if libre else "ocupado: ¿la aplicación ya está abierta? Si no, elija otro puerto"))


def _libro_de_prueba(ruta: Path | None) -> tuple[Path | None, Path | None]:
    candidatos = [ruta] if ruta else [ROOT.parent / "prueba", ROOT / "data" / "raw" / "p2"]
    for c in candidatos:
        if c is None or not c.exists():
            continue
        if c.is_file():
            return c, None
        libros = sorted(c.rglob("Formulario*.xls[xm]"))
        if libros:
            ecv = sorted(libros[0].parent.glob("ecv*.xlsx"))
            return libros[0], ecv[0] if ecv else None
    return None, None


@contextlib.contextmanager
def sin_stderr():
    """Silencia el canal de errores del proceso mientras dura el bloque (los errores reales se leen de la prueba)."""
    sys.stderr.flush()
    copia = os.dup(2)
    nulo = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(nulo, 2)
        yield
    finally:
        sys.stderr.flush()
        os.dup2(copia, 2)
        os.close(nulo)
        os.close(copia)


def prueba_punta_a_punta(ruta: Path | None) -> None:
    libro, ecv = _libro_de_prueba(ruta)
    if libro is None:
        informe(None, "Sin formulario de prueba: se omite la prueba de punta a punta")
        return
    tmp = Path(tempfile.mkdtemp(prefix="valorsalud_prueba_"))
    anterior = os.environ.get("VLM_DATA_ROOT")
    try:
        os.environ["VLM_DATA_ROOT"] = str(tmp)
        for m in [m for m in sys.modules if m == "pipeline" or m.startswith("pipeline.")]:
            del sys.modules[m]                     # config se vuelve a leer con la carpeta temporal
        from pipeline import ingest
        if not BREVE:
            print(f"        procesando {libro.name} en una carpeta temporal (≈1 minuto)…", flush=True)
        res = ingest.registrar_entrega(prestador="prueba", version="5.4.0", usuario="verificación de la instalación",
                                       libro=libro.read_bytes(), libro_nombre=libro.name,
                                       ecv=ecv.read_bytes() if ecv else None, ecv_nombre=ecv.name if ecv else "ecv.xlsx",
                                       costos_modo="libro")
        informe((res["processed"] / "tablero_pteojo.parquet").is_file(), "El pipeline procesó el formulario de prueba")
        from streamlit.testing.v1 import AppTest
        for pagina in ("app.py", "paginas/aplicaciones.py", "paginas/adherencia.py", "paginas/completitud.py"):
            at = AppTest.from_file(str(ROOT / "dashboard" / pagina), default_timeout=240)
            at.run()
            errores = [str(e.value)[:200] for e in at.exception] + [str(e.body)[:200] for e in at.error]
            informe(not errores, f"La página {pagina} abre sin errores" + (f": {errores[0]}" if errores else ""))
    except Exception as e:  # noqa: BLE001 — se informa cualquier falla de la prueba
        informe(False, f"La prueba de punta a punta falló: {type(e).__name__}: {e}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        # deja todo como estaba: la carpeta de datos real y los módulos leídos con ella
        if anterior is None:
            os.environ.pop("VLM_DATA_ROOT", None)
        else:
            os.environ["VLM_DATA_ROOT"] = anterior
        for m in [m for m in sys.modules if m == "pipeline" or m.startswith("pipeline.") or m in ("logic", "comun")]:
            del sys.modules[m]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--prueba", type=Path, help="Formulario de prueba o carpeta que lo contiene.")
    ap.add_argument("--puerto", type=int, default=8501)
    ap.add_argument("--sin-prueba", action="store_true", help="Omite la prueba de punta a punta.")
    ap.add_argument("--sin-puerto", action="store_true", help="No revisa el puerto (servidor: el servicio ya lo usa).")
    ap.add_argument("--breve", action="store_true", help="Solo muestra avisos, fallas y el resultado.")
    args = ap.parse_args(argv)
    global BREVE
    BREVE = args.breve
    if not BREVE:
        print("Verificación de la instalación · Valor en Salud · Retina\n", flush=True)
    revisar_python()
    revisar_librerias()
    revisar_datos()
    if not args.sin_puerto:
        revisar_puerto(args.puerto)
    if not args.sin_prueba:
        if BREVE:
            print("  Probando con el formulario sintético (1-2 minutos)…", flush=True)
            with sin_stderr():                    # sin los mensajes del pipeline y de Streamlit: las fallas se informan igual
                prueba_punta_a_punta(args.prueba)
        else:
            prueba_punta_a_punta(args.prueba)
    fallas = RESULTADOS.count(False)
    total = len(RESULTADOS)
    print(("\n" if not BREVE else "  ") + (f"TODO EN ORDEN ({total} revisiones)." if not fallas
                                         else f"{fallas} de {total} revisiones FALLARON: revise las líneas marcadas FALLA."))
    return 1 if fallas else 0


if __name__ == "__main__":
    # En Windows, una salida redirigida usa cp1252 y un símbolo como «≈» detendría el programa: UTF-8 siempre.
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
