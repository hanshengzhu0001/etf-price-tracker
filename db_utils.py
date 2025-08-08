import logging
from sqlalchemy import create_engine, text, MetaData, Table, Column, String, Date, Float, BigInteger, UniqueConstraint
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base
import pandas as pd
from config import DATABASE_CONFIG

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

Base = declarative_base()

class ETFPrice(Base):
    __tablename__ = 'etf_prices'
    
    symbol = Column(String, primary_key=True)
    date = Column(Date, primary_key=True)
    open = Column(Float)
    high = Column(Float)
    low = Column(Float)
    close = Column(Float)
    volume = Column(BigInteger)
    
    __table_args__ = (
        UniqueConstraint('symbol', 'date'),
    )

class AlertLog(Base):
    __tablename__ = 'alert_logs'
    
    symbol = Column(String, primary_key=True)
    date = Column(Date, primary_key=True)
    alert_type = Column(String, primary_key=True)
    message = Column(String)
    price = Column(Float)
    rsi = Column(Float)
    
    __table_args__ = (
        UniqueConstraint('symbol', 'date', 'alert_type'),
    )

class DatabaseManager:
    def __init__(self):
        self.engine = None
        self.Session = None
        self.connect()
    
    def connect(self):
        """Establish database connection"""
        try:
            db_url = f"postgresql://{DATABASE_CONFIG['username']}:{DATABASE_CONFIG['password']}@{DATABASE_CONFIG['host']}:{DATABASE_CONFIG['port']}/{DATABASE_CONFIG['database']}"
            self.engine = create_engine(db_url)
            self.Session = sessionmaker(bind=self.engine)
            logger.info("Successfully connected to PostgreSQL database")
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
    
    def create_tables(self):
        """Create database tables if they don't exist"""
        try:
            Base.metadata.create_all(self.engine)
            logger.info("Database tables created successfully")
        except Exception as e:
            logger.error(f"Failed to create tables: {e}")
            raise
    
    def insert_etf_data(self, df, symbol):
        """Insert ETF price data into database"""
        try:
            # Prepare data for insertion
            df_copy = df.copy()
            df_copy.reset_index(inplace=True)
            df_copy['symbol'] = symbol
            df_copy.columns = ['date', 'open', 'high', 'low', 'close', 'volume', 'symbol']
            
            # Reorder columns to match table schema
            df_copy = df_copy[['symbol', 'date', 'open', 'high', 'low', 'close', 'volume']]
            
            # Insert data using pandas to_sql with conflict resolution
            df_copy.to_sql('etf_prices', self.engine, if_exists='append', index=False, method='multi')
            logger.info(f"Successfully inserted {len(df_copy)} records for {symbol}")
            
        except Exception as e:
            logger.error(f"Failed to insert data for {symbol}: {e}")
            # Try upsert approach for conflicts
            try:
                with self.engine.connect() as conn:
                    for _, row in df_copy.iterrows():
                        conn.execute(text("""
                            INSERT INTO etf_prices (symbol, date, open, high, low, close, volume)
                            VALUES (:symbol, :date, :open, :high, :low, :close, :volume)
                            ON CONFLICT (symbol, date) 
                            DO UPDATE SET 
                                open = EXCLUDED.open,
                                high = EXCLUDED.high,
                                low = EXCLUDED.low,
                                close = EXCLUDED.close,
                                volume = EXCLUDED.volume
                        """), row.to_dict())
                    conn.commit()
                logger.info(f"Successfully upserted data for {symbol}")
            except Exception as upsert_error:
                logger.error(f"Failed to upsert data for {symbol}: {upsert_error}")
                raise
    
    def get_etf_data(self, symbol, start_date=None, end_date=None):
        """Retrieve ETF data from database"""
        try:
            query = "SELECT date, open, high, low, close, volume FROM etf_prices WHERE symbol = :symbol"
            params = {'symbol': symbol}
            
            if start_date:
                query += " AND date >= :start_date"
                params['start_date'] = start_date
            
            if end_date:
                query += " AND date <= :end_date"
                params['end_date'] = end_date
            
            query += " ORDER BY date"
            
            df = pd.read_sql(query, self.engine, params=params, index_col='date', parse_dates=['date'])
            return df
        except Exception as e:
            logger.error(f"Failed to retrieve data for {symbol}: {e}")
            return pd.DataFrame()
    
    def log_alert(self, symbol, date, alert_type, message, price, rsi):
        """Log alert to database"""
        try:
            with self.engine.connect() as conn:
                conn.execute(text("""
                    INSERT INTO alert_logs (symbol, date, alert_type, message, price, rsi)
                    VALUES (:symbol, :date, :alert_type, :message, :price, :rsi)
                    ON CONFLICT (symbol, date, alert_type) DO NOTHING
                """), {
                    'symbol': symbol,
                    'date': date,
                    'alert_type': alert_type,
                    'message': message,
                    'price': price,
                    'rsi': rsi
                })
                conn.commit()
            logger.info(f"Logged alert for {symbol}: {alert_type}")
        except Exception as e:
            logger.error(f"Failed to log alert: {e}")
    
    def get_recent_alerts(self, days=7):
        """Get recent alerts from database"""
        try:
            query = """
                SELECT symbol, date, alert_type, message, price, rsi 
                FROM alert_logs 
                WHERE date >= CURRENT_DATE - INTERVAL '%s days'
                ORDER BY date DESC, symbol
            """ % days
            
            df = pd.read_sql(query, self.engine, parse_dates=['date'])
            return df
        except Exception as e:
            logger.error(f"Failed to retrieve recent alerts: {e}")
            return pd.DataFrame()
    
    def close(self):
        """Close database connection"""
        if self.engine:
            self.engine.dispose()
            logger.info("Database connection closed")

# Global database manager instance
db_manager = DatabaseManager() 