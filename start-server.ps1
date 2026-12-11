$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\server"
if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
  $python = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
  if (-not (Test-Path $python)) { throw "没找到 Python 3.12" }
  & $python -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
}
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
