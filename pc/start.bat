@echo off
chcp 65001 >nul
title JM Studio
cd /d "%~dp0"
where python >nul 2>nul && (python server.py & goto end)
where py >nul 2>nul && (py -3 server.py & goto end)
if exist "%USERPROFILE%\anaconda3\python.exe" ("%USERPROFILE%\anaconda3\python.exe" server.py & goto end)
if exist "%USERPROFILE%\miniconda3\python.exe" ("%USERPROFILE%\miniconda3\python.exe" server.py & goto end)
echo.
echo Python을 찾지 못했습니다. README.txt의 "실행이 안 될 때"를 봐 주세요.
:end
echo.
pause
