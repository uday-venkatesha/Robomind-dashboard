"""Shared reviewer access; signed, expiring API and path-scoped media tokens."""
import base64
import hashlib
import hmac
import json
import os
import threading
import time
from collections import deque

from fastapi import HTTPException


class Access:
    def __init__(self):
        self.production = os.getenv('ROBOMIND_ENV') == 'production'
        self.password = os.getenv('ROBOMIND_ACCESS_PASSWORD', '')
        secret = os.getenv('ROBOMIND_SESSION_SECRET', '')
        self.origins = [s.strip().rstrip('/') for s in os.getenv(
            'ROBOMIND_ALLOWED_ORIGINS',
            'http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:8000,http://localhost:8000'
        ).split(',') if s.strip()]
        if self.production:
            if len(self.password) < 16 or len(secret) < 32:
                raise ValueError('Production requires an access password (16+ characters) and session secret (32+ characters)')
            if not os.getenv('ROBOMIND_DATA_DIR'):
                raise ValueError('Production requires ROBOMIND_DATA_DIR on a persistent volume')
            if os.getenv('RAILWAY_SERVICE_ID') and os.getenv('RAILWAY_VOLUME_MOUNT_PATH') != os.getenv('ROBOMIND_DATA_DIR'):
                raise ValueError('Attach a Railway persistent volume at ROBOMIND_DATA_DIR before starting')
            if not self.origins or any(not o.startswith('https://') or '*' in o for o in self.origins):
                raise ValueError('Production requires explicit HTTPS dashboard origins')
        self.key = hashlib.sha256((secret + '\0' + self.password).encode()).digest()
        self.attempts = deque()
        self.lock = threading.Lock()

    @property
    def required(self):
        return bool(self.password)

    def issue(self, scope='api', expires=None):
        payload = base64.urlsafe_b64encode(json.dumps({
            'scope': scope, 'exp': expires or int(time.time()) + 12 * 3600
        }, separators=(',', ':')).encode()).decode().rstrip('=')
        signature = hmac.new(self.key, payload.encode(), hashlib.sha256).hexdigest()
        return payload + '.' + signature

    def valid(self, token, scope='api'):
        try:
            payload, signature = token.split('.')
            if not hmac.compare_digest(signature, hmac.new(self.key, payload.encode(), hashlib.sha256).hexdigest()):
                return False
            data = json.loads(base64.urlsafe_b64decode(payload + '=' * (-len(payload) % 4)))
            return data['scope'] == scope and data['exp'] > time.time()
        except (ValueError, TypeError, KeyError):
            return False

    def login(self, password):
        with self.lock:
            now = time.monotonic()
            while self.attempts and self.attempts[0] < now - 60:
                self.attempts.popleft()
            if len(self.attempts) >= 10:
                raise HTTPException(429, 'Too many sign-in attempts. Try again in a minute.')
            self.attempts.append(now)
            if not self.required or not hmac.compare_digest(password.encode(), self.password.encode()):
                raise HTTPException(401, 'Incorrect access password')
        return {'token': self.issue(), 'expires_in': 12 * 3600}

    def media_url(self, path):
        if not self.required:
            return path
        # Stable during polling; every URL remains valid for at least one hour.
        expiry = (int(time.time()) // 3600 + 2) * 3600
        return path + '?access=' + self.issue(path, expiry)
