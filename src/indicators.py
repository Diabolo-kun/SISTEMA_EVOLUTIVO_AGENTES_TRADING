# src/indicators.py
# =============================================================================
# MÓDULO DE INDICADORES TÉCNICOS — SEAT V1
# =============================================================================
# Funciones puras (sin estado) que calculan indicadores técnicos sobre
# Series/DataFrames de pandas. Los agentes usan estos indicadores para
# evaluar la fuerza de tendencia, volatilidad y señales de entrada/salida.
#
# IMPORTANTE: Todas las funciones esperan datos OHLCV con columnas:
# ['timestamp', 'open', 'high', 'low', 'close', 'volume']
# =============================================================================

import pandas as pd
import numpy as np


def compute_ema(series: pd.Series, period: int) -> pd.Series:
    """
    Calcula la Media Móvil Exponencial (EMA) de una serie de precios.

    La EMA da más peso a los precios recientes, lo que la hace más reactiva
    que una SMA (media simple) a cambios de tendencia.

    Parámetros:
        series: Serie de precios (típicamente 'close')
        period: Número de períodos para el cálculo (ej: 12, 26, 50)

    Retorna:
        Serie pandas con los valores EMA calculados.
        Los primeros (period-1) valores serán NaN.
    """
    if len(series) < period:
        # REVISIÓN: Si no hay suficientes datos, retornar serie vacía con NaN
        return pd.Series(np.nan, index=series.index)

    return series.ewm(span=period, adjust=False).mean()


def compute_sma(series: pd.Series, period: int) -> pd.Series:
    """
    Calcula la Media Móvil Simple (SMA) de una serie de precios.

    Útil como referencia base y para cálculos auxiliares.

    Parámetros:
        series: Serie de precios
        period: Ventana de cálculo

    Retorna:
        Serie pandas con SMA. Primeros (period-1) valores serán NaN.
    """
    if len(series) < period:
        return pd.Series(np.nan, index=series.index)

    return series.rolling(window=period).mean()


def compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """
    Calcula el Relative Strength Index (RSI) de Wilder.

    RSI oscila entre 0 y 100:
    - RSI < 30  → Sobreventa (posible señal de compra)
    - RSI > 70  → Sobrecompra (posible señal de venta)
    - RSI ~ 50  → Zona neutral

    Los agentes usan los umbrales de su ADN (rsi_oversold, rsi_overbought)
    para decidir si el RSI confirma una entrada o salida.

    Parámetros:
        series: Serie de precios de cierre
        period: Período RSI (default 14, pero cada agente puede mutar esto)

    Retorna:
        Serie pandas con RSI (0-100). Primeros valores serán NaN.
    """
    if len(series) < period + 1:
        return pd.Series(np.nan, index=series.index)

    # Calcular cambios diarios
    delta = series.diff()

    # Separar ganancias y pérdidas
    gains = delta.where(delta > 0, 0.0)
    losses = (-delta).where(delta < 0, 0.0)

    # Media móvil exponencial de ganancias y pérdidas (método Wilder)
    avg_gain = gains.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
    avg_loss = losses.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

    # Evitar división por cero
    # REVISIÓN: Si avg_loss es 0, RSI = 100 (todo son ganancias)
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))

    # Donde avg_loss era 0, RSI = 100 (mercado solo sube)
    rsi = rsi.fillna(100.0)

    return rsi


def compute_trend_strength(df: pd.DataFrame, fast_period: int, slow_period: int) -> float:
    """
    Calcula la fuerza de tendencia actual basada en el cruce de EMAs.

    La fuerza se mide como la diferencia porcentual normalizada entre
    la EMA rápida y la EMA lenta:
        trend_strength = (EMA_fast - EMA_slow) / EMA_slow

    Interpretación:
        > 0  → Tendencia alcista (cuanto mayor, más fuerte)
        < 0  → Tendencia bajista
        ~ 0  → Sin tendencia clara (mercado lateral)

    Los agentes comparan este valor con su ADN min_trend_strength para
    decidir si el mercado merece su atención.

    Parámetros:
        df: DataFrame OHLCV con columna 'close'
        fast_period: Período de la EMA rápida (ej: 12)
        slow_period: Período de la EMA lenta (ej: 26)

    Retorna:
        Float con la fuerza de tendencia normalizada.
        Retorna 0.0 si no hay suficientes datos.
    """
    if len(df) < slow_period:
        return 0.0

    close = df['close']
    ema_fast = compute_ema(close, fast_period)
    ema_slow = compute_ema(close, slow_period)

    # Tomar el último valor válido
    last_fast = ema_fast.iloc[-1]
    last_slow = ema_slow.iloc[-1]

    if pd.isna(last_fast) or pd.isna(last_slow) or last_slow == 0:
        return 0.0

    # Diferencia normalizada: positiva = alcista, negativa = bajista
    return (last_fast - last_slow) / last_slow


