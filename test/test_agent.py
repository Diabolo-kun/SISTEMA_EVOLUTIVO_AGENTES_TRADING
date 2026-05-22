# test/test_agent.py
# =============================================================================
# Tests unitarios para TradingAgent
# =============================================================================

import sys
import os
import unittest
import shutil

# Añadir raíz del proyecto al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.agent import TradingAgent, DNA_RANGES


class TestTradingAgent(unittest.TestCase):
    """Tests para el agente de trading."""

    def test_creation_random_dna(self):
        """Un agente nuevo debe tener ADN válido dentro de los rangos."""
        agent = TradingAgent(initial_capital=1000)
        self.assertEqual(agent.status, "ALIVE")
        self.assertEqual(agent.current_capital, 1000)
        self.assertEqual(agent.generation, 0)
        self.assertIsNone(agent.parent_id)

        # Verificar que todos los genes están presentes
        for gene in DNA_RANGES:
            self.assertIn(gene, agent.dna)
            min_val, max_val = DNA_RANGES[gene]
            self.assertGreaterEqual(agent.dna[gene], min_val)
            self.assertLessEqual(agent.dna[gene], max_val)

    def test_mutation(self):
        """Los hijos deben tener ADN diferente al padre."""
        parent = TradingAgent(initial_capital=1000)
        child = TradingAgent(parent_dna=parent.dna, initial_capital=500,
                             generation=1, parent_id=parent.id)

        self.assertEqual(child.generation, 1)
        self.assertEqual(child.parent_id, parent.id)
        # Al menos algún gen debe haber mutado
        differences = sum(1 for g in parent.dna if parent.dna[g] != child.dna[g])
        self.assertGreater(differences, 0, "La mutación no produjo cambios")

    def test_mutation_stays_in_range(self):
        """La mutación debe mantener los genes dentro de rangos válidos."""
        parent = TradingAgent(initial_capital=1000)
        for _ in range(50):  # 50 mutaciones para cubrir edge cases
            child = TradingAgent(parent_dna=parent.dna, initial_capital=500)
            for gene in DNA_RANGES:
                min_val, max_val = DNA_RANGES[gene]
                self.assertGreaterEqual(child.dna[gene], min_val,
                    f"{gene}={child.dna[gene]} < {min_val}")
                self.assertLessEqual(child.dna[gene], max_val,
                    f"{gene}={child.dna[gene]} > {max_val}")

    def test_emergency_protocol(self):
        """El modo emergencia se activa al caer por debajo del umbral."""
        agent = TradingAgent(initial_capital=1000)
        agent.current_capital = 150  # 15% → debajo del 20%
        agent.check_emergency_protocol(0.20)
        self.assertTrue(agent.emergency_mode)
        self.assertEqual(agent.status, "HIBERNATING")

    def test_fitness_calculation(self):
        """Fitness = beneficio / max(trades, 1)."""
        agent = TradingAgent(initial_capital=1000)
        agent.current_capital = 1500
        agent.num_trades = 5
        self.assertAlmostEqual(agent.get_fitness(), 100.0)  # 500/5

    def test_persistence(self):
        """Un agente debe poder guardarse y cargarse de disco."""
        test_dir = "data/test_state"
        os.makedirs(test_dir, exist_ok=True)

        try:
            agent = TradingAgent(initial_capital=1000)
            agent.current_capital = 1234.56
            agent.num_trades = 7
            agent.survival_points = 2
            agent.save_state(test_dir)

            loaded = TradingAgent.load_state(os.path.join(test_dir, f"{agent.id}.json"))
            self.assertEqual(loaded.id, agent.id)
            self.assertAlmostEqual(loaded.current_capital, 1234.56)
            self.assertEqual(loaded.num_trades, 7)
            self.assertEqual(loaded.dna, agent.dna)
        finally:
            shutil.rmtree(test_dir, ignore_errors=True)

    def test_position_management(self):
        """Abrir y cerrar posiciones debe actualizar el capital."""
        agent = TradingAgent(initial_capital=1000)

        # Abrir posición
        agent.open_position("BTC/USDT", quantity=0.01, price=50000, capital_used=500)
        self.assertEqual(agent.current_capital, 500)
        self.assertIn("BTC/USDT", agent.positions)

        # Cerrar con ganancia
        agent.close_position("BTC/USDT", proceeds=600)
        self.assertEqual(agent.current_capital, 1100)
        self.assertNotIn("BTC/USDT", agent.positions)
        self.assertEqual(len(agent.trade_history), 1)


if __name__ == "__main__":
    unittest.main()
