<#
.SYNOPSIS
  Instala Valor en Salud · Retina en un PC con Windows desde el paquete sin conexión (INSTALAR.bat lo llama).

.DESCRIPTION
  No necesita permisos de administrador ni internet si el paquete trae las carpetas wheels\ y python\.
    1. Busca Python 3.11 o 3.12; si no hay, instala el del paquete solo para este usuario, dentro de la carpeta destino.
    2. Copia la aplicación a <Destino>\app (una reinstalación conserva el archivo .env).
    3. Crea un entorno de Python propio (<Destino>\venv) e instala las librerías del paquete.
    4. Crea la carpeta de datos y el archivo de configuración .env.
    5. Crea los accesos «Abrir tablero» y «Cargar formulario» (en la carpeta destino y en el escritorio).
    6. Verifica la instalación con el formulario de prueba sintético.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File instalar.ps1 -Paquete D:\paquete_ValorSalud_20261210
  powershell -ExecutionPolicy Bypass -File instalar.ps1 -Paquete D:\paquete -Destino D:\ValorSalud -Datos E:\DatosValorSalud -Prestador imevi
#>
param(
    [string]$Paquete = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [string]$Destino = "C:\ValorSalud",
    [string]$Datos = "",
    [string]$Prestador = "",
    [int]$Puerto = 8501,
    [switch]$SinAccesosEnEscritorio,
    [switch]$SinVerificacion
)
$ErrorActionPreference = "Stop"
$Paquete = (Resolve-Path $Paquete).Path
if (-not $Datos) { $Datos = Join-Path $Destino "datos" }

function Paso($n, $texto) { Write-Host ""; Write-Host "[$n/6] $texto" -ForegroundColor Cyan }
function Escribir-Utf8($ruta, $texto) {
    # UTF-8 sin BOM: con BOM, python-dotenv leería mal la primera variable
    [System.IO.File]::WriteAllText($ruta, $texto, (New-Object System.Text.UTF8Encoding $false))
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
    foreach ($v in @("3.11", "3.12")) {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            if ((Version-Python "py" @("-$v")) -eq $v) { return @{ Exe = "py"; Extra = @("-$v") } }
        }
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and ((Version-Python $cmd.Source @()) -in @("3.11", "3.12"))) { return @{ Exe = $cmd.Source; Extra = @() } }
    return $null
}

Write-Host "Instalación de Valor en Salud · Retina" -ForegroundColor Green
Write-Host "  Paquete:  $Paquete"
Write-Host "  Destino:  $Destino"
Write-Host "  Datos:    $Datos"
if (-not (Test-Path (Join-Path $Paquete "app\requirements.txt"))) {
    throw "No encuentro la aplicación en $Paquete\app. Ejecute INSTALAR.bat desde la carpeta del paquete."
}
New-Item -ItemType Directory -Force -Path $Destino | Out-Null

