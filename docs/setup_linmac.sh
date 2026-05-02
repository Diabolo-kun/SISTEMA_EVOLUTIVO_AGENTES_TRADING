#!/bin/bash

echo "🚀 Iniciando instalación del ecosistema SEAT..."

# 1. Crear entorno virtual si no existe
if [ ! -d "venv" ]; then
    echo "📦 Creando entorno virtual..."
    python3 -m venv venv
fi

# 2. Activar entorno virtual
source venv/bin/activate

# 3. Actualizar pip e instalar dependencias
echo "🛠 Instalando librerías desde requirements.txt..."
pip install --upgrade pip
pip install -r requirements.txt

# 4. Crear estructura de carpetas faltantes
echo "📁 Asegurando estructura de directorios..."
mkdir -p data/historical data/state docs src tests config

# 5. Crear archivo .env si no existe
if [ ! -f "config/.env" ]; then
    echo "🔑 Creando plantilla de variables de entorno en config/.env..."
    echo "BINANCE_API_KEY=tu_clave_aqui" > config/.env
    echo "BINANCE_SECRET_KEY=tu_secreto_aqui" >> config/.env
fi

echo "✅ Instalación completada con éxito."
echo "💡 Para empezar, activa el entorno con: source venv/bin/activate"