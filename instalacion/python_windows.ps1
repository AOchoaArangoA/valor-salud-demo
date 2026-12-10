<#
  Consigue Python 3.11 o 3.12 sin que el usuario tenga que instalarlo. Lo usan instalar.ps1 y preparar_paquete.ps1.

  Orden:
    1. El Python propio de la carpeta destino, si ya está (reinstalación).
    2. El Python comprimido que trae el paquete (python\python.<versión>.nupkg): se extrae en la carpeta destino sin
       registrarlo en Windows, así no choca con otro Python del equipo. Es el camino normal de la instalación.
    3. Sin paquete (p. ej. al armarlo): un Python 3.11/3.12 que ya esté en el equipo.
    4. Descarga del mismo Python comprimido desde nuget.org (paquete oficial de python.org), extraído igual.
    5. winget y, por último, el instalador oficial de python.org.
  Devuelve @{ Exe = <ruta o "py">; Extra = @(<argumentos, p. ej. "-3.11">) } o lanza un error claro.
#>

$script:VersionPython = "3.11.9"   # última 3.11 con instalador para Windows; las librerías se probaron con 3.11

function Version-Python($exe, $extra) {
    try {
        $v = & $exe @extra -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -eq 0) { return ($v | Select-Object -First 1).Trim() }
    } catch { }
    return $null
}

function Buscar-Python($DirDestino) {
    $propio = Join-Path $DirDestino "python.exe"
    if (Test-Path $propio) { return @{ Exe = $propio; Extra = @() } }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($v in @("3.11", "3.12")) {
            if ((Version-Python "py" @("-$v")) -eq $v) { return @{ Exe = "py"; Extra = @("-$v") } }
        }
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and ((Version-Python $cmd.Source @()) -in @("3.11", "3.12"))) { return @{ Exe = $cmd.Source; Extra = @() } }
    # rutas habituales de una instalación con winget o python.org que todavía no esté en el PATH de esta ventana
    foreach ($base in @("$env:LOCALAPPDATA\Programs\Python", "$env:ProgramFiles")) {
        foreach ($d in @("Python311", "Python312")) {
            $exe = Join-Path $base "$d\python.exe"
            if (Test-Path $exe) { return @{ Exe = $exe; Extra = @() } }
        }
    }
    return $null
}

