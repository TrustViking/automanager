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

rem Проверка, переданы ли аргументы вообще
if "%~1"=="" (
    echo Ошибка: Не передана ни одна папка проекта.
    echo Использование: перетащите одну или несколько папок на этот .bat-файл
    echo.
    pause
    exit /b 1
)

rem Путь к python-скрипту, который лежит рядом с этим .bat
set "python_script=manage_project.py"
set "SCRIPT_PATH=!bat_dir!\!python_script!"

rem Проверка существования python-скрипта
if not exist "!SCRIPT_PATH!" (
    echo Ошибка: Не найден python-скрипт "!python_script!" по пути:
    echo !SCRIPT_PATH!
    echo.
    pause
    exit /b 2
)

rem Какой python запускать (можно поменять на просто "python" или полный путь)
set "PYTHON=py -3.13"
rem Если py -3.13 не работает — раскомментируй строку ниже:
rem set "PYTHON=python"

rem ====================== ЦИКЛ ПО ВСЕМ ПЕРЕДАННЫМ ПАПКАМ ======================

:processLoop
    if "%~1"=="" goto done

    set "folder_path=%~f1"        rem полный путь
    set "folder_name=%~n1"        rem только имя папки

    echo.
    echo ==========================================
    echo Обработка папки: "!folder_path!"
    echo Имя папки: "!folder_name!"
    echo ==========================================

    rem Проверка существования папки
    if not exist "!folder_path!\" (
        echo [ОШИБКА] Папка не существует: "!folder_path!"
        shift
        goto processLoop
    )

    rem Запуск python-скрипта
    !PYTHON! "!SCRIPT_PATH!" -n "!folder_name!"

    if !errorlevel! neq 0 (
        echo.
        echo !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
        echo [ОШИБКА] Python-скрипт завершился с ошибкой!
        echo Папка: "!folder_name!"
        echo Команда: !PYTHON! "!SCRIPT_PATH!" -n "!folder_name!"
        echo !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
        echo.
    ) else (
        echo.
        echo [OK] Папка "!folder_name!" обработана успешно.
        echo.
    )

    shift
    goto processLoop

:done

pause
exit /b 0
