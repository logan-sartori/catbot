import cloudscraper
import time
from requests.exceptions import SSLError
import ssl
from datetime import datetime, timedelta

from util import cat_log

class SessionManager:
    def __init__(self, refresh_interval=timedelta(hours=6)):
        self.refresh_interval = refresh_interval
        self.last_refresh = None
        self.scraper = None
        self.create_new_session()

    def create_new_session(self):
        """Creates a new cloudscraper session with fresh SSL context"""
        # Create new SSL context
        ssl_context = ssl.create_default_context()
        ssl_context.set_ciphers('DEFAULT@SECLEVEL=1')

        # Create new scraper instance
        self.scraper = cloudscraper.create_scraper(
            browser={
                'browser': 'chrome',
                'platform': 'windows',
                'desktop': True
            }
        )

        # Update refresh timestamp
        self.last_refresh = datetime.now()

        return self.scraper

    def get_scraper(self):
        """Returns current scraper, creating new one if needed"""
        if (self.last_refresh is None or 
            datetime.now() - self.last_refresh > self.refresh_interval):
            cat_log("[SessionManager] refreshing scraper session...")
            return self.create_new_session()
        return self.scraper

def make_request(url, session_manager, max_retries=5, retry_delay=2):
    """
    Makes HTTP request with automatic session refresh and retry logic.

    Args:
        url (str): URL to request
        session_manager (SessionManager): Session manager instance
        max_retries (int): Maximum number of retry attempts
        retry_delay (int): Delay between retries in seconds
    """
    attempts = 0

    while attempts < max_retries:
        try:
            # Get current or new scraper instance
            scraper = session_manager.get_scraper()
            response = scraper.get(url)
            return response

        except SSLError as e:
            attempts += 1
            cat_log(f"SSL Error occurred (attempt {attempts}/{max_retries}): {str(e)}")

            if "certificate verify failed" in str(e).lower():
                cat_log("certificate verification failed, forcing session refresh...")
                session_manager.create_new_session()

            if attempts == max_retries:
                raise Exception(f"max retries ({max_retries}) reached. last error: {str(e)}")

            cat_log(f"retrying in {retry_delay} seconds...")
            time.sleep(retry_delay)

        except Exception as e:
            raise Exception(f"Unexpected error: {str(e)}")
