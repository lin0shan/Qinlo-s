@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 启动 Qinlo-s 前端开发服务器...
call npm run dev
pause