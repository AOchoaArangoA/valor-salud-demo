"""Carga un formulario y ejecuta el pipeline desde la línea de comandos, sin abrir la aplicación.

Es lo que usan los scripts de instalación (instalacion/cargar_formulario.ps1 y «Cargar formulario.bat»). La entrega
queda versionada y con su log, igual que cuando se carga desde la página «Pipeline de datos».

Fuente «anclada»: la primera carga que termina bien guarda la fuente (un archivo o una carpeta), el prestador, la
versión y quién carga en <carpeta de datos>/fuente_formulario.json. Las siguientes cargas solo necesitan ejecutar el
comando sin argumentos (doble clic en «Cargar formulario»). Si la fuente es una carpeta, se toma el libro .xlsx/.xlsm
más reciente que haya en ella. --recordar actualiza lo guardado con los valores nuevos; --sin-preguntas es para la carga
programada (no pregunta nada y, si el archivo ya se cargó, termina sin hacer nada).

Ejemplos:
  python tools/cargar_formulario.py --fuente "C:\\Formularios\\Formulario.xlsm" --prestador prestador1 --version 5.4.0 --usuario "Ana" --recordar
  python tools/cargar_formulario.py --fuente "C:\\Formularios"          (carpeta: toma el libro más reciente)
  python tools/cargar_formulario.py                                     (usa la fuente recordada)
  python tools/cargar_formulario.py --mostrar                           (muestra la fuente recordada y sale)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVO_FUENTE = "fuente_formulario.json"
EXT_LIBRO = (".xlsx", ".xlsm")


def _argumentos(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Carga un formulario de Valor en Salud y ejecuta el pipeline.")
    ap.add_argument("--fuente", help="Libro del formulario (.xlsx/.xlsm) o carpeta donde se deja (se toma el más reciente).")
    ap.add_argument("--prestador", help="Nombre corto del prestador, p. ej. las siglas de la institución.")
    ap.add_argument("--version", help="Versión del formulario, p. ej. 5.4.0.")
    ap.add_argument("--usuario", help="Quién carga (queda en el registro de la entrega).")
    ap.add_argument("--ecv", help="Resultado de calidad de vida (opcional, .xlsx).")
    ap.add_argument("--costos", help="Tabla de costos en un archivo aparte (opcional). Sin ella se usa la hoja maestra_costos del formulario.")
    ap.add_argument("--datos", help="Carpeta de datos. Por defecto, VLM_DATA_ROOT (archivo .env) o data/ del proyecto.")
    ap.add_argument("--recordar", action="store_true", help="Actualiza la fuente guardada con estos valores (la primera vez se guarda sola).")
    ap.add_argument("--sin-preguntas", action="store_true", help="Para cargas programadas: no abre ventanas ni pregunta en la consola.")
    ap.add_argument("--abrir", action="store_true", help="Al terminar, pregunta si se abre el tablero.")
    ap.add_argument("--solo-anclar", action="store_true",
                    help="Guarda la fuente y los datos del prestador sin cargar nada (lo usa el instalador).")
    ap.add_argument("--mostrar", action="store_true", help="Muestra la fuente recordada y sale.")
    ap.add_argument("--forzar", action="store_true", help="Carga el libro aunque ese mismo archivo ya se haya cargado.")
    return ap.parse_args(argv)


def elegir_libro(fuente: Path) -> Path:
    """Un archivo se usa tal cual; en una carpeta se toma el libro de Excel modificado más recientemente."""
    if fuente.is_dir():
        libros = [p for p in fuente.iterdir() if p.is_file() and p.suffix.lower() in EXT_LIBRO and not p.name.startswith("~$")]
        if not libros:
            raise SystemExit(f"No hay libros .xlsx o .xlsm en la carpeta {fuente}")
        return max(libros, key=lambda p: p.stat().st_mtime)
    if not fuente.is_file():
        raise SystemExit(f"No existe el archivo {fuente}")
    if fuente.suffix.lower() not in EXT_LIBRO:
        raise SystemExit(f"El archivo debe ser .xlsx o .xlsm: {fuente.name}")
    return fuente


def ya_cargado(datos: Path, prestador_slug: str, libro: Path) -> str | None:
    """Carpeta de una entrega anterior del mismo prestador con exactamente el mismo archivo (misma huella SHA-256)."""
    huella = hashlib.sha256(libro.read_bytes()).hexdigest()
    for manifest in sorted((datos / "raw" / prestador_slug).glob("*/manifest.json")):
        try:
            archivos = json.loads(manifest.read_text(encoding="utf-8")).get("archivos", {})
        except (OSError, ValueError):
            continue
        if any(a.get("sha256") == huella for a in archivos.values()):
            return manifest.parent.name
    return None


def anclar(datos: Path, ruta_fuente: Path, valores: dict) -> int:
    """Guarda la fuente sin cargar. La ruta debe existir; una carpeta todavía vacía se acepta con aviso (el formulario
    puede llegar después, p. ej. en un servidor)."""
    fuente = Path(valores["fuente"])
    if not fuente.exists():
        print(f"NO SE ANCLÓ: no existe la ruta {fuente}")
        return 1
    if fuente.is_file():
        elegir_libro(fuente)                       # valida la extensión
        print(f"Formulario anclado: {fuente}")
    else:
        libros = [p for p in fuente.iterdir() if p.is_file() and p.suffix.lower() in EXT_LIBRO and not p.name.startswith("~$")]
        if libros:
            print(f"Carpeta anclada: {fuente} (hoy tiene {len(libros)} libro(s); se usará el más reciente)")
        else:
            print(f"Carpeta anclada: {fuente} (todavía sin formularios: se cargará cuando llegue uno)")
    if not all(valores.get(k) for k in ("prestador", "version", "usuario")):
        print("NO SE ANCLÓ: faltan el prestador, la versión o quién carga.")
        return 1
    datos.mkdir(parents=True, exist_ok=True)
    valores["recordado_el"] = f"{date.today():%Y-%m-%d}"
    ruta_fuente.write_text(json.dumps(valores, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Prestador {valores['prestador']} · versión {valores['version']} · carga {valores['usuario']}")
    return 0


def _pedir_archivo() -> str:
    """Sin fuente indicada ni recordada: ventana para elegir el libro; si no hay entorno gráfico, se pregunta en la consola."""
    try:
        import tkinter as tk
        from tkinter import filedialog
        raiz = tk.Tk()
        raiz.withdraw()
        ruta = filedialog.askopenfilename(title="Elija el libro del formulario",
                                          filetypes=[("Libro de Excel", "*.xlsm *.xlsx"), ("Todos", "*.*")])
        raiz.destroy()
        return ruta
    except Exception:
        return input("Ruta del libro del formulario (.xlsm o .xlsx): ").strip().strip('"')


def main(argv=None) -> int:
    args = _argumentos(argv)
    if args.datos:
        os.environ["VLM_DATA_ROOT"] = str(Path(args.datos).expanduser().resolve())
    sys.path.insert(0, str(ROOT))
    from pipeline import config, ingest  # después de fijar VLM_DATA_ROOT: config la lee al importarse

    datos = Path(os.environ["VLM_DATA_ROOT"]) if args.datos else config.DATA_ROOT
    ruta_fuente = datos / ARCHIVO_FUENTE
    guardada = json.loads(ruta_fuente.read_text(encoding="utf-8")) if ruta_fuente.is_file() else {}
    if args.mostrar:
        print(f"Carpeta de datos: {datos}")
        print(json.dumps(guardada, ensure_ascii=False, indent=2) if guardada else "No hay una fuente recordada.")
        return 0

    def preguntar(texto: str, defecto: str = "") -> str:
        if args.sin_preguntas:
            raise SystemExit(f"Falta «{texto}» y la carga programada no puede preguntar: haga una primera carga con doble clic en «Cargar formulario».")
        r = input(f"{texto}" + (f" [{defecto}]" if defecto else "") + ": ").strip()
        return r or defecto

    if not (args.fuente or guardada.get("fuente")):
        if args.sin_preguntas:
            raise SystemExit("No hay una fuente guardada: haga una primera carga con doble clic en «Cargar formulario».")
        print("Elija el libro del formulario en la ventana que se abre…")
    fuente = args.fuente or guardada.get("fuente") or _pedir_archivo()
    if not fuente:
        print("No se eligió ningún formulario.")
        return 1
    valores = {
        "fuente": str(Path(fuente).expanduser().resolve()),
        "prestador": args.prestador or guardada.get("prestador") or preguntar("Nombre corto del prestador (p. ej. las siglas de la institución)", os.getenv("VLM_PRESTADOR_DEFECTO", "")),
        "version": args.version or guardada.get("version") or preguntar("Versión del formulario", "5.4.0"),
        "usuario": args.usuario or guardada.get("usuario") or preguntar("Su nombre (queda registrado en la carga)"),
        "ecv": args.ecv or guardada.get("ecv"),
        "costos": args.costos or guardada.get("costos"),
    }
    if args.solo_anclar:
        return anclar(datos, ruta_fuente, valores)
    carpeta = Path(valores["fuente"])
    if args.sin_preguntas and carpeta.is_dir() and not any(
            p.suffix.lower() in EXT_LIBRO and not p.name.startswith("~$") for p in carpeta.iterdir() if p.is_file()):
        print(f"Todavía no hay formularios en {carpeta}: no hay nada que cargar.")
        return 0
    libro = elegir_libro(carpeta)
    print(f"Formulario: {libro}\nPrestador: {valores['prestador']} · versión {valores['version']} · carga {valores['usuario']}")
    print(f"Carpeta de datos: {datos}\n")

    previa = ya_cargado(datos, ingest._slug(valores["prestador"]), libro)
    if previa and not args.forzar:
        print(f"Este mismo archivo ya se cargó (entrega {previa}). No se vuelve a procesar; use --forzar para cargarlo de nuevo.")
        return 0

    ecv = Path(valores["ecv"]) if valores["ecv"] else None
    costos = Path(valores["costos"]) if valores["costos"] else None
    for nombre, ruta in (("calidad de vida", ecv), ("costos", costos)):
        if ruta is not None and not ruta.is_file():
            raise SystemExit(f"No existe el archivo de {nombre}: {ruta}")
    try:
        res = ingest.registrar_entrega(
            prestador=valores["prestador"], version=valores["version"], usuario=valores["usuario"],
            libro=libro.read_bytes(), libro_nombre=libro.name,
            ecv=ecv.read_bytes() if ecv else None, ecv_nombre=ecv.name if ecv else "ecv.xlsx",
            costos_modo="archivo" if costos else "libro", costos=costos.read_bytes() if costos else None,
            costos_nombre=costos.name if costos else "costos.xlsx", raiz=datos,
            en_vivo=lambda linea: print(linea, flush=True))
    except ingest.CargaError as e:
        print(f"\nNO SE CARGÓ: {e}")
        return 1

    if args.recordar or not guardada:
        datos.mkdir(parents=True, exist_ok=True)
        valores["recordado_el"] = f"{date.today():%Y-%m-%d}"
        ruta_fuente.write_text(json.dumps(valores, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nFuente guardada: la próxima vez basta con doble clic en «Cargar formulario» ({ruta_fuente}).")

    meta = json.loads((res["processed"] / "metadata.json").read_text(encoding="utf-8"))
    calidad = meta.get("calidad_insumo", {})
    print(f"\nLISTO. Entrega guardada en {res['raw']}")
    print(f"Resultados en {res['processed']} ({meta.get('filas_mart', '?')} paciente-ojo reingreso)")
    for clave, texto in (("aplicaciones_no_intravitreas", "aplicaciones de otros tratamientos (no cuentan como inyección)"),
                         ("con_dosis_calculado", "consecutivos de dosis calculados"),
                         ("consultas_av_no_corregida", "agudezas visuales no corregidas (fuera de los cálculos de AV)")):
        if calidad.get(clave):
            print(f"  · {calidad[clave]} {texto}")
    if args.abrir and not args.sin_preguntas and input("\n¿Abrir el tablero ahora? [S/n]: ").strip().lower() in ("", "s", "si", "sí"):
        abrir_tablero()
    else:
        print("Abra el tablero para ver los resultados.")
    return 0


def abrir_tablero(puerto: int | None = None) -> None:
    """Abre el tablero en el navegador; si no está corriendo, lo arranca en una ventana aparte (Windows)."""
    import socket
    import subprocess
    import webbrowser
    puerto = puerto or int(os.getenv("VLM_PUERTO", "8501"))
    with socket.socket() as s:
        corriendo = s.connect_ex(("127.0.0.1", puerto)) == 0
    if not corriendo:
        lanzador = ROOT.parent / "Abrir tablero.bat"
        if lanzador.is_file() and os.name == "nt":
            subprocess.Popen(["cmd", "/c", "start", "", str(lanzador)], cwd=str(ROOT.parent))
            return                                # el lanzador abre el navegador cuando la app responde
        print("El tablero no está abierto: use el acceso «Valor en Salud».")
        return
    webbrowser.open(f"http://localhost:{puerto}")


if __name__ == "__main__":
    # En Windows, una salida redirigida usa cp1252 y un símbolo como «≈» detendría el programa: UTF-8 siempre.
    for _s in (sys.stdout, sys.stderr):
        try:
            _s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
