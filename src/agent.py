# src/agent.py
# =============================================================================
# AGENTE DE TRADING (INDIVIDUO) — SEAT V1
# =============================================================================
# Cada agente es una entidad autónoma con:
# - ADN (Cromosoma): Diccionario de hiperparámetros que define su comportamiento
# - Estrategia Trend Following: Busca tendencias fuertes y las sigue
# - Sistema de supervivencia: Puntos, escudos, modo emergencia
# - Persistencia: Puede guardarse/cargarse de disco
# =============================================================================

import uuid
import json
import os
import random
import logging
from copy import deepcopy

from src.indicators import (
    compute_trend_strength, compute_volatility,
    get_current_rsi, compute_atr
)

logger = logging.getLogger("SEAT.Agent")

# Rangos válidos para cada gen del ADN (para clamp post-mutación)
DNA_RANGES = {
    "min_trend_strength": (0.001, 0.15),
    "min_volatility":     (0.002, 0.08),
    "rsi_oversold":       (15, 45),
    "rsi_overbought":     (55, 85),
    "position_size_pct":  (0.10, 0.95),
    "stop_loss_pct":      (0.02, 0.20),
    "take_profit_pct":    (0.03, 0.40),
    "ema_fast_period":    (3, 30),
    "ema_slow_period":    (15, 80),
    "rsi_period":         (5, 25),
}


