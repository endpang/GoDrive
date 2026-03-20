@echo off
chcp 65001
REM GoDrive 打包脚本

echo ==========================================
echo GoDrive 打包工具
echo ==========================================
echo.

REM 检查虚拟环境
if exist ".venv\Scripts\activate.bat" (
    echo [1/5] 激活虚拟环境...
    call .venv\Scripts\activate.bat
) else (
    echo [1/5] 创建虚拟环境...
    python -m venv .venv
    call .venv\Scripts\activate.bat
    echo 安装依赖...
    pip install -r requirements.txt
)

echo.
echo [2/5] 清理旧构建...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist

echo.
echo [3/5] 打包可执行文件...
pyinstaller ^
    --name="GoDrive" ^
    --windowed ^
    --onefile ^
    --icon=NONE ^
    --add-data="src;src" ^
    --clean ^
    src\main.py

echo.
echo [4/5] 复制依赖文件...
if exist "dist\GoDrive.exe" (
    copy "requirements.txt" "dist\" >nul 2>&1
    echo 完成
) else (
    echo 错误：打包失败
    exit /b 1
)

echo.
echo [5/5] 验证输出...
if exist "dist\GoDrive.exe" (
    echo ==========================================
    echo 打包成功！
    echo 输出文件: dist\GoDrive.exe
    echo ==========================================
) else (
    echo 打包失败，请检查错误信息
    exit /b 1
)

echo.
pause
