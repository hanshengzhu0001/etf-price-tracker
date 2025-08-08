import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import logging
from datetime import datetime
from config import EMAIL_CONFIG

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EmailNotifier:
    def __init__(self):
        self.smtp_server = EMAIL_CONFIG['smtp_server']
        self.smtp_port = EMAIL_CONFIG['smtp_port']
        self.sender_email = EMAIL_CONFIG['sender_email']
        self.sender_password = EMAIL_CONFIG['sender_password']
        self.recipient_emails = EMAIL_CONFIG['recipient_emails']
        
        # Validate configuration
        if not all([self.sender_email, self.sender_password]):
            logger.warning("Email configuration incomplete. Notifications will not be sent.")
    
    def create_alert_email_body(self, alerts):
        """
        Create HTML email body from alerts
        
        Args:
            alerts (dict): Dictionary of alerts by symbol
        
        Returns:
            tuple: (html_body, text_body)
        """
        # Create HTML email body
        html_body = """
        <html>
        <head>
            <style>
                body { font-family: Arial, sans-serif; margin: 20px; }
                .header { color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }
                .symbol { color: #e74c3c; font-weight: bold; margin-top: 20px; }
                .alert { margin: 10px 0; padding: 10px; border-left: 4px solid #3498db; background-color: #ecf0f1; }
                .critical { border-left-color: #e74c3c; background-color: #fadbd8; }
                .high { border-left-color: #f39c12; background-color: #fdeaa7; }
                .medium { border-left-color: #f1c40f; background-color: #fcf3cf; }
                .signal { font-weight: bold; color: #2c3e50; }
                .buy { color: #27ae60; }
                .sell { color: #e74c3c; }
                .watch { color: #f39c12; }
                .timestamp { color: #7f8c8d; font-size: 0.9em; }
            </style>
        </head>
        <body>
            <h1 class="header">🚨 ETF Trading Alerts</h1>
            <p class="timestamp">Generated on: """ + datetime.now().strftime("%Y-%m-%d %H:%M:%S") + """</p>
        """
        
        # Create text version
        text_body = "ETF TRADING ALERTS\n"
        text_body += "=" * 50 + "\n"
        text_body += f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        
        # Process each symbol
        for symbol, symbol_alerts in alerts.items():
            html_body += f'<h2 class="symbol">📈 {symbol}</h2>'
            text_body += f"\n{symbol}:\n" + "-" * 20 + "\n"
            
            for alert in symbol_alerts:
                # Determine CSS class based on priority
                priority_class = alert['priority'].lower()
                signal_class = alert['signal'].lower().replace('_', '')
                
                html_body += f'''
                <div class="alert {priority_class}">
                    <div class="signal {signal_class}">🔔 {alert['signal']} Signal</div>
                    <div><strong>Type:</strong> {alert['type']}</div>
                    <div><strong>Message:</strong> {alert['message']}</div>
                    <div><strong>Priority:</strong> {alert['priority']}</div>
                    <div><strong>Price:</strong> ${alert['price']:.2f}</div>
                    <div><strong>RSI:</strong> {alert['rsi']:.2f}</div>
                    <div class="timestamp">Time: {alert['timestamp'].strftime("%H:%M:%S")}</div>
                </div>
                '''
                
                # Text version
                text_body += f"  🔔 {alert['signal']} Signal\n"
                text_body += f"     Type: {alert['type']}\n"
                text_body += f"     Message: {alert['message']}\n"
                text_body += f"     Priority: {alert['priority']}\n"
                text_body += f"     Price: ${alert['price']:.2f}\n"
                text_body += f"     RSI: {alert['rsi']:.2f}\n"
                text_body += f"     Time: {alert['timestamp'].strftime('%H:%M:%S')}\n\n"
        
        html_body += """
        </body>
        </html>
        """
        
        text_body += "\n" + "=" * 50
        text_body += "\nThis is an automated message from your ETF Price Tracker."
        
        return html_body, text_body
    
    def send_alerts_email(self, alerts):
        """
        Send alerts via email
        
        Args:
            alerts (dict): Dictionary of alerts by symbol
        
        Returns:
            bool: True if successful, False otherwise
        """
        if not alerts:
            logger.info("No alerts to send")
            return True
        
        if not all([self.sender_email, self.sender_password]):
            logger.error("Email configuration incomplete")
            return False
        
        if not self.recipient_emails or not any(self.recipient_emails):
            logger.error("No recipient emails configured")
            return False
        
        try:
            # Count total alerts
            total_alerts = sum(len(symbol_alerts) for symbol_alerts in alerts.values())
            
            # Create email content
            html_body, text_body = self.create_alert_email_body(alerts)
            
            # Create message
            message = MIMEMultipart("alternative")
            message["Subject"] = f"🚨 ETF Alerts: {total_alerts} signals detected"
            message["From"] = self.sender_email
            message["To"] = ", ".join([email for email in self.recipient_emails if email.strip()])
            
            # Create the plain-text and HTML version of your message
            part1 = MIMEText(text_body, "plain")
            part2 = MIMEText(html_body, "html")
            
            # Add HTML/plain-text parts to MIMEMultipart message
            message.attach(part1)
            message.attach(part2)
            
            # Create secure connection and send email
            context = ssl.create_default_context()
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls(context=context)
                server.login(self.sender_email, self.sender_password)
                
                # Send to each recipient
                for recipient in self.recipient_emails:
                    if recipient.strip():
                        server.sendmail(self.sender_email, recipient.strip(), message.as_string())
            
            logger.info(f"Successfully sent alert email with {total_alerts} alerts to {len([e for e in self.recipient_emails if e.strip()])} recipients")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False
    
    def send_daily_summary(self, alerts_summary):
        """
        Send daily summary email
        
        Args:
            alerts_summary (dict): Summary of daily alerts
        
        Returns:
            bool: True if successful, False otherwise
        """
        if not all([self.sender_email, self.sender_password]):
            logger.error("Email configuration incomplete")
            return False
        
        try:
            # Create summary content
            html_body = f"""
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; margin: 20px; }}
                    .header {{ color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }}
                    .summary {{ background-color: #ecf0f1; padding: 15px; border-radius: 5px; margin: 10px 0; }}
                    .metric {{ margin: 5px 0; }}
                </style>
            </head>
            <body>
                <h1 class="header">📊 Daily ETF Tracking Summary</h1>
                <p>Date: {datetime.now().strftime("%Y-%m-%d")}</p>
                
                <div class="summary">
                    <h3>Today's Activity</h3>
                    <div class="metric">Total Alerts Sent: {alerts_summary.get('total_alerts', 0)}</div>
                    <div class="metric">Symbols with Alerts: {alerts_summary.get('symbols_with_alerts', 0)}</div>
                    <div class="metric">Critical Alerts: {alerts_summary.get('critical_alerts', 0)}</div>
                    <div class="metric">High Priority Alerts: {alerts_summary.get('high_alerts', 0)}</div>
                </div>
                
                <p>Your ETF Price Tracker is running successfully!</p>
            </body>
            </html>
            """
            
            text_body = f"""
            DAILY ETF TRACKING SUMMARY
            =========================
            Date: {datetime.now().strftime("%Y-%m-%d")}
            
            Today's Activity:
            - Total Alerts Sent: {alerts_summary.get('total_alerts', 0)}
            - Symbols with Alerts: {alerts_summary.get('symbols_with_alerts', 0)}
            - Critical Alerts: {alerts_summary.get('critical_alerts', 0)}
            - High Priority Alerts: {alerts_summary.get('high_alerts', 0)}
            
            Your ETF Price Tracker is running successfully!
            """
            
            # Create message
            message = MIMEMultipart("alternative")
            message["Subject"] = f"📊 Daily ETF Summary - {datetime.now().strftime('%Y-%m-%d')}"
            message["From"] = self.sender_email
            message["To"] = ", ".join([email for email in self.recipient_emails if email.strip()])
            
            # Add content
            part1 = MIMEText(text_body, "plain")
            part2 = MIMEText(html_body, "html")
            message.attach(part1)
            message.attach(part2)
            
            # Send email
            context = ssl.create_default_context()
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls(context=context)
                server.login(self.sender_email, self.sender_password)
                
                for recipient in self.recipient_emails:
                    if recipient.strip():
                        server.sendmail(self.sender_email, recipient.strip(), message.as_string())
            
            logger.info("Successfully sent daily summary email")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send daily summary email: {e}")
            return False
    
    def test_email_connection(self):
        """
        Test email connection and configuration
        
        Returns:
            bool: True if connection successful, False otherwise
        """
        if not all([self.sender_email, self.sender_password]):
            logger.error("Email configuration incomplete")
            return False
        
        try:
            context = ssl.create_default_context()
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls(context=context)
                server.login(self.sender_email, self.sender_password)
            
            logger.info("Email connection test successful")
            return True
            
        except Exception as e:
            logger.error(f"Email connection test failed: {e}")
            return False

# Global notifier instance
email_notifier = EmailNotifier() 