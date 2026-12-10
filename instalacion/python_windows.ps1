<#
  Consigue Python 3.11 o 3.12 sin que el usuario tenga que instalarlo. Lo usan instalar.ps1 y preparar_paquete.ps1.

  Orden:
    1. Un Python 3.11/3.12 que ya esté en el equipo (lanzador py, python del PATH o la carpeta destino).
    2. El instalador oficial que trae el paquete (carpeta python\), instalado en silencio dentro de la carpeta destino.
    3. winget (Windows 10/11), en silencio.
    4. Descarga del instalador oficial desde python.org, instalado en silencio dentro de la carpeta destino.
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
    $propio = Join-Path $DirDestino "python.exe"
    $hayInstalador = $CarpetaInstaladores -and (Get-ChildItem $CarpetaInstaladores -Filter "python-*-amd64.exe" -ErrorAction SilentlyContinue)
    if ($PreferirPaquete -and $hayInstalador) {
        if (Test-Path $propio) { return @{ Exe = $propio; Extra = @() } }
    } else {
        $py = Buscar-Python $DirDestino
        if ($py) { return $py }
    }

    # 2. instalador del paquete
    if ($CarpetaInstaladores) {
        $inst = Get-ChildItem $CarpetaInstaladores -Filter "python-*-amd64.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($inst) {
            Write-Host "  Instalando Python desde el paquete (1-2 minutos)…"
            if (Instalar-PythonOficial $inst.FullName $DirDestino $TodosLosUsuarios.IsPresent) {
                $py = Buscar-Python $DirDestino
                if ($py) { return $py }
            }
        }
    }

    # 3. winget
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

    # 4. descarga desde python.org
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
