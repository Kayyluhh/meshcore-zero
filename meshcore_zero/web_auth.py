"""One-time pairing codes and browser sessions for Wi-Fi access.

Only hashes of session tokens are stored, in a table that backups do not
include. A code exists only while it is shown on the device.
"""
import hashlib
import hmac
import re
import secrets
import time

CODE_SECONDS = 5 * 60
CODE_TRIES = 5
SESSION_SECONDS = 30 * 24 * 3600
SESSIONS = 8
COOKIE = 'meshcore_zero_session'


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def cookie_token(header):
    for part in (header or '').split(';'):
        name, _, value = part.strip().partition('=')
        if name == COOKIE and re.fullmatch('[A-Za-z0-9_-]{43}', value):
            return value
    return None


class Auth:
    def __init__(self, store):
        self.store = store
        self.code = None
        self.expires = 0
        self.tries = 0
        self.outcome = ''
        with store.db:
            store.db.execute('CREATE TABLE IF NOT EXISTS web_sessions(hash TEXT PRIMARY KEY, created REAL NOT NULL)')

    def remaining(self):
        if self.code and time.monotonic() >= self.expires:
            self.cancel('Code expired')
        return max(0, int(self.expires - time.monotonic()) + 1) if self.code else 0

    def start(self):
        self.code = f'{secrets.randbelow(10 ** 6):06d}'
        self.expires = time.monotonic() + CODE_SECONDS
        self.tries = 0
        self.outcome = ''

    def cancel(self, outcome=''):
        self.code, self.outcome = None, outcome

    def pair(self, code):
        """Return a new session token, or raise ValueError."""
        if not self.remaining():
            raise ValueError('No pairing code is active · choose Pair a browser on the device')
        if not isinstance(code, str) or not re.fullmatch('[0-9]{6}', code):
            raise ValueError('Enter the 6 digits shown on the device')
        self.tries += 1
        if not hmac.compare_digest(code, self.code):
            if self.tries >= CODE_TRIES:
                self.cancel('Too many wrong codes')
                raise ValueError('Too many wrong codes · get a new one on the device')
            raise ValueError('Wrong code')
        token = secrets.token_urlsafe(32)
        with self.store.db:
            self.store.db.execute('INSERT INTO web_sessions VALUES(?,?)', (digest(token), time.time()))
            self.store.db.execute('DELETE FROM web_sessions WHERE hash NOT IN '
                                  '(SELECT hash FROM web_sessions ORDER BY created DESC, rowid DESC LIMIT ?)', (SESSIONS,))
        self.cancel('Browser paired')
        return token

    def valid(self, token):
        if not token:
            return False
        row = self.store.db.execute('SELECT created FROM web_sessions WHERE hash=?', (digest(token),)).fetchone()
        return bool(row) and time.time() - row[0] < SESSION_SECONDS

    def count(self):
        return self.store.db.execute('SELECT count(*) FROM web_sessions WHERE created>?',
                                     (time.time() - SESSION_SECONDS,)).fetchone()[0]

    def revoke(self, token):
        with self.store.db:
            self.store.db.execute('DELETE FROM web_sessions WHERE hash=?', (digest(token),))

    def revoke_all(self):
        self.cancel()
        with self.store.db:
            self.store.db.execute('DELETE FROM web_sessions')
