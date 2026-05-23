# src/manager.py
# =============================================================================
# GESTOR DEL ECOSISTEMA (ECOSYSTEM MANAGER) — SEAT V1
# =============================================================================
# Actúa como las "leyes físicas" de la simulación. Orquesta:
# - Ciclos temporales (semanas simuladas o reales)
# - Evaluación de fitness al cierre de cada ciclo
# - Reproducción (agentes que alcanzan 150% generan hijos)
# - Extinción (agentes en bancarrota o ineficientes)
# - Control de recursos (disco, población máxima)
# - Cuenta Central de Reserva (capital de agentes muertos)
# =============================================================================

import json
import os
import shutil
import logging

from src.agent import TradingAgent
from src.data_feed import DataFeed
from src.execution import ExecutionBridge
from src.logger import log_generation_summary, log_evolution_event

logger = logging.getLogger("SEAT.Manager")


class EcosystemManager:
    """
    Gestor principal del ecosistema evolutivo.

    Atributos:
        settings (dict): Configuración global
        population (list): Lista de agentes vivos (TradingAgent)
        data_feed (DataFeed): Gestor centralizado de datos
        execution (ExecutionBridge): Puente de ejecución
        central_reserve (float): Capital de agentes muertos
        generation (int): Generación actual
        births_this_cycle (int): Nacimientos en el ciclo actual
        deaths_this_cycle (int): Muertes en el ciclo actual
    """

    def __init__(self, config_path: str = "config/settings.json"):
        """Inicializa el ecosistema cargando la configuración."""
        # Cargar configuración
        with open(config_path, 'r', encoding='utf-8') as f:
            self.settings = json.load(f)

        # Componentes principales
        self.data_feed = DataFeed(self.settings)
        self.execution = ExecutionBridge(self.settings)

        # Estado del ecosistema
        self.population = []
        self.central_reserve = 0.0
        self.generation = 0
        self.births_this_cycle = 0
        self.deaths_this_cycle = 0

        # Directorios
        self.state_dir = self.settings.get("state_dir", "data/state")
        os.makedirs(self.state_dir, exist_ok=True)

        logger.info("EcosystemManager inicializado")
        logger.info(f"  Modo: {self.settings.get('mode')}")
        logger.info(f"  Población inicial: {self.settings.get('initial_population_size')}")
        logger.info(f"  Hito reproducción: {self.settings.get('reproduction_target_multiplier')}x")
        logger.info(f"  Tasa mutación: ±{self.settings.get('mutation_rate')*100:.0f}%")

    # =========================================================================
    # INICIALIZACIÓN DE LA POBLACIÓN
    # =========================================================================

    def create_initial_population(self):
        """
        Genera la Población Cero: N agentes con ADN aleatorio y capital igual.
        """
        pop_size = self.settings.get("initial_population_size", 50)
        capital = self.settings.get("initial_agent_capital", 1000)

        logger.info(f"Creando Población Cero: {pop_size} agentes con ${capital:,.2f}")

        for i in range(pop_size):
            agent = TradingAgent(
                initial_capital=capital,
                generation=0,
                parent_id=None
            )
            self.population.append(agent)

        logger.info(f"Población Cero creada: {len(self.population)} agentes vivos")

    def restore_population(self) -> bool:
        """
        Intenta restaurar la población desde archivos de estado en disco.
        Retorna True si se restauró al menos un agente.
        """
        if not os.path.exists(self.state_dir):
            return False

        state_files = [f for f in os.listdir(self.state_dir) if f.endswith('.json')]

        if not state_files:
            return False

        logger.info(f"Restaurando {len(state_files)} agentes desde disco...")

        for filename in state_files:
            filepath = os.path.join(self.state_dir, filename)
            try:
                agent = TradingAgent.load_state(filepath)
                if agent.status != "DEAD":
                    self.population.append(agent)
            except Exception as e:
                logger.error(f"Error restaurando {filename}: {e}")

        logger.info(f"Restaurados: {len(self.population)} agentes vivos")
        return len(self.population) > 0

    # =========================================================================
    # CICLO SEMANAL (BUCLE PRINCIPAL DE SIMULACIÓN)
    # =========================================================================

    def run_weekly_cycle(self):
        """
        Ejecuta un ciclo semanal completo.

        En BACKTEST: avanza N velas (cycle_days * candles_per_day).
        En cada vela:
          1. DataFeed obtiene datos (centralizado)
          2. Cada agente evalúa y decide
          3. Se ejecutan las órdenes
          4. Se verifican protocolos de emergencia
        """
        candles_per_day = self.settings.get("cycle_candles_per_day", 24)
        cycle_days = self.settings.get("cycle_days", 7)
        total_candles = cycle_days * candles_per_day
        emergency_threshold = self.settings.get("emergency_drop_threshold", 0.20)

        self.births_this_cycle = 0
        self.deaths_this_cycle = 0

        logger.info(f"--- Ciclo Semanal Gen-{self.generation}: "
                    f"{total_candles} velas, {len(self.population)} agentes ---")

        for candle_idx in range(total_candles):
            # Verificar que hay datos disponibles (backtest puede agotarse)
            mode = self.settings.get("mode", "BACKTEST")
            if mode == "BACKTEST":
                if not self.data_feed.advance_backtest():
                    logger.warning("Datos de backtest agotados, terminando ciclo")
                    break

            # 1. Obtener datos de todos los mercados (1 llamada centralizada)
            all_market_data = self.data_feed.get_all_market_data()

            if not all_market_data:
                continue

            # 2. Cada agente toma decisiones
            for agent in list(self.population):
                if agent.status == "DEAD":
                    continue

                # Verificar protocolo de emergencia
                agent.check_emergency_protocol(emergency_threshold)

                # Tomar decisión
                decision = agent.make_decision(all_market_data)
                action = decision.get("action", "HOLD")
                asset = decision.get("asset")

                if action == "HOLD" or asset is None:
                    continue

                # Obtener precio actual
                df = all_market_data.get(asset)
                if df is None or df.empty:
                    continue
                current_price = float(df['close'].iloc[-1])

                # Ejecutar la orden
                if action == "BUY":
                    amount = decision.get("amount", 0)
                    if amount <= 0 or amount > agent.current_capital:
                        continue

                    result = self.execution.execute_order(
                        agent.id, asset, "BUY", amount, current_price
                    )

                    if result.get("filled"):
                        agent.open_position(
                            asset, result['quantity'],
                            result['price'], result['net_cost']
                        )

                elif action == "SELL":
                    if asset not in agent.positions:
                        continue

                    pos = agent.positions[asset]
                    sell_value = pos['quantity'] * current_price

                    result = self.execution.execute_order(
                        agent.id, asset, "SELL", sell_value, current_price
                    )

                    if result.get("filled"):
                        agent.close_position(asset, result['net_proceeds'])

            # Log de progreso cada 24 velas (1 día simulado)
            if (candle_idx + 1) % candles_per_day == 0:
                day = (candle_idx + 1) // candles_per_day
                alive = sum(1 for a in self.population if a.status != "DEAD")
                logger.debug(f"  Día {day}/{cycle_days}: {alive} agentes activos")

    # =========================================================================
    # EVALUACIÓN DE GENERACIÓN (FIN DE CICLO)
    # =========================================================================

    def evaluate_generation(self):
        """
        Evaluación al cierre de cada ciclo:
        1. Liquidar posiciones abiertas para calcular capital real
        2. Calcular Fitness Score de cada agente
        3. Otorgar puntos de constancia y escudos
        4. Reproducción de agentes exitosos (≥150%)
        5. Extinción de agentes en bancarrota
        """
        logger.info("=" * 50)
        logger.info(f"EVALUACIÓN DE GENERACIÓN {self.generation}")
        logger.info("=" * 50)

        current_prices = self.data_feed.get_current_prices()
        reproduction_target = self.settings.get("reproduction_target_multiplier", 1.5)
        bankruptcy_threshold = self.settings.get("bankruptcy_threshold", 0.05)
        max_pop = self.settings.get("max_population", 200)

        agents_to_reproduce = []
        agents_to_kill = []

        for agent in list(self.population):
            if agent.status == "DEAD":
                continue

            # Liquidar posiciones abiertas para tener capital real
            agent.force_liquidate(current_prices)

            # Calcular fitness
            fitness = agent.get_fitness()
            profit_pct = (agent.current_capital - agent.initial_capital) / \
                         agent.initial_capital if agent.initial_capital > 0 else 0

            logger.debug(
                f"  {agent.id[:8]} | Capital: ${agent.current_capital:>10,.2f} | "
                f"PnL: {profit_pct:+.1%} | Fitness: {fitness:+.4f} | "
                f"Trades: {agent.num_trades} | Puntos: {agent.survival_points} | "
                f"Escudo: {'✓' if agent.has_shield else '✗'}"
            )

            # --- PUNTOS DE CONSTANCIA ---
            if agent.current_capital > agent.initial_capital:
                agent.survival_points += 1
                if agent.survival_points >= self.settings.get("shield_points_required", 3):
                    agent.has_shield = True
                    agent.survival_points = 0
                    log_evolution_event(logger, "SHIELD", agent.id,
                                        "Escudo salvavidas otorgado")

            # --- EXTINCIÓN ---
            capital_ratio = agent.current_capital / agent.initial_capital \
                if agent.initial_capital > 0 else 0

            if agent.current_capital <= 0:
                # Capital 0 → muerte fulminante, sin escudo
                agents_to_kill.append(agent)
                log_evolution_event(logger, "DEATH", agent.id,
                                    "Capital agotado (bancarrota total)")

            elif capital_ratio < bankruptcy_threshold and not agent.has_shield:
                # Muy bajo sin escudo → muerte
                agents_to_kill.append(agent)
                log_evolution_event(logger, "DEATH", agent.id,
                                    f"Capital crítico ({capital_ratio:.1%}) sin escudo")

            elif capital_ratio < bankruptcy_threshold and agent.has_shield:
                # Muy bajo con escudo → consume escudo, sobrevive
                agent.has_shield = False
                agent.emergency_mode = False
                agent.status = "ALIVE"
                log_evolution_event(logger, "SHIELD", agent.id,
                                    "Escudo consumido, sobrevive 1 ciclo más")

            # --- REPRODUCCIÓN ---
            elif capital_ratio >= reproduction_target:
                if len(self.population) + 2 <= max_pop:
                    agents_to_reproduce.append(agent)

            # Resetear modo emergencia para el siguiente ciclo
            if agent.emergency_mode and agent not in agents_to_kill:
                agent.emergency_mode = False
                agent.status = "ALIVE"

        # Ejecutar extinciones
        for agent in agents_to_kill:
            self._kill_agent(agent)

        # Ejecutar reproducciones
        for agent in agents_to_reproduce:
            self._reproduce_agent(agent)

        # Log resumen
        log_generation_summary(
            logger, self.generation, self.population,
            self.births_this_cycle, self.deaths_this_cycle,
            self.central_reserve
        )

        self.generation += 1

        # Guardar automáticamente el estado al final de cada ciclo semanal (resiliencia ante apagones)
        self.save_all_states()
        self.save_ecosystem_state()

    # =========================================================================
    # REPRODUCCIÓN
    # =========================================================================

    def _reproduce_agent(self, parent: TradingAgent):
        """
        El padre genera 2 hijos, cediéndoles el 50% de su capital.
        Cada hijo hereda ADN mutado.
        """
        capital_for_children = parent.current_capital * 0.50
        capital_per_child = capital_for_children / 2

        # Restar capital al padre
        parent.current_capital -= capital_for_children
        # Resetear el baseline del padre
        parent.initial_capital = parent.current_capital
        parent.num_trades = 0
        parent.trade_history = []

        log_evolution_event(
            logger, "REPRODUCE", parent.id,
            f"Genera 2 hijos con ${capital_per_child:,.2f} cada uno | "
            f"Padre conserva ${parent.current_capital:,.2f}"
        )

        for i in range(2):
            child = TradingAgent(
                parent_dna=parent.dna,
                initial_capital=capital_per_child,
                generation=parent.generation + 1,
                parent_id=parent.id,
            )
            self.population.append(child)
            self.births_this_cycle += 1

            log_evolution_event(
                logger, "BIRTH", child.id,
                f"Hijo #{i+1} de {parent.id[:8]} | Gen-{child.generation} | "
                f"Capital: ${capital_per_child:,.2f}"
            )

    # =========================================================================
    # EXTINCIÓN
    # =========================================================================

    def _kill_agent(self, agent: TradingAgent):
        """
        Elimina un agente del ecosistema.
        Transfiere capital remanente a la Cuenta Central de Reserva.
        """
        self.central_reserve += agent.current_capital
        agent.status = "DEAD"
        agent.current_capital = 0

        # Eliminar del disco
        agent.delete_state(self.state_dir)

        # Eliminar de la población
        if agent in self.population:
            self.population.remove(agent)

        self.deaths_this_cycle += 1

    # =========================================================================
    # CONTROL DE RECURSOS
    # =========================================================================

    def enforce_disk_limit(self):
        """
        Controla población máxima y uso de disco.
        Si se supera el límite, elimina a los agentes con peor fitness.
        """
        max_pop = self.settings.get("max_population", 200)
        max_disk_mb = self.settings.get("max_disk_space_mb", 50000)

        # 1. Limitar por población máxima
        if len(self.population) > max_pop:
            excess = len(self.population) - max_pop
            logger.warning(
                f"Población ({len(self.population)}) excede máximo ({max_pop}). "
                f"Eliminando {excess} agentes con peor fitness."
            )
            # Ordenar por fitness (peores primero)
            sorted_agents = sorted(self.population, key=lambda a: a.get_fitness())
            for agent in sorted_agents[:excess]:
                log_evolution_event(logger, "DEATH", agent.id,
                                    f"Criba por sobrepoblación (Fitness={agent.get_fitness():.4f})")
                self._kill_agent(agent)

        # 2. Limitar por espacio en disco
        disk_usage = self._get_state_dir_size_mb()
        if disk_usage > max_disk_mb:
            logger.warning(
                f"Uso de disco ({disk_usage:.1f}MB) excede límite ({max_disk_mb}MB). "
                f"Eliminando agentes con peor rendimiento."
            )
            sorted_agents = sorted(self.population, key=lambda a: a.get_fitness())
            while self._get_state_dir_size_mb() > max_disk_mb * 0.9 and sorted_agents:
                agent = sorted_agents.pop(0)
                log_evolution_event(logger, "DEATH", agent.id,
                                    "Criba por límite de disco")
                self._kill_agent(agent)

    def _get_state_dir_size_mb(self) -> float:
        """Calcula el tamaño del directorio de estados en MB."""
        total = 0
        if os.path.exists(self.state_dir):
            for f in os.listdir(self.state_dir):
                fp = os.path.join(self.state_dir, f)
                if os.path.isfile(fp):
                    total += os.path.getsize(fp)
        return total / (1024 * 1024)

    # =========================================================================
    # PERSISTENCIA DEL ECOSISTEMA
    # =========================================================================

    def save_all_states(self):
        """Guarda el estado de todos los agentes vivos en disco."""
        saved = 0
        # Asegurarnos de limpiar archivos de agentes que murieron
        if os.path.exists(self.state_dir):
            all_files = os.listdir(self.state_dir)
            active_ids = {f"{a.id}.json" for a in self.population if a.status != "DEAD"}
            for filename in all_files:
                if filename.endswith(".json") and filename != "ecosystem_state.json":
                    if filename not in active_ids:
                        os.remove(os.path.join(self.state_dir, filename))

        for agent in self.population:
            if agent.status != "DEAD":
                agent.save_state(self.state_dir)
                saved += 1
        logger.info(f"Estado guardado: {saved} agentes en {self.state_dir}/")

    def save_ecosystem_state(self):
        """
        Guarda el estado global del EcosystemManager y del DataFeed.
        Esto permite reanudar la simulación tras un reinicio de PC o corte de luz.
        """
        filepath = os.path.join(self.state_dir, "ecosystem_state.json")
        state = {
            "generation": self.generation,
            "central_reserve": self.central_reserve,
            "backtest_index": self.data_feed.backtest_index,
            "mode": self.settings.get("mode")
        }
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(state, f, indent=2, ensure_ascii=False)
            logger.info(f"💾 Estado global del ecosistema guardado con éxito en {filepath}")
        except Exception as e:
            logger.error(f"Error guardando estado global del ecosistema: {e}")

    def restore_ecosystem_state(self) -> bool:
        """
        Restaura el estado global del EcosystemManager y DataFeed.

        Retorna:
            True si se pudo restaurar el estado previo, False en caso contrario.
        """
        filepath = os.path.join(self.state_dir, "ecosystem_state.json")
        if not os.path.exists(filepath):
            logger.info("No se encontró ningún estado global previo. Se iniciará desde cero.")
            return False

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                state = json.load(f)

            self.generation = state.get("generation", 0)
            self.central_reserve = state.get("central_reserve", 0.0)
            
            # Guardamos el índice temporalmente para que main.py pueda pasarlo a initialize_backtest
            self.restored_backtest_index = state.get("backtest_index")
            
            logger.info(
                f"🔌 ESTADO GLOBAL RECUPERADO | Generación: {self.generation} | "
                f"Reserva Central: ${self.central_reserve:,.2f} | "
                f"Índice de Backtest previo: {self.restored_backtest_index}"
            )
            return True
        except Exception as e:
            logger.error(f"Error restaurando estado global del ecosistema: {e}")
            return False

    def get_stats(self) -> dict:
        """Retorna estadísticas del ecosistema para monitoring."""
        alive = [a for a in self.population if a.status != "DEAD"]
        capitals = [a.current_capital for a in alive]
        return {
            "generation": self.generation,
            "alive": len(alive),
            "total_capital": sum(capitals) if capitals else 0,
            "avg_capital": sum(capitals) / len(capitals) if capitals else 0,
            "best_fitness": max((a.get_fitness() for a in alive), default=0),
            "central_reserve": self.central_reserve,
            "births": self.births_this_cycle,
            "deaths": self.deaths_this_cycle,
        }