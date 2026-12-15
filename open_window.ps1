# Opens the Sentinel in its own app-style window (no tabs, no address bar) once the dashboard is up.
# Edge or Chrome is used if installed, otherwise the default browser. Pass -Tab for a normal browser tab.
param([string]$Url = "http://localhost:8501", [switch]$Tab)
$ready = $false
for ($i = 0; $i -lt 90 -and -not $ready; $i++) {
    try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "$Url/_stcore/health" | Out-Null; $ready = $true }
    catch { Start-Sleep -Seconds 1 }
}
if (-not $ready) { exit 1 }
$browser = $null
if (-not $Tab) {
    $roots = @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA) | Where-Object { $_ }
    $rel = @("Microsoft\Edge\Application\msedge.exe", "Google\Chrome\Application\chrome.exe")
    foreach ($r in $rel) { foreach ($root in $roots) { $p = Join-Path $root $r; if (-not $browser -and (Test-Path $p)) { $browser = $p } } }
}
if ($browser) { Start-Process $browser -ArgumentList "--app=$Url", "--window-size=1500,950" }
else { Start-Process $Url }
