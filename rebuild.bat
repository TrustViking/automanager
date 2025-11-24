@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

REM ====================== НАЧАЛО ======================

rem Получение пути к директории, где лежит этот .bat-файл
set "bat_dir=%~dp0"
if "!bat_dir:~-1!"=="\" set "bat_dir=!bat_dir:~0,-1!"

echo.
echo Директория скрипта: !bat_dir!
echo.

rem Путь к python-скрипту, который лежит рядом с этим .bat
set "SCRIPT=manage_project.py"
set "SCRIPT_PATH=!bat_dir!\!SCRIPT!"

rem Проверка существования python-скрипта
if not exist "!SCRIPT_PATH!" (
    echo Ошибка: Не найден python-скрипт "!SCRIPT!" по пути:
    echo !SCRIPT_PATH!
    echo.
    pause
    exit /b 2
)

rem Какой python запускать (можно поменять на просто "python" или полный путь)
set "PYTHON=py -3.13"

rem Запуск python-скрипта
!PYTHON! "!SCRIPT_PATH!" -r

if !errorlevel! neq 0 (
    echo.
    echo !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
    echo [ОШИБКА] Python-скрипт завершился с ошибкой!
    echo Команда: "!SCRIPT_PATH!" -r "!folder_name!"
    echo !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
    echo.
) else (
    echo.
    echo [OK] все обработано успешно...
    echo.
)

pause
exit /b 0
