<#
  exportar_sicar.ps1 — Exporta las queries 01/02/03 de cada tienda SICAR a TSV (UTF-8).
  Uso:
    1) Copia tiendas.example.csv -> tiendas.csv y llena host/usuario (NO se sube a git).
    2) .\exportar_sicar.ps1 -Desde 2023-01-01 -Hasta 2027-01-01
  Requiere mysql.exe en el PATH (viene con MySQL Server/Workbench; ej. C:\Program Files\MySQL\MySQL Server 5.6\bin).
  Salida: .\export\<TIENDA>_<query>.tsv
#>
param(
  [string]$Desde = "2023-01-01",
  [string]$Hasta = "2027-01-01",
  [string]$Config = ".\tiendas.csv",
  [string[]]$Queries = @("01_venta_mensual_sku_segmento", "02_clientes_segmentados", "03_resumen_mensual_segmento")
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$out  = Join-Path $here "export"; New-Item -ItemType Directory -Force -Path $out | Out-Null
$tiendas = Import-Csv (Join-Path $here $Config)

# Contraseña: se pide una vez y viaja solo en variable de entorno de este proceso
$sec = Read-Host "Contraseña MySQL (Enter si cada tienda usa la misma)" -AsSecureString
$env:MYSQL_PWD = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))

$setup = Get-Content -Raw -Encoding UTF8 (Join-Path $here "00_setup_segmento_cliente.sql")
foreach ($t in $tiendas) {
  foreach ($q in $Queries) {
    $sql  = "SET @tienda='$($t.tienda)', @desde='$Desde', @hasta='$Hasta';`n" + $setup + "`n" +
            (Get-Content -Raw -Encoding UTF8 (Join-Path $here "$q.sql"))
    $tmp  = Join-Path $env:TEMP "sicar_$($t.tienda)_$q.sql"
    [IO.File]::WriteAllText($tmp, $sql, (New-Object Text.UTF8Encoding $false))
    $dest = Join-Path $out "$($t.tienda)_$q.tsv"
    Write-Host ("[{0}] {1} ..." -f $t.tienda, $q) -NoNewline
    # cmd /c para redirección byte a byte (PowerShell 5.1 escribiría UTF-16)
    cmd /c "mysql --host=$($t.host) --port=$($t.port) --user=$($t.user) --default-character-set=utf8mb4 -B $($t.db) < `"$tmp`" > `"$dest`""
    if ($LASTEXITCODE -ne 0) { Write-Host " ERROR" -ForegroundColor Red } else {
      $n = (Get-Content $dest | Measure-Object -Line).Lines - 1; Write-Host " $n filas" -ForegroundColor Green }
    Remove-Item $tmp -Force
  }
}
Remove-Item Env:\MYSQL_PWD
Write-Host "Listo -> $out"
