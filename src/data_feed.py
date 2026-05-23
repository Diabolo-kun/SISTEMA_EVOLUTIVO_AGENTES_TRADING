# src/data_feed.py
# =============================================================================
# CAPA DE DATOS CENTRALIZADA — SEAT V1
# =============================================================================
# El DataFeed es el punto ÚNICO de acceso a datos de mercado para todo el
# ecosistema. Centraliza las peticiones para:
#
# 1. EVITAR saturar APIs con N agentes haciendo llamadas independientes
# 2. CACHEAR datos para que múltiples agentes compartan la misma descarga
# 3. SOPORTAR modo BACKTEST (datos históricos) y LIVE (datos en tiempo real)
#
# En modo BACKTEST:
#   - Se descargan datos históricos una sola vez al inicio
#   - Se simulan "ventanas" de tiempo que avanzan vela a vela
#   - Los agentes reciben un DataFrame recortado como si fuera "tiempo real"
#
# En modo LIVE / PAPER_TRADING:
#   - Se conecta a la API del exchange (ccxt) para datos frescos
#   - Caché con TTL para evitar llamadas duplicadas
# =============================================================================

import os
import time
import json
import logging
import pandas as pd
import numpy as np
import ccxt
from datetime import datetime

logger = logging.getLogger("SEAT.DataFeed")


