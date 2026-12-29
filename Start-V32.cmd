@echo off
setlocal
cd /d "%~dp0"
set "DAYLINE_LAB=1"
if not defined DAYLINE_DEVICE set "DAYLINE_DEVICE=cuda"
if not defined DAYLINE_CUDA_LIB set "DAYLINE_CUDA_LIB=%USERPROFILE%\Desktop\windows-ai-assistant\runtime\Ollama\lib\ollama\cuda_v12"
if exist "Start-Dayline.cmd" (
  call "Start-Dayline.cmd"
) else (
  python -m app.local_agenda --lab
  if errorlevel 1 pause
)
