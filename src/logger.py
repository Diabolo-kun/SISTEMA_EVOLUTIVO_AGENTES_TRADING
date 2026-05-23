# src/logger.py
# =============================================================================
# SISTEMA DE LOGGING CENTRALIZADO — SEAT V1
# =============================================================================
# Proporciona logging estructurado para todo el ecosistema SEAT.
# Cada componente (Manager, Agent, DataFeed, ExecutionBridge) usa este
# logger para registrar eventos, decisiones y errores.
#
# Niveles de logging:
#   DEBUG   → Detalles internos de cálculos (ADN, indicadores, etc.)
#   INFO    → Flujo normal (inicio/fin de ciclos, decisiones, trades)
#   WARNING → Situaciones atípicas (modo emergencia, escudo usado, etc.)
#   ERROR   → Errores recuperables (API caída, datos corruptos)
#   CRITICAL→ Errores fatales (disco lleno, sin agentes vivos)
# =============================================================================

import logging
import os
import sys
from datetime import datetime


def setup_logger(log_dir: str = "data/logs", log_level: int = logging.DEBUG) -> logging.Logger:
    """
    Configura y retorna el logger principal del ecosistema SEAT.

    El logger escribe simultáneamente a:
    1. Consola (stdout) — con colores y formato resumido
    2. Archivo — con formato detallado incluyendo timestamps

    Parámetros:
        log_dir: Directorio donde guardar los archivos de log
        log_level: Nivel mínimo de logging (default: DEBUG para máxima visibilidad)

    Retorna:
        Logger configurado listo para usar
    """
    # Asegurar soporte UTF-8 en consola de Windows para emojis y cajas de formato ASCII
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding='utf-8')
        except Exception:
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding='utf-8')
        except Exception:
            pass

    # Crear directorio de logs si no existe
    os.makedirs(log_dir, exist_ok=True)

    # Nombre del archivo con fecha para rotación natural
    log_filename = os.path.join(
        log_dir,
        f"seat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    )

    # Crear el logger raíz del proyecto
    logger = logging.getLogger("SEAT")
    logger.setLevel(log_level)

    # Evitar duplicar handlers si se llama más de una vez
    if logger.handlers:
        return logger

    # -------------------------------------------------------------------------
    # Handler 1: ARCHIVO — registro detallado y persistente
    # -------------------------------------------------------------------------
    file_handler = logging.FileHandler(log_filename, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_format = logging.Formatter(
        fmt='[%(asctime)s] [%(levelname)-8s] [%(name)-20s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_format)

    # -------------------------------------------------------------------------
    # Handler 2: CONSOLA — formato legible y resumido
    # -------------------------------------------------------------------------
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)  # Solo INFO+ en consola para no saturar
    console_format = logging.Formatter(
        fmt='[%(levelname)-8s] %(name)-15s │ %(message)s'
    )
    console_handler.setFormatter(console_format)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.info(f"Logger inicializado. Archivo de log: {log_filename}")

    return logger


def log_generation_summary(logger: logging.Logger, generation: int,
                           population: list, births: int, deaths: int,
                           central_reserve: float):
    """
    Imprime un resumen visual del estado del ecosistema al final de cada ciclo.

    Este es el "panel de control" principal para monitorear la evolución.
    Muestra estadísticas clave de la población actual.

    Parámetros:
        logger: Logger del ecosistema
        generation: Número de generación actual
        population: Lista de agentes vivos
        births: Nacimientos en este ciclo
        deaths: Muertes en este ciclo
        central_reserve: Capital en la cuenta central de reserva
    """
    # Calcular métricas de la población
    alive_count = len(population)

    if alive_count == 0:
        logger.critical("╔══════════════════════════════════════════════════════╗")
        logger.critical("║  ⚠️  EXTINCIÓN TOTAL — NO QUEDAN AGENTES VIVOS    ║")
        logger.critical(f"║  Generación: {generation:<39}║")
        logger.critical(f"║  Reserva Central: ${central_reserve:>14,.2f}              ║")
        logger.critical("╚══════════════════════════════════════════════════════╝")
        return

    capitals = [a.current_capital for a in population]
    total_capital = sum(capitals)
    avg_capital = total_capital / alive_count
    best_capital = max(capitals)
    worst_capital = min(capitals)

    # Calcular fitness promedio (solo agentes con trades)
    fitness_scores = []
    for a in population:
        if a.num_trades > 0:
            profit = a.current_capital - a.initial_capital
            fitness_scores.append(profit / a.num_trades)

    avg_fitness = sum(fitness_scores) / len(fitness_scores) if fitness_scores else 0.0

    # Contar agentes en diferentes estados
    hibernating = sum(1 for a in population if a.emergency_mode)
    shielded = sum(1 for a in population if a.has_shield)

    # Imprimir resumen formateado
    logger.info("╔══════════════════════════════════════════════════════╗")
    logger.info(f"║  📊 RESUMEN GENERACIÓN {generation:<30}║")
    logger.info("╠══════════════════════════════════════════════════════╣")
    logger.info(f"║  👥 Población:     {alive_count:>6} agentes vivos            ║")
    logger.info(f"║  🐣 Nacimientos:   {births:>6} este ciclo                ║")
    logger.info(f"║  💀 Muertes:       {deaths:>6} este ciclo                ║")
    logger.info(f"║  🛡️  Con escudo:    {shielded:>6} agentes protegidos       ║")
    logger.info(f"║  😴 Hibernando:    {hibernating:>6} en modo emergencia       ║")
    logger.info("╠══════════════════════════════════════════════════════╣")
    logger.info(f"║  💰 Capital Total: ${total_capital:>14,.2f}              ║")
    logger.info(f"║  📈 Capital Medio: ${avg_capital:>14,.2f}              ║")
    logger.info(f"║  🏆 Mejor Capital: ${best_capital:>14,.2f}              ║")
    logger.info(f"║  📉 Peor Capital:  ${worst_capital:>14,.2f}              ║")
    logger.info(f"║  🎯 Fitness Medio: {avg_fitness:>14.4f}              ║")
    logger.info(f"║  🏦 Reserva Central: ${central_reserve:>12,.2f}              ║")
    logger.info("╚══════════════════════════════════════════════════════╝")


def log_agent_decision(logger: logging.Logger, agent_id: str, asset: str,
                       decision: str, reason: str, details: dict = None):
    """
    Registra una decisión individual de un agente para depuración.

    Parámetros:
        logger: Logger del ecosistema
        agent_id: ID corto del agente (primeros 8 chars del UUID)
        asset: Activo evaluado (ej: 'BTC/USDT')
        decision: Acción tomada ('BUY', 'SELL', 'HOLD')
        reason: Razón legible de la decisión
        details: Dict opcional con datos numéricos (trend, RSI, etc.)
    """
    short_id = agent_id[:8]
    msg = f"Agente {short_id} → {decision:4s} {asset:<10s} | {reason}"

    if details:
        detail_str = " | ".join(f"{k}={v:.4f}" if isinstance(v, float) else f"{k}={v}"
                                for k, v in details.items())
        msg += f" | {detail_str}"

    logger.debug(msg)


def log_trade_execution(logger: logging.Logger, agent_id: str, asset: str,
                        action: str, amount: float, price: float,
                        commission: float, net_result: float):
    """
    Registra una operación ejecutada (trade) para auditoría.

    Parámetros:
        logger: Logger del ecosistema
        agent_id: ID del agente
        asset: Activo operado
        action: 'BUY' o 'SELL'
        amount: Cantidad operada
        price: Precio de ejecución
        commission: Comisión cobrada
        net_result: Resultado neto después de comisiones
    """
    short_id = agent_id[:8]
    emoji = "🟢" if action == "BUY" else "🔴"
    logger.info(
        f"{emoji} TRADE | Agente {short_id} | {action:4s} {asset} | "
        f"Cantidad: {amount:.6f} | Precio: ${price:,.2f} | "
        f"Comisión: ${commission:.4f} | Neto: ${net_result:,.2f}"
    )


def log_evolution_event(logger: logging.Logger, event_type: str,
                        agent_id: str, details: str = ""):
    """
    Registra eventos evolutivos (nacimiento, muerte, mutación, hibernación).

    Parámetros:
        logger: Logger del ecosistema
        event_type: Tipo de evento ('BIRTH', 'DEATH', 'MUTATION', 'HIBERNATE', 'SHIELD')
        agent_id: ID del agente implicado
        details: Descripción adicional del evento
    """
    short_id = agent_id[:8]

    emojis = {
        "BIRTH": "🐣",
        "DEATH": "💀",
        "MUTATION": "🧬",
        "HIBERNATE": "😴",
        "SHIELD": "🛡️",
        "REPRODUCE": "👶",
    }
    emoji = emojis.get(event_type, "📌")

    logger.info(f"{emoji} {event_type:10s} | Agente {short_id} | {details}")
