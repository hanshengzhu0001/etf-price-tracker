import yfinance as yf
import pandas as pd
import logging
from datetime import datetime, timedelta
from config import ETF_SYMBOLS, DATA_CONFIG
from db_utils import db_manager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ETFDataFetcher:
    def __init__(self):
        self.symbols = ETF_SYMBOLS
        
    def fetch_single_etf(self, symbol, start_date=None, end_date=None, period="1y"):
        """
        Fetch data for a single ETF
        
        Args:
            symbol (str): ETF symbol
            start_date (str): Start date in YYYY-MM-DD format
            end_date (str): End date in YYYY-MM-DD format
            period (str): Period for data (1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, ytd, max)
        
        Returns:
            pandas.DataFrame: OHLCV data
        """
        try:
            ticker = yf.Ticker(symbol)
            
            if start_date and end_date:
                data = ticker.history(start=start_date, end=end_date)
            else:
                data = ticker.history(period=period)
            
            if data.empty:
                logger.warning(f"No data found for {symbol}")
                return pd.DataFrame()
            
            # Clean column names
            data.columns = [col.lower().replace(' ', '_') for col in data.columns]
            
            # Remove timezone info from index if present
            if data.index.tz is not None:
                data.index = data.index.tz_localize(None)
            
            # Ensure we have the required columns
            required_columns = ['open', 'high', 'low', 'close', 'volume']
            if not all(col in data.columns for col in required_columns):
                logger.error(f"Missing required columns for {symbol}")
                return pd.DataFrame()
            
            logger.info(f"Successfully fetched {len(data)} records for {symbol}")
            return data[required_columns]
            
        except Exception as e:
            logger.error(f"Error fetching data for {symbol}: {e}")
            return pd.DataFrame()
    
    def fetch_all_etfs(self, start_date=None, end_date=None, period="1y"):
        """
        Fetch data for all configured ETFs
        
        Returns:
            dict: Dictionary with symbol as key and DataFrame as value
        """
        etf_data = {}
        
        for symbol in self.symbols:
            logger.info(f"Fetching data for {symbol}...")
            data = self.fetch_single_etf(symbol, start_date, end_date, period)
            
            if not data.empty:
                etf_data[symbol] = data
            else:
                logger.warning(f"Failed to fetch data for {symbol}")
        
        return etf_data
    
    def fetch_and_store(self, start_date=None, end_date=None, period="1y"):
        """
        Fetch ETF data and store in database
        """
        logger.info("Starting ETF data fetch and store process...")
        
        # Fetch data for all ETFs
        etf_data = self.fetch_all_etfs(start_date, end_date, period)
        
        if not etf_data:
            logger.error("No data was fetched for any ETF")
            return False
        
        # Store data in database
        success_count = 0
        for symbol, data in etf_data.items():
            try:
                db_manager.insert_etf_data(data, symbol)
                success_count += 1
            except Exception as e:
                logger.error(f"Failed to store data for {symbol}: {e}")
        
        logger.info(f"Successfully stored data for {success_count}/{len(etf_data)} ETFs")
        return success_count > 0
    
    def fetch_latest_data(self):
        """
        Fetch the latest day's data for all ETFs
        """
        # Get today's date and yesterday's date
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=5)).strftime("%Y-%m-%d")  # 5 days to ensure we get latest trading day
        
        return self.fetch_and_store(start_date=start_date, end_date=end_date)
    
    def fetch_historical_data(self, days=None):
        """
        Fetch historical data for all ETFs
        
        Args:
            days (int): Number of days of historical data to fetch
        """
        if days:
            start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
            end_date = datetime.now().strftime("%Y-%m-%d")
            return self.fetch_and_store(start_date=start_date, end_date=end_date)
        else:
            # Use default configuration
            start_date = DATA_CONFIG['data_start_date']
            return self.fetch_and_store(start_date=start_date)
    
    def get_etf_info(self, symbol):
        """
        Get basic information about an ETF
        
        Returns:
            dict: ETF information
        """
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            
            relevant_info = {
                'symbol': symbol,
                'name': info.get('longName', 'N/A'),
                'description': info.get('longBusinessSummary', 'N/A'),
                'currency': info.get('currency', 'N/A'),
                'exchange': info.get('exchange', 'N/A'),
                'market_cap': info.get('marketCap', 'N/A'),
                'expense_ratio': info.get('totalExpenseRatio', 'N/A'),
                'category': info.get('category', 'N/A')
            }
            
            return relevant_info
            
        except Exception as e:
            logger.error(f"Error getting info for {symbol}: {e}")
            return {}

def main():
    """Main function for standalone execution"""
    try:
        # Initialize database
        db_manager.create_tables()
        
        # Create fetcher instance
        fetcher = ETFDataFetcher()
        
        # Fetch historical data
        logger.info("Fetching historical ETF data...")
        fetcher.fetch_historical_data()
        
        logger.info("ETF data fetch completed successfully!")
        
    except Exception as e:
        logger.error(f"Error in main execution: {e}")
        raise

if __name__ == "__main__":
    main() 