function Extraer-PythonComprimido($nupkg, $DirDestino) {
    # un .nupkg es un .zip; Expand-Archive de PowerShell 5.1 solo acepta la extensión .zip
    # se extrae junto al destino (mismo disco): Move-Item no mueve carpetas entre discos distintos
    $padre = Split-Path -Parent $DirDestino
    New-Item -ItemType Directory -Force -Path $padre | Out-Null
    $tmp = Join-Path $padre ("_python_" + [guid]::NewGuid().ToString("N").Substring(0, 8))
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    $ProgressPreference = "SilentlyContinue"   # la barra de progreso hace muy lenta la extracción
    try {
        Copy-Item $nupkg (Join-Path $tmp "python.zip")
        Expand-Archive -Path (Join-Path $tmp "python.zip") -DestinationPath (Join-Path $tmp "x") -Force
        if (Test-Path $DirDestino) { Remove-Item $DirDestino -Recurse -Force }
        Move-Item (Join-Path $tmp "x\tools") $DirDestino
    } finally {
        Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
    $exe = Join-Path $DirDestino "python.exe"
    if ((Test-Path $exe) -and ((Version-Python $exe @()) -in @("3.11", "3.12"))) { return @{ Exe = $exe; Extra = @() } }
    return $null
}

function Instalar-PythonOficial($instalador, $DirDestino, [bool]$TodosLosUsuarios) {
    $todos = 0
    if ($TodosLosUsuarios) { $todos = 1 }
    $argumentos = "/quiet InstallAllUsers=$todos PrependPath=0 Include_launcher=0 Include_test=0 Include_doc=0 Shortcuts=0 AssociateFiles=0 TargetDir=`"$DirDestino`""
    $p = Start-Process -FilePath $instalador -ArgumentList $argumentos -Wait -PassThru
    return ($p.ExitCode -eq 0)
}

function Obtener-Python {
    param(
        [Parameter(Mandatory = $true)] [string]$DirDestino,   # dónde instalarlo si hay que instalarlo
        [string]$CarpetaInstaladores = "",                     # carpeta python\ del paquete (opcional)
        [switch]$TodosLosUsuarios,                             # servidor: el servicio corre con otra cuenta
        [switch]$PreferirPaquete                               # servidor: no depender de un Python de algún usuario
    )
    # 1. el Python propio de una instalación anterior
    $propio = Join-Path $DirDestino "python.exe"
    if ((Test-Path $propio) -and ((Version-Python $propio @()) -in @("3.11", "3.12"))) { return @{ Exe = $propio; Extra = @() } }

    # 2. el Python comprimido del paquete
    $comprimido = $null
    if ($CarpetaInstaladores) {
        $comprimido = Get-ChildItem $CarpetaInstaladores -Filter "python.*.nupkg" -ErrorAction SilentlyContinue | Select-Object -First 1
    }
    if ($comprimido) {
        Write-Host "  Preparando el Python que trae el paquete…"
        $py = Extraer-PythonComprimido $comprimido.FullName $DirDestino
        if ($py) { return $py }
        Write-Host "  No se pudo usar el Python del paquete; se busca otra opción." -ForegroundColor Yellow
    }

    # 3. un Python que ya esté en el equipo
    $py = Buscar-Python $DirDestino
    if ($py) { return $py }

    # 4. el mismo Python comprimido, descargado de nuget.org
    try {
        Write-Host "  Descargando Python $script:VersionPython (unos 17 MB)…"
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $ProgressPreference = "SilentlyContinue"
        $nupkg = Join-Path $env:TEMP "python.$script:VersionPython.nupkg"
        Invoke-WebRequest -Uri "https://www.nuget.org/api/v2/package/python/$script:VersionPython" -OutFile $nupkg -UseBasicParsing
        $py = Extraer-PythonComprimido $nupkg $DirDestino
        Remove-Item $nupkg -Force -ErrorAction SilentlyContinue
        if ($py) { return $py }
    } catch {
        Write-Host "  No se pudo descargar de nuget.org; se intenta con winget." -ForegroundColor Yellow
    }

    # 5. winget
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Host "  Instalando Python con winget (1-3 minutos)…"
        $alcance = "user"
        if ($TodosLosUsuarios) { $alcance = "machine" }
        & winget install --exact --id Python.Python.3.11 --scope $alcance --silent --disable-interactivity `
            --accept-package-agreements --accept-source-agreements | Out-Host
        $py = Buscar-Python $DirDestino
        if ($py) { return $py }
        Write-Host "  winget no dejó Python disponible; se intenta la descarga directa." -ForegroundColor Yellow
    }

    # 6. instalador oficial de python.org
    $url = "https://www.python.org/ftp/python/$script:VersionPython/python-$script:VersionPython-amd64.exe"
    $tmp = Join-Path $env:TEMP "python-$script:VersionPython-amd64.exe"
    Write-Host "  Descargando Python $script:VersionPython de python.org (unos 25 MB)…"
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $ProgressPreference = "SilentlyContinue"
        Invoke-WebRequest -Uri $url -OutFile $tmp -UseBasicParsing
    } catch {
        throw "No hay Python 3.11/3.12 y no se pudo descargar ($($_.Exception.Message)). Use un paquete que traiga la carpeta python\ o pida a TI acceso a python.org."
    }
    Write-Host "  Instalando Python (1-2 minutos)…"
    if (-not (Instalar-PythonOficial $tmp $DirDestino $TodosLosUsuarios.IsPresent)) { throw "El instalador de Python no terminó bien." }
    Remove-Item $tmp -Force -ErrorAction SilentlyContinue
    $py = Buscar-Python $DirDestino
    if (-not $py) { throw "Python no quedó disponible en $DirDestino." }
    return $py
}
