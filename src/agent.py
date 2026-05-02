# src/agent.py
import uuid
import random

class TradingAgent:
    def __init__(self, parent_dna=None, initial_capital=1000):
        """
        Inicializa un nuevo agente. Si tiene un padre, hereda y muta su ADN[cite: 1].
        """
        self.id = str(uuid.uuid4())
        self.status = "ALIVE"
        
        # Capital y seguimiento[cite: 1]
        self.initial_capital = initial_capital
        self.current_capital = initial_capital
        
        # Sistema de Supervivencia[cite: 1]
        self.survival_points = 0
        self.has_shield = False
        self.emergency_mode = False
        
        # ADN (Hiperparámetros). Si hay padre, hereda con mutación, si no, es aleatorio.
        if parent_dna:
            self.dna = self._mutate_dna(parent_dna)
        else:
            self.dna = self._generate_random_dna()

    def _generate_random_dna(self):
        # TODO: Rellenar con los parámetros iniciales (riesgo, timeframes, etc.)
        return {"risk_tolerance": random.uniform(0.01, 0.1)}

    def _mutate_dna(self, parent_dna):
        # TODO: Rellenar con la lógica para alterar levemente el ADN del padre[cite: 1]
        mutated_dna = parent_dna.copy()
        # Ejemplo: mutación del +- 5%
        return mutated_dna

    def check_emergency_protocol(self):
        """
        Verifica si el capital ha caído peligrosamente. 
        Si es así, activa el Modo Ahorro Absoluto[cite: 1].
        """
        # TODO: Leer el umbral desde settings.json
        if self.current_capital <= (self.initial_capital * 0.2): # Cae un 80%
            self.emergency_mode = True
            self._execute_panic_sell()

    def _execute_panic_sell(self):
        """
        Cierra posiciones de riesgo y pasa a stablecoins/cash[cite: 1].
        """
        # TODO: Lógica para vender todo y bloquear operaciones hasta fin de ciclo[cite: 1].
        pass

    def make_decision(self, market_data):
        """
        El núcleo de la IA. Analiza datos y decide comprar, vender o esperar.
        """
        if self.emergency_mode:
            return "HOLD" # No hace nada si está en pánico
        
        # TODO: Lógica de trading basada en su self.dna y market_data
        pass