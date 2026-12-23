@echo off
REM 后端启动脚本，支持通过 APP_ENV 指定环境：dev(默认) / test / prod
REM 用法：start.bat        启动开发环境
REM       start.bat test   启动测试环境
REM       start.bat prod   启动生产环境
cd /d "%~dp0"
if "%~1"=="" (
    set APP_ENV=dev
) else (
    set APP_ENV=%~1
)
echo 启动后端环境: %APP_ENV%
if "%APP_ENV%"=="prod" (
    echo 生产模式：关闭热重载，单进程运行（SQLite 写串行）
    python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
) else (
    echo 开发/测试模式：启用热重载
    python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
)
