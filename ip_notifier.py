#!/usr/bin/env python3
"""Monitor server IP address and send email notifications when it changes."""

import os
import sys
import time
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv
import platform
import subprocess
import re
import ipaddress


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(), logging.FileHandler("ip-notifier.log")],
)
logger = logging.getLogger(__name__)


class IPMonitor:
    """Monitor IP address changes and send email notifications."""

    def __init__(self):
        """Initialize the IP monitor with configuration from environment variables."""
        load_dotenv()

        # Email configuration
        self.smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user = os.getenv("SMTP_USER")
        self.smtp_password = os.getenv("SMTP_PASSWORD")
        self.email_from = os.getenv("EMAIL_FROM", self.smtp_user)
        self.email_to = os.getenv("EMAIL_TO")

        # Check interval (in seconds)
        self.check_interval = int(
            os.getenv("CHECK_INTERVAL", "72000")
        )  # 20 hours default

        # IP storage file
        self.ip_file = Path(os.getenv("IP_FILE", "last_known_ip.txt"))

        # Operating system name (used to choose network command)
        # Example values: 'Linux', 'Darwin' (macOS), 'Windows'
        self.os_name = platform.system()

        # Validate required configuration
        if not self.smtp_user or not self.smtp_password:
            logger.error(
                "SMTP_USER and SMTP_PASSWORD must be set in environment variables"
            )
            sys.exit(1)

        if not self.email_to:
            logger.error("EMAIL_TO must be set in environment variables")
            sys.exit(1)

    def get_local_ip(self) -> Optional[str]:
        """Get the current local/internal IP address.

        Uses `ip addr` on Linux and `ifconfig` on macOS to list addresses,
        then selects an IPv4 address used on the internal network. Preference
        is given to private addresses (RFC1918) such as 10.x.x.x, 172.16-31.x.x,
        and 192.168.x.x. Loopback and link-local (169.254.x.x) addresses are
        ignored.
        """
        # Choose command based on OS
        cmd = None
        if self.os_name == "Linux":
            cmd = ["ip", "addr"]
        elif self.os_name == "Darwin":
            # macOS
            cmd = ["ifconfig"]
        else:
            logger.error(f"Unsupported OS for local IP detection: {self.os_name}")
            return None

        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            out = proc.stdout
        except FileNotFoundError:
            logger.error(f"Network command not found: {' '.join(cmd)}")
            return None
        except Exception as e:
            logger.error(f"Failed to run network command {' '.join(cmd)}: {e}")
            return None

        # Find all IPv4 addresses in the output
        ips = re.findall(r"\binet\s+(\d+\.\d+\.\d+\.\d+)", out)
        unique_ips = []
        for ip in ips:
            if ip not in unique_ips:
                unique_ips.append(ip)

        # Filter out loopback and link-local addresses
        candidates = []
        for ip in unique_ips:
            try:
                addr = ipaddress.IPv4Address(ip)
            except Exception:
                continue

            if addr.is_loopback:
                continue
            if ip.startswith("169.254."):
                # link-local
                continue

            candidates.append((ip, addr.is_private))

        # Prefer private addresses
        for ip, is_private in candidates:
            if is_private:
                logger.debug(f"Selected private local IP: {ip}")
                return ip

        # If no private, return first non-loopback candidate
        if candidates:
            logger.debug(f"Selected non-private local IP: {candidates[0][0]}")
            return candidates[0][0]

        logger.error("No suitable local IP address found")
        return None

    def get_last_known_ip(self) -> Optional[str]:
        """Read the last known IP address from file."""
        try:
            if self.ip_file.exists():
                return self.ip_file.read_text().strip()
        except Exception as e:
            logger.warning(f"Failed to read last known IP: {e}")
        return None

    def save_ip(self, ip: str) -> None:
        """Save the current IP address to file."""
        try:
            self.ip_file.parent.mkdir(parents=True, exist_ok=True)
            self.ip_file.write_text(ip)
            logger.info(f"Saved IP address: {ip}")
        except Exception as e:
            logger.error(f"Failed to save IP address: {e}")

    def send_email(self, subject: str, body: str) -> bool:
        """Send email notification."""
        try:
            msg = MIMEMultipart()
            msg["From"] = self.email_from
            msg["To"] = self.email_to
            msg["Subject"] = subject

            msg.attach(MIMEText(body, "plain"))

            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_user, self.smtp_password)
                server.send_message(msg)

            logger.info(f"Email sent successfully to {self.email_to}")
            return True
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False

    def check_and_notify(self) -> None:
        """Check IP address and send notification if it changed."""
        current_ip = self.get_local_ip()

        if not current_ip:
            logger.error("Unable to retrieve current IP address")
            return

        last_ip = self.get_last_known_ip()

        if last_ip is None:
            # First run - save IP and send initial notification
            logger.info(f"First run - current IP: {current_ip}")
            self.save_ip(current_ip)

            subject = "IP Notifier - Initial IP Address"
            body = f"""IP Notifier has started monitoring your server.

Current IP Address: {current_ip}
Timestamp: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

You will receive notifications when your IP address changes.
"""
            self.send_email(subject, body)

        elif current_ip != last_ip:
            # IP has changed - send notification
            logger.info(f"IP address changed: {last_ip} -> {current_ip}")
            self.save_ip(current_ip)

            subject = "IP Notifier - IP Address Changed"
            body = f"""Your server's IP address has changed!

Previous IP: {last_ip}
New IP: {current_ip}
Timestamp: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

Please update any configurations or services that depend on this IP address.
"""
            self.send_email(subject, body)
        else:
            logger.debug(f"IP address unchanged: {current_ip}")

    def run(self) -> None:
        """Main monitoring loop."""
        logger.info("IP Notifier started")
        logger.info(f"Check interval: {self.check_interval} seconds")
        logger.info(f"Email notifications will be sent to: {self.email_to}")

        while True:
            try:
                self.check_and_notify()
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")

            time.sleep(self.check_interval)


def main():
    """Entry point for the IP notifier."""
    try:
        monitor = IPMonitor()
        monitor.run()
    except KeyboardInterrupt:
        logger.info("IP Notifier stopped by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
