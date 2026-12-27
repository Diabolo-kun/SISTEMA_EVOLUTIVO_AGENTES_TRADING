# SEAT - Sistema Evolutivo de Agentes de Trading

SEAT es un proyecto experimental en Python para investigar ecosistemas de agentes de trading que evolucionan a lo largo de ciclos semanales. Cada agente dispone de ADN configurable, capital propio, puntos de supervivencia y mecanismos de reproducción, mutación y protección.

> **Estado del proyecto:** prototipo inicial / desarrollo activo. La estructura principal está preparada, pero la integración de mercado, las decisiones de trading, la ejecución y la evolución todavía contienen implementaciones pendientes marcadas con `TODO`.

## Objetivos

- Ejecutar agentes con reglas y parámetros heredables.
- Simular ciclos de mercado de siete días.
- Evaluar rendimiento y gestionar supervivencia, reproducción y mutación.
- Separar el modo paper trading del modo con operaciones reales.
- Limitar el almacenamiento ocupado por los estados de los agentes.
- Mantener una cuenta central con el capital recuperado de agentes eliminados.

## Estado actual

| Componente | Estado |
| --- | --- |
| Configuración y estructura del proyecto | Disponible |
| Scripts de instalación | Disponibles |
| Esqueleto de agente | Implementado |
| Entrada de datos de mercado | Pendiente |
| Cerebro y decisiones del agente | Pendiente |
| Ejecución y sandbox | Pendiente |
| Ciclos y evaluación | Parcial |
| Reproducción, mutación y disco | Pendiente |

Consulta [ROADMAP.md](./ROADMAP.md) y la carpeta [tasks](./tasks) para seguir el desarrollo por fases.

## Arquitectura

```text
.
├── main.py                 # Entrada principal y bucle semanal
├── src/
│   ├── agent.py            # Estado, ADN y protocolo de emergencia del agente
│   ├── data_feed.py        # Fuente de datos históricos y en tiempo real
│   ├── execution.py        # Puente entre las decisiones y el intercambio
│   └── manager.py          # Población, ciclos y evaluación
├── config/
│   ├── settings.json       # Parámetros globales del ecosistema
│   └── .env.example        # Plantilla de variables de entorno
├── test/
│   └── test_agent.py       # Pruebas iniciales
├── tasks/                  # Tareas por fase de desarrollo
├── setup_linmac.sh         # Instalación en Linux/macOS
└── setupwin.bat            # Instalación en Windows
```

## Requisitos

- Python 3.10 o superior recomendado.
- `pip` y `venv`.
- Linux, macOS o Windows.
- Credenciales de exchange únicamente si se implementa y activa el modo real.

Las dependencias principales se encuentran en [requirements.txt](./requirements.txt): pandas, NumPy, ccxt, yfinance, scikit-learn, Stable-Baselines3, python-dotenv y requests.

## Instalación

### Linux o macOS

```bash
git clone https://github.com/Diabolo-kun/SISTEMA_EVOLUTIVO_AGENTES_TRADING.git
cd SISTEMA_EVOLUTIVO_AGENTES_TRADING
chmod +x setup_linmac.sh
./setup_linmac.sh
source venv/bin/activate
```

### Windows

```bat
git clone https://github.com/Diabolo-kun/SISTEMA_EVOLUTIVO_AGENTES_TRADING.git
cd SISTEMA_EVOLUTIVO_AGENTES_TRADING
setupwin.bat
venv\Scripts\activate
```

### Instalación manual

```bash
python3 -m venv venv
source venv/bin/activate       # Linux/macOS
# venv\Scripts\activate        # Windows
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
mkdir -p data/historical data/state
```

## Configuración

La configuración general se encuentra en [config/settings.json](./config/settings.json):

```json
{
  "cycle_days": 7,
  "reproduction_target_multiplier": 1.5,
  "emergency_drop_threshold": 0.2,
  "max_disk_space_mb": 50000,
  "initial_agent_capital": 1000,
  "mode": "PAPER_TRADING"
}
```

Los scripts de instalación pueden crear `config/.env`. También puedes copiar la plantilla manualmente:

```bash
cp config/.env.example config/.env
```

Ejemplo de variables admitidas por los scripts:

```dotenv
BINANCE_API_KEY=tu_clave_aqui
BINANCE_SECRET_KEY=tu_secreto_aqui
```

No publiques claves reales ni confirmes archivos `.env` en Git. Mantén el proyecto en `PAPER_TRADING` mientras no hayas implementado y probado la gestión de riesgos y la conexión al exchange.

## Ejecución

Con el entorno virtual activo:

```bash
python main.py
```

La ejecución imprime el inicio de cada generación y delega el ciclo en `EcosystemManager`. El bucle actual es infinito y no contiene todavía una población inicial ni una pausa configurada.

Para detener el proceso:

```text
Ctrl+C
```

## Pruebas

Las pruebas se pueden ejecutar con el ejecutor disponible:

```bash
python -m unittest discover -s test -p "test_*.py"
```

O, si tienes pytest instalado:

```bash
pytest -q
```

Las pruebas existentes son una base inicial y deberán ampliarse junto con las implementaciones pendientes.

## Funcionamiento previsto

1. `EcosystemManager` crea una población inicial de agentes.
2. `DataFeed` suministra datos históricos o en tiempo real.
3. Cada `TradingAgent` analiza el mercado usando su ADN y produce una decisión.
4. `ExecutionBridge` simula o envía la orden según el modo configurado.
5. Al finalizar el ciclo se evalúa el capital y el rendimiento.
6. Los agentes rentables pueden reproducirse; los perdedores pueden morir o consumir escudos.
7. Las mutaciones heredables generan una nueva generación.

## Seguridad y operación

- No uses el modo `LIVE` sin controles verificables de riesgo y autorización.
- No incluyas tokens, claves privadas o credenciales en el código o en commits.
- Considera paper trading, límites máximos de pérdida y un circuito de parada.
- El protocolo de emergencia está diseñado para pasar a efectivo/stablecoins, pero todavía no realiza operaciones reales.
- Protege el tamaño de `data/state` mediante la configuración de disco antes de ejecutar ciclos prolongados.

## Contribución

1. Crea una rama desde `main`.
2. Implementa una fase pequeña y cubre su comportamiento con pruebas.
3. Evita mezclar cambios de trading real con cambios de simulación.
4. Ejecuta las pruebas antes de enviar la propuesta.
5. Documenta nuevas variables de entorno y parámetros de configuración.
