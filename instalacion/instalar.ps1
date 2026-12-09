<#
.SYNOPSIS
  Instala Valor en Salud · Retina en Windows. Lo llaman los dos archivos del paquete:
    «Instalar en este PC.bat»   -> -Modo Local     (sin permisos de administrador)
    «Instalar en servidor.bat»  -> -Modo Servidor  (pide permisos de administrador)

.DESCRIPTION
  No necesita internet si el paquete trae las carpetas wheels\ y python\.
  Local:    instala en la carpeta del usuario, crea los accesos «Valor en Salud» y «Valor en Salud - Cargar formulario»,
            ofrece cargar el formulario y abre el tablero.
  Servidor: instala en C:\ValorSalud, deja la aplicación como servicio que arranca con el equipo, abre el puerto en el
            firewall de la red interna y, si se indica la carpeta donde llega el formulario, lo carga solo todos los días.
            Si la carpeta del paquete «certificado» trae cert.pem y key.pem, la aplicación usa HTTPS.
  En los dos modos verifica la instalación con un formulario de prueba sintético y deja «Desinstalar.bat».

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File instalar.ps1 -Paquete D:\paquete -Modo Local
  powershell -ExecutionPolicy Bypass -File instalar.ps1 -Paquete D:\paquete -Modo Servidor -Destino D:\ValorSalud -SinPreguntas
#>
param(
    [string]$Paquete = "",
    [ValidateSet("Local", "Servidor")] [string]$Modo = "Local",
    [string]$Destino = "",
    [string]$Datos = "",
    [int]$Puerto = 8501,
    [string]$Formulario = "",
    [string]$Prestador = "",
    [string]$VersionFormulario = "5.4.0",
    [switch]$SinPreguntas,
    [switch]$SinVerificacion
)
$ErrorActionPreference = "Stop"
$Host.UI.RawUI.WindowTitle = "Instalación de Valor en Salud"
if (-not $Paquete) { $Paquete = Split-Path -Parent (Split-Path -Parent $PSScriptRoot) }
$Paquete = (Resolve-Path $Paquete).Path
$esServidor = $Modo -eq "Servidor"
if (-not $Destino) {
    if ($esServidor) { $Destino = "C:\ValorSalud" } else { $Destino = Join-Path $env:LOCALAPPDATA "ValorSalud" }
}
$total = 7

function Paso($n, $texto) { Write-Host ""; Write-Host "[$n/$total] $texto" -ForegroundColor Cyan }
function Escribir-Utf8($ruta, $texto) {
    # UTF-8 sin BOM: con BOM, python-dotenv leería mal la primera variable
    [System.IO.File]::WriteAllText($ruta, $texto, (New-Object System.Text.UTF8Encoding $false))
}
function Preguntar($texto, $defecto) {
    if ($SinPreguntas) { return $defecto }
    $etiqueta = $texto
    if ($defecto) { $etiqueta = "$texto [$defecto]" }
    $r = Read-Host $etiqueta
    if ([string]::IsNullOrWhiteSpace($r)) { return $defecto }
    return $r.Trim().Trim('"')
}
function Version-Python($exe, $extra) {
    try {
        $v = & $exe @extra -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -eq 0) { return ($v | Select-Object -First 1).Trim() }
    } catch { }
    return $null
}
function Buscar-Python {
    $propio = Join-Path $Destino "python311\python.exe"
    if (Test-Path $propio) { return @{ Exe = $propio; Extra = @() } }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($v in @("3.11", "3.12")) {
            if ((Version-Python "py" @("-$v")) -eq $v) { return @{ Exe = "py"; Extra = @("-$v") } }
        }
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and ((Version-Python $cmd.Source @()) -in @("3.11", "3.12"))) { return @{ Exe = $cmd.Source; Extra = @() } }
    return $null
}
function Acceso($nombre, $destinoAcceso, $carpetas, [switch]$Minimizado) {
    $shell = New-Object -ComObject WScript.Shell
    foreach ($c in $carpetas) {
        New-Item -ItemType Directory -Force -Path $c | Out-Null
        $a = $shell.CreateShortcut((Join-Path $c "$nombre.lnk"))
        $a.TargetPath = $destinoAcceso
        $a.WorkingDirectory = $Destino
        if ($Minimizado) { $a.WindowStyle = 7 }   # minimizado: la ventana negra del tablero no estorba
        $a.Save()
    }
}

