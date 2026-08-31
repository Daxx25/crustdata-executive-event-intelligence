# Pushing to GitHub

## 1. Tidy the folder

```powershell
cd $HOME\liquidity-signal
mkdir _probes -Force
Move-Item pipeline\01*_*.py, pipeline\04b_check.py _probes\ -Force -ErrorAction SilentlyContinue
```

Copy `README.md`, `.gitignore`, `.env.example` into the project root.

## 2. CRITICAL — check your keys aren't going up

```powershell
Get-Content .gitignore | Select-String "^\.env$"
```

Must print `.env`. If it doesn't, stop and fix it.

## 3. Init and commit

```powershell
git init
git add .
git status
```

**Read the `git status` output before committing.** If `.env`, `cache/`, or
`db/pipeline.db` appear, do not continue — the .gitignore isn't in the right place.

The only thing under `out/` that should be listed is the `.xlsx`.

```powershell
git commit -m "GTM experiment: executive transition signals on the Crustdata API"
```

## 4. Create the repo and push

```powershell
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/crustdata-executive-event-intelligence.git
git push -u origin main
```

Create the empty repo at github.com/new first. Don't let GitHub add a README or
.gitignore — you already have both.

## 5. Verify

Open the repo in a browser and confirm:

- No `.env` file anywhere
- `out/Crustdata_Executive_Event_Intelligence.xlsx` is present and downloadable
- `_probes/` is there (it's evidence of the schema discovery, not clutter)

## If a key was already committed

Rotate it at the provider immediately. Rewriting git history doesn't help once a
key is public — it's already been scraped.
