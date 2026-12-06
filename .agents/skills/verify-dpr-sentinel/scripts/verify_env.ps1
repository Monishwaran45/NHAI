param(
  [Parameter(Mandatory = $true)]
  [ValidateSet("launch", "doctor", "cleanup")]
  [string]$Action,

  [Parameter(Mandatory = $true)]
  [string]$EvidenceDir,

  [int]$BackendPort = 18000,
  [int]$FrontendPort = 15173
)

$ErrorActionPreference = "Stop"
$RepoRoot = "c:\projects\NHAI"
$BackendDir = Join-Path $RepoRoot "dpr-sentinel-backend"
$FrontendDir = Join-Path $RepoRoot "dpr-sentinel-frontend"
$PidsFile = Join-Path $EvidenceDir "pids.json"

function Wait-HttpOk {
  param([string]$Url, [int]$TimeoutSec = 30)
  $deadline = (Get-Date).AddSeconds($TimeoutSec)
  while ((Get-Date) -lt $deadline) {
    try {
      $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
      if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 300) {
        return $resp
      }
    } catch {
      Start-Sleep -Milliseconds 400
    }
  }
  throw "Timed out waiting for $Url"
}

if ($Action -eq "launch") {
  New-Item -ItemType Directory -Force -Path $EvidenceDir | Out-Null
  $DataDir = Join-Path $EvidenceDir "isolated_data"
  if (Test-Path $DataDir) { Remove-Item -Recurse -Force $DataDir }
  New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
  $DbPath = Join-Path $DataDir "dpr_sentinel.sqlite3"

  $env:DPR_DATA_DIR = $DataDir
  $env:DPR_DB_PATH = $DbPath
  $backendOut = Join-Path $EvidenceDir "backend.stdout.log"
  $backendErr = Join-Path $EvidenceDir "backend.stderr.log"
  $backendProc = Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "dpr_sentinel.api.app:app", "--host", "127.0.0.1", "--port", "$BackendPort" `
    -WorkingDirectory $BackendDir `
    -RedirectStandardOutput $backendOut `
    -RedirectStandardError $backendErr `
    -PassThru -WindowStyle Hidden

  $env:VITE_API_PROXY_TARGET = "http://127.0.0.1:$BackendPort"
  $frontendOut = Join-Path $EvidenceDir "frontend.stdout.log"
  $frontendErr = Join-Path $EvidenceDir "frontend.stderr.log"
  $frontendProc = Start-Process -FilePath "cmd.exe" `
    -ArgumentList "/c", "npx vite --host 127.0.0.1 --port $FrontendPort --strictPort" `
    -WorkingDirectory $FrontendDir `
    -RedirectStandardOutput $frontendOut `
    -RedirectStandardError $frontendErr `
    -PassThru -WindowStyle Hidden

  $meta = @{
    backendPid = $backendProc.Id
    frontendPid = $frontendProc.Id
    backendPort = $BackendPort
    frontendPort = $FrontendPort
    dataDir = $DataDir
    dbPath = $DbPath
    backendUrl = "http://127.0.0.1:$BackendPort"
    frontendUrl = "http://127.0.0.1:$FrontendPort"
  }
  $meta | ConvertTo-Json | Set-Content -Path $PidsFile -Encoding UTF8

  try {
    Wait-HttpOk -Url "http://127.0.0.1:$BackendPort/health" -TimeoutSec 25 | Out-Null
    Wait-HttpOk -Url "http://127.0.0.1:$FrontendPort/" -TimeoutSec 25 | Out-Null
  } catch {
    & $PSCommandPath -Action cleanup -EvidenceDir $EvidenceDir
    throw
  }

  Write-Output ($meta | ConvertTo-Json -Compress)
  while (-not $backendProc.HasExited -and -not $frontendProc.HasExited) {
    Start-Sleep -Seconds 1
  }
}
elseif ($Action -eq "doctor") {
  if (-not (Test-Path $PidsFile)) {
    throw "No pids.json found at $PidsFile. Run -Action launch first."
  }
  $meta = Get-Content $PidsFile -Raw | ConvertFrom-Json
  $bAlive = $null -ne (Get-Process -Id $meta.backendPid -ErrorAction SilentlyContinue)
  $fAlive = $null -ne (Get-Process -Id $meta.frontendPid -ErrorAction SilentlyContinue)
  $health = Invoke-RestMethod -Uri "$($meta.backendUrl)/health" -TimeoutSec 3
  $rules = Invoke-RestMethod -Uri "$($meta.backendUrl)/rules" -TimeoutSec 3
  $ui = Invoke-WebRequest -Uri "$($meta.frontendUrl)/" -UseBasicParsing -TimeoutSec 3
  $report = @{
    backendPidAlive = $bAlive
    frontendPidAlive = $fAlive
    health = $health
    rulesVersion = $rules.version
    rulesCount = $rules.rules.Count
    frontendStatus = $ui.StatusCode
    dbExists = (Test-Path $meta.dbPath)
  }
  Write-Output ($report | ConvertTo-Json -Compress)
}
elseif ($Action -eq "cleanup") {
  if (Test-Path $PidsFile) {
    $meta = Get-Content $PidsFile -Raw | ConvertFrom-Json
    foreach ($procId in @($meta.frontendPid, $meta.backendPid)) {
      if ($procId) {
        try {
          & taskkill /PID $procId /T /F 2>$null | Out-Null
        } catch {}
      }
    }
    if ($meta.dataDir -and (Test-Path $meta.dataDir)) {
      Remove-Item -Recurse -Force $meta.dataDir -ErrorAction SilentlyContinue
    }
    Remove-Item -Force $PidsFile -ErrorAction SilentlyContinue
  }
  Write-Output "Cleaned up verification processes and isolated data directory; evidence preserved in $EvidenceDir"
}
