import time
import requests
from datetime import datetime

class RateLimitedRequester:
    def __init__(self, min_delay=3, max_retries=3, backoff_factor=2):
        self.min_delay = min_delay
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor
        self._last_call = 0

    def post(self, url, json, headers=None):
        for attempt in range(self.max_retries):
            now = time.time()
            since_last = now - self._last_call
            if since_last < self.min_delay:
                wait = self.min_delay - since_last
                print(f"[{self._timestamp()}] Throttling: waiting {wait:.1f}s...")
                time.sleep(wait)

            self._last_call = time.time()
            print(f"[{self._timestamp()}] Sending request to {url}")

            resp = requests.post(url, json=json, headers=headers)

            if resp.status_code == 429:
                wait = self.backoff_factor * (2 ** attempt)
                print(f"[{self._timestamp()}] 429 Too Many Requests. Retrying in {wait}s...")
                time.sleep(wait)
                continue

            resp.raise_for_status()
            print(f"[{self._timestamp()}] Success: {resp.status_code}")
            return resp.json()

        raise Exception("Too many retries, still getting 429.")

    def _timestamp(self):
        return datetime.utcnow().isoformat(timespec='seconds')
