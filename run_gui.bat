@echo off
chcp 65001 >nul
echo ============================================
echo 逐飞资源管理器 - 启动中...
echo ============================================
echo.

REM 检查 PyQt5
pip show PyQt5 >nul 2>&1
if errorlevel 1 (
    echo 首次运行，正在安装依赖...
    pip install -r requirements_gui.txt
    echo.
)

echo 启动图形界面...
python seekfree_gui.py

pause
