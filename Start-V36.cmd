@echo off
setlocal
cd /d "%~dp0"
set "DAYLINE_DEVICE=cuda"
if not defined DAYLINE_CUDA_LIB set "DAYLINE_CUDA_LIB=%USERPROFILE%\Desktop\windows-ai-assistant\runtime\Ollama\lib\ollama\cuda_v12"
set "PY=%USERPROFILE%\anaconda3\python.exe"
if not exist "%PY%" goto missing
echo Dayline - keep this window open. Press Ctrl+C to stop.
"%PY%" -I -B -c "import sys,runpy,pathlib;sys.path.insert(0,str(pathlib.Path.cwd()));sys.path.append(str(pathlib.Path.home()/'AppData/Local/Programs/Python/Python311/Lib/site-packages'));runpy.run_module('app.intent_lab',run_name='__main__')"
if errorlevel 1 pause
exit /b
:missing
echo Python not found. See README.txt
pause
