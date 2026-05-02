# src/__init__.py

# Exponemos las clases principales para que sean accesibles fácilmente
from .agent import TradingAgent
from .manager import EcosystemManager
from .execution import ExecutionBridge
from .data_feed import DataFeed

# Definimos la versión del software
__version__ = "1.0.0"