class DataFeed:
    """
    Gestor centralizado de datos de mercado.

    Atributos:
        assets (list): Lista de activos a vigilar (ej: ['BTC/USDT', 'ETH/USDT'])
        settings (dict): Configuración global del ecosistema
        cache (dict): Caché en memoria {asset: DataFrame_OHLCV}
        backtest_data (dict): Datos históricos completos para backtesting
        backtest_index (int): Posición actual en la simulación de backtest
    """

    def __init__(self, settings: dict):
        """
        Inicializa el DataFeed con la configuración del ecosistema.

        Parámetros:
            settings: Diccionario de configuración global (de settings.json)
        """
        self.settings = settings
        self.assets = settings.get("assets_pool", ["BTC/USDT"])
        self.data_source = settings.get("data_source", "ccxt")
        self.exchange_id = settings.get("exchange_id", "binance")
        self.timeframe = settings.get("ohlcv_timeframe", "1h")
        self.ohlcv_limit = settings.get("ohlcv_limit", 2000)
        self.historical_dir = settings.get("historical_dir", "data/historical")

        # Caché en memoria: {asset: DataFrame}
        self.cache = {}
        self.cache_timestamp = {}  # Cuándo se cacheó cada asset
        self.cache_ttl = 60  # Segundos antes de refrescar caché (modo live)

        # Datos de backtesting: {asset: DataFrame_completo}
        self.backtest_data = {}
        self.backtest_index = 0  # Vela actual en la simulación

        # Exchange (ccxt) — se inicializa lazy cuando se necesita
        self._exchange = None

        # Crear directorios necesarios
        os.makedirs(self.historical_dir, exist_ok=True)

        logger.info(f"DataFeed inicializado | Assets: {self.assets} | "
                    f"Fuente: {self.data_source} | Exchange: {self.exchange_id}")

    # =========================================================================
    # INICIALIZACIÓN DEL EXCHANGE
    # =========================================================================

    def _get_exchange(self):
        """
        Inicializa la conexión al exchange de forma lazy (solo cuando se necesita).
        Usa ccxt para conectar a Binance, Coinbase, etc.
        """
        if self._exchange is None:
            try:
                import ccxt
            except ImportError:
                logger.critical("La librería 'ccxt' no está instalada. Ejecute 'pip install ccxt' antes de continuar.")
                raise ImportError("ccxt no está instalado.")

            exchange_id_clean = self.exchange_id.lower()
            if not hasattr(ccxt, exchange_id_clean):
                logger.error(f"El exchange '{self.exchange_id}' no está soportado o no existe en ccxt.")
                raise ValueError(f"Exchange '{self.exchange_id}' no soportado en ccxt.")

            try:
                exchange_class = getattr(ccxt, exchange_id_clean)
                self._exchange = exchange_class({
                    'enableRateLimit': True,  # ccxt gestiona rate limiting automáticamente
                    'timeout': 30000,
                })
                logger.info(f"Conexión lazy establecida con exchange ccxt: {exchange_id_clean}")
            except Exception as e:
                logger.error(f"Error crítico al instanciar el exchange {exchange_id_clean} en ccxt: {e}")
                raise

        return self._exchange

    # =========================================================================
    # DESCARGA DE DATOS OHLCV
    # =========================================================================

    def _download_ohlcv(self, asset: str, timeframe: str = None,
                        limit: int = None) -> pd.DataFrame:
        """
        Descarga datos OHLCV (Open, High, Low, Close, Volume) desde el exchange.
        Implementa reintentos automáticos con backoff exponencial para soportar
        pérdidas temporales de conexión (útil en reinicios del sistema).

        Parámetros:
            asset: Par de trading (ej: 'BTC/USDT')
            timeframe: Intervalo de velas (ej: '1h', '4h', '1d')
            limit: Número máximo de velas a descargar

        Retorna:
            DataFrame con columnas: ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        """
        timeframe = timeframe or self.timeframe
        limit = limit or self.ohlcv_limit

        max_retries = 5
        retry_delay = 5  # Retraso inicial de 5 segundos

        for attempt in range(max_retries):
            try:
                exchange = self._get_exchange()
                import ccxt  # para las excepciones

                logger.debug(f"Descargando {limit} velas {timeframe} para {asset} (Intento {attempt + 1}/{max_retries})...")
                raw_ohlcv = exchange.fetch_ohlcv(asset, timeframe, limit=limit)

                if not raw_ohlcv:
                    logger.warning(f"El exchange retornó datos vacíos para {asset} en intento {attempt + 1}")
                    return pd.DataFrame()

                # Convertir a DataFrame
                df = pd.DataFrame(
                    raw_ohlcv,
                    columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
                )

                # Convertir timestamp de milisegundos a datetime
                df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')

                # Asegurar tipos numéricos
                for col in ['open', 'high', 'low', 'close', 'volume']:
                    df[col] = pd.to_numeric(df[col], errors='coerce')

                logger.debug(f"Descargadas {len(df)} velas para {asset} "
                             f"({df['timestamp'].iloc[0]} → {df['timestamp'].iloc[-1]})")

                return df

            except Exception as e:
                # Verificar si es una excepción de ccxt (de red) o una excepción general de red
                # ccxt unifica sus errores de red en ccxt.NetworkError
                is_network_error = isinstance(e, (ccxt.NetworkError, ccxt.RequestTimeout))

                # También comprobamos si el mensaje de error indica problemas de conexión/timeout
                err_msg = str(e).lower()
                if "connection" in err_msg or "timeout" in err_msg or "network" in err_msg or "disconnected" in err_msg:
                    is_network_error = True

                if is_network_error and attempt < max_retries - 1:
                    logger.warning(
                        f"Fallo de conexión o red descargando datos de {asset}: {e}. "
                        f"Reintentando en {retry_delay}s (Intento {attempt + 1}/{max_retries})..."
                    )
                    time.sleep(retry_delay)
                    retry_delay *= 2  # Backoff exponencial: 5s, 10s, 20s, 40s...
                else:
                    logger.error(f"Error no recuperable o reintentos agotados descargando {asset}: {e}")
                    break

        # Fallback: intentar cargar datos antiguos del disco
        logger.info(f"Intentando cargar fallback local de disco para {asset} debido al fallo en la descarga...")
        return self._load_from_disk(asset)

    def _load_from_disk(self, asset: str) -> pd.DataFrame:
        """
        Carga datos históricos previamente guardados en disco como fallback.

        Parámetros:
            asset: Par de trading

        Retorna:
            DataFrame OHLCV o DataFrame vacío si no hay datos guardados.
        """
        # Sanitizar nombre del archivo (reemplazar / por _)
        filename = asset.replace("/", "_") + ".csv"
        filepath = os.path.join(self.historical_dir, filename)

        if os.path.exists(filepath):
            logger.info(f"Cargando datos de disco para {asset}: {filepath}")
            df = pd.read_csv(filepath)
            if 'timestamp' in df.columns:
                df['timestamp'] = pd.to_datetime(df['timestamp'])
            return df
        else:
            logger.warning(f"No hay datos en disco para {asset}")
            return pd.DataFrame()

    def _save_to_disk(self, asset: str, df: pd.DataFrame):
        """
        Persiste datos OHLCV en disco como CSV para uso futuro.

        Parámetros:
            asset: Par de trading
            df: DataFrame OHLCV a guardar
        """
        filename = asset.replace("/", "_") + ".csv"
        filepath = os.path.join(self.historical_dir, filename)

        df.to_csv(filepath, index=False)
        logger.debug(f"Datos guardados en disco: {filepath} ({len(df)} filas)")

    # =========================================================================
    # INTERFAZ PÚBLICA — OBTENER DATOS DE MERCADO
    # =========================================================================

    def get_market_data(self, asset: str, use_cache: bool = True) -> pd.DataFrame:
        """
        Obtiene datos OHLCV para un asset específico.

        En modo LIVE/PAPER_TRADING: descarga datos frescos (con caché).
        En modo BACKTEST: retorna la ventana actual de datos históricos.

        Parámetros:
            asset: Par de trading
            use_cache: Si True, usa datos cacheados si están frescos

        Retorna:
            DataFrame OHLCV limpio y validado.
        """
        mode = self.settings.get("mode", "BACKTEST")

        if mode == "BACKTEST":
            return self._get_backtest_window(asset)
        else:
            return self._get_live_data(asset, use_cache)

    def _get_live_data(self, asset: str, use_cache: bool = True) -> pd.DataFrame:
        """
        Obtiene datos en tiempo real con sistema de caché.

        Parámetros:
            asset: Par de trading
            use_cache: Si usar caché o forzar descarga

        Retorna:
            DataFrame OHLCV
        """
        now = time.time()

        # Verificar si hay datos frescos en caché
        if use_cache and asset in self.cache:
            age = now - self.cache_timestamp.get(asset, 0)
            if age < self.cache_ttl:
                logger.debug(f"Usando datos cacheados para {asset} (edad: {age:.0f}s)")
                return self.cache[asset]

        # Descargar datos frescos
        df = self._download_ohlcv(asset)

        if not df.empty:
            df = self.clean_data(df)
            self.cache[asset] = df
            self.cache_timestamp[asset] = now

        return df

    def get_all_market_data(self) -> dict:
        """
        Obtiene datos de TODOS los assets del pool de una sola vez.

        Esta es la función principal que el Manager llama una vez por tick.
        Centraliza las descargas para que N agentes no hagan N*M llamadas.

        Retorna:
            Diccionario {asset: DataFrame_OHLCV} con datos de todos los mercados.
        """
        all_data = {}

        for asset in self.assets:
            df = self.get_market_data(asset)
            if not df.empty:
                all_data[asset] = df
            else:
                logger.warning(f"Sin datos disponibles para {asset} — omitido del pool")

        logger.debug(f"Datos obtenidos para {len(all_data)}/{len(self.assets)} assets")
        return all_data

    # =========================================================================
    # MODO BACKTEST — Simulación con Datos Históricos
    # =========================================================================

    def initialize_backtest(self, restore_index: int = None):
        """
        Prepara los datos históricos para simulación de backtesting.

        Descarga (o carga de disco) los datos completos para todos los assets
        y los almacena en self.backtest_data. El índice de backtest se
        inicializa en una posición que deje suficiente historia para que
        los indicadores técnicos funcionen, a menos que se restaure un
        índice previo.

        Parámetros:
            restore_index: Índice de restauración opcional (para reanudar tras apagón)
        """
        logger.info("=" * 60)
        logger.info("INICIALIZANDO MODO BACKTEST")
        logger.info("=" * 60)

        for asset in self.assets:
            logger.info(f"Cargando datos históricos para {asset}...")

            # Primero intentar cargar de disco
            df = self._load_from_disk(asset)

            # Si no hay datos en disco, descargar
            if df.empty:
                logger.info(f"No hay datos locales para {asset}, descargando...")
                df = self._download_ohlcv(asset, limit=self.ohlcv_limit)

                if not df.empty:
                    df = self.clean_data(df)
                    self._save_to_disk(asset, df)

            if not df.empty:
                self.backtest_data[asset] = df
                logger.info(f"  ✓ {asset}: {len(df)} velas cargadas "
                            f"({df['timestamp'].iloc[0]} → {df['timestamp'].iloc[-1]})")
            else:
                logger.error(f"  ✗ {asset}: NO se pudieron cargar datos")

        if not self.backtest_data:
            logger.critical("No hay datos para ningún asset. Backtest imposible.")
            raise ValueError("No hay datos históricos disponibles para backtesting.")

        # Determinar el tamaño mínimo de datos disponibles entre todos los assets
        min_length = min(len(df) for df in self.backtest_data.values())

        # Iniciar el índice de backtest dejando margen para indicadores
        # (60 velas mínimo para que EMAs de período largo tengan datos)
        if restore_index is not None and restore_index >= 60:
            self.backtest_index = min(restore_index, min_length - 1)
            logger.info(f"Restaurando índice del backtest desde el estado guardado: {self.backtest_index}")
        else:
            self.backtest_index = 60
            logger.info(f"Iniciando índice del backtest desde el valor por defecto: {self.backtest_index}")

        self.backtest_max_index = min_length

        candles_per_cycle = self.settings.get("cycle_days", 7) * \
                            self.settings.get("cycle_candles_per_day", 24)
        total_cycles = (self.backtest_max_index - self.backtest_index) // candles_per_cycle

        logger.info(f"Backtest inicializado:")
        logger.info(f"  Velas disponibles: {min_length}")
        logger.info(f"  Vela actual: {self.backtest_index}")
        logger.info(f"  Velas por ciclo: {candles_per_cycle}")
        logger.info(f"  Ciclos simulables restantes: {total_cycles}")
        logger.info("=" * 60)

    def _get_backtest_window(self, asset: str) -> pd.DataFrame:
        """
        Retorna la ventana de datos "visible" para un asset en el momento
        actual del backtest.

        Simula que el agente solo puede ver datos hasta la vela actual,
        exactamente como si estuviera operando en tiempo real.

        Parámetros:
            asset: Par de trading

        Retorna:
            DataFrame OHLCV recortado hasta la vela actual del backtest.
        """
        if asset not in self.backtest_data:
            return pd.DataFrame()

        # Retornar datos desde el inicio hasta la vela actual (inclusive)
        df = self.backtest_data[asset].iloc[:self.backtest_index + 1].copy()
        return df

    def advance_backtest(self) -> bool:
        """
        Avanza el reloj del backtest una vela.

        Retorna:
            True si hay más datos disponibles, False si llegamos al final.
        """
        self.backtest_index += 1

        if self.backtest_index >= self.backtest_max_index:
            logger.warning("Backtest: se agotaron los datos históricos")
            return False

        return True

    def get_current_prices(self) -> dict:
        """
        Obtiene el precio actual (último cierre) de cada asset.

        Útil para calcular el valor de las posiciones abiertas de un agente.

        Retorna:
            Diccionario {asset: precio_actual}
        """
        prices = {}

        for asset in self.assets:
            df = self.get_market_data(asset)
            if not df.empty:
                prices[asset] = float(df['close'].iloc[-1])

        return prices

    # =========================================================================
    # LIMPIEZA Y VALIDACIÓN DE DATOS
    # =========================================================================

    def clean_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Limpia y valida un DataFrame OHLCV para asegurar calidad de datos.

        Operaciones de limpieza:
        1. Eliminar filas con valores nulos en columnas críticas
        2. Eliminar filas duplicadas por timestamp
        3. Ordenar por timestamp ascendente
        4. Verificar que los precios son positivos
        5. Resetear índice

        REVISIÓN: Podría añadirse detección de outliers (velas con precios
        anormalmente alejados de la media) para evitar datos corruptos.

        Parámetros:
            df: DataFrame OHLCV crudo

        Retorna:
            DataFrame limpio y validado.
        """
        if df.empty:
            return df

        original_len = len(df)

        # 1. Verificar columnas obligatorias
        required_columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        missing = [col for col in required_columns if col not in df.columns]
        if missing:
            logger.error(f"Columnas faltantes en datos OHLCV: {missing}")
            return pd.DataFrame()

        # 2. Eliminar filas con NaN en columnas de precio
        price_cols = ['open', 'high', 'low', 'close']
        df = df.dropna(subset=price_cols)

        # 3. Eliminar duplicados por timestamp
        df = df.drop_duplicates(subset=['timestamp'], keep='last')

        # 4. Ordenar por timestamp
        df = df.sort_values('timestamp').reset_index(drop=True)

        # 5. Filtrar precios negativos o cero (datos corruptos)
        for col in price_cols:
            df = df[df[col] > 0]

        # 6. Rellenar volumen NaN con 0 (puede ser normal en algunos mercados)
        df['volume'] = df['volume'].fillna(0)

        cleaned_len = len(df)
        if cleaned_len < original_len:
            removed = original_len - cleaned_len
            logger.debug(f"Limpieza: {removed} filas eliminadas "
                         f"({original_len} → {cleaned_len})")

        return df.reset_index(drop=True)

    # =========================================================================
    # GENERACIÓN DE DATOS SINTÉTICOS PARA TESTING
    # =========================================================================

    def generate_synthetic_data(self, asset: str, num_candles: int = 2000,
                                initial_price: float = 50000.0,
                                volatility: float = 0.02,
                                trend: float = 0.0001) -> pd.DataFrame:
        """
        Genera datos OHLCV sintéticos realistas para testing sin necesidad
        de conexión a internet.

        Usa un modelo de random walk con tendencia (drift) y volatilidad
        configurable. Los precios OHLCV se generan de forma coherente
        (high >= open, close, low; low <= open, close, high).

        Parámetros:
            asset: Nombre del asset (para logging)
            num_candles: Número de velas a generar
            initial_price: Precio inicial
            volatility: Volatilidad por vela (desviación estándar)
            trend: Drift por vela (positivo = tendencia alcista)

        Retorna:
            DataFrame OHLCV sintético.
        """
        logger.info(f"Generando {num_candles} velas sintéticas para {asset} "
                    f"(precio inicial: ${initial_price:,.2f})")

        np.random.seed(None)  # Seed aleatorio para variedad

        timestamps = pd.date_range(
            end=datetime.now(),
            periods=num_candles,
            freq='1h'
        )

        prices = [initial_price]
        for i in range(1, num_candles):
            # Random walk con drift: precio * (1 + trend + volatility * random)
            change = trend + volatility * np.random.randn()
            new_price = prices[-1] * (1 + change)
            prices.append(max(new_price, 0.01))  # Precio nunca negativo

        # Generar OHLCV coherente
        data = []
        for i, (ts, close) in enumerate(zip(timestamps, prices)):
            # Variación intra-vela
            intra_vol = abs(close * volatility * 0.5)
            open_price = close + np.random.uniform(-intra_vol, intra_vol)
            high = max(open_price, close) + abs(np.random.normal(0, intra_vol * 0.5))
            low = min(open_price, close) - abs(np.random.normal(0, intra_vol * 0.5))
            volume = abs(np.random.normal(1000, 300)) * close / initial_price

            data.append({
                'timestamp': ts,
                'open': round(open_price, 2),
                'high': round(high, 2),
                'low': round(max(low, 0.01), 2),
                'close': round(close, 2),
                'volume': round(volume, 2)
            })

        df = pd.DataFrame(data)

        # Guardar en disco para reutilizar
        self._save_to_disk(asset, df)
        self.backtest_data[asset] = df

        logger.info(f"  ✓ Datos sintéticos generados para {asset}: {len(df)} velas")
        return df