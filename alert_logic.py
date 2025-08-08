import pandas as pd
import numpy as np
import logging
from datetime import datetime, date
from config import ALERT_THRESHOLDS, ETF_SYMBOLS
from db_utils import db_manager
from indicators import indicators_calculator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AlertEngine:
    def __init__(self):
        self.thresholds = ALERT_THRESHOLDS
        
    def check_rsi_signals(self, indicators):
        """
        Check for RSI-based signals (oversold/overbought)
        
        Args:
            indicators (dict): Latest indicator values
        
        Returns:
            list: List of alert dictionaries
        """
        alerts = []
        rsi = indicators.get('rsi', np.nan)
        
        if pd.isna(rsi):
            return alerts
        
        # RSI Oversold signal
        if rsi < self.thresholds['rsi_oversold']:
            alerts.append({
                'type': 'RSI_OVERSOLD',
                'message': f"RSI Oversold Signal: RSI {rsi:.2f} < {self.thresholds['rsi_oversold']}",
                'priority': 'HIGH',
                'signal': 'BUY'
            })
        
        # RSI Overbought signal
        elif rsi > self.thresholds['rsi_overbought']:
            alerts.append({
                'type': 'RSI_OVERBOUGHT',
                'message': f"RSI Overbought Signal: RSI {rsi:.2f} > {self.thresholds['rsi_overbought']}",
                'priority': 'HIGH',
                'signal': 'SELL'
            })
        
        return alerts
    
    def check_bollinger_band_signals(self, indicators):
        """
        Check for Bollinger Band-based signals
        
        Args:
            indicators (dict): Latest indicator values
        
        Returns:
            list: List of alert dictionaries
        """
        alerts = []
        close = indicators.get('close', np.nan)
        bb_upper = indicators.get('bb_upper', np.nan)
        bb_lower = indicators.get('bb_lower', np.nan)
        bb_position = indicators.get('bb_position', np.nan)
        
        if any(pd.isna(val) for val in [close, bb_upper, bb_lower, bb_position]):
            return alerts
        
        # Price touching lower Bollinger Band (potential buy signal)
        if close <= bb_lower:
            alerts.append({
                'type': 'BB_LOWER_TOUCH',
                'message': f"Bollinger Band Lower Touch: Price ${close:.2f} at lower band ${bb_lower:.2f}",
                'priority': 'MEDIUM',
                'signal': 'BUY'
            })
        
        # Price touching upper Bollinger Band (potential sell signal)
        elif close >= bb_upper:
            alerts.append({
                'type': 'BB_UPPER_TOUCH',
                'message': f"Bollinger Band Upper Touch: Price ${close:.2f} at upper band ${bb_upper:.2f}",
                'priority': 'MEDIUM',
                'signal': 'SELL'
            })
        
        # Price in extreme positions
        if bb_position <= 0.05:  # Close to lower band
            alerts.append({
                'type': 'BB_EXTREME_LOW',
                'message': f"Price in extreme low position: {bb_position:.2%} of BB range",
                'priority': 'MEDIUM',
                'signal': 'BUY'
            })
        elif bb_position >= 0.95:  # Close to upper band
            alerts.append({
                'type': 'BB_EXTREME_HIGH',
                'message': f"Price in extreme high position: {bb_position:.2%} of BB range",
                'priority': 'MEDIUM',
                'signal': 'SELL'
            })
        
        return alerts
    
    def check_moving_average_signals(self, indicators):
        """
        Check for Moving Average crossover signals
        
        Args:
            indicators (dict): Latest indicator values
        
        Returns:
            list: List of alert dictionaries
        """
        alerts = []
        
        # Golden Cross
        if indicators.get('golden_cross', False):
            alerts.append({
                'type': 'GOLDEN_CROSS',
                'message': f"Golden Cross: 50-day SMA crossed above 200-day SMA",
                'priority': 'HIGH',
                'signal': 'BUY'
            })
        
        # Death Cross
        if indicators.get('death_cross', False):
            alerts.append({
                'type': 'DEATH_CROSS',
                'message': f"Death Cross: 50-day SMA crossed below 200-day SMA",
                'priority': 'HIGH',
                'signal': 'SELL'
            })
        
        return alerts
    
    def check_volume_signals(self, indicators):
        """
        Check for unusual volume activity
        
        Args:
            indicators (dict): Latest indicator values
        
        Returns:
            list: List of alert dictionaries
        """
        alerts = []
        volume_ratio = indicators.get('volume_ratio', np.nan)
        
        if pd.isna(volume_ratio):
            return alerts
        
        # Volume spike
        if volume_ratio >= self.thresholds['volume_spike_multiplier']:
            alerts.append({
                'type': 'VOLUME_SPIKE',
                'message': f"Volume Spike: {volume_ratio:.1f}x average volume",
                'priority': 'MEDIUM',
                'signal': 'WATCH'
            })
        
        return alerts
    
    def check_combined_signals(self, indicators):
        """
        Check for combined signals that are stronger indicators
        
        Args:
            indicators (dict): Latest indicator values
        
        Returns:
            list: List of alert dictionaries
        """
        alerts = []
        
        rsi = indicators.get('rsi', np.nan)
        close = indicators.get('close', np.nan)
        bb_lower = indicators.get('bb_lower', np.nan)
        bb_upper = indicators.get('bb_upper', np.nan)
        volume_ratio = indicators.get('volume_ratio', np.nan)
        
        # Strong Buy Signal: RSI oversold + price below lower BB + high volume
        if (not pd.isna(rsi) and rsi < self.thresholds['rsi_oversold'] and
            not pd.isna(close) and not pd.isna(bb_lower) and close < bb_lower and
            not pd.isna(volume_ratio) and volume_ratio > 1.5):
            
            alerts.append({
                'type': 'STRONG_BUY',
                'message': f"STRONG BUY: RSI oversold ({rsi:.1f}) + Below BB lower + High volume ({volume_ratio:.1f}x)",
                'priority': 'CRITICAL',
                'signal': 'STRONG_BUY'
            })
        
        # Strong Sell Signal: RSI overbought + price above upper BB + high volume
        elif (not pd.isna(rsi) and rsi > self.thresholds['rsi_overbought'] and
              not pd.isna(close) and not pd.isna(bb_upper) and close > bb_upper and
              not pd.isna(volume_ratio) and volume_ratio > 1.5):
            
            alerts.append({
                'type': 'STRONG_SELL',
                'message': f"STRONG SELL: RSI overbought ({rsi:.1f}) + Above BB upper + High volume ({volume_ratio:.1f}x)",
                'priority': 'CRITICAL',
                'signal': 'STRONG_SELL'
            })
        
        return alerts
    
    def check_all_signals(self, symbol, indicators):
        """
        Check all signal types for a given symbol
        
        Args:
            symbol (str): ETF symbol
            indicators (dict): Latest indicator values
        
        Returns:
            list: List of all alerts for the symbol
        """
        all_alerts = []
        
        # Check each signal type
        all_alerts.extend(self.check_rsi_signals(indicators))
        all_alerts.extend(self.check_bollinger_band_signals(indicators))
        all_alerts.extend(self.check_moving_average_signals(indicators))
        all_alerts.extend(self.check_volume_signals(indicators))
        all_alerts.extend(self.check_combined_signals(indicators))
        
        # Add symbol and timestamp to each alert
        for alert in all_alerts:
            alert['symbol'] = symbol
            alert['timestamp'] = datetime.now()
            alert['date'] = date.today()
            alert['price'] = indicators.get('close', np.nan)
            alert['rsi'] = indicators.get('rsi', np.nan)
        
        return all_alerts
    
    def process_symbol_alerts(self, symbol):
        """
        Process alerts for a single symbol
        
        Args:
            symbol (str): ETF symbol
        
        Returns:
            list: List of alerts
        """
        try:
            # Get latest data from database
            df = db_manager.get_etf_data(symbol)
            
            if df.empty:
                logger.warning(f"No data found for {symbol}")
                return []
            
            # Calculate indicators
            df_with_indicators = indicators_calculator.calculate_all_indicators(df)
            
            # Get latest indicators
            latest_indicators = indicators_calculator.get_latest_indicators(df_with_indicators)
            
            if not latest_indicators:
                logger.warning(f"No indicators calculated for {symbol}")
                return []
            
            # Check for alerts
            alerts = self.check_all_signals(symbol, latest_indicators)
            
            return alerts
            
        except Exception as e:
            logger.error(f"Error processing alerts for {symbol}: {e}")
            return []
    
    def process_all_symbols(self):
        """
        Process alerts for all configured symbols
        
        Returns:
            dict: Dictionary with symbol as key and alerts list as value
        """
        all_alerts = {}
        
        for symbol in ETF_SYMBOLS:
            logger.info(f"Processing alerts for {symbol}...")
            alerts = self.process_symbol_alerts(symbol)
            
            if alerts:
                all_alerts[symbol] = alerts
                logger.info(f"Found {len(alerts)} alerts for {symbol}")
            else:
                logger.info(f"No alerts for {symbol}")
        
        return all_alerts
    
    def filter_new_alerts(self, alerts):
        """
        Filter out alerts that have already been sent today
        
        Args:
            alerts (dict): Dictionary of alerts by symbol
        
        Returns:
            dict: Filtered alerts (only new ones)
        """
        new_alerts = {}
        today = date.today()
        
        for symbol, symbol_alerts in alerts.items():
            new_symbol_alerts = []
            
            for alert in symbol_alerts:
                # Check if this alert type was already sent today
                try:
                    existing_alerts = db_manager.get_recent_alerts(days=1)
                    
                    # Filter for today's alerts for this symbol and type
                    today_alerts = existing_alerts[
                        (existing_alerts['symbol'] == symbol) &
                        (existing_alerts['date'] == today) &
                        (existing_alerts['alert_type'] == alert['type'])
                    ]
                    
                    if today_alerts.empty:
                        new_symbol_alerts.append(alert)
                        
                        # Log the alert to database
                        db_manager.log_alert(
                            symbol=symbol,
                            date=today,
                            alert_type=alert['type'],
                            message=alert['message'],
                            price=alert['price'],
                            rsi=alert['rsi']
                        )
                    else:
                        logger.info(f"Alert {alert['type']} for {symbol} already sent today")
                        
                except Exception as e:
                    logger.error(f"Error checking existing alerts: {e}")
                    # If we can't check, assume it's new to be safe
                    new_symbol_alerts.append(alert)
            
            if new_symbol_alerts:
                new_alerts[symbol] = new_symbol_alerts
        
        return new_alerts

# Global alert engine instance
alert_engine = AlertEngine() 