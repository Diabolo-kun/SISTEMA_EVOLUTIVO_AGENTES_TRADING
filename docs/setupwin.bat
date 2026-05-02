@echo off
echo 🚀 Iniciando instalacion del ecosistema SEAT...

:: 1. Crear entorno virtual
if not exist venv (
    echo 📦 Creando entorno virtual...
    python -m venv venv
)

:: 2. Activar entorno virtual
call venv\Scripts\activate

:: 3. Actualizar pip e instalar dependencias
echo 🛠 Instalando librerias...
python -m pip install --upgrade pip
pip install -r requirements.txt

:: 4. Crear carpetas
if not exist data mkdir data
if not exist data\historical mkdir data\historical
if not exist data\state mkdir data\state
if not exist config mkdir config

:: 5. Crear .env inicial
if not exist config\.env (
    echo 🔑 Creando plantilla .env...
    echo BINANCE_API_KEY=tu_clave_aqui > config\.env
    echo BINANCE_SECRET_KEY=tu_secreto_aqui >> config\.env
)

echo ✅ Instalacion completada.
echo 💡 Para empezar, escribe: venv\Scripts\activate
pause