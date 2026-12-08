Write-Output "=== MediGrid AI Phase 1 Foundation Verification ==="
.\.venv\Scripts\ruff.exe check .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
.\.venv\Scripts\python.exe -m pytest -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Push-Location apps\web
npm test
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
npm run lint
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
npm run build
Pop-Location
