# FULL RUN - final deliverable
$env:CO_LIMIT="200"; $env:P_LIMIT="200"; $env:B_LIMIT="100"
$env:MOVER_LIMIT="200"; $env:CO_NAMES="100"; $env:ENRICH_N="25"
New-Item -ItemType Directory -Force -Path out | Out-Null
.venv\Scripts\python.exe pipeline\02_signal.py    2>&1 | Tee-Object out\signal.log
.venv\Scripts\python.exe pipeline\03_score.py     2>&1 | Tee-Object out\score.log
.venv\Scripts\python.exe pipeline\05_buyers.py    2>&1 | Tee-Object out\buyers.log
.venv\Scripts\python.exe pipeline\06_compose.py   2>&1 | Tee-Object out\emails.log
.venv\Scripts\python.exe pipeline\07_economics.py 2>&1 | Tee-Object out\econ.log
.venv\Scripts\python.exe pipeline\08_deliverable.py
