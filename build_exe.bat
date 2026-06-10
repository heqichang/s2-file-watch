@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================
echo   打包为 Windows 可执行程序 (exe)
echo ========================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到 Python
    pause
    exit /b 1
)

if not exist "venv" (
    python -m venv venv
)
call venv\Scripts\activate.bat

pip install -r requirements.txt
pip install pyinstaller

echo.
echo [信息] 开始打包...
pyinstaller --noconfirm --clean --windowed --name "FileMonitor" --icon=NONE main.py

if errorlevel 1 (
    echo [错误] 打包失败
    pause
    exit /b 1
)

echo.
echo [成功] 打包完成！可执行文件在 dist\FileMonitor\ 目录下
pause
