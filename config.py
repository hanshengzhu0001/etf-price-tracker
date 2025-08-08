import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Database Configuration
DATABASE_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': os.getenv('DB_PORT', '5432'),
    'database': os.getenv('DB_NAME', 'etf_tracker'),
    'username': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', 'password')
}

# ETF Symbols to track
ETF_SYMBOLS = ['SPY', 'QQQ', 'VTI', 'IWM', 'ARKK', 'GLD', 'TLT']

# Technical Indicator Parameters
INDICATORS_CONFIG = {
    'rsi_period': 14,
    'bollinger_period': 20,
    'bollinger_std': 2,
    'sma_short': 50,
    'sma_long': 200,
    'ema_short': 12,
    'ema_long': 26
}

# Alert Thresholds
ALERT_THRESHOLDS = {
    'rsi_oversold': 30,
    'rsi_overbought': 70,
    'volume_spike_multiplier': 2.0
}

# Email Configuration
EMAIL_CONFIG = {
    'smtp_server': os.getenv('SMTP_SERVER', 'smtp.gmail.com'),
    'smtp_port': int(os.getenv('SMTP_PORT', '587')),
    'sender_email': os.getenv('SENDER_EMAIL'),
    'sender_password': os.getenv('SENDER_PASSWORD'),
    'recipient_emails': os.getenv('RECIPIENT_EMAILS', '').split(',')
}

# Scheduling Configuration
SCHEDULE_CONFIG = {
    'data_fetch_time': '18:00',  # 6 PM daily
    'timezone': 'US/Eastern'
}

# Data Configuration
DATA_CONFIG = {
    'historical_days': 252,  # ~1 year of trading days
    'data_start_date': '2020-01-01'
} 