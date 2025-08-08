import pandas as pd
import numpy as np
import logging
from config import INDICATORS_CONFIG

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TechnicalIndicators:
    def __init__(self, config=None):
        self.config = config or INDICATORS_CONFIG
    
    def calculate_rsi(self, prices, period=None):
        """
        Calculate Relative Strength Index (RSI)
        
        Args:
            prices (pd.Series): Price series (typically closing prices)
            period (int): RSI period (default: 14)
        
        Returns:
            pd.Series: RSI values
        """
        period = period or self.config['rsi_period']
        
        # Calculate price changes
        delta = prices.diff()
        
        # Separate gains and losses
        gains = delta.where(delta > 0, 0)
        losses = -delta.where(delta < 0, 0)
        
        # Calculate average gains and losses
        avg_gains = gains.rolling(window=period).mean()
        avg_losses = losses.rolling(window=period).mean()
        
        # Calculate RSI
        rs = avg_gains / avg_losses
        rsi = 100 - (100 / (1 + rs))
        
        return rsi
    
    def calculate_bollinger_bands(self, prices, period=None, std_dev=None):
        """
        Calculate Bollinger Bands
        
        Args:
            prices (pd.Series): Price series (typically closing prices)
            period (int): Moving average period (default: 20)
            std_dev (float): Standard deviation multiplier (default: 2)
        
        Returns:
            dict: Dictionary containing 'middle', 'upper', and 'lower' bands
        """
        period = period or self.config['bollinger_period']
        std_dev = std_dev or self.config['bollinger_std']
        
        # Calculate middle band (SMA)
        middle_band = prices.rolling(window=period).mean()
        
        # Calculate standard deviation
        std = prices.rolling(window=period).std()
        
        # Calculate upper and lower bands
        upper_band = middle_band + (std * std_dev)
        lower_band = middle_band - (std * std_dev)
        
        return {
            'middle': middle_band,
            'upper': upper_band,
            'lower': lower_band
        }
    
    def calculate_sma(self, prices, period):
        """
        Calculate Simple Moving Average (SMA)
        
        Args:
            prices (pd.Series): Price series
            period (int): Moving average period
        
        Returns:
            pd.Series: SMA values
        """
        return prices.rolling(window=period).mean()
    
    def calculate_ema(self, prices, period):
        """
        Calculate Exponential Moving Average (EMA)
        
        Args:
            prices (pd.Series): Price series
            period (int): Moving average period
        
        Returns:
            pd.Series: EMA values
        """
        return prices.ewm(span=period).mean()
    
    def calculate_volume_sma(self, volumes, period=20):
        """
        Calculate Volume Simple Moving Average
        
        Args:
            volumes (pd.Series): Volume series
            period (int): Moving average period
        
        Returns:
            pd.Series: Volume SMA values
        """
        return volumes.rolling(window=period).mean()
    
    def detect_golden_cross(self, short_ma, long_ma):
        """
        Detect Golden Cross (short MA crossing above long MA)
        
        Args:
            short_ma (pd.Series): Short period moving average
            long_ma (pd.Series): Long period moving average
        
        Returns:
            pd.Series: Boolean series indicating golden cross points
        """
        # Current short MA is above long MA, previous short MA was below long MA
        current_above = short_ma > long_ma
        previous_below = short_ma.shift(1) <= long_ma.shift(1)
        
        return current_above & previous_below
    
    def detect_death_cross(self, short_ma, long_ma):
        """
        Detect Death Cross (short MA crossing below long MA)
        
        Args:
            short_ma (pd.Series): Short period moving average
            long_ma (pd.Series): Long period moving average
        
        Returns:
            pd.Series: Boolean series indicating death cross points
        """
        # Current short MA is below long MA, previous short MA was above long MA
        current_below = short_ma < long_ma
        previous_above = short_ma.shift(1) >= long_ma.shift(1)
        
        return current_below & previous_above
    
    def calculate_all_indicators(self, df):
        """
        Calculate all technical indicators for a given DataFrame
        
        Args:
            df (pd.DataFrame): OHLCV data with columns: open, high, low, close, volume
        
        Returns:
            pd.DataFrame: DataFrame with all indicators added
        """
        try:
            # Make a copy to avoid modifying original data
            result_df = df.copy()
            
            # Ensure we have the required columns
            required_columns = ['open', 'high', 'low', 'close', 'volume']
            if not all(col in df.columns for col in required_columns):
                logger.error(f"Missing required columns. Found: {df.columns.tolist()}")
                return df
            
            # Calculate RSI
            result_df['rsi'] = self.calculate_rsi(result_df['close'])
            
            # Calculate Bollinger Bands
            bb = self.calculate_bollinger_bands(result_df['close'])
            result_df['bb_middle'] = bb['middle']
            result_df['bb_upper'] = bb['upper']
            result_df['bb_lower'] = bb['lower']
            
            # Calculate Moving Averages
            result_df['sma_short'] = self.calculate_sma(result_df['close'], self.config['sma_short'])
            result_df['sma_long'] = self.calculate_sma(result_df['close'], self.config['sma_long'])
            result_df['ema_short'] = self.calculate_ema(result_df['close'], self.config['ema_short'])
            result_df['ema_long'] = self.calculate_ema(result_df['close'], self.config['ema_long'])
            
            # Calculate Volume indicators
            result_df['volume_sma'] = self.calculate_volume_sma(result_df['volume'])
            result_df['volume_ratio'] = result_df['volume'] / result_df['volume_sma']
            
            # Detect crossovers
            result_df['golden_cross'] = self.detect_golden_cross(result_df['sma_short'], result_df['sma_long'])
            result_df['death_cross'] = self.detect_death_cross(result_df['sma_short'], result_df['sma_long'])
            
            # Calculate Bollinger Band position
            result_df['bb_position'] = (result_df['close'] - result_df['bb_lower']) / (result_df['bb_upper'] - result_df['bb_lower'])
            
            # Calculate price change and percent change
            result_df['price_change'] = result_df['close'].diff()
            result_df['price_change_pct'] = result_df['close'].pct_change() * 100
            
            logger.info(f"Successfully calculated all indicators for {len(result_df)} records")
            return result_df
            
        except Exception as e:
            logger.error(f"Error calculating indicators: {e}")
            return df
    
    def get_latest_indicators(self, df):
        """
        Get the latest indicator values from a DataFrame
        
        Args:
            df (pd.DataFrame): DataFrame with calculated indicators
        
        Returns:
            dict: Latest indicator values
        """
        if df.empty:
            return {}
        
        latest = df.iloc[-1]
        
        indicators = {
            'date': latest.name,
            'close': latest.get('close', np.nan),
            'rsi': latest.get('rsi', np.nan),
            'bb_upper': latest.get('bb_upper', np.nan),
            'bb_middle': latest.get('bb_middle', np.nan),
            'bb_lower': latest.get('bb_lower', np.nan),
            'bb_position': latest.get('bb_position', np.nan),
            'sma_short': latest.get('sma_short', np.nan),
            'sma_long': latest.get('sma_long', np.nan),
            'ema_short': latest.get('ema_short', np.nan),
            'ema_long': latest.get('ema_long', np.nan),
            'volume': latest.get('volume', np.nan),
            'volume_ratio': latest.get('volume_ratio', np.nan),
            'price_change': latest.get('price_change', np.nan),
            'price_change_pct': latest.get('price_change_pct', np.nan),
            'golden_cross': latest.get('golden_cross', False),
            'death_cross': latest.get('death_cross', False)
        }
        
        return indicators

# Global indicators calculator instance
indicators_calculator = TechnicalIndicators() 