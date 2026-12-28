@echo off
rem Build the front end if needed, then run the app at http://127.0.0.1:8000
cd /d "%~dp0"
if not exist frontend\dist\index.html (
  pushd frontend
  call npm install && call npm run build
  popd
)
".venv\Scripts\python.exe" -m uvicorn app.main:create_app --factory --app-dir backend --port 8000
