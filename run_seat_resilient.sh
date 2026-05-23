#!/bin/bash
# =============================================================================
# SEAT — SCRIPT DE ARRANQUE RESILIENTE ANTE CAÍDAS DE ENERGÍA (LINUX)
# =============================================================================
# Este script está diseñado para ejecutarse automáticamente al arrancar el sistema.
# 1. Activa el entorno virtual de Python.
# 2. Lanza SEAT con el flag '--restore' para continuar la evolución desde el 
#    último ciclo semanal guardado.
# 3. Si no existe un estado previo, iniciará una nueva simulación de forma limpia.
#
# Para configurar en el inicio de Linux (ej: systemd):
#   Crea un archivo de servicio en /etc/systemd/system/seat.service
# =============================================================================

echo "====================================================================="
echo "🔌 SEAT — SISTEMA EVOLUTIVO DE AGENTES DE TRADING (AUTO-RECUPERACIÓN)"
echo "====================================================================="

# Obtener directorio del script
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
cd "$DIR"

# Verificar existencia del entorno virtual
if [ ! -f "venv/bin/python" ]; then
    echo "[!] Entorno virtual 'venv' no detectado. Creándolo e instalando dependencias..."
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
else
    echo "[✓] Entorno virtual detectado. Activando..."
    source venv/bin/activate
fi

echo "[✓] Lanzando simulación evolutiva con reanudación automática (--restore)..."
echo "[i] Presiona Ctrl+C en cualquier momento para guardar y salir ordenadamente."
echo "---------------------------------------------------------------------"

# Ejecutar
python main.py --restore --cycles 50 --synthetic

if [ $? -ne 0 ]; then
    echo ""
    echo "[⚠️] La ejecución terminó con código de error."
    sleep 10
else
    echo ""
    echo "[✓] Simulación completada con éxito."
fi
