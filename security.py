"""Auth scopes + rate limiting (Phase C3).

API keys hashed at rest: env MYTHOS_API_KEYS = "sha256hex:scope,..."
scopes read < simulate < admin. Legacy ACCESS_KEY = admin scope.
Prod mode (MYTHOS_ENV=production): no keys configured = fail closed,
no auth bypass. Rotation: add new hash, deploy, remove old hash.
Revoke: remove hash and redeploy/restart.
Rate limiting per-key + per-IP, simulate stricter, env-configurable:
MYTHOS_RATE_LIMIT_PER_MIN, MYTHOS_SIMULATE_RATE_LIMIT_PER_MIN.
"""
import hashlib
import hmac
import os
import time
from collections import defaultdict, deque

SCOPE_RANK = {'read': 1, 'simulate': 2, 'admin': 3}
PUBLIC = {'/health', '/version', '/v1/health', '/v1/version', '/targets', '/ping'}
_hits = defaultdict(deque)


def _key_hashes():
    out = {}
    for part in os.environ.get('MYTHOS_API_KEYS', '').split(','):
        if ':' in part:
            h, scope = part.strip().rsplit(':', 1)
            if scope in SCOPE_RANK:
                out[h] = scope
    legacy = os.environ.get('ACCESS_KEY')
    if legacy:
        out[hashlib.sha256(legacy.encode()).hexdigest()] = 'admin'
    return out


def required_scope(path):
    if path in PUBLIC:
        return None
    if 'simulate' in path or 'dissolution' in path or 'pulse' in path:
        return 'simulate'
    return 'simulate'


def authenticate(key):
    if not key:
        return None
    digest = hashlib.sha256(key.encode()).hexdigest()
    for h, scope in _key_hashes().items():
        if hmac.compare_digest(digest, h):
            return scope
    return None


def check(path, key, ip, legacy_key=None):
    """Return (status, message, retry_after) or None if allowed."""
    scope_needed = required_scope(path)
    if scope_needed:
        if not _key_hashes() and not legacy_key:
            return 403, 'auth not configured: fail closed', None
        scope = authenticate(key)
        if scope is None and legacy_key and key and hmac.compare_digest(key, legacy_key):
            scope = 'admin'
        if scope is None:
            return 401, 'invalid or missing API key', None
        if SCOPE_RANK[scope] < SCOPE_RANK[scope_needed]:
            return 403, f'scope {scope} insufficient, need {scope_needed}', None
    limit = int(os.environ.get(
        'MYTHOS_SIMULATE_RATE_LIMIT_PER_MIN' if 'simulate' in path
        else 'MYTHOS_RATE_LIMIT_PER_MIN',
        '30' if 'simulate' in path else '120'))
    now = time.time()
    for ident in (f'key:{hashlib.sha256((key or "").encode()).hexdigest()[:16]}', f'ip:{ip}'):
        bucket = _hits[(ident, 'simulate' if 'simulate' in path else 'general')]
        while bucket and bucket[0] < now - 60:
            bucket.popleft()
        if len(bucket) >= limit:
            return 429, 'rate limit exceeded', max(1, int(60 - (now - bucket[0])))
        bucket.append(now)
    return None
