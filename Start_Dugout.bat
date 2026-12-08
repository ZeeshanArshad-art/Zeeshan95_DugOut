@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto dependencies
echo Setting up The Dugout with Python 3.12...
py -3.12 -m venv .venv 2>nul
if not errorlevel 1 goto dependencies
python -c "import sys; sys.exit(sys.version_info < (3, 12))" 2>nul
if errorlevel 1 goto missing
python -m venv .venv
if errorlevel 1 goto error
:dependencies
"%PY%" -c "import scipy, fastapi, pydantic, uvicorn, numpy, pandas, pytest, httpx; assert (fastapi.__version__, pydantic.__version__, uvicorn.__version__) == ('0.141.1','2.13.4','0.52.1')" >nul 2>&1
if not errorlevel 1 goto start
echo Installing packages. Internet is needed for this step.
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto error
:start
echo Open http://127.0.0.1:8000/builder if the browser does not start.
echo Press Ctrl+C to stop the server.
"%PY%" run.py
if errorlevel 1 goto error
exit /b 0
:missing
echo Install Python 3.12 from python.org and enable the Python launcher.
pause
exit /b 1
:error
echo Setup or startup failed. See the message above and the README.
pause
exit /b 1
