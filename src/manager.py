# src/manager.py
import json
import os

class EcosystemManager:
    def __init__(self):
        # Cargar configuración global
        with open('config/settings.json', 'r') as f:
            self.settings = json.load(f)
            
        self.population = []
        self.central_bank_reserve = 0 # Dinero de las IAs muertas[cite: 1]

    def run_weekly_cycle(self):
        """
        Ejecuta el bucle principal de 7 días naturales[cite: 1].
        """
        # TODO: Simular el paso del tiempo o esperar 7 días reales.
        # Durante el ciclo, llamar a agent.make_decision() y agent.check_emergency_protocol()
        pass

    def evaluate_generation(self):
        """
        Se ejecuta al final del ciclo para evaluar puntuaciones[cite: 1].
        """
        for agent in self.population:
            # 1. Calcular Puntuación de Rendimiento (P)[cite: 1]
            # TODO: Lógica matemática para dar puntos
            
            # 2. Asignar Puntos de Constancia o Escudos[cite: 1]
            if agent.current_capital > agent.initial_capital:
                agent.survival_points += 1
                if agent.survival_points >= 3:
                    agent.has_shield = True
                    agent.survival_points = 0 # Reinicia al ganar el escudo
            
            # 3. Comprobar Hito de Reproducción[cite: 1]
            target = agent.initial_capital * self.settings["reproduction_target_multiplier"]
            if agent.current_capital >= target:
                self._reproduce_agent(agent)

            # 4. Comprobar Muertes o uso de Escudo[cite: 1]
            # TODO: Lógica para eliminar al agente si el capital es 0 o muy bajo, o gastar su escudo[cite: 1]

    def _reproduce_agent(self, parent):
        """
        El padre genera 2 hijos, cediéndoles el 50% de su capital[cite: 1].
        """
        # TODO: Crear 2 instancias nuevas de TradingAgent
        # TODO: Restar 50% del capital al padre y repartirlo a los hijos[cite: 1]
        pass

    def enforce_disk_limit(self):
        """
        Verifica el tamaño de la carpeta data/state/. 
        Si supera el límite, elimina a los peores[cite: 1].
        """
        # TODO: Lógica para medir el tamaño de la carpeta en MB
        # TODO: Si se pasa, ordenar self.population por ratio de Sharpe y hacer self._kill_agent() a los peores[cite: 1]
        pass

    def _kill_agent(self, agent):
        """
        Elimina la IA y transfiere sus fondos a la Cuenta Central de Reserva[cite: 1].
        """
        self.central_bank_reserve += agent.current_capital
        agent.status = "DEAD"
        self.population.remove(agent)
        # TODO: Borrar sus archivos del disco para liberar espacio