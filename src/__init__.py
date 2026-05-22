# src/__init__.py
# =============================================================================
# Paquete principal SEAT — Exporta las clases y módulos del ecosistema
# =============================================================================

from .agent import TradingAgent
from .manager import EcosystemManager
from .execution import ExecutionBridge
from .data_feed import DataFeed
from .logger import setup_logger, log_generation_summary
from . import indicators

# Versión del software
__version__ = "1.0.0"