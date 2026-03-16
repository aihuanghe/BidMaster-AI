@echo off
chcp 65001 >nul
title BidMaster AI - 启动中...

echo =========================================
echo   BidMaster AI 启动器
echo =========================================
echo.

cd /d "%~dp0"

REM 检查Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未安装Python，请先安装 Python 3.10+
    pause
    exit /b 1
)

echo [1/4] 检查并安装依赖...

REM 安装前端依赖
if not exist "node_modules" (
    echo   安装前端依赖...
    call npm install
)


echo [2/4] 初始化数据库...
if not exist "bidmaster.db" (
    echo   创建数据库...
    python -c "from sqlalchemy import create_engine; e = create_engine('sqlite:///bidmaster.db'); e.execute('CREATE TABLE IF NOT EXISTS alembic_version (version_num VARCHAR(32) NOT NULL)'); print('数据库已创建')" 2>nul
)

echo [3/4] 启动后端服务...
start "BidMaster后端:8000" cmd /k "title BidMaster后端 && cd /d "%~dp0apps\api" && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo [4/4] 启动前端服务...
start "BidMaster前端:3000" cmd /k "title BidMaster前端 && cd /d "%~dp0apps\web" && npm run dev"

echo.
echo =========================================
echo   启动完成！
echo =========================================
echo.
echo   后端: http://127.0.0.1:8000
echo   前端: http://127.0.0.1:3000
echo   API文档: http://127.0.0.1:8000/docs
echo.
echo   账号: admin@bidmaster.ai
echo   密码: admin123
echo.