# ---------------------------------------------------------------- 1. Python
Paso 1 "Python 3.11 o 3.12"
$py = Buscar-Python
if (-not $py) {
    $instalador = Get-ChildItem (Join-Path $Paquete "python") -Filter "python-*-amd64.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $instalador) { throw "No hay Python 3.11/3.12 en este equipo y el paquete no trae el instalador (carpeta python\)." }
    $dirPy = Join-Path $Destino "python311"
    Write-Host "  Instalando $($instalador.Name) solo para este usuario en $dirPy (sin tocar el PATH)…"
    $argumentos = "/quiet InstallAllUsers=0 PrependPath=0 Include_launcher=0 Include_test=0 Include_doc=0 Shortcuts=0 AssociateFiles=0 TargetDir=`"$dirPy`""
    $p = Start-Process -FilePath $instalador.FullName -ArgumentList $argumentos -Wait -PassThru
    if ($p.ExitCode -ne 0) { throw "El instalador de Python terminó con código $($p.ExitCode)." }
    $py = Buscar-Python
    if (-not $py) { throw "Python no quedó disponible en $dirPy." }
}
Write-Host "  Usando: $($py.Exe) $($py.Extra -join ' ') (Python $(Version-Python $py.Exe $py.Extra))"

# ---------------------------------------------------------------- 2. Aplicación
Paso 2 "Copiando la aplicación"
$app = Join-Path $Destino "app"
# /MIR deja app\ idéntica al paquete; /XF .env conserva la configuración de una instalación anterior
robocopy (Join-Path $Paquete "app") $app /MIR /XF .env /XD __pycache__ /NFL /NDL /NJH /NJS /NP | Out-Null
if ($LASTEXITCODE -ge 8) { throw "robocopy no pudo copiar la aplicación (código $LASTEXITCODE)." }
$global:LASTEXITCODE = 0

# ---------------------------------------------------------------- 3. Entorno y librerías
Paso 3 "Entorno de Python y librerías"
$venv = Join-Path $Destino "venv"
$vpy = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $vpy)) {
    & $py.Exe @($py.Extra) -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el entorno de Python en $venv." }
}
$wheels = Join-Path $Paquete "wheels"
if (Test-Path $wheels) {
    Write-Host "  Instalando sin conexión desde $wheels…"
    & $vpy -m pip install --no-index --find-links $wheels -r (Join-Path $app "requirements.txt") --disable-pip-version-check -q
} else {
    Write-Host "  El paquete no trae wheels\: se descargan de internet (PyPI)…"
    & $vpy -m pip install -r (Join-Path $app "requirements.txt") --disable-pip-version-check -q
}
if ($LASTEXITCODE -ne 0) { throw "No se pudieron instalar las librerías." }

# ---------------------------------------------------------------- 4. Datos y configuración
Paso 4 "Carpeta de datos y configuración"
New-Item -ItemType Directory -Force -Path $Datos | Out-Null
$envFile = Join-Path $app ".env"
if (Test-Path $envFile) {
    Write-Host "  Se conserva la configuración existente: $envFile"
} else {
    $lineas = @(
        "# Configuración de Valor en Salud · Retina (creada por instalar.ps1 el $(Get-Date -Format 'yyyy-MM-dd'))",
        "VLM_DATA_ROOT=$Datos",
        "VLM_CARGA_HABILITADA=1",
        "VLM_EJECUCION_HABILITADA=1"
    )
    if ($Prestador) { $lineas += "VLM_PRESTADORES_ORDEN=$($Prestador.ToLower())" }
    $lineas += @("# Opcionales: PIN para cargar formularios y PIN para ver nombres y documentos", "# VLM_UPLOAD_PIN=", "# VLM_PIN_IDENTIFICACION=")
    Escribir-Utf8 $envFile (($lineas -join "`r`n") + "`r`n")
    Write-Host "  Configuración creada: $envFile"
}

# ---------------------------------------------------------------- 5. Accesos
Paso 5 "Accesos directos"
$abrir = Join-Path $Destino "Abrir tablero.bat"
Escribir-Utf8 $abrir (@(
    "@echo off",
    "rem Abre el tablero en el navegador (http://localhost:$Puerto). Cierre esta ventana para detenerlo.",
    "cd /d `"%~dp0app`"",
    "start `"`" cmd /c `"timeout /t 8 /nobreak >nul & start http://localhost:$Puerto`"",
    "`"%~dp0venv\Scripts\python.exe`" -m streamlit run dashboard\app.py --server.address 127.0.0.1 --server.port $Puerto --server.headless true",
    "pause"
) -join "`r`n")
$cargar = Join-Path $Destino "Cargar formulario.bat"
Escribir-Utf8 $cargar (@(
    "@echo off",
    "rem Carga un formulario y ejecuta el pipeline. Sin argumentos usa la fuente recordada o pide el archivo.",
    "`"%~dp0venv\Scripts\python.exe`" `"%~dp0app\tools\cargar_formulario.py`" %*",
    "pause"
) -join "`r`n")
Copy-Item (Join-Path $app "instalacion\cargar_formulario.ps1") (Join-Path $Destino "cargar_formulario.ps1") -Force
if (-not $SinAccesosEnEscritorio) {
    $shell = New-Object -ComObject WScript.Shell
    $escritorio = [Environment]::GetFolderPath("Desktop")
    foreach ($par in @(@("Valor en Salud - Tablero", $abrir), @("Valor en Salud - Cargar formulario", $cargar))) {
        $acceso = $shell.CreateShortcut((Join-Path $escritorio "$($par[0]).lnk"))
        $acceso.TargetPath = $par[1]
        $acceso.WorkingDirectory = $Destino
        $acceso.Save()
    }
    Write-Host "  Accesos creados en el escritorio."
}

# ---------------------------------------------------------------- 6. Verificación
if ($SinVerificacion) {
    Paso 6 "Verificación omitida (-SinVerificacion)"
} else {
    Paso 6 "Verificación con el formulario de prueba (sintético)"
    & $vpy (Join-Path $app "instalacion\verificar_instalacion.py") --prueba (Join-Path $Paquete "prueba") --puerto $Puerto
    if ($LASTEXITCODE -ne 0) { Write-Host "La verificación encontró problemas: revise las líneas FALLA." -ForegroundColor Yellow }
}

Write-Host ""
Write-Host "Instalación terminada." -ForegroundColor Green
Write-Host "  Abrir el tablero:   $abrir"
Write-Host "  Cargar formulario:  $cargar   (o: powershell -ExecutionPolicy Bypass -File `"$Destino\cargar_formulario.ps1`" -Fuente <archivo o carpeta> -Recordar)"
Write-Host "  Datos:              $Datos"
