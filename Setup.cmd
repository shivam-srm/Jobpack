@echo off
setlocal
cd /d "%~dp0"
call Start.cmd --test
exit /b %errorlevel%
