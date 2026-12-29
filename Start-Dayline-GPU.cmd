@echo off
setlocal
set "DAYLINE_DEVICE=cuda"
if not defined DAYLINE_CUDA_LIB set "DAYLINE_CUDA_LIB=%USERPROFILE%\Desktop\windows-ai-assistant\runtime\Ollama\lib\ollama\cuda_v12"
cd /d "%~dp0"
if exist "Start-Dayline.cmd" (
  call "Start-Dayline.cmd"
) else (
  python -m app.local_agenda
  if errorlevel 1 pause
)
