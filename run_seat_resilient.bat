@echo off
REM =============================================================================
REM SEAT — SCRIPT DE ARRANQUE RESILIENTE ANTE CAÍDAS DE ENERGÍA
REM =============================================================================
REM Este script está diseñado para ejecutarse automáticamente al arrancar la PC.
REM 1. Activa el entorno virtual de Python.
REM 2. Lanza SEAT con el flag '--restore' para continuar la evolución desde el 
REM    último ciclo semanal guardado.
REM 3. Si no existe un estado previo, iniciará una nueva simulación de forma limpia.
REM
REM Para configurar en el inicio de Windows:
REM   Abre 'Programador de Tareas' -> Crear Tarea Básica -> Al iniciar el equipo
REM   -> Iniciar un programa -> Selecciona este archivo .bat.
REM =============================================================================

echo =====================================================================
echo 🔌 SEAT — SISTEMA EVOLUTIVO DE AGENTES DE TRADING (AUTO-RECUPERACIÓN)
echo =====================================================================

REM Navegar al directorio de este script
cd /d "%~dp0"

REM Verificar existencia del entorno virtual
if not exist "venv\Scripts\python.exe" (
    echo [!] Entorno virtual 'venv' no detectado. Creándolo e instalando dependencias...
    python -m venv venv
    call venv\Scripts\activate.bat
    pip install -r requirements.txt
) else (
    echo [✓] Entorno virtual detectado. Activando...
    call venv\Scripts\activate.bat
)

echo [✓] Lanzando simulación evolutiva con reanudación automática (--restore)...
echo [i] Presiona Ctrl+C en cualquier momento para guardar y salir ordenadamente.
echo ---------------------------------------------------------------------

REM Cambia o añade los parámetros CLI que prefieras aquí. 
REM Por defecto, ejecuta 50 ciclos restaurando el estado previo de los agentes y del manager.
python main.py --restore --cycles 50 --synthetic

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [⚠️] La ejecución terminó con código de error: %ERRORLEVEL%
    echo [i] Esperando 10 segundos antes de cerrar...
    timeout /t 10
) else (
    echo.
    echo [✓] Simulación completada con éxito.
    pause
)
