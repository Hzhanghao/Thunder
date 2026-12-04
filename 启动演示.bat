@echo off
chcp 936 >nul
cd /d "%~dp0"
title 手语辅助演示 - Thunder
python --version >nul 2>&1
if errorlevel 1 (
  echo [错误] 找不到 python 命令。请安装 Python 并勾选 Add to PATH。
  pause
  exit /b 1
)
python -c "import socket,sys; s=socket.socket(); s.settimeout(0.4); sys.exit(0 if s.connect_ex(('127.0.0.1',8766))==0 else 1)"
if not errorlevel 1 goto already
echo 正在启动本地服务器...
start "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 2; Start-Process 'http://localhost:8766/'"
python -I "工具\本地服务器.py" 8766 "."
echo.
echo 服务器已停止，关闭窗口即可。
pause
exit /b 0

:already
echo 本地服务器已在运行，正在打开网页...
start "" "http://localhost:8766/"
timeout /t 2 >nul
exit /b 0