Clear-Host
Write-Host "==============================================" -ForegroundColor Green
Write-Host "  Valor en Salud · Retina - Instalación ($Modo)" -ForegroundColor Green
Write-Host "==============================================" -ForegroundColor Green
if (-not (Test-Path (Join-Path $Paquete "app\requirements.txt"))) {
    throw "No encuentro la aplicación en $Paquete\app. Abra el instalador desde la carpeta del paquete."
}
if ($esServidor) {
    $esAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    if (-not $esAdmin) { throw "La instalación en servidor necesita permisos de administrador: use «Instalar en servidor.bat»." }
    Write-Host "Responda o presione Enter para aceptar el valor entre corchetes."
    $Destino = Preguntar "Carpeta de instalación" $Destino
    if (-not $Datos) { $Datos = Preguntar "Carpeta de datos (debe tener respaldo)" (Join-Path $Destino "datos") }
}
if (-not $Datos) { $Datos = Join-Path $Destino "datos" }

# ---- formulario anclado: dónde lo deja el prestador cada mes (archivo o carpeta)
Write-Host ""
Write-Host "¿Dónde quedará el formulario del prestador cada mes?" -ForegroundColor Cyan
Write-Host "  Escriba la ruta de la carpeta (o del archivo), o arrástrela a esta ventana y presione Enter."
if ($esServidor) { Write-Host "  Si es una carpeta de red, el servidor (su cuenta de equipo) debe poder leerla." }
Write-Host "  Enter sin escribir nada: se omite y se elige el archivo en la primera carga."
for ($i = 0; $i -lt 3; $i++) {
    if ($Formulario -or $SinPreguntas) { break }
    $r = Preguntar "Ruta del formulario" ""
    if (-not $r) { break }
    if (Test-Path -LiteralPath $r) { $Formulario = (Resolve-Path -LiteralPath $r).Path; break }
    if ($esServidor -and (Preguntar "La carpeta $r no existe. ¿Crearla?" "S") -match "^[sS]") {
        New-Item -ItemType Directory -Force -Path $r | Out-Null
        $Formulario = (Resolve-Path -LiteralPath $r).Path
        break
    }
    Write-Host "  No encuentro $r. Revise la ruta e intente de nuevo." -ForegroundColor Yellow
}
if ($Formulario) {
    for ($i = 0; $i -lt 3 -and -not $Prestador; $i++) { $Prestador = Preguntar "Nombre corto del prestador (p. ej. imevi)" "" }
    $VersionFormulario = Preguntar "Versión del formulario" $VersionFormulario
    $quienCarga = "carga automática del servidor"
    if (-not $esServidor) { $quienCarga = Preguntar "Su nombre (queda registrado en cada carga)" $env:USERNAME }
}
Write-Host ""
Write-Host "  Se instala en:  $Destino"
Write-Host "  Datos en:       $Datos"
New-Item -ItemType Directory -Force -Path $Destino | Out-Null

