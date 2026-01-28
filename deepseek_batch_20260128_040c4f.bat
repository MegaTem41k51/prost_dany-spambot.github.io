@echo off
title Twitch Bot Controller
echo ========================================
echo     Twitch Bot Controller
echo ========================================
echo.

REM Проверяем наличие Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ОШИБКА: Python не установлен!
    echo Установите Python 3.8+ с https://python.org
    pause
    exit /b 1
)

REM Создаем виртуальное окружение если его нет
if not exist "venv" (
    echo Создание виртуального окружения...
    python -m venv venv
)

REM Активируем виртуальное окружение
echo Активация виртуального окружения...
call venv\Scripts\activate.bat

REM Устанавливаем зависимости если нужно
echo Проверка зависимостей...
pip install -r requirements.txt

REM Запускаем программу
echo Запуск программы...
echo.
echo ========================================
echo   Программа запускается...
echo   Для фонового режима: --minimized
echo ========================================
echo.

python main.py %*

REM Если программа завершилась с ошибкой
if errorlevel 1 (
    echo.
    echo ========================================
    echo ОШИБКА: Программа завершилась с кодом %errorlevel%
    echo ========================================
    pause
)