
import sys, re
from pathlib import Path
from openpyxl import load_workbook

SRC = Path("out/Crustdata_Executive_Event_Intelligence.xlsx")
DST = Path("out/Crustdata_Executive_Event_Intelligence_FINAL.xlsx")
if not SRC.exists(): sys.exit(f"{SRC} not found. Run 08_deliverable.py first.")

# Firms whose business model makes transitioning executives valuable prospects.
ICP = {"betterment","wealthfront","acorns","vestwell","cais","arch","republic",
       "kalshi","current","bluevine","happen bank","every","future standard"}
NOT_A_BUYER = ("executive assistant", "ea to ")

wb = load_workbook(SRC)
if "Buyer Firm Drafts" in wb.sheetnames:
    del wb["Buyer Firm Drafts"]; print("removed empty sheet: Buyer Firm Drafts")

ws = wb["Outreach List"]
kept, dropped = [], []
for r in range(2, ws.max_row + 1):
    name, title, firm = (ws.cell(r,3).value, ws.cell(r,4).value, ws.cell(r,5).value)
    if not name or not firm: continue
    if any(x in str(title).lower() for x in NOT_A_BUYER):
        dropped.append((name, firm, "not a buyer role")); continue
    if str(firm).strip().lower() not in ICP:
        dropped.append((name, firm, "not wealth/investment ICP")); continue
    kept.append([ws.cell(r,c).value for c in range(1, ws.max_column+1)])

# claims the data does not support
FIX = [
    (r"\bnow (President|CEO|Chief[^,]*|VP[^,]*) (of|at) ", r"\1 at "),
    (r"\bmoved to a ", "is flagged as recently changing into a "),
    (r"\bmoved to ", "is flagged as recently changing roles at "),
    (r"\brecently left ", "is flagged as recently changing roles at "),
    (r"\bwho recently changed roles after a long tenure",
     "who is flagged as recently changing roles, after a long tenure at the same employer"),
]
for row in kept:
    for i, v in enumerate(row):
        if isinstance(v, str):
            for pat, rep in FIX: v = re.sub(pat, rep, v)
            row[i] = v

for r in range(ws.max_row, 1, -1): ws.delete_rows(r)
for i, row in enumerate(kept, 1):
    row[0] = i
    ws.append(row)

ws2 = wb["Qualified Targets"]
for r in range(ws2.max_row, 1, -1):
    if ws2.cell(r, 3).value in (None, ""): ws2.delete_rows(r)

wb.save(DST)
print(f"\nKept {len(kept)} ICP contacts:")
for row in kept: print(f"  {str(row[2])[:26]:<28}{row[4]}")
print(f"\nDropped {len(dropped)}:")
for n, f, why in dropped: print(f"  {str(n)[:24]:<26}{str(f)[:22]:<24}{why}")
print(f"\nWrote {DST}")
