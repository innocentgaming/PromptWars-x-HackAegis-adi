# Development Guide

## Prerequisites
- Python 3.12+
- Node.js 20+ & npm 10+
- Git

## Local Setup
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
cd apps\web; npm install
```

## Verification Commands
```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\python.exe -m pytest -v
cd apps\web; npm test; npm run lint; npm run build
```
