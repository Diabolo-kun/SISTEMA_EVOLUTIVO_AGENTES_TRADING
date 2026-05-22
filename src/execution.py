# src/execution.py
# =============================================================================
# PUENTE DE EJECUCIÓN (EXECUTION BRIDGE) — SEAT V1
# =============================================================================
# Funciona como un conmutador de entornos entre simulación y trading real.
#
# Modo PAPER_TRADING / BACKTEST (Sandbox):
#   - Simula la ejecución de órdenes con capital ficticio
#   - Aplica comisiones y slippage realistas
#   - Registra todas las operaciones en un log auditable
#
# Modo LIVE (futuro):
#   - Conecta con exchanges reales vía ccxt
#   - Ejecuta órdenes con dinero real
#   - Misma interfaz que sandbox para intercambio transparente
#
# IMPORTANTE: Cada operación se loguea en formato JSONL para análisis
# posterior. Esto permite reconstruir el historial completo de cualquier agente.
# =============================================================================

import os
import json
import random
import logging
from datetime import datetime

logger = logging.getLogger("SEAT.Execution")


class ExecutionBridge:
    """
    Puente de ejecución que abstrae la diferencia entre simulación y trading real.

    En modo sandbox, simula operaciones con comisiones y slippage realistas.
    En modo live, conectaría con exchanges reales (no implementado en V1).

    Atributos:
        mode (str): Modo de operación ('BACKTEST', 'PAPER_TRADING', 'LIVE')
        commission_rate (float): Tasa de comisión por operación (ej: 0.001 = 0.1%)
        slippage_pct (float): Porcentaje de slippage simulado
        trade_log (list): Historial de todas las operaciones ejecutadas
        log_file (str): Ruta al archivo de log de operaciones
    """

    def __init__(self, settings: dict):
        """
        Inicializa el puente de ejecución.

        Parámetros:
            settings: Configuración global del ecosistema (de settings.json)
        """
        self.mode = settings.get("mode", "BACKTEST")
        self.commission_rate = settings.get("sandbox_commission_rate", 0.001)
        self.slippage_pct = settings.get("sandbox_slippage_pct", 0.0005)
        self.log_dir = settings.get("log_dir", "data/logs")

        # Historial de operaciones en memoria (para acceso rápido)
        self.trade_log = []

        # Archivo de log persistente (JSONL = una línea JSON por operación)
        os.makedirs(self.log_dir, exist_ok=True)
        self.log_file = os.path.join(
            self.log_dir,
            f"trades_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl"
        )

        logger.info(f"ExecutionBridge inicializado | Modo: {self.mode} | "
                    f"Comisión: {self.commission_rate*100:.2f}% | "
                    f"Slippage: {self.slippage_pct*100:.3f}%")

    # =========================================================================
    # INTERFAZ PÚBLICA — EJECUTAR ORDEN
    # =========================================================================

    def execute_order(self, agent_id: str, asset: str, action: str,
                      amount: float, price: float) -> dict:
        """
        Punto de entrada principal para ejecutar una orden de trading.

        Dependiendo del modo, delega a simulación o a exchange real.

        Parámetros:
            agent_id (str): ID del agente que emite la orden
            asset (str): Par de trading (ej: 'BTC/USDT')
            action (str): Tipo de orden ('BUY' o 'SELL')
            amount (float): Cantidad de capital a usar (en USDT/USD)
            price (float): Precio actual del activo

        Retorna:
            Diccionario con resultado de la ejecución:
            {
                'filled': bool,       # Si la orden se ejecutó correctamente
                'action': str,        # 'BUY' o 'SELL'
                'asset': str,         # Par operado
                'amount': float,      # Cantidad de capital usada
                'quantity': float,    # Cantidad del activo comprada/vendida
                'price': float,       # Precio real de ejecución (con slippage)
                'commission': float,  # Comisión cobrada
                'net_cost': float,    # Coste neto total (para BUY)
                'net_proceeds': float,# Ingreso neto total (para SELL)
                'timestamp': str,     # Momento de ejecución
                'agent_id': str,      # ID del agente
            }
        """
        if self.mode in ("PAPER_TRADING", "BACKTEST"):
            return self._simulate_order(agent_id, asset, action, amount, price)
        elif self.mode == "LIVE":
            return self._send_to_exchange(agent_id, asset, action, amount, price)
        else:
            logger.error(f"Modo de ejecución desconocido: {self.mode}")
            return {"filled": False, "error": f"Modo desconocido: {self.mode}"}

    # =========================================================================
    # MODO SANDBOX — Simulación Realista
    # =========================================================================

    def _simulate_order(self, agent_id: str, asset: str, action: str,
                        amount: float, price: float) -> dict:
        """
        Simula la ejecución de una orden aplicando comisiones y slippage.

        El slippage simula la diferencia entre el precio esperado y el precio
        real de ejecución. En mercados reales esto ocurre por:
        - Falta de liquidez (orderbook delgado)
        - Latencia en la ejecución
        - Movimiento del precio entre envío y ejecución

        Parámetros:
            agent_id: ID del agente
            asset: Par de trading
            action: 'BUY' o 'SELL'
            amount: Capital a usar
            price: Precio de referencia

        Retorna:
            Dict con detalles de la ejecución simulada.
        """
        # -----------------------------------------------------------------
        # 1. Calcular SLIPPAGE (desviación del precio esperado)
        # -----------------------------------------------------------------
        # Slippage aleatorio: el precio real difiere ±slippage_pct del ideal
        # Para BUY: slippage sube el precio (pagamos más)
        # Para SELL: slippage baja el precio (recibimos menos)
        slippage_factor = random.uniform(-self.slippage_pct, self.slippage_pct)

        if action == "BUY":
            # Al comprar, el slippage tiende a ser desfavorable (precio sube)
            execution_price = price * (1 + abs(slippage_factor))
        else:
            # Al vender, el slippage tiende a ser desfavorable (precio baja)
            execution_price = price * (1 - abs(slippage_factor))

        # -----------------------------------------------------------------
        # 2. Calcular CANTIDAD del activo
        # -----------------------------------------------------------------
        # Cuántas unidades del activo podemos comprar/vender con 'amount'
        quantity = amount / execution_price

        # -----------------------------------------------------------------
        # 3. Calcular COMISIÓN
        # -----------------------------------------------------------------
        commission = amount * self.commission_rate

        # -----------------------------------------------------------------
        # 4. Calcular RESULTADO NETO
        # -----------------------------------------------------------------
        if action == "BUY":
            # Al comprar: pagamos amount + commission
            net_cost = amount + commission
            net_proceeds = 0.0
        else:
            # Al vender: recibimos amount - commission
            net_cost = 0.0
            net_proceeds = amount - commission

        # -----------------------------------------------------------------
        # 5. Construir resultado
        # -----------------------------------------------------------------
        result = {
            "filled": True,
            "action": action,
            "asset": asset,
            "amount": round(amount, 4),
            "quantity": round(quantity, 8),
            "price": round(execution_price, 2),
            "original_price": round(price, 2),
            "slippage": round(slippage_factor * 100, 4),  # en porcentaje
            "commission": round(commission, 4),
            "net_cost": round(net_cost, 4),
            "net_proceeds": round(net_proceeds, 4),
            "timestamp": datetime.now().isoformat(),
            "agent_id": agent_id,
            "mode": self.mode,
        }

        # -----------------------------------------------------------------
        # 6. Registrar la operación
        # -----------------------------------------------------------------
        self._log_trade(result)

        short_id = agent_id[:8]
        emoji = "🟢" if action == "BUY" else "🔴"
        logger.info(
            f"{emoji} TRADE | {short_id} | {action:4s} {asset} | "
            f"${amount:>10,.2f} @ ${execution_price:>12,.2f} | "
            f"Comisión: ${commission:.4f} | Slippage: {slippage_factor*100:+.3f}%"
        )

        return result

    # =========================================================================
    # MODO LIVE — Exchange Real (Preparado para V2)
    # =========================================================================

    def _send_to_exchange(self, agent_id: str, asset: str, action: str,
                          amount: float, price: float) -> dict:
        """
        Envía una orden real a un exchange vía ccxt.

        REVISIÓN: Este método está preparado pero NO implementado en V1.
        Cuando se active, usará ccxt para crear órdenes de mercado reales.
        Se necesitará:
        - API Key y Secret configurados en config/.env
        - Validación adicional de fondos en el exchange
        - Manejo de errores de red y timeouts

        ⚠️ PELIGRO: Este modo usa DINERO REAL. Solo activar después de
        extenso testing en modo PAPER_TRADING/BACKTEST.
        """
        logger.critical(
            f"⚠️  MODO LIVE NO IMPLEMENTADO EN V1. "
            f"Orden rechazada: {action} {asset} por agente {agent_id[:8]}"
        )
        return {
            "filled": False,
            "error": "Modo LIVE no implementado en V1. Use BACKTEST o PAPER_TRADING.",
            "agent_id": agent_id,
        }

    # =========================================================================
    # LOGGING DE OPERACIONES
    # =========================================================================

    def _log_trade(self, trade_result: dict):
        """
        Registra una operación en memoria y en disco (formato JSONL).

        El formato JSONL (JSON Lines) permite:
        - Append rápido sin leer el archivo completo
        - Procesamiento línea por línea para análisis
        - Compatibilidad con herramientas de data science

        Parámetros:
            trade_result: Dict con los detalles de la operación
        """
        # Guardar en memoria
        self.trade_log.append(trade_result)

        # Guardar en disco (append)
        try:
            with open(self.log_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(trade_result, ensure_ascii=False) + '\n')
        except IOError as e:
            logger.error(f"Error escribiendo log de trades: {e}")

    def get_agent_trades(self, agent_id: str) -> list:
        """
        Obtiene todas las operaciones de un agente específico.

        Útil para calcular métricas de rendimiento, auditar decisiones,
        y para el cálculo de Fitness Score.

        Parámetros:
            agent_id: ID del agente

        Retorna:
            Lista de dicts con las operaciones del agente.
        """
        return [t for t in self.trade_log if t.get("agent_id") == agent_id]

    def get_trade_count(self, agent_id: str) -> int:
        """
        Cuenta las operaciones totales de un agente.

        Parámetros:
            agent_id: ID del agente

        Retorna:
            Número de operaciones ejecutadas.
        """
        return len(self.get_agent_trades(agent_id))

    def get_summary(self) -> dict:
        """
        Genera un resumen estadístico de todas las operaciones.

        Retorna:
            Dict con métricas globales: total_trades, total_commission,
            total_volume, buys, sells.
        """
        total = len(self.trade_log)
        buys = sum(1 for t in self.trade_log if t.get("action") == "BUY")
        sells = sum(1 for t in self.trade_log if t.get("action") == "SELL")
        total_commission = sum(t.get("commission", 0) for t in self.trade_log)
        total_volume = sum(t.get("amount", 0) for t in self.trade_log)

        return {
            "total_trades": total,
            "buys": buys,
            "sells": sells,
            "total_commission": round(total_commission, 4),
            "total_volume": round(total_volume, 2),
        }