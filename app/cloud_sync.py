"""
Monthly Budget and Savings Advisor - Secure Cloud & Admin Sync Helper
Provides HMAC-SHA256 request signing, optional Upstash Redis REST persistence,
and non-blocking telemetry push to the separate Monthly Advisor Admin App.
"""

import hashlib
import hmac
import json
import threading
import urllib.error
import urllib.request


def compute_sync_signature(secret, body_bytes):
    """Compute hex HMAC-SHA256 signature for an encoded JSON payload."""
    key = str(secret or '').encode('utf-8')
    return hmac.new(key, body_bytes, hashlib.sha256).hexdigest()


def verify_sync_signature(secret, body_bytes, provided_sig):
    """Constant-time verification of either HMAC signature or shared secret token."""
    if not secret:
        return False
    expected_sig = compute_sync_signature(secret, body_bytes)
    if provided_sig and hmac.compare_digest(expected_sig, str(provided_sig).strip()):
        return True
    return False


def verify_sync_secret_header(secret, provided_secret):
    """Constant-time check for X-Sync-Secret header."""
    if not secret or not provided_secret:
        return False
    return hmac.compare_digest(str(secret), str(provided_secret).strip())


def upstash_get_json(rest_url, rest_token, key):
    """Fetch JSON object stored at `key` from Upstash Redis REST API."""
    if not rest_url or not rest_token:
        return None
    url = f"{rest_url.rstrip('/')}/get/{key}"
    req = urllib.request.Request(
        url,
        headers={'Authorization': f'Bearer {rest_token}'},
        method='GET',
    )
    try:
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            payload = json.loads(resp.read().decode('utf-8'))
            raw_val = payload.get('result')
            if isinstance(raw_val, str) and raw_val:
                return json.loads(raw_val)
            if isinstance(raw_val, dict):
                return raw_val
    except (urllib.error.URLError, ValueError, OSError):
        return None
    return None


def upstash_set_json(rest_url, rest_token, key, data):
    """Persist JSON object at `key` into Upstash Redis REST API."""
    if not rest_url or not rest_token:
        return False
    url = f"{rest_url.rstrip('/')}/set/{key}"
    serialized = json.dumps(data, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(
        url,
        data=serialized,
        headers={
            'Authorization': f'Bearer {rest_token}',
            'Content-Type': 'application/json',
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, OSError):
        return False


def push_telemetry_to_admin(admin_sync_url, shared_secret, payload, async_mode=True):
    """Push signed logged-in users telemetry snapshot to the separate Admin App."""
    if not admin_sync_url or not shared_secret:
        return False

    target_url = f"{admin_sync_url.rstrip('/')}/api/ingest"
    body = json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    sig = compute_sync_signature(shared_secret, body)
    headers = {
        'Content-Type': 'application/json',
        'X-Sync-Secret': shared_secret,
        'X-Sync-Signature': sig,
    }

    def _send():
        req = urllib.request.Request(target_url, data=body, headers=headers, method='POST')
        try:
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                return 200 <= resp.status < 300
        except (urllib.error.URLError, OSError):
            return False

    if async_mode:
        t = threading.Thread(target=_send, daemon=True)
        t.start()
        return True
    return _send()
