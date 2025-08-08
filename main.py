#!/usr/bin/env python3
"""
ETF Price Tracker & Alert System - Main Scheduler
This script orchestrates the entire ETF tracking and alerting process.
"""

import logging
import schedule
import time
from datetime import datetime, timedelta
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
import signal
import sys
import os

# Import our modules
from config import SCHEDULE_CONFIG, ETF_SYMBOLS
from db_utils import db_manager
from fetch_etf_data import ETFDataFetcher
from alert_logic import alert_engine
from notifier import email_notifier

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('etf_tracker.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ETFTracker:
    def __init__(self):
        self.data_fetcher = ETFDataFetcher()
        self.scheduler = BlockingScheduler()
        self.is_running = False
        
        # Statistics tracking
        self.daily_stats = {
            'alerts_sent': 0,
            'symbols_processed': 0,
            'errors': 0,
            'last_run': None
        }
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        def signal_handler(signum, frame):
            logger.info(f"Received signal {signum}. Shutting down gracefully...")
            self.shutdown()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    
    def initialize_database(self):
        """Initialize database tables"""
        try:
            logger.info("Initializing database...")
            db_manager.create_tables()
            logger.info("Database initialized successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            return False
    
    def fetch_latest_data(self):
        """Fetch latest ETF data"""
        try:
            logger.info("Starting data fetch process...")
            success = self.data_fetcher.fetch_latest_data()
            
            if success:
                logger.info("Data fetch completed successfully")
                return True
            else:
                logger.error("Data fetch failed")
                self.daily_stats['errors'] += 1
                return False
                
        except Exception as e:
            logger.error(f"Error during data fetch: {e}")
            self.daily_stats['errors'] += 1
            return False
    
    def process_alerts(self):
        """Process and send alerts"""
        try:
            logger.info("Starting alert processing...")
            
            # Get all alerts
            all_alerts = alert_engine.process_all_symbols()
            
            if not all_alerts:
                logger.info("No alerts detected")
                return True
            
            # Filter for new alerts (not sent today)
            new_alerts = alert_engine.filter_new_alerts(all_alerts)
            
            if not new_alerts:
                logger.info("No new alerts to send")
                return True
            
            # Send email alerts
            success = email_notifier.send_alerts_email(new_alerts)
            
            if success:
                # Update statistics
                total_new_alerts = sum(len(alerts) for alerts in new_alerts.values())
                self.daily_stats['alerts_sent'] += total_new_alerts
                self.daily_stats['symbols_processed'] = len(new_alerts)
                
                logger.info(f"Successfully sent {total_new_alerts} alerts for {len(new_alerts)} symbols")
                return True
            else:
                logger.error("Failed to send alert emails")
                self.daily_stats['errors'] += 1
                return False
                
        except Exception as e:
            logger.error(f"Error during alert processing: {e}")
            self.daily_stats['errors'] += 1
            return False
    
    def run_daily_update(self):
        """Main daily update process"""
        logger.info("=" * 50)
        logger.info("Starting daily ETF tracker update")
        logger.info("=" * 50)
        
        start_time = datetime.now()
        
        try:
            # Step 1: Fetch latest data
            data_success = self.fetch_latest_data()
            
            # Step 2: Process alerts (even if data fetch partially failed)
            alert_success = self.process_alerts()
            
            # Update last run time
            self.daily_stats['last_run'] = start_time
            
            # Log summary
            duration = datetime.now() - start_time
            logger.info(f"Daily update completed in {duration.total_seconds():.2f} seconds")
            logger.info(f"Data fetch: {'SUCCESS' if data_success else 'FAILED'}")
            logger.info(f"Alert processing: {'SUCCESS' if alert_success else 'FAILED'}")
            
            return data_success and alert_success
            
        except Exception as e:
            logger.error(f"Critical error during daily update: {e}")
            self.daily_stats['errors'] += 1
            return False
    
    def send_daily_summary(self):
        """Send daily summary email"""
        try:
            logger.info("Sending daily summary...")
            
            # Prepare summary data
            summary = {
                'total_alerts': self.daily_stats['alerts_sent'],
                'symbols_with_alerts': self.daily_stats['symbols_processed'],
                'errors': self.daily_stats['errors'],
                'last_run': self.daily_stats['last_run']
            }
            
            success = email_notifier.send_daily_summary(summary)
            
            if success:
                logger.info("Daily summary sent successfully")
                # Reset daily stats
                self.daily_stats = {
                    'alerts_sent': 0,
                    'symbols_processed': 0,
                    'errors': 0,
                    'last_run': None
                }
            else:
                logger.error("Failed to send daily summary")
            
            return success
            
        except Exception as e:
            logger.error(f"Error sending daily summary: {e}")
            return False
    
    def fetch_historical_data(self):
        """Fetch historical data for initial setup"""
        try:
            logger.info("Fetching historical data for initial setup...")
            success = self.data_fetcher.fetch_historical_data()
            
            if success:
                logger.info("Historical data fetch completed successfully")
            else:
                logger.error("Historical data fetch failed")
            
            return success
            
        except Exception as e:
            logger.error(f"Error fetching historical data: {e}")
            return False
    
    def test_system(self):
        """Test system components"""
        logger.info("Testing system components...")
        
        # Test database connection
        try:
            db_manager.create_tables()
            logger.info("✓ Database connection: OK")
        except Exception as e:
            logger.error(f"✗ Database connection: FAILED - {e}")
            return False
        
        # Test email configuration
        if email_notifier.test_email_connection():
            logger.info("✓ Email connection: OK")
        else:
            logger.warning("⚠ Email connection: FAILED - Check configuration")
        
        # Test data fetching for one symbol
        try:
            test_data = self.data_fetcher.fetch_single_etf('SPY', period='5d')
            if not test_data.empty:
                logger.info("✓ Data fetching: OK")
            else:
                logger.error("✗ Data fetching: FAILED - No data retrieved")
                return False
        except Exception as e:
            logger.error(f"✗ Data fetching: FAILED - {e}")
            return False
        
        logger.info("System test completed successfully!")
        return True
    
    def setup_scheduler(self):
        """Setup scheduled jobs"""
        try:
            # Daily data fetch and alert processing at configured time
            self.scheduler.add_job(
                func=self.run_daily_update,
                trigger=CronTrigger(hour=18, minute=0),  # 6 PM
                id='daily_update',
                name='Daily ETF Update',
                replace_existing=True
            )
            
            # Daily summary at 9 PM
            self.scheduler.add_job(
                func=self.send_daily_summary,
                trigger=CronTrigger(hour=21, minute=0),  # 9 PM
                id='daily_summary',
                name='Daily Summary',
                replace_existing=True
            )
            
            # Weekly historical data refresh on Sundays at 2 AM
            self.scheduler.add_job(
                func=self.fetch_historical_data,
                trigger=CronTrigger(day_of_week=6, hour=2, minute=0),  # Sunday 2 AM
                id='weekly_historical',
                name='Weekly Historical Data Refresh',
                replace_existing=True
            )
            
            logger.info("Scheduler setup completed")
            logger.info("Scheduled jobs:")
            for job in self.scheduler.get_jobs():
                logger.info(f"  - {job.name}: {job.trigger}")
            
        except Exception as e:
            logger.error(f"Failed to setup scheduler: {e}")
            raise
    
    def start(self):
        """Start the ETF tracker"""
        logger.info("Starting ETF Price Tracker & Alert System")
        
        # Initialize system
        if not self.initialize_database():
            logger.error("Failed to initialize database. Exiting.")
            return False
        
        # Test system
        if not self.test_system():
            logger.error("System test failed. Please check configuration.")
            return False
        
        # Setup signal handlers
        self.setup_signal_handlers()
        
        # Setup scheduler
        self.setup_scheduler()
        
        # Mark as running
        self.is_running = True
        
        logger.info("ETF Tracker started successfully!")
        logger.info("Press Ctrl+C to stop")
        
        try:
            # Start the scheduler
            self.scheduler.start()
        except KeyboardInterrupt:
            logger.info("Received interrupt signal")
        except Exception as e:
            logger.error(f"Scheduler error: {e}")
        finally:
            self.shutdown()
        
        return True
    
    def shutdown(self):
        """Shutdown the ETF tracker"""
        if self.is_running:
            logger.info("Shutting down ETF Tracker...")
            
            if self.scheduler.running:
                self.scheduler.shutdown(wait=False)
            
            # Close database connection
            db_manager.close()
            
            self.is_running = False
            logger.info("ETF Tracker shutdown complete")

def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='ETF Price Tracker & Alert System')
    parser.add_argument('--mode', choices=['run', 'test', 'fetch-historical', 'run-once'], 
                       default='run', help='Operation mode')
    parser.add_argument('--symbols', nargs='*', help='Specific symbols to process')
    
    args = parser.parse_args()
    
    # Create tracker instance
    tracker = ETFTracker()
    
    if args.mode == 'test':
        # Test mode
        logger.info("Running in test mode...")
        success = tracker.test_system()
        sys.exit(0 if success else 1)
        
    elif args.mode == 'fetch-historical':
        # Fetch historical data
        logger.info("Fetching historical data...")
        tracker.initialize_database()
        success = tracker.fetch_historical_data()
        sys.exit(0 if success else 1)
        
    elif args.mode == 'run-once':
        # Run once mode (for testing)
        logger.info("Running once...")
        tracker.initialize_database()
        success = tracker.run_daily_update()
        sys.exit(0 if success else 1)
        
    else:
        # Normal operation mode
        success = tracker.start()
        sys.exit(0 if success else 1)

if __name__ == "__main__":
    main() 