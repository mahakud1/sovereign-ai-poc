# Shows every network connection opened by Ollama, Python (the app) and Streamlit.
# Run during the demo in a PowerShell window:   powershell -ExecutionPolicy Bypass -File .\network_check.ps1
# Expected result: only 127.0.0.1 (localhost) addresses.

$procs = Get-Process -Name ollama, "ollama app", python, pythonw, streamlit -ErrorAction SilentlyContinue
if (-not $procs) { Write-Host "Ollama / app not running." -ForegroundColor Yellow; exit }

while ($true) {
    Clear-Host
    Write-Host "Sovereign AI POC - live network connections  ($(Get-Date -Format T))" -ForegroundColor Cyan
    Write-Host "Press Ctrl+C to stop.`n"
    $ids = (Get-Process -Name ollama, "ollama app", python, pythonw, streamlit -ErrorAction SilentlyContinue).Id
    $conns = Get-NetTCPConnection -ErrorAction SilentlyContinue |
        Where-Object { $ids -contains $_.OwningProcess -and $_.State -in 'Listen','Established' } |
        Select-Object @{n='Process';e={(Get-Process -Id $_.OwningProcess).ProcessName}},
                      LocalAddress, LocalPort, RemoteAddress, RemotePort, State
    $conns | Format-Table -AutoSize
    $external = $conns | Where-Object {
        $_.State -eq 'Established' -and $_.RemoteAddress -notin '127.0.0.1','::1','0.0.0.0','::'
    }
    if ($external) {
        Write-Host "WARNING: external connections found (see above)." -ForegroundColor Red
    } else {
        Write-Host "OK: no external connections - all traffic stays on this laptop." -ForegroundColor Green
    }
    Start-Sleep -Seconds 3
}
