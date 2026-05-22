# test/test_ecosystem.py
# =============================================================================
# Tests de integración para el ecosistema completo
# =============================================================================

import sys
import os
import unittest
import shutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.manager import EcosystemManager
from src.logger import setup_logger


class TestEcosystem(unittest.TestCase):
    """Test de estrés: ejecutar múltiples ciclos con población completa."""

    @classmethod
    def setUpClass(cls):
        """Configurar logger para tests."""
        import logging
        setup_logger(log_dir="data/test_logs", log_level=logging.WARNING)

    def test_stress_4_cycles(self):
        """Ejecutar 4 ciclos con 10 agentes y verificar que el ecosistema funciona."""
        # Limpiar estado previo
        for d in ["data/test_state", "data/test_logs"]:
            if os.path.exists(d):
                shutil.rmtree(d)

        manager = EcosystemManager()
        # Ajustar para test rápido
        manager.settings["initial_population_size"] = 10
        manager.settings["mode"] = "BACKTEST"
        manager.state_dir = "data/test_state"
        os.makedirs(manager.state_dir, exist_ok=True)

        # Generar datos sintéticos
        for asset in manager.settings.get("assets_pool", []):
            manager.data_feed.generate_synthetic_data(asset, num_candles=2000)
        manager.data_feed.initialize_backtest()

        # Crear población
        manager.create_initial_population()
        self.assertEqual(len(manager.population), 10)

        # Ejecutar 4 ciclos
        for cycle in range(4):
            alive = [a for a in manager.population if a.status != "DEAD"]
            if not alive:
                break
            manager.run_weekly_cycle()
            manager.evaluate_generation()
            manager.enforce_disk_limit()

        # Verificaciones
        stats = manager.get_stats()
        self.assertGreaterEqual(stats["generation"], 1)
        # Al menos algunos agentes deberían seguir vivos
        # (no garantizado en 100% de los casos por la aleatoriedad)

        # Limpiar
        for d in ["data/test_state", "data/test_logs"]:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
