@echo off
chcp 65001 >nul
title 逐飞资源管理器 - EXE打包工具

echo.
echo ╔════════════════════════════════════════════════════════╗
echo ║                                                        ║
echo ║          逐飞资源管理器 - EXE打包工具                 ║
echo ║                                                        ║
echo ╚════════════════════════════════════════════════════════╝
echo.

REM 检查Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 错误: 未找到Python
    echo 请先安装Python: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo ✅ Python已安装
echo.

REM 检查并安装依赖
echo ═══════════════════════════════════════════════════════
echo [1/4] 检查并安装依赖...
echo ═══════════════════════════════════════════════════════
echo.

pip show PyQt5 >nul 2>&1
if errorlevel 1 (
    echo 📦 安装 PyQt5...
    pip install PyQt5 -i https://pypi.tuna.tsinghua.edu.cn/simple
) else (
    echo ✅ PyQt5 已安装
)

pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo 📦 安装 PyInstaller...
    pip install pyinstaller -i https://pypi.tuna.tsinghua.edu.cn/simple
) else (
    echo ✅ PyInstaller 已安装
)

pip show requests >nul 2>&1
if errorlevel 1 (
    echo 📦 安装 requests...
    pip install requests beautifulsoup4 lxml -i https://pypi.tuna.tsinghua.edu.cn/simple
) else (
    echo ✅ requests 已安装
)

echo.
echo ═══════════════════════════════════════════════════════
echo [2/4] 清理旧文件...
echo ═══════════════════════════════════════════════════════
echo.

if exist "build" (
    echo 🗑️  删除 build 目录...
    rmdir /s /q build
)

if exist "dist" (
    echo 🗑️  删除 dist 目录...
    rmdir /s /q dist
)

if exist "逐飞资源管理器.spec" (
    echo 🗑️  删除旧的 spec 文件...
    del /q 逐飞资源管理器.spec
)

echo ✅ 清理完成
echo.

echo ═══════════════════════════════════════════════════════
echo [3/4] 开始打包 EXE...
echo ═══════════════════════════════════════════════════════
echo.
echo ⏳ 这可能需要几分钟，请耐心等待...
echo.

REM 使用 spec 文件打包
if exist "build_exe_complete.spec" (
    echo 使用 spec 配置文件打包...
    pyinstaller build_exe_complete.spec --clean
) else (
    echo 使用命令行参数打包...
    pyinstaller --name=逐飞资源管理器 ^
        --onefile ^
        --windowed ^
        --add-data="config.json;." ^
        --add-data="download_config.json;." ^
        --hidden-import=PyQt5 ^
        --hidden-import=PyQt5.QtCore ^
        --hidden-import=PyQt5.QtGui ^
        --hidden-import=PyQt5.QtWidgets ^
        --hidden-import=requests ^
        --hidden-import=bs4 ^
        --hidden-import=lxml ^
        seekfree_gui.py
)

if errorlevel 1 (
    echo.
    echo ❌ 打包失败！
    echo.
    echo 可能的原因:
    echo 1. 依赖未完全安装
    echo 2. 磁盘空间不足
    echo 3. 杀毒软件拦截
    echo.
    echo 请检查上方的错误信息
    pause
    exit /b 1
)

echo.
echo ═══════════════════════════════════════════════════════
echo [4/4] 打包完成！
echo ═══════════════════════════════════════════════════════
echo.

REM 检查 EXE 文件
if exist "dist\逐飞资源管理器.exe" (
    echo ✅ EXE 文件已生成！
    echo.
    echo 📂 文件位置: dist\逐飞资源管理器.exe

    REM 获取文件大小
    for %%A in ("dist\逐飞资源管理器.exe") do (
        set size=%%~zA
    )

    REM 计算 MB
    set /a sizeMB=!size! / 1024 / 1024
    echo 📊 文件大小: !sizeMB! MB
    echo.

    REM 复制配置文件到 dist
    if not exist "dist\config.json" (
        copy config.json dist\ >nul 2>&1
    )
    if not exist "dist\download_config.json" (
        copy download_config.json dist\ >nul 2>&1
    )

    echo ╔════════════════════════════════════════════════════╗
    echo ║                                                    ║
    echo ║              🎉 打包成功！                         ║
    echo ║                                                    ║
    echo ║  EXE 文件: dist\逐飞资源管理器.exe                ║
    echo ║                                                    ║
    echo ║  使用方法:                                         ║
    echo ║  1. 双击 EXE 文件运行                             ║
    echo ║  2. 可以复制到其他电脑使用                        ║
    echo ║  3. 不需要安装Python                              ║
    echo ║                                                    ║
    echo ╚════════════════════════════════════════════════════╝
    echo.

    choice /C YN /M "是否立即运行 EXE"
    if errorlevel 2 goto :end
    if errorlevel 1 (
        echo.
        echo 🚀 启动应用...
        start "" "dist\逐飞资源管理器.exe"
    )

) else (
    echo ❌ 未找到生成的 EXE 文件
    echo 请检查打包过程是否有错误
)

:end
echo.
pause
