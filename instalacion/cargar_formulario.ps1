<#
.SYNOPSIS
  Carga un formulario de Valor en Salud y ejecuta el pipeline (opción local, sin abrir la aplicación).

.DESCRIPTION
  -Fuente puede ser el libro (.xlsm/.xlsx) o la carpeta donde el prestador deja el formulario: en una carpeta se toma
  el libro más reciente. Con -Recordar, la fuente y los datos del prestador quedan «anclados» en la carpeta de datos
  (fuente_formulario.json): las siguientes cargas solo necesitan ejecutar el script sin parámetros.
  Si el mismo archivo ya se cargó, no se vuelve a procesar (use -Forzar para cargarlo de nuevo).

.EXAMPLE
  .\cargar_formulario.ps1 -Fuente "\\servidor\compartida\Formularios" -Prestador prestador1 -Version 5.4.0 -Usuario "Ana" -Recordar
  .\cargar_formulario.ps1                     # usa la fuente anclada
  .\cargar_formulario.ps1 -Mostrar            # muestra la fuente anclada
#>
param(
    [string]$Fuente,
    [string]$Prestador,
    [string]$Version,
    [string]$Usuario,
    [string]$Ecv,
    [string]$Costos,
    [string]$Datos,
    [switch]$Recordar,
    [switch]$Forzar,
    [switch]$Mostrar
)
$ErrorActionPreference = "Stop"
# Funciona desde la carpeta de instalación (C:\ValorSalud) o desde app\instalacion
$base = $PSScriptRoot
if (-not (Test-Path (Join-Path $base "venv"))) { $base = Split-Path -Parent (Split-Path -Parent $PSScriptRoot) }
$python = Join-Path $base "venv\Scripts\python.exe"
$script = Join-Path $base "app\tools\cargar_formulario.py"
if (-not (Test-Path $python)) { throw "No encuentro la instalación (falta $python). Instale primero con «Instalar en este PC» o «Instalar en servidor»." }

$argumentos = @($script)
if ($Fuente)    { $argumentos += @("--fuente", $Fuente) }
if ($Prestador) { $argumentos += @("--prestador", $Prestador) }
if ($Version)   { $argumentos += @("--version", $Version) }
if ($Usuario)   { $argumentos += @("--usuario", $Usuario) }
if ($Ecv)       { $argumentos += @("--ecv", $Ecv) }
if ($Costos)    { $argumentos += @("--costos", $Costos) }
if ($Datos)     { $argumentos += @("--datos", $Datos) }
if ($Recordar)  { $argumentos += "--recordar" }
if ($Forzar)    { $argumentos += "--forzar" }
if ($Mostrar)   { $argumentos += "--mostrar" }

& $python @argumentos
exit $LASTEXITCODE