# ---------------------------------------------------------------- 1. Python
Paso 1 "Python"
$py = Buscar-Python
if (-not $py) {
    $instalador = Get-ChildItem (Join-Path $Paquete "python") -Filter "python-*-amd64.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $instalador) { throw "Este equipo no tiene Python 3.11 o 3.12 y el paquete no trae el instalador (carpeta python)." }
    $dirPy = Join-Path $Destino "python311"
    Write-Host "  Instalando $($instalador.Name) dentro de la carpeta de la aplicación (1-2 minutos)…"
    $todos = 0
    if ($esServidor) { $todos = 1 }
    $argumentos = "/quiet InstallAllUsers=$todos PrependPath=0 Include_launcher=0 Include_test=0 Include_doc=0 Shortcuts=0 AssociateFiles=0 TargetDir=`"$dirPy`""
    $p = Start-Process -FilePath $instalador.FullName -ArgumentList $argumentos -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "El instalador de Python terminó con código $($p.ExitCode)." }
    $py = Buscar-Python
    if (-not $py) { throw "Python no quedó disponible en $dirPy." }
}
Write-Host "  Python $(Version-Python $py.Exe $py.Extra) listo."

# ---------------------------------------------------------------- 2. Aplicación
Paso 2 "Copiando la aplicación"
$app = Join-Path $Destino "app"
Get-ScheduledTask -TaskName "ValorSalud" -ErrorAction SilentlyContinue | Stop-ScheduledTask -ErrorAction SilentlyContinue
# /MIR deja app\ igual al paquete; /XF .env conserva la configuración de una instalación anterior
robocopy (Join-Path $Paquete "app") $app /MIR /XF .env /XD __pycache__ /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "No se pudo copiar la aplicación (robocopy, código $LASTEXITCODE)." }
# formulario sintético de prueba dentro de la instalación, para «Verificar instalación» en cualquier momento
if (Test-Path (Join-Path $Paquete "prueba")) {
    robocopy (Join-Path $Paquete "prueba") (Join-Path $app "instalacion\prueba") /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
}
$global:LASTEXITCODE = 0
Write-Host "  Listo."

# ---------------------------------------------------------------- 3. Librerías
Paso 3 "Instalando las librerías (1-3 minutos)"
$venv = Join-Path $Destino "venv"
$vpy = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $vpy)) {
    & $py.Exe @($py.Extra) -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el entorno de Python en $venv." }
}
$wheels = Join-Path $Paquete "wheels"
if (Test-Path $wheels) {
    & $vpy -m pip install --no-index --find-links $wheels -r (Join-Path $app "requirements.txt") --disable-pip-version-check -q
} else {
    Write-Host "  El paquete no trae las librerías: se descargan de internet…"
    & $vpy -m pip install -r (Join-Path $app "requirements.txt") --disable-pip-version-check -q
}
if ($LASTEXITCODE -ne 0) { throw "No se pudieron instalar las librerías." }
Write-Host "  Listo."

# ---------------------------------------------------------------- 4. Configuración
Paso 4 "Carpeta de datos y configuración"
New-Item -ItemType Directory -Force -Path $Datos | Out-Null
$envFile = Join-Path $app ".env"
if (Test-Path $envFile) {
    Write-Host "  Se conserva la configuración de la instalación anterior."
} else {
    Escribir-Utf8 $envFile ((@(
        "# Configuración de Valor en Salud · Retina (instalación $Modo del $(Get-Date -Format 'yyyy-MM-dd'))",
        "VLM_DATA_ROOT=$Datos",
        "VLM_PUERTO=$Puerto",
        "VLM_CARGA_HABILITADA=1",
        "VLM_EJECUCION_HABILITADA=1",
        "# Opcionales: PIN para cargar formularios y PIN para ver nombres y documentos",
        "# VLM_UPLOAD_PIN=",
        "# VLM_PIN_IDENTIFICACION="
    ) -join "`r`n") + "`r`n")
}
Write-Host "  Listo."

# ---------------------------------------------------------------- 5. Accesos y lanzadores
Paso 5 "Accesos"
$https = (Test-Path (Join-Path $Paquete "certificado\cert.pem")) -and (Test-Path (Join-Path $Paquete "certificado\key.pem"))
$ssl = ""
$protocolo = "http"
if ($https) {
    $dirCert = Join-Path $Destino "certificado"
    New-Item -ItemType Directory -Force -Path $dirCert | Out-Null
    Copy-Item (Join-Path $Paquete "certificado\*.pem") $dirCert -Force
    $ssl = " --server.sslCertFile `"$dirCert\cert.pem`" --server.sslKeyFile `"$dirCert\key.pem`""
    $protocolo = "https"
}
$direccion = "127.0.0.1"
if ($esServidor) { $direccion = "0.0.0.0" }
$comandoApp = "`"%~dp0venv\Scripts\python.exe`" -m streamlit run dashboard\app.py --server.address $direccion --server.port $Puerto --server.headless true$ssl"
$verificarPuerto = "`"%~dp0venv\Scripts\python.exe`" -c `"import socket,sys; s=socket.socket(); sys.exit(0 if s.connect_ex(('127.0.0.1',$Puerto))==0 else 1)`""

