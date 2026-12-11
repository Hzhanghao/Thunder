@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 手语动作编辑器

echo ============================================
echo    手语动作编辑器 - 启动中
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo [出错了] 没有找到 Python。
  echo 去 https://www.python.org/downloads/ 安装，安装第一页勾选 "Add python.exe to PATH"。
  echo.
  pause
  exit /b 1
)

rem 检查本地服务是否已经在跑（8000 端口）
powershell -NoProfile -Command "try{(New-Object Net.Sockets.TcpClient).Connect('127.0.0.1',8000);exit 0}catch{exit 1}" >nul 2>nul
if errorlevel 1 (
  echo [1/2] 本地服务没开，正在启动...
  start "手语服务" /min python 启动服务.py 8000
  echo       等待服务就绪...
  powershell -NoProfile -Command "for($i=0;$i -lt 40;$i++){try{(New-Object Net.Sockets.TcpClient).Connect('127.0.0.1',8000);exit 0}catch{Start-Sleep -Milliseconds 250}};exit 1" >nul 2>nul
) else (
  echo [1/2] 本地服务已经在运行
)

echo [2/2] 打开手语动作编辑器...
start "" "http://localhost:8000/网页/动作编辑器.html"

echo.
echo --------------------------------------------
echo  编辑器已打开。
echo  如果浏览器没弹出来，手动访问：
echo  http://localhost:8000/网页/动作编辑器.html
echo.
echo  服务窗口在任务栏（最小化），关掉它就等于关服务。
echo --------------------------------------------
timeout /t 3 >nul
exit /b 0