class TradingAgent:
    """
    Agente autónomo de trading con ADN heredable y mutable.

    Atributos:
        id (str): Identificador único (UUID)
        status (str): Estado actual ('ALIVE', 'HIBERNATING', 'DEAD')
        dna (dict): Cromosoma con hiperparámetros de decisión
        initial_capital (float): Capital al inicio del ciclo actual
        current_capital (float): Capital disponible ahora
        positions (dict): Posiciones abiertas {asset: {entry_price, quantity, capital_used}}
        trade_history (list): Historial de operaciones completadas
        num_trades (int): Contador total de operaciones
        survival_points (int): Puntos de constancia acumulados
        has_shield (bool): Si tiene escudo salvavidas
        emergency_mode (bool): Si está en Modo Ahorro Absoluto
        generation (int): Generación a la que pertenece
        parent_id (str): ID del agente padre (None si es gen-0)
    """

    def __init__(self, parent_dna=None, initial_capital=1000,
                 generation=0, parent_id=None):
        self.id = str(uuid.uuid4())
        self.status = "ALIVE"
        self.generation = generation
        self.parent_id = parent_id

        # Capital
        self.initial_capital = initial_capital
        self.current_capital = initial_capital

        # Posiciones abiertas: {asset: {entry_price, quantity, capital_used}}
        self.positions = {}

        # Historial de operaciones
        self.trade_history = []
        self.num_trades = 0

        # Sistema de supervivencia
        self.survival_points = 0
        self.has_shield = False
        self.emergency_mode = False

        # ADN: heredar con mutación o generar aleatorio
        if parent_dna:
            self.dna = self._mutate_dna(parent_dna)
        else:
            self.dna = self._generate_random_dna()

        short_id = self.id[:8]
        logger.debug(
            f"Agente {short_id} creado | Gen: {generation} | "
            f"Capital: ${initial_capital:,.2f} | "
            f"Padre: {parent_id[:8] if parent_id else 'NINGUNO'}"
        )

    # =========================================================================
    # GENERACIÓN Y MUTACIÓN DE ADN
    # =========================================================================

    def _generate_random_dna(self) -> dict:
        """Genera un cromosoma aleatorio dentro de los rangos válidos."""
        dna = {
            # Paciencia: cuándo operar
            "min_trend_strength": random.uniform(0.005, 0.08),
            "min_volatility": random.uniform(0.005, 0.04),
            "rsi_oversold": random.randint(20, 40),
            "rsi_overbought": random.randint(60, 80),
            # Riesgo: cuánto arriesgar
            "position_size_pct": random.uniform(0.20, 0.80),
            "stop_loss_pct": random.uniform(0.03, 0.12),
            "take_profit_pct": random.uniform(0.05, 0.25),
            # Indicadores: configuración técnica
            "ema_fast_period": random.randint(5, 20),
            "ema_slow_period": random.randint(20, 55),
            "rsi_period": random.randint(7, 21),
        }
        logger.debug(f"ADN aleatorio generado: {self._dna_summary(dna)}")
        return dna

    def _mutate_dna(self, parent_dna: dict) -> dict:
        """
        Muta el ADN heredado del padre aplicando variaciones ±10%.
        Variables float: valor * uniform(0.90, 1.10)
        Variables int: valor + randint(-2, 2)
        Post-mutación: clamp a rangos válidos.
        """
        mutated = deepcopy(parent_dna)
        mutations = []

        for gene, value in mutated.items():
            old_value = value
            if isinstance(value, float):
                mutated[gene] = value * random.uniform(0.90, 1.10)
            elif isinstance(value, int):
                mutated[gene] = value + random.randint(-2, 2)

            # Clamp a rangos válidos
            if gene in DNA_RANGES:
                min_val, max_val = DNA_RANGES[gene]
                if isinstance(mutated[gene], float):
                    mutated[gene] = max(min_val, min(max_val, mutated[gene]))
                else:
                    mutated[gene] = max(int(min_val), min(int(max_val), mutated[gene]))

            if mutated[gene] != old_value:
                mutations.append(gene)

        # Asegurar que ema_fast < ema_slow
        if mutated["ema_fast_period"] >= mutated["ema_slow_period"]:
            mutated["ema_slow_period"] = mutated["ema_fast_period"] + 5

        logger.debug(f"Mutación: {len(mutations)} genes alterados: {mutations}")
        return mutated

    def _dna_summary(self, dna: dict) -> str:
        """Resumen compacto del ADN para logging."""
        return (f"trend>{dna['min_trend_strength']:.3f} "
                f"vol>{dna['min_volatility']:.3f} "
                f"risk={dna['position_size_pct']:.0%} "
                f"SL={dna['stop_loss_pct']:.0%} "
                f"TP={dna['take_profit_pct']:.0%} "
                f"EMA={dna['ema_fast_period']}/{dna['ema_slow_period']}")

    # =========================================================================
    # LÓGICA DE DECISIÓN — TREND FOLLOWING
    # =========================================================================

    def make_decision(self, all_market_data: dict) -> dict:
        """
        Núcleo de la IA. Analiza todos los mercados y decide la mejor acción.

        Flujo:
        1. Si está en emergencia → HOLD (no hacer nada)
        2. Verificar posiciones abiertas → ¿hay que cerrar por SL/TP?
        3. Escanear mercados → buscar la tendencia más fuerte
        4. Si cumple criterios del ADN → BUY
        5. Si nada cumple → HOLD (inactividad productiva)

        Retorna:
            dict con {action, asset, amount, reason, details}
        """
        short_id = self.id[:8]

        # 1. Modo emergencia: no hacer nada
        if self.emergency_mode:
            return {"action": "HOLD", "asset": None,
                    "reason": "Modo Ahorro Absoluto activo"}

        # 2. Verificar posiciones abiertas (SL/TP)
        close_decision = self._check_open_positions(all_market_data)
        if close_decision:
            return close_decision

        # 3. Si ya tenemos posición, no abrir otra (un asset a la vez)
        if self.positions:
            return {"action": "HOLD", "asset": None,
                    "reason": "Ya hay posición abierta, esperando SL/TP"}

        # 4. Escanear mercados buscando la mejor oportunidad
        best_asset = None
        best_strength = 0.0
        scan_details = {}

        for asset, df in all_market_data.items():
            if len(df) < self.dna["ema_slow_period"] + 10:
                continue

            trend = compute_trend_strength(
                df, self.dna["ema_fast_period"], self.dna["ema_slow_period"]
            )
            vol = compute_volatility(df, 20)
            rsi = get_current_rsi(df, self.dna["rsi_period"])

            scan_details[asset] = {"trend": trend, "vol": vol, "rsi": rsi}

            # Filtro 1: fuerza de tendencia mínima
            if abs(trend) < self.dna["min_trend_strength"]:
                continue
            # Filtro 2: volatilidad mínima
            if vol < self.dna["min_volatility"]:
                continue
            # Filtro 3: RSI no sobrecomprado (para compra en tendencia alcista)
            if trend > 0 and rsi > self.dna["rsi_overbought"]:
                continue
            # Filtro 4: RSI no sobrevendido (para venta en tendencia bajista)
            if trend < 0 and rsi < self.dna["rsi_oversold"]:
                continue

            if abs(trend) > best_strength:
                best_strength = abs(trend)
                best_asset = asset

        # 5. Si encontramos un buen mercado → BUY
        if best_asset and best_strength > 0:
            amount = self.current_capital * self.dna["position_size_pct"]
            details = scan_details.get(best_asset, {})

            logger.debug(
                f"Agente {short_id} → SEÑAL BUY en {best_asset} | "
                f"Fuerza: {best_strength:.4f} | RSI: {details.get('rsi', 0):.1f}"
            )

            return {
                "action": "BUY",
                "asset": best_asset,
                "amount": amount,
                "reason": f"Tendencia fuerte detectada (strength={best_strength:.4f})",
                "details": details,
            }

        # 6. Nada cumple los criterios → HOLD
        return {"action": "HOLD", "asset": None,
                "reason": "Ningún mercado cumple criterios del ADN",
                "details": scan_details}

    def _check_open_positions(self, all_market_data: dict) -> dict:
        """
        Verifica posiciones abiertas contra Stop Loss y Take Profit.

        Retorna:
            Dict con decisión de cierre, o None si no hay que cerrar.
        """
        for asset, pos in list(self.positions.items()):
            if asset not in all_market_data:
                continue

            df = all_market_data[asset]
            if df.empty:
                continue

            current_price = float(df['close'].iloc[-1])
            entry_price = pos['entry_price']
            pnl_pct = (current_price - entry_price) / entry_price

            # Stop Loss: cerrar si la pérdida supera el umbral
            if pnl_pct <= -self.dna["stop_loss_pct"]:
                sell_amount = pos['quantity'] * current_price
                logger.debug(
                    f"Agente {self.id[:8]} → STOP LOSS en {asset} | "
                    f"PnL: {pnl_pct:.2%}"
                )
                return {
                    "action": "SELL",
                    "asset": asset,
                    "amount": sell_amount,
                    "reason": f"Stop Loss activado (PnL={pnl_pct:.2%})",
                    "details": {"pnl_pct": pnl_pct, "price": current_price},
                }

            # Take Profit: cerrar si el beneficio alcanza el objetivo
            if pnl_pct >= self.dna["take_profit_pct"]:
                sell_amount = pos['quantity'] * current_price
                logger.debug(
                    f"Agente {self.id[:8]} → TAKE PROFIT en {asset} | "
                    f"PnL: {pnl_pct:.2%}"
                )
                return {
                    "action": "SELL",
                    "asset": asset,
                    "amount": sell_amount,
                    "reason": f"Take Profit alcanzado (PnL={pnl_pct:.2%})",
                    "details": {"pnl_pct": pnl_pct, "price": current_price},
                }

        return None

    # =========================================================================
    # GESTIÓN DE POSICIONES
    # =========================================================================

    def open_position(self, asset: str, quantity: float, price: float,
                      capital_used: float):
        """Registra una nueva posición abierta."""
        self.positions[asset] = {
            "entry_price": price,
            "quantity": quantity,
            "capital_used": capital_used,
        }
        self.current_capital -= capital_used
        self.num_trades += 1

        logger.debug(
            f"Agente {self.id[:8]} abrió posición: {asset} | "
            f"Qty: {quantity:.6f} @ ${price:,.2f} | "
            f"Capital usado: ${capital_used:,.2f} | "
            f"Capital restante: ${self.current_capital:,.2f}"
        )

    def close_position(self, asset: str, proceeds: float):
        """Cierra una posición y registra el resultado."""
        if asset not in self.positions:
            return

        pos = self.positions.pop(asset)
        pnl = proceeds - pos['capital_used']

        self.current_capital += proceeds
        self.num_trades += 1

        self.trade_history.append({
            "asset": asset,
            "entry_price": pos['entry_price'],
            "capital_used": pos['capital_used'],
            "proceeds": proceeds,
            "pnl": pnl,
            "pnl_pct": pnl / pos['capital_used'] if pos['capital_used'] > 0 else 0,
        })

        logger.debug(
            f"Agente {self.id[:8]} cerró posición: {asset} | "
            f"PnL: ${pnl:+,.2f} ({pnl/pos['capital_used']:.2%}) | "
            f"Capital: ${self.current_capital:,.2f}"
        )

    def get_total_value(self, current_prices: dict) -> float:
        """Calcula el valor total (capital + posiciones abiertas)."""
        total = self.current_capital
        for asset, pos in self.positions.items():
            if asset in current_prices:
                total += pos['quantity'] * current_prices[asset]
            else:
                total += pos['capital_used']
        return total

    # =========================================================================
    # PROTOCOLO DE EMERGENCIA
    # =========================================================================

    def check_emergency_protocol(self, emergency_threshold: float = 0.20):
        """
        Si el capital cae por debajo del umbral, activa Modo Ahorro Absoluto.
        El agente liquida todo y entra en hibernación.
        """
        if self.emergency_mode:
            return

        total = self.current_capital
        for pos in self.positions.values():
            total += pos['capital_used']

        if total <= (self.initial_capital * emergency_threshold):
            self.emergency_mode = True
            self.status = "HIBERNATING"
            logger.warning(
                f"😴 Agente {self.id[:8]} → MODO AHORRO ABSOLUTO | "
                f"Capital: ${total:,.2f} (umbral: "
                f"${self.initial_capital * emergency_threshold:,.2f})"
            )

    def force_liquidate(self, current_prices: dict):
        """Liquida todas las posiciones abiertas (para emergencia o muerte)."""
        for asset in list(self.positions.keys()):
            if asset in current_prices:
                pos = self.positions[asset]
                proceeds = pos['quantity'] * current_prices[asset]
                self.close_position(asset, proceeds)

    # =========================================================================
    # PERSISTENCIA EN DISCO
    # =========================================================================

    def save_state(self, state_dir: str = "data/state"):
        """Serializa el estado completo del agente a un archivo JSON."""
        os.makedirs(state_dir, exist_ok=True)
        filepath = os.path.join(state_dir, f"{self.id}.json")

        state = {
            "id": self.id,
            "status": self.status,
            "generation": self.generation,
            "parent_id": self.parent_id,
            "dna": self.dna,
            "initial_capital": self.initial_capital,
            "current_capital": self.current_capital,
            "positions": self.positions,
            "trade_history": self.trade_history,
            "num_trades": self.num_trades,
            "survival_points": self.survival_points,
            "has_shield": self.has_shield,
            "emergency_mode": self.emergency_mode,
        }

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(state, f, indent=2, ensure_ascii=False)

    @classmethod
    def load_state(cls, filepath: str) -> 'TradingAgent':
        """Reconstruye un agente desde un archivo de estado."""
        with open(filepath, 'r', encoding='utf-8') as f:
            state = json.load(f)

        agent = cls.__new__(cls)
        agent.id = state["id"]
        agent.status = state["status"]
        agent.generation = state.get("generation", 0)
        agent.parent_id = state.get("parent_id")
        agent.dna = state["dna"]
        agent.initial_capital = state["initial_capital"]
        agent.current_capital = state["current_capital"]
        agent.positions = state.get("positions", {})
        agent.trade_history = state.get("trade_history", [])
        agent.num_trades = state.get("num_trades", 0)
        agent.survival_points = state.get("survival_points", 0)
        agent.has_shield = state.get("has_shield", False)
        agent.emergency_mode = state.get("emergency_mode", False)

        logger.debug(f"Agente {agent.id[:8]} restaurado desde disco")
        return agent

    def delete_state(self, state_dir: str = "data/state"):
        """Elimina el archivo de estado del agente del disco."""
        filepath = os.path.join(state_dir, f"{self.id}.json")
        if os.path.exists(filepath):
            os.remove(filepath)

    def get_fitness(self) -> float:
        """
        Calcula el Fitness Score del agente.
        Fitness = Beneficio_Neto / max(Num_Operaciones, 1)
        Premia pocos trades muy rentables (trend following eficiente).
        """
        profit = self.current_capital - self.initial_capital
        return profit / max(self.num_trades, 1)

    def __repr__(self):
        return (f"Agent({self.id[:8]} Gen{self.generation} "
                f"${self.current_capital:,.2f} "
                f"Fitness={self.get_fitness():+.2f} "
                f"Trades={self.num_trades})")