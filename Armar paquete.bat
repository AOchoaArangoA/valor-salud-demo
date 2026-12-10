@echo off
rem Arma el paquete de instalacion de Valor en Salud - Retina. Si no hay Python, lo instala solo. Necesita internet.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalacion\preparar_paquete.ps1" %*
pause
