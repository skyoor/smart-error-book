@echo off
chcp 65001 >nul
title 智能错题本 - 启动中...

echo.
echo   📖 智能错题本
echo   ============
echo.

:: 检查 Python 是否安装
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo   ❌ 未检测到 Python，请先安装！
    echo.
    echo   下载地址：https://www.python.org/downloads/
    echo   安装时请勾选 "Add Python to PATH"
    echo.
    pause
    exit /b
)

echo   ✅ Python 已检测到
echo   📦 正在安装依赖（首次运行需要）...
pip install -r requirements.txt -q 2>nul

echo   🚀 正在启动服务...
echo.
echo   ╔══════════════════════════════════════╗
echo   ║  浏览器打开: http://localhost:8000  ║
echo   ║  按 Ctrl+C 可以停止服务             ║
echo   ╚══════════════════════════════════════╝
echo.

start "" http://localhost:8000
python main.py
pause
