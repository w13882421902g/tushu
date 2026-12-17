@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PYTHON="
if exist ".venv\Scripts\python.exe" set "PYTHON=.venv\Scripts\python.exe"
if not defined PYTHON if exist "E:\python\python.exe" set "PYTHON=E:\python\python.exe"
if not defined PYTHON set "PYTHON=python"

echo ============================================
echo  书库借阅管理系统 · 一键启动
echo  解释器: %PYTHON%
echo ============================================

%PYTHON% -c "import django, MySQLdb" >nul 2>nul
if errorlevel 1 (
    %PYTHON% -c "import django, pymysql" >nul 2>nul
    if errorlevel 1 (
        echo [错误] 依赖不完整，请先安装：
        echo   %PYTHON% -m pip install -r requirements.txt
        pause
        exit /b 1
    )
)

echo [1/3] 同步数据库表结构...
%PYTHON% manage.py migrate
if errorlevel 1 goto fail

echo [2/3] 初始化演示数据（可重复执行）...
%PYTHON% manage.py init_demo
if errorlevel 1 goto fail

echo [3/3] 启动开发服务器 http://127.0.0.1:8001/login/
start "" http://127.0.0.1:8001/login/
%PYTHON% manage.py runserver 127.0.0.1:8001
goto end

:fail
echo.
echo [错误] 启动失败，请检查上方输出（常见原因：MySQL 服务未启动、.env 密码不对）。
pause

:end