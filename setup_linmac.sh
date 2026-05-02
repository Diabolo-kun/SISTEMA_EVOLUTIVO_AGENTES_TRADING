#!/bin/bash

echo "🚀 Iniciando instalación del ecosistema SEAT..."

# 1. Crear entorno virtual si no existe
if [ ! -d "venv" ]; then
    echo "📦 Creando entorno virtual..."
    python3 -m venv venv
fi

# 2. Activar entorno virtual
source venv/bin/activate

# 3. Actualizar herramientas de construcción e instalar dependencias
echo "🛠 Actualizando pip, setuptools y wheel..."
# Esto soluciona el error "No module named pkg_resources"
pip install --upgrade pip setuptools wheel

echo "🛠 Instalando librerías desde requirements.txt..."
if [ -f "requirements.txt" ]; then
    # Instalamos las librerías del proyecto[cite: 1]
    pip install -r requirements.txt
else
    echo "⚠️ Error: No se encontró requirements.txt en la raíz del proyecto."
fi

# 4. Crear estructura de carpetas faltantes[cite: 1]
echo "📁 Asegurando estructura de directorios..."
mkdir -p data/historical data/state docs src tests config[cite: 1]

# 5. Crear archivo .env si no existe[cite: 1]
if [ ! -f "config/.env" ]; then
    echo "🔑 Creando plantilla de variables de entorno en config/.env..."
    echo "BINANCE_API_KEY=tu_clave_aqui" > config/.env[cite: 1]
    echo "BINANCE_SECRET_KEY=tu_secreto_aqui" >> config/.env[cite: 1]
fi

echo "✅ Instalación completada con éxito."
echo "💡 Para empezar, activa el entorno con: source venv/bin/activate"