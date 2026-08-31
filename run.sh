#!/usr/bin/env bash
set -e
source .venv/bin/activate 2>/dev/null || true
mkdir -p out
echo "### 1 PROBE";    python pipeline/01_probe.py 2>&1 | tee out/probe.log
echo "### 3 SIGNAL";   python pipeline/02_signal.py
echo "### 4 SCORE";    python pipeline/03_score.py
echo "### 5 ENRICH";   python pipeline/04_enrich.py
echo "### 6 BUYERS";   python pipeline/05_buyers.py
echo "### 7 COMPOSE";  python pipeline/06_compose.py
echo "### 8 ECON";     python pipeline/07_economics.py
