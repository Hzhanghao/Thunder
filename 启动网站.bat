@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 惊蛰网站

where python >nul 2>nul
if errorlevel 1 (
  echo [错误] 没找到 Python，请先安装并勾选 Add python.exe to PATH
  pause
  exit /b 1
)

powershell -NoProfile -Command "try{(New-Object Net.Sockets.TcpClient).Connect('127.0.0.1',8000);exit 0}catch{exit 1}" >nul 2>nul
if errorlevel 1 (
  echo 正在启动本地服务...
  start "惊蛰服务" /min python 启动服务.py 8000
  timeout /t 3 >nul
) else (
  echo 服务已在运行
)

echo 打开网站...
start "" "http://localhost:8000/网页/站/index.html"
echo.
echo 地址: http://localhost:8000/网页/站/index.html
echo 服务窗口在任务栏(惊蛰服务)，别关它。
timeout /t 4 >nul
exit /b 0
