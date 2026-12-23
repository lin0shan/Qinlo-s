@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ======================================================
echo   Qinlo-s CI 流水线
echo ======================================================

set PYTHON=python
set SCRIPTS_DIR=%~dp0
set BACKEND_DIR=%SCRIPTS_DIR%..\backend
set FRONTEND_DIR=%SCRIPTS_DIR%..\frontend
set PASSED=0
set FAILED=0
set TOTAL=0

:: ------------------------------------------------------------------
:: 1. ruff 代码风格检查
:: ------------------------------------------------------------------
set /a TOTAL+=1
echo.
echo [%TOTAL%/4] ruff 代码风格检查...
cd /d "%BACKEND_DIR%"
call %PYTHON% -m ruff check . 2>&1
if %ERRORLEVEL%==0 (
    echo   [通过] ruff
    set /a PASSED+=1
) else (
    echo   [失败] ruff
    set /a FAILED+=1
)

:: ------------------------------------------------------------------
:: 2. mypy 类型检查
:: ------------------------------------------------------------------
set /a TOTAL+=1
echo.
echo [%TOTAL%/4] mypy 类型检查...
cd /d "%BACKEND_DIR%"
call %PYTHON% -m mypy app 2>&1
if %ERRORLEVEL%==0 (
    echo   [通过] mypy
    set /a PASSED+=1
) else (
    echo   [失败] mypy
    set /a FAILED+=1
)

:: ------------------------------------------------------------------
:: 3. 数据库迁移验证
:: ------------------------------------------------------------------
set /a TOTAL+=1
echo.
echo [%TOTAL%/4] 数据库迁移验证...
cd /d "%BACKEND_DIR%"
call %PYTHON% -m alembic upgrade head 2>&1
if %ERRORLEVEL%==0 (
    echo   [通过] alembic
    set /a PASSED+=1
) else (
    echo   [失败] alembic
    set /a FAILED+=1
)

:: ------------------------------------------------------------------
:: 4. 前端构建验证
:: ------------------------------------------------------------------
set /a TOTAL+=1
echo.
echo [%TOTAL%/4] 前端构建验证 (vue-tsc + vite build)...
cd /d "%FRONTEND_DIR%"
call npm run build 2>&1
if %ERRORLEVEL%==0 (
    echo   [通过] 前端构建
    set /a PASSED+=1
) else (
    echo   [失败] 前端构建
    set /a FAILED+=1
)

:: ------------------------------------------------------------------
:: 结果汇总
:: ------------------------------------------------------------------
echo.
echo ======================================================
echo   CI 结果: 通过 %PASSED%/%TOTAL%, 失败 %FAILED%/%TOTAL%
echo ======================================================
if %FAILED% GTR 0 (
    echo   CI 未通过，请修复上述问题
    exit /b 1
)
echo   CI 全部通过
exit /b 0