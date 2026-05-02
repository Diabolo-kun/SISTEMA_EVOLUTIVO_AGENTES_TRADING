# src/data_feed.py
import pandas as pd
# import ccxt  # Para Cripto (opcional)
# import yfinance as yf  # Para Acciones (opcional)

class DataFeed:
    def __init__(self, assets_list):
        """
        Configura los activos que el sistema va a vigilar (ej: ['BTC/USDT', 'AAPL']).
        """
        self.assets = assets_list
        self.history_path = "data/historical/"

    def get_realtime_data(self):
        """
        Obtiene el precio actual y volumen de los activos configurados.
        Este método se usará durante el ciclo de 7 días.
        """
        # TODO: Conectar con la API (Alpaca, Binance, etc.)
        # Retornar un diccionario o DataFrame con los precios actuales
        pass

    def get_historical_data(self, timeframe="1h", limit=100):
        """
        Descarga datos pasados para que las IAs puedan 'aprender' o hacer Backtesting.
        """
        # TODO: Lógica para descargar velas (OHLCV) y guardarlas en data/historical/
        pass

    def clean_data(self, raw_data):
        """
        Asegura que los datos no tengan errores o valores nulos antes de dárselos a la IA.
        """
        # TODO: Limpieza con Pandas (fillna, dropna, etc.)
        pass