"""
Monthly Budget and Savings Advisor - Secure Cloud & Admin Sync Helper
Provides HMAC-SHA256 request signing, authenticated blob encryption,
optional Vercel Blob / Upstash Redis REST persistence, and telemetry push
to the separate Monthly Advisor Admin App.
"""

import base64
import hashlib
import hmac
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


def compute_sync_signature(secret, body_bytes):
    """Compute hex HMAC-SHA256 signature for an encoded JSON payload."""
    key = str(secret or '').encode('utf-8')
    return hmac.new(key, body_bytes, hashlib.sha256).hexdigest()


def verify_sync_signature(secret, body_bytes, provided_sig):
    """Constant-time verification of HMAC signature."""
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


# --- Pure-Stdlib Authenticated Encryption for Cloud Blob Storage ---

def _derive_keys(secret):
    raw = str(secret or 'fallback-secret').encode('utf-8')
    enc_key = hashlib.sha256(b'enc:' + raw).digest()
    mac_key = hashlib.sha256(b'mac:' + raw).digest()
    return enc_key, mac_key


def _ctr_xor(enc_key, nonce, data):
    out = bytearray(len(data))
    counter = 0
    offset = 0
    while offset < len(data):
        block = hashlib.sha256(enc_key + nonce + counter.to_bytes(4, 'big')).digest()
        chunk_len = min(32, len(data) - offset)
        for i in range(chunk_len):
            out[offset + i] = data[offset + i] ^ block[i]
        offset += chunk_len
        counter += 1
    return bytes(out)


def encrypt_json_blob(secret, payload):
    """Encrypt & HMAC-sign JSON payload into URL-safe bytes."""
    plain = json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    enc_key, mac_key = _derive_keys(secret)
    nonce = os.urandom(16)
    cipher = _ctr_xor(enc_key, nonce, plain)
    mac = hmac.new(mac_key, nonce + cipher, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + mac + cipher)


def decrypt_json_blob(secret, blob_bytes):
    """Verify HMAC tag and decrypt JSON payload."""
    try:
        raw = base64.urlsafe_b64decode(blob_bytes)
        if len(raw) < 48:
            return None
        nonce = raw[:16]
        mac = raw[16:48]
        cipher = raw[48:]
        enc_key, mac_key = _derive_keys(secret)
        expected_mac = hmac.new(mac_key, nonce + cipher, hashlib.sha256).digest()
        if not hmac.compare_digest(mac, expected_mac):
            return None
        plain = _ctr_xor(enc_key, nonce, cipher)
        return json.loads(plain.decode('utf-8'))
    except (ValueError, TypeError, json.JSONDecodeError):
        return None


# --- Vercel Blob REST Helpers ($0 Hobby Tier Compatible) ---

def vercel_blob_put_encrypted(blob_token, secret, prefix, payload):
    """Upload encrypted JSON snapshot to Vercel Blob (supports Private & Public stores)."""
    if not blob_token or not secret:
        return False
    clean_prefix = prefix.lstrip('/')
    pathname = f"{clean_prefix}{int(time.time() * 1000)}.enc"
    url = f"https://blob.vercel-storage.com?pathname={urllib.parse.quote(pathname, safe='/')}"
    encrypted = encrypt_json_blob(secret, payload)

    ok = False
    for access_mode in ('private', 'public'):
        req = urllib.request.Request(
            url,
            data=encrypted,
            headers={
                'Authorization': f'Bearer {blob_token}',
                'x-api-version': '12',
                'x-vercel-blob-access': access_mode,
                'x-add-random-suffix': '1',
                'x-content-type': 'application/octet-stream',
            },
            method='PUT',
        )
        try:
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                if 200 <= resp.status < 300:
                    ok = True
                    break
        except urllib.error.HTTPError as herr:
            if herr.code in (400, 403):
                continue
            return False
        except (urllib.error.URLError, OSError):
            return False

    # Best-effort prune of older blobs under this prefix (keep latest 3)
    if ok:
        try:
            list_url = f"https://blob.vercel-storage.com?prefix={urllib.parse.quote(clean_prefix)}&limit=20"
            list_req = urllib.request.Request(
                list_url,
                headers={'Authorization': f'Bearer {blob_token}', 'x-api-version': '12'},
                method='GET',
            )
            with urllib.request.urlopen(list_req, timeout=2.5) as lresp:
                listing = json.loads(lresp.read().decode('utf-8'))
                blobs = sorted(
                    listing.get('blobs', []),
                    key=lambda b: str(b.get('uploadedAt', '')),
                    reverse=True,
                )
                stale_urls = [b.get('url') for b in blobs[3:] if b.get('url')]
                if stale_urls:
                    del_body = json.dumps({'urls': stale_urls}).encode('utf-8')
                    del_req = urllib.request.Request(
                        'https://blob.vercel-storage.com/delete',
                        data=del_body,
                        headers={
                            'Authorization': f'Bearer {blob_token}',
                            'x-api-version': '12',
                            'Content-Type': 'application/json',
                        },
                        method='POST',
                    )
                    urllib.request.urlopen(del_req, timeout=2.5).close()
        except Exception:
            pass
    return ok


def vercel_blob_get_latest_encrypted(blob_token, secret, prefix):
    """Fetch & decrypt the most recently uploaded blob matching `prefix`."""
    if not blob_token or not secret:
        return None
    clean_prefix = prefix.lstrip('/')
    list_url = f"https://blob.vercel-storage.com?prefix={urllib.parse.quote(clean_prefix)}&limit=20"
    list_req = urllib.request.Request(
        list_url,
        headers={'Authorization': f'Bearer {blob_token}', 'x-api-version': '12'},
        method='GET',
    )
    try:
        with urllib.request.urlopen(list_req, timeout=3.5) as lresp:
            listing = json.loads(lresp.read().decode('utf-8'))
        blobs = sorted(
            listing.get('blobs', []),
            key=lambda b: str(b.get('uploadedAt', '')),
            reverse=True,
        )
        if not blobs:
            return None
        target_url = blobs[0].get('downloadUrl') or blobs[0].get('url')
        if not target_url:
            return None
        dl_req = urllib.request.Request(
            target_url,
            headers={'Authorization': f'Bearer {blob_token}', 'x-api-version': '12'},
            method='GET',
        )
        with urllib.request.urlopen(dl_req, timeout=3.5) as dresp:
            raw = dresp.read()
        return decrypt_json_blob(secret, raw)
    except (urllib.error.URLError, ValueError, OSError):
        return None


# --- Upstash Redis REST Helpers (Optional) ---

def upstash_get_json(rest_url, rest_token, key):
    if not rest_url or not rest_token:
        return None
    url = f"{rest_url.rstrip('/')}/get/{key}"
    req = urllib.request.Request(url, headers={'Authorization': f'Bearer {rest_token}'}, method='GET')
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
    if not rest_url or not rest_token:
        return False
    url = f"{rest_url.rstrip('/')}/set/{key}"
    serialized = json.dumps(data, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(
        url,
        data=serialized,
        headers={'Authorization': f'Bearer {rest_token}', 'Content-Type': 'application/json'},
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
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                return 200 <= resp.status < 300
        except (urllib.error.URLError, OSError):
            return False

    if async_mode:
        t = threading.Thread(target=_send, daemon=True)
        t.start()
        return True
    return _send()
