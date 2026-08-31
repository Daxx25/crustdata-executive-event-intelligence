# Wipe results, KEEP cache (cache makes repeat searches free)
Remove-Item -Recurse -Force db\pipeline.db -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force out\* -ErrorAction SilentlyContinue
Write-Host "Cleared db/pipeline.db and out/. Cache kept." -ForegroundColor Green
