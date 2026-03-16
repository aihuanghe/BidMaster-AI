@echo off
chcp 65001 >nul
echo =============================================
echo   BidMaster AI - 投标文件辅助编写工具
echo =============================================
echo.

cd /d "%~dp0"

echo 检查Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未找到Python，请先安装Python 3.10+
    pause
    exit /b 1
)

echo 检查Node.js环境...
node --version >nul 2>&1
if errorlevel 1 (
    echo 警告: 未找到Node.js，部分功能可能不可用
)

echo.
echo 选择启动模式:
echo   [1] 开发模式（需要Node.js和Python环境）
echo   [2] 快速启动（使用预构建文件）
echo   [3] 安装依赖
echo   [4] 打包为EXE
echo   [0] 退出
echo.
set /p choice=请选择 (0-4):

if "%choice%"=="1" goto dev
if "%choice%"=="2" goto quick
if "%choice%"=="3" goto install
if "%choice%"=="4" goto build
if "%choice%"=="0" exit /b

:dev
echo.
echo 启动开发模式...
echo.
echo 启动后端服务...
start "BidMaster Backend" cmd /k "cd /d "%~dp0apps\api" && python -m uvicorn app.main:app --reload --port 8000"
timeout /t 3 /nobreak >nul
echo 启动前端服务...
start "BidMaster Frontend" cmd /k "cd /d "%~dp0apps\web" && npm run dev"
echo.
echo 服务已启动:
echo   后端: http://localhost:8000
echo   前端: http://localhost:3000
echo.
echo 按任意键打开浏览器并关闭此窗口...
pause >nul
start http://localhost:3000
exit /b

:quick
echo.
echo 快速启动模式...
echo.
echo 启动后端服务...
start "BidMaster Backend" cmd /k "cd /d "%~dp0apps\api" && python -m uvicorn app.main:app --port 8000"
timeout /t 3 /nobreak >nul

echo 检查前端静态文件...
if exist "apps\web\out" (
    echo 启动前端静态服务器...
    start "BidMaster Frontend" cmd /k "cd /d "%~dp0apps\web\out" && python -m http.server 3000"
) else (
    echo 前端未构建，使用开发模式...
    start "BidMaster Frontend" cmd /k "cd /d "%~dp0apps\web" && npm run dev"
)

echo.
echo 应用已启动: http://localhost:3000
echo.
pause
start http://localhost:3000
exit /b

:install
echo.
echo 安装依赖...
echo.
echo 安装前端依赖...
cd apps\web
call npm install
cd ..\..

echo.
echo 安装后端依赖...
if not exist ".venv" (
    python -m venv .venv
)
.venv\Scripts\pip install -r apps\api\requirements.txt

echo.
echo 依赖安装完成！
echo.
pause
exit /b

:build
echo.
echo 开始打包为EXE...
echo.
echo 构建前端...
cd apps\web
call npm run build
cd ..\..

echo.
echo 安装后端依赖...
if not exist ".venv" (
    python -m venv .venv
)
.venv\Scripts\pip install -r apps\api\requirements.txt

echo.
echo 打包为EXE...
.venv\Scripts\pip install pyinstaller
cd apps\desktop
..\..\.venv\Scripts\pyinstaller build_exe.py --noconfirm

echo.
echo =============================================
echo 打包完成！
echo EXE文件位置: apps\desktop\dist\BidMaster-AI\BidMaster-AI.exe
echo =============================================
echo.
pause
explorer "apps\desktop\dist\BidMaster-AI"
exit /b
