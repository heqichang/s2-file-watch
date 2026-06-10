@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================
echo   Windows 文件实时监控工具 - 启动脚本
echo ========================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.8+
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

if not exist "venv" (
    echo [信息] 首次运行，正在创建虚拟环境...
    python -m venv venv
    if errorlevel 1 (
        echo [错误] 创建虚拟环境失败
        pause
        exit /b 1
    )
    echo [信息] 虚拟环境创建完成
)

echo [信息] 激活虚拟环境...
call venv\Scripts\activate.bat

echo [信息] 检查并安装依赖...
pip install -r requirements.txt
if errorlevel 1 (
    echo [错误] 依赖安装失败
    pause
    exit /b 1
)

echo.
echo [信息] 启动程序...
python main.py

if errorlevel 1 (
    echo.
    echo [错误] 程序运行出错
    pause
)
