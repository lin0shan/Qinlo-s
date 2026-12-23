@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ====================================
echo   Qinlo-s 一键启动
echo ====================================
echo.

REM 首次运行引导：检查并生成 .env
if not exist ".env" (
    echo [初始化] 生成 .env 配置文件...
    copy /y .env.example .env >nul
)

REM 首次运行引导：生成 SSL 证书
if not exist "frontend\certs\localhost.pem" (
    echo [初始化] 生成 SSL 证书...
    node frontend\gen-certs.cjs
)

REM 首次运行引导：安装前端依赖
if not exist "frontend\node_modules" (
    echo [初始化] 安装前端依赖 (npm install)...
    cd frontend
    call npm install
    cd ..
)

REM 首次运行引导：安装后端依赖
if not exist "backend\venv\pyvenv.cfg" (
    if not exist ".venv\pyvenv.cfg" (
        echo.
        echo [提示] 如首次运行，请先执行后端依赖安装：
        echo   cd backend ^&^& pip install -r requirements.txt
        echo   cd backend ^&^& alembic upgrade head
        echo.
    )
)

REM 执行数据库迁移
echo [检查] 数据库迁移...
cd backend
python -m alembic upgrade head 2>nul
cd ..

echo.
echo [1/2] 启动后端 (8000)...
start "Qinlo-s-backend" cmd /c "backend\start.bat"
echo [2/2] 启动前端 (5173)...
start "Qinlo-s-frontend" cmd /c "frontend\start.bat"
echo.
echo 后端: http://localhost:8000/docs
echo 前端: https://localhost:5173
echo.
pause