# Abrir tablero.bat: si ya está corriendo solo abre el navegador; si no, lo arranca en una ventana minimizada
Escribir-Utf8 (Join-Path $Destino "Abrir tablero.bat") ((@(
    "@echo off",
    "title Valor en Salud",
    "cd /d `"%~dp0app`"",
    "$verificarPuerto",
    "if %errorlevel%==0 (start `"`" ${protocolo}://localhost:$Puerto & exit /b)",
    "start `"Valor en Salud - cierre esta ventana para apagar el tablero`" /min cmd /c `"$comandoApp`"",
    "set /a intentos=0",
    ":esperar",
    "timeout /t 2 /nobreak >nul",
    "set /a intentos+=1",
    "$verificarPuerto",
    "if %errorlevel%==0 goto abrir",
    "if %intentos% lss 60 goto esperar",
    "echo El tablero no arranco en 2 minutos. Revise la ventana minimizada 'Valor en Salud' en la barra de tareas.",
    "pause",
    "exit /b 1",
    ":abrir",
    "start `"`" ${protocolo}://localhost:$Puerto"
) -join "`r`n") + "`r`n")
Escribir-Utf8 (Join-Path $Destino "Cargar formulario.bat") ((@(
    "@echo off",
    "title Valor en Salud - Cargar formulario",
    "`"%~dp0venv\Scripts\python.exe`" `"%~dp0app\tools\cargar_formulario.py`" --abrir %*",
    "echo.",
    "pause"
) -join "`r`n") + "`r`n")
Escribir-Utf8 (Join-Path $Destino "Verificar instalacion.bat") ((@(
    "@echo off",
    "chcp 65001 >nul",
    "title Valor en Salud - Verificar instalación",
    "`"%~dp0venv\Scripts\python.exe`" `"%~dp0app\instalacion\verificar_instalacion.py`" --prueba `"%~dp0app\instalacion\prueba`" --sin-puerto",
    "echo.",
    "pause"
) -join "`r`n") + "`r`n")
Escribir-Utf8 (Join-Path $Destino "Desinstalar.bat") ((@(
    "@echo off",
    "powershell -NoProfile -ExecutionPolicy Bypass -File `"%~dp0app\instalacion\desinstalar.ps1`" -Destino `"%~dp0.`"",
    "pause"
) -join "`r`n") + "`r`n")

$escritorio = [Environment]::GetFolderPath("Desktop")
$menu = Join-Path ([Environment]::GetFolderPath("Programs")) "Valor en Salud"
if ($esServidor) {
    $escritorio = [Environment]::GetFolderPath("CommonDesktopDirectory")
    $menu = Join-Path ([Environment]::GetFolderPath("CommonPrograms")) "Valor en Salud"
    Acceso "Valor en Salud - Cargar formulario" (Join-Path $Destino "Cargar formulario.bat") @($escritorio, $menu)
} else {
    Acceso "Valor en Salud" (Join-Path $Destino "Abrir tablero.bat") @($escritorio, $menu) -Minimizado
    Acceso "Valor en Salud - Cargar formulario" (Join-Path $Destino "Cargar formulario.bat") @($escritorio, $menu)
}
Acceso "Verificar instalación" (Join-Path $Destino "Verificar instalacion.bat") @($menu)
Acceso "Desinstalar Valor en Salud" (Join-Path $Destino "Desinstalar.bat") @($menu)
Write-Host "  Accesos creados en el escritorio y en el menú Inicio."

