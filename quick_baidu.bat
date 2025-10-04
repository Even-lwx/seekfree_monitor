@echo off
chcp 65001 >nul
echo ============================================
echo 逐飞科技百度网盘资源快速下载
echo ============================================
echo.

echo 已发现 38 个百度网盘链接！
echo.
echo 使用方法：
echo 1. 本脚本会在浏览器中自动打开链接
echo 2. 在浏览器中输入提取码
echo 3. 点击"保存到网盘"
echo 4. 然后在百度网盘客户端下载
echo.
echo ============================================
echo.

pause

echo.
echo 启动百度网盘助手...
python baidu_helper.py

pause
