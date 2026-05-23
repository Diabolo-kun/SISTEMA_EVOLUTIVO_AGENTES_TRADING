# main.py
# =============================================================================
# PUNTO DE ENTRADA PRINCIPAL — SEAT V1
# =============================================================================
# Arranca el ecosistema completo: carga configuración, crea la población,
# ejecuta los ciclos evolutivos, y guarda el estado al terminar.
#
# Modos de ejecución:
#   python main.py                       → Backtest con datos sintéticos
#   python main.py --mode PAPER_TRADING  → Paper trading (datos reales, dinero ficticio)
#   python main.py --cycles 20           → Ejecutar 20 ciclos (generaciones)
#   python main.py --population 100      → Empezar con 100 agentes
#
# El programa captura Ctrl+C para guardar estado antes de salir.
# =============================================================================

import sys
import signal
import argparse
import logging

from src.manager import EcosystemManager
from src.logger import setup_logger


def parse_arguments():
    """Parsea argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        description="SEAT — Sistema Evolutivo de Agentes de Trading"
    )
    parser.add_argument(
        "--mode", type=str, default=None,
        choices=["BACKTEST", "PAPER_TRADING", "LIVE"],
        help="Modo de ejecución (default: BACKTEST, lee de settings.json)"
    )
    parser.add_argument(
        "--cycles", type=int, default=10,
        help="Número de ciclos (generaciones) a ejecutar (default: 10)"
    )
    parser.add_argument(
        "--population", type=int, default=None,
        help="Tamaño de población inicial (default: lee de settings.json)"
    )
    parser.add_argument(
        "--restore", action="store_true",
        help="Intentar restaurar población desde disco"
    )
    parser.add_argument(
        "--synthetic", action="store_true", default=True,
        help="Usar datos sintéticos para backtest (no requiere internet)"
    )
    parser.add_argument(
        "--no-synthetic", action="store_false", dest="synthetic",
        help="Usar datos reales del exchange para backtest"
    )
    return parser.parse_args()


def main():
    # =========================================================================
    # 1. CONFIGURACIÓN INICIAL
    # =========================================================================
    args = parse_arguments()
    logger = setup_logger()

    logger.info("=" * 60)
    logger.info(" SISTEMA EVOLUTIVO DE AGENTES DE TRADING — SEAT V1.0")
    logger.info("=" * 60)

    # =========================================================================
    # 2. INICIALIZAR EL ECOSISTEMA
    # =========================================================================
    manager = EcosystemManager()

    # Aplicar argumentos CLI sobre la configuración
    if args.mode:
        manager.settings["mode"] = args.mode
        manager.data_feed.settings["mode"] = args.mode
        manager.execution.mode = args.mode
        logger.info(f"Modo sobrescrito por CLI: {args.mode}")

    if args.population:
        manager.settings["initial_population_size"] = args.population
        logger.info(f"Población sobrescrita por CLI: {args.population}")

    # =========================================================================
    # 3. CREAR O RESTAURAR POBLACIÓN Y ESTADO
    # =========================================================================
    restored = False
    restored_index = None
    if args.restore:
        ecosystem_restored = manager.restore_ecosystem_state()
        population_restored = manager.restore_population()
        if ecosystem_restored or population_restored:
            restored = True
            restored_index = getattr(manager, "restored_backtest_index", None)
            logger.info("Ecosistema y población restaurados correctamente desde disco.")
        else:
            logger.warning("No se encontraron archivos de estado previos para restaurar.")

    if not restored:
        logger.info("Iniciando simulación desde cero...")
        manager.create_initial_population()

    # =========================================================================
    # 4. PREPARAR DATOS
    # =========================================================================
    mode = manager.settings.get("mode", "BACKTEST")

    if mode == "BACKTEST":
        if args.synthetic:
            # Generar datos sintéticos (no requiere conexión a internet)
            logger.info("Generando datos sintéticos para backtest...")
            assets_config = {
                "BTC/USDT":  {"price": 67000, "vol": 0.015, "trend": 0.00008},
                "ETH/USDT":  {"price": 3500,  "vol": 0.020, "trend": 0.00012},
                "SOL/USDT":  {"price": 170,   "vol": 0.025, "trend": 0.00015},
            }
            for asset in manager.settings.get("assets_pool", []):
                config = assets_config.get(asset, {
                    "price": 100, "vol": 0.02, "trend": 0.0001
                })
                manager.data_feed.generate_synthetic_data(
                    asset,
                    num_candles=manager.data_feed.ohlcv_limit,
                    initial_price=config["price"],
                    volatility=config["vol"],
                    trend=config["trend"]
                )
        else:
            logger.info("Descargando datos históricos reales...")

        # Inicializar motor de backtest pasando el índice restaurado si existe
        manager.data_feed.initialize_backtest(restore_index=restored_index)

    # =========================================================================
    # 5. SIGNAL HANDLER — Guardar estado al recibir Ctrl+C
    # =========================================================================
    def signal_handler(sig, frame):
        logger.info("")
        logger.info("=" * 60)
        logger.info("⛔ INTERRUPCIÓN DETECTADA — Guardando estado...")
        logger.info("=" * 60)
        manager.save_all_states()
        manager.save_ecosystem_state()

        stats = manager.get_stats()
        logger.info(f"Estado final: {stats['alive']} agentes vivos, "
                    f"${stats['total_capital']:,.2f} capital total")
        logger.info("Estado guardado. Puedes restaurar con: python main.py --restore")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    # =========================================================================
    # 6. BUCLE PRINCIPAL DE EVOLUCIÓN
    # =========================================================================
    max_cycles = args.cycles

    logger.info("")
    logger.info(f"🚀 INICIANDO EVOLUCIÓN: {max_cycles} ciclos con "
                f"{len(manager.population)} agentes")
    logger.info("")

    for cycle in range(max_cycles):
        # Verificar que hay agentes vivos
        alive = [a for a in manager.population if a.status != "DEAD"]
        if not alive:
            logger.critical("¡EXTINCIÓN TOTAL! No quedan agentes vivos.")
            break

        # Ejecutar ciclo semanal
        manager.run_weekly_cycle()

        # Evaluar generación (fitness, reproducción, extinción)
        manager.evaluate_generation()

        # Controlar recursos (población y disco)
        manager.enforce_disk_limit()

        # Guardar estado cada 5 ciclos (seguridad ante crashes)
        if (cycle + 1) % 5 == 0:
            manager.save_all_states()
            manager.save_ecosystem_state()
            logger.info(f"💾 Checkpoint guardado (ciclo {cycle + 1}/{max_cycles})")

    # =========================================================================
    # 7. FINALIZACIÓN
    # =========================================================================
    logger.info("")
    logger.info("=" * 60)
    logger.info(" SIMULACIÓN COMPLETADA")
    logger.info("=" * 60)

    # Guardar estado final
    manager.save_all_states()
    manager.save_ecosystem_state()

    # Resumen final
    stats = manager.get_stats()
    logger.info(f"  Generaciones completadas: {stats['generation']}")
    logger.info(f"  Agentes vivos: {stats['alive']}")
    logger.info(f"  Capital total: ${stats['total_capital']:,.2f}")
    logger.info(f"  Capital medio: ${stats['avg_capital']:,.2f}")
    logger.info(f"  Mejor fitness: {stats['best_fitness']:+.4f}")
    logger.info(f"  Reserva central: ${stats['central_reserve']:,.2f}")

    # Mostrar resumen del puente de ejecución
    exec_summary = manager.execution.get_summary()
    logger.info(f"  Operaciones totales: {exec_summary['total_trades']}")
    logger.info(f"  Comisiones pagadas: ${exec_summary['total_commission']:,.4f}")
    logger.info(f"  Volumen operado: ${exec_summary['total_volume']:,.2f}")

    # Mostrar TOP 5 agentes
    alive = [a for a in manager.population if a.status != "DEAD"]
    if alive:
        top5 = sorted(alive, key=lambda a: a.get_fitness(), reverse=True)[:5]
        logger.info("")
        logger.info("🏆 TOP 5 AGENTES:")
        for i, agent in enumerate(top5, 1):
            logger.info(
                f"  #{i} {agent.id[:8]} | Gen-{agent.generation} | "
                f"Capital: ${agent.current_capital:,.2f} | "
                f"Fitness: {agent.get_fitness():+.4f} | "
                f"Trades: {agent.num_trades} | "
                f"ADN: {agent._dna_summary(agent.dna)}"
            )

    logger.info("")
    logger.info("Puedes restaurar esta simulación con: python main.py --restore")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()