def compute_volatility(df: pd.DataFrame, period: int = 20) -> float:
    """
    Calcula la volatilidad reciente del activo como la desviación estándar
    de los retornos logarítmicos.

    Volatilidad alta = el precio se mueve mucho → oportunidad pero también riesgo.
    Volatilidad baja = mercado dormido → posiblemente no vale la pena operar.

    Los agentes comparan este valor con su ADN min_volatility para decidir
    si el mercado tiene suficiente movimiento para justificar una entrada.

    Parámetros:
        df: DataFrame OHLCV con columna 'close'
        period: Ventana de cálculo (default 20 períodos)

    Retorna:
        Float con la volatilidad (desviación estándar de log-returns).
        Retorna 0.0 si no hay suficientes datos.
    """
    if len(df) < period + 1:
        return 0.0

    close = df['close']

    # Retornos logarítmicos: ln(precio_t / precio_t-1)
    # Son más estables numéricamente que retornos simples para cálculos
    log_returns = np.log(close / close.shift(1)).dropna()

    if len(log_returns) < period:
        return 0.0

    # Volatilidad = desviación estándar de los últimos N retornos
    return float(log_returns.tail(period).std())


def compute_atr(df: pd.DataFrame, period: int = 14) -> float:
    """
    Calcula el Average True Range (ATR) — mide la volatilidad en términos
    de rango de precios absoluto.

    Útil para calcular niveles de Stop Loss dinámicos: un agente puede
    colocar su stop a N * ATR del precio de entrada.

    Parámetros:
        df: DataFrame OHLCV con columnas 'high', 'low', 'close'
        period: Período de cálculo (default 14)

    Retorna:
        Float con el ATR actual. Retorna 0.0 si datos insuficientes.
    """
    if len(df) < period + 1:
        return 0.0

    high = df['high']
    low = df['low']
    close = df['close']

    # True Range = max de:
    #   1. High - Low (rango de la vela actual)
    #   2. |High - Close_anterior| (gap alcista)
    #   3. |Low - Close_anterior| (gap bajista)
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()

    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    # ATR = media móvil del True Range
    atr = true_range.rolling(window=period).mean()

    last_atr = atr.iloc[-1]
    return float(last_atr) if not pd.isna(last_atr) else 0.0


def get_current_rsi(df: pd.DataFrame, period: int = 14) -> float:
    """
    Atajo para obtener el RSI actual (último valor) de un DataFrame.

    Parámetros:
        df: DataFrame OHLCV
        period: Período RSI

    Retorna:
        Float con RSI actual (0-100), o 50.0 si no hay datos suficientes.
    """
    rsi_series = compute_rsi(df['close'], period)
    last_rsi = rsi_series.iloc[-1] if len(rsi_series) > 0 else 50.0
    return float(last_rsi) if not pd.isna(last_rsi) else 50.0


def get_trend_direction(df: pd.DataFrame, fast_period: int, slow_period: int) -> str:
    """
    Determina la dirección de la tendencia actual en texto legible.

    Retorna:
        'BULLISH'  → Tendencia alcista fuerte
        'BEARISH'  → Tendencia bajista fuerte
        'NEUTRAL'  → Sin tendencia clara

    REVISIÓN: El umbral de 0.001 para definir "neutral" podría necesitar
    ajuste según el activo. Crypto suele tener movimientos más amplios.
    """
    strength = compute_trend_strength(df, fast_period, slow_period)

    if strength > 0.001:
        return "BULLISH"
    elif strength < -0.001:
        return "BEARISH"
    else:
        return "NEUTRAL"
