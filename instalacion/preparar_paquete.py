"""Arma el paquete de instalación sin conexión de Valor en Salud · Retina para un PC o servidor con Windows.

Se ejecuta ANTES de la visita, en un equipo con internet y Python (cualquier sistema operativo):
    python instalacion/preparar_paquete.py                  -> carpeta paquete_ValorSalud_<fecha> + .zip
    python instalacion/preparar_paquete.py --sin-python     -> sin el instalador de Python (el equipo destino ya lo tiene)

El paquete queda así (cópielo a una USB o compártalo):
    paquete_ValorSalud_<fecha>/
      Instalar en este PC.bat   doble clic: instalación local (sin administrador)
      Instalar en servidor.bat  doble clic: instalación en servidor (pide administrador)
      certificado/              opcional: cert.pem y key.pem para HTTPS en servidor
      sandbox/                  «Probar en Windows Sandbox»: prueba la instalación en un Windows desechable
      LEEME_INSTALACION.md      pasos y solución de problemas
      app/                      la aplicación (sin datos de prestadores)
      wheels/                   librerías de Python para Windows (instalación sin internet)
      python/                   instalador oficial de Python para Windows
      prueba/                   formulario sintético para probar la instalación (sin personas reales)
      SHA256SUMS.txt            huellas de todos los archivos, para comprobar que llegaron completos
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON_VERSION = "3.11.9"   # última versión 3.11 con instalador para Windows; las librerías se probaron con 3.11
CARPETAS_APP = ["dashboard", "pipeline", "tools", "instalacion", ".streamlit", "data/reference"]
ARCHIVOS_APP = ["requirements.txt", "LEEME.txt"]
IGNORAR = shutil.ignore_patterns("__pycache__", "*.pyc", ".env", "sintetico")
PRUEBA = ROOT / "data" / "raw" / "p2"


def copiar_app(destino: Path) -> None:
    app = destino / "app"
    for c in CARPETAS_APP:
        if (ROOT / c).exists():
            shutil.copytree(ROOT / c, app / c, ignore=IGNORAR)
    for f in ARCHIVOS_APP:
        if (ROOT / f).is_file():
            shutil.copy2(ROOT / f, app / f)
    (app / "data").mkdir(exist_ok=True)
    try:
        commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        commit = ""
    (app / "VERSION.txt").write_text(f"Valor en Salud · Retina\npaquete del {date.today():%Y-%m-%d}\ncommit {commit or 'desconocido'}\n", encoding="utf-8")


def copiar_prueba(destino: Path) -> None:
    libros = sorted(PRUEBA.rglob("Formulario*.xls[xm]"))
    if not libros:
        print("  (sin formulario sintético de prueba)")
        return
    (destino / "prueba").mkdir()
    shutil.copy2(libros[0], destino / "prueba" / libros[0].name)
    for ecv in libros[0].parent.glob("ecv*.xlsx"):
        shutil.copy2(ecv, destino / "prueba" / ecv.name)


def descargar_librerias(destino: Path, python_corto: str) -> None:
    cmd = [sys.executable, "-m", "pip", "download", "-q", "-r", str(ROOT / "requirements.txt"), "-d", str(destino / "wheels"),
           "--platform", "win_amd64", "--python-version", python_corto, "--implementation", "cp", "--only-binary=:all:"]
    subprocess.run(cmd, check=True)
    print(f"  {len(list((destino / 'wheels').glob('*.whl')))} librerías descargadas")


def descargar_python(destino: Path, version: str) -> None:
    # Python oficial en formato comprimido (paquete NuGet de python.org): el instalador lo extrae en la carpeta
    # de la aplicación sin registrarlo en Windows, así no choca con otro Python que ya tenga el equipo.
    nombre = f"python.{version}.nupkg"
    url = f"https://www.nuget.org/api/v2/package/python/{version}"
    (destino / "python").mkdir()
    print(f"  descargando {url}")
    with urllib.request.urlopen(url, timeout=300) as r, open(destino / "python" / nombre, "wb") as f:
        shutil.copyfileobj(r, f)


def escribir_lanzador(destino: Path) -> None:
    """Dos instaladores de doble clic en la raíz del paquete; el de servidor pide permisos de administrador solo."""
    local = ("@echo off\r\n"
             "rem Instala Valor en Salud - Retina en este PC. No necesita internet ni permisos de administrador.\r\n"
             "powershell -NoProfile -ExecutionPolicy Bypass -File \"%~dp0app\\instalacion\\instalar.ps1\" -Paquete \"%~dp0.\" -Modo Local %*\r\n"
             "pause\r\n")
    servidor = ("@echo off\r\n"
                "rem Instala Valor en Salud - Retina en un servidor: servicio que arranca solo, firewall y carga automatica.\r\n"
                "net session >nul 2>&1\r\n"
                "if %errorlevel% neq 0 (\r\n"
                "  echo Se piden permisos de administrador...\r\n"
                "  powershell -NoProfile -Command \"Start-Process -FilePath '%~f0' -Verb RunAs\"\r\n"
                "  exit /b\r\n"
                ")\r\n"
                "powershell -NoProfile -ExecutionPolicy Bypass -File \"%~dp0app\\instalacion\\instalar.ps1\" -Paquete \"%~dp0.\" -Modo Servidor %*\r\n"
                "pause\r\n")
    (destino / "Instalar en este PC.bat").write_bytes(local.encode("ascii"))
    (destino / "Instalar en servidor.bat").write_bytes(servidor.encode("ascii"))
    pruebas = destino / "sandbox"           # herramienta para probar sin tocar el equipo (Windows Sandbox)
    pruebas.mkdir()
    for f in (ROOT / "instalacion" / "pruebas").glob("*.bat"):
        shutil.copy2(f, pruebas / f.name)
    cert = destino / "certificado"
    cert.mkdir()
    (cert / "LEEME.txt").write_text(
        "Opcional, solo para la instalacion en servidor.\r\n"
        "Para que la aplicacion use HTTPS, copie aqui el certificado interno en formato PEM con estos nombres:\r\n"
        "  cert.pem  (certificado)\r\n  key.pem   (clave privada)\r\n"
        "Sin estos archivos la aplicacion funciona con http dentro de la red interna.\r\n", encoding="ascii")
    shutil.copy2(ROOT / "instalacion" / "LEEME_INSTALACION.md", destino / "LEEME_INSTALACION.md")


def escribir_huellas(destino: Path) -> None:
    lineas = []
    for f in sorted(p for p in destino.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt"):
        lineas.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(destino).as_posix()}")
    (destino / "SHA256SUMS.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Arma el paquete de instalación sin conexión para Windows.")
    ap.add_argument("--salida", type=Path, default=Path.cwd() / f"paquete_ValorSalud_{date.today():%Y%m%d}")
    ap.add_argument("--python", default=PYTHON_VERSION, help=f"Versión de Python a incluir (por defecto {PYTHON_VERSION}).")
    ap.add_argument("--sin-python", action="store_true", help="No incluye el instalador de Python.")
    ap.add_argument("--sin-zip", action="store_true", help="Deja solo la carpeta, sin el .zip.")
    args = ap.parse_args(argv)
    destino = args.salida.resolve()
    if destino.exists():
        raise SystemExit(f"Ya existe {destino}: bórrela o indique otra con --salida")
    python_corto = ".".join(args.python.split(".")[:2])
    print(f"Armando el paquete en {destino}")
    destino.mkdir(parents=True)
    print("1/5 Copiando la aplicación (sin datos de prestadores)…")
    copiar_app(destino)
    print("2/5 Copiando el formulario de prueba (sintético)…")
    copiar_prueba(destino)
    print(f"3/5 Descargando las librerías para Windows · Python {python_corto}…")
    descargar_librerias(destino, python_corto)
    if args.sin_python:
        print("4/5 Sin instalador de Python (--sin-python)")
    else:
        print(f"4/5 Descargando Python {args.python} (comprimido)…")
        descargar_python(destino, args.python)
    print("5/5 Lanzador, guía y huellas de los archivos…")
    escribir_lanzador(destino)
    escribir_huellas(destino)
    if not args.sin_zip:
        zip_ = shutil.make_archive(str(destino), "zip", root_dir=destino.parent, base_dir=destino.name)
        print(f"\nPaquete listo: {destino}\nComprimido:    {zip_} ({Path(zip_).stat().st_size / 1e6:.0f} MB)")
    else:
        print(f"\nPaquete listo: {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
