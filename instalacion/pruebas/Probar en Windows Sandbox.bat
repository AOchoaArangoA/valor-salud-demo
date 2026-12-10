@echo off
rem Abre un Windows limpio y desechable (Windows Sandbox) con el paquete de instalacion conectado en C:\paquete.
rem Sirve para probar "Instalar en servidor" sin tocar este PC. Al cerrar la ventana del Sandbox se borra todo.
setlocal
set "PAQ=%~dp0.."
for %%I in ("%PAQ%") do set "PAQ=%%~fI"
if not exist "%PAQ%\Instalar en servidor.bat" (
  echo No encuentro el paquete. Ejecute este archivo desde la carpeta "sandbox" del paquete.
  pause
  exit /b 1
)
if not exist "%windir%\System32\WindowsSandbox.exe" (
  echo Windows Sandbox no esta activado en este PC.
  echo Para activarlo: menu Inicio, escriba "Activar o desactivar las caracteristicas de Windows",
  echo marque "Espacio aislado de Windows" o "Windows Sandbox", acepte y reinicie el PC.
  echo Requiere Windows 10 u 11 Pro, Enterprise o Education.
  pause
  exit /b 1
)
set "WSB=%TEMP%\ValorSalud_prueba.wsb"
> "%WSB%" echo ^<Configuration^>
>> "%WSB%" echo   ^<MappedFolders^>^<MappedFolder^>^<HostFolder^>%PAQ%^</HostFolder^>^<SandboxFolder^>C:\paquete^</SandboxFolder^>^<ReadOnly^>false^</ReadOnly^>^</MappedFolder^>^</MappedFolders^>
>> "%WSB%" echo   ^<MemoryInMB^>6144^</MemoryInMB^>
>> "%WSB%" echo   ^<LogonCommand^>^<Command^>explorer.exe C:\paquete^</Command^>^</LogonCommand^>
>> "%WSB%" echo ^</Configuration^>
echo Abriendo Windows Sandbox con el paquete en C:\paquete ...
echo Dentro del Sandbox: doble clic en "Instalar en servidor" (o "Instalar en este PC").
start "" "%WSB%"
