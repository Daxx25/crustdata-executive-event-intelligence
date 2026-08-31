# SMOKE TEST - tiny limits, ~2 credits total
$env:CO_LIMIT="10"; $env:P_LIMIT="10"; $env:B_LIMIT="10"
$env:MOVER_LIMIT="10"; $env:CO_NAMES="10"; $env:ENRICH_N="2"
New-Item -ItemType Directory -Force -Path out | Out-Null
Write-Host "`n--- 02 SIGNAL ---" -ForegroundColor Cyan
.venv\Scripts\python.exe pipeline\02_signal.py
Write-Host "`n--- 03 SCORE ---" -ForegroundColor Cyan
.venv\Scripts\python.exe pipeline\03_score.py
Write-Host "`n--- 05 BUYERS ---" -ForegroundColor Cyan
.venv\Scripts\python.exe pipeline\05_buyers.py
Write-Host "`n--- 06 COMPOSE ---" -ForegroundColor Cyan
.venv\Scripts\python.exe pipeline\06_compose.py
Write-Host "`n--- 07 ECONOMICS ---" -ForegroundColor Cyan
.venv\Scripts\python.exe pipeline\07_economics.py
Write-Host "`n--- 08 DELIVERABLE ---" -ForegroundColor Cyan
.venv\Scripts\python.exe pipeline\08_deliverable.py
