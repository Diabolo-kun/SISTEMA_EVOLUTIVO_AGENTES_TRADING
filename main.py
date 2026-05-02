# main.py
from src.manager import EcosystemManager
from src.agent import TradingAgent

def main():
    print("=====================================================")
    print(" INICIANDO SISTEMA EVOLUTIVO DE AGENTES DE TRADING   ")
    print("=====================================================")
    
    # 1. Inicializar el Gestor del Ecosistema
    manager = EcosystemManager()
    
    # 2. Generar la "Población Cero" (Adán y Eva del Trading)
    # TODO: Crear los primeros 10 o 20 agentes con capital inicial y añadirlos a manager.population
    
    # 3. Bucle infinito (o hasta que quieras parar)
    generacion = 1
    while True:
        print(f"--- Iniciando Ciclo Semanal: Generación {generacion} ---")
        
        # Ejecutar el ciclo de mercado
        manager.run_weekly_cycle()
        
        # Evaluar resultados al final del ciclo
        manager.evaluate_generation()
        
        # Controlar la población según los recursos físicos
        manager.enforce_disk_limit()
        
        generacion += 1
        
        # TODO: Añadir un sleep() o pausa si estás operando en tiempo real.

if __name__ == "__main__":
    main()