# ---------------------------------------------------------------- 6. Formulario anclado y servicio
Paso 6 "Formulario anclado y servicio"
$anclado = $false
if ($Formulario) {
    & $vpy (Join-Path $app "tools\cargar_formulario.py") --solo-anclar --sin-preguntas --fuente $Formulario `
        --prestador $Prestador --version $VersionFormulario --usuario $quienCarga
    $anclado = ($LASTEXITCODE -eq 0)
    if (-not $anclado) { Write-Host "  No se pudo anclar el formulario: se elegirá en la primera carga." -ForegroundColor Yellow }
} else {
    Write-Host "  Sin ruta del formulario: se elegirá en la primera carga."
}
if ($esServidor) {
    $ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
        -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
    $principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Limited
    $argsApp = "-m streamlit run dashboard\app.py --server.address 0.0.0.0 --server.port $Puerto --server.headless true$($ssl.Replace('%~dp0', ''))"
    $accion = New-ScheduledTaskAction -Execute $vpy -WorkingDirectory $app -Argument $argsApp
    Register-ScheduledTask -TaskName "ValorSalud" -Action $accion -Trigger (New-ScheduledTaskTrigger -AtStartup) `
        -Settings $ajustes -Principal $principal -Force | Out-Null
    Get-NetFirewallRule -DisplayName "Valor en Salud" -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    New-NetFirewallRule -DisplayName "Valor en Salud" -Direction Inbound -Protocol TCP -LocalPort $Puerto -Action Allow -Profile Domain,Private | Out-Null
    Start-ScheduledTask -TaskName "ValorSalud"
    Write-Host "  Servicio «ValorSalud» activo: arranca solo con el servidor y se reinicia si falla."
    Write-Host "  Firewall: puerto $Puerto abierto para la red interna."

    if ($anclado) {
        $accionCarga = New-ScheduledTaskAction -Execute $vpy -WorkingDirectory $app -Argument "tools\cargar_formulario.py --sin-preguntas"
        Register-ScheduledTask -TaskName "ValorSalud - Carga diaria" -Action $accionCarga -Trigger (New-ScheduledTaskTrigger -Daily -At "05:30") `
            -Settings (New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2)) -Principal $principal -Force | Out-Null
        Write-Host "  Carga automática: cada día a las 5:30 se procesa el formulario más reciente de $Formulario (si es nuevo)."
    }
}

# ---------------------------------------------------------------- 7. Verificación
if ($SinVerificacion) {
    Paso 7 "Verificación omitida"
} else {
    Paso 7 "Verificando la instalación con un formulario de prueba (1-2 minutos)"
    $argsVerif = @((Join-Path $app "instalacion\verificar_instalacion.py"), "--prueba", (Join-Path $Paquete "prueba"), "--puerto", $Puerto, "--breve")
    if ($esServidor) { $argsVerif += "--sin-puerto" }     # el servicio ya está usando el puerto
    & $vpy @argsVerif
    if ($LASTEXITCODE -ne 0) { Write-Host "  La verificación encontró problemas: copie el mensaje de arriba y envíelo a soporte." -ForegroundColor Yellow }
}

# ---------------------------------------------------------------- Final
Write-Host ""
Write-Host "==============================================" -ForegroundColor Green
Write-Host "  Instalación terminada" -ForegroundColor Green
Write-Host "==============================================" -ForegroundColor Green
if ($esServidor) {
    $nombre = $env:COMPUTERNAME
    try { $nombre = [System.Net.Dns]::GetHostEntry($env:COMPUTERNAME).HostName } catch { }
    Write-Host ""
    Write-Host "  Comparta esta dirección con los usuarios:" -ForegroundColor Green
    Write-Host "     ${protocolo}://${nombre}:$Puerto" -ForegroundColor White
    Write-Host ""
    Write-Host "  Cargar un formulario: «Valor en Salud - Cargar formulario» en el escritorio, o desde la aplicación (Pipeline de datos)."
} else {
    Write-Host ""
    Write-Host "  En el escritorio quedaron dos accesos: «Valor en Salud» (el tablero) y «Valor en Salud - Cargar formulario»."
    if (-not $SinPreguntas) {
        $r = Read-Host "  ¿Cargar ahora el formulario del prestador? [S/n]"
        if ($r -eq "" -or $r -match "^[sS]") {
            & $vpy (Join-Path $app "tools\cargar_formulario.py")   # con la ruta anclada no pregunta nada
        }
    }
    Start-Process (Join-Path $Destino "Abrir tablero.bat") -WindowStyle Minimized
    Write-Host "  Abriendo el tablero en el navegador…"
}
