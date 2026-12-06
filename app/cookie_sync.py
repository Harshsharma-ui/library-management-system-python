"""
Monthly Budget and Savings Advisor - Signed Cookie State Sync
Ensures File I/O workspaces and registered accounts stay consistent across
stateless serverless instances (e.g. Vercel /tmp containers) using HMAC-signed,
zlib-compressed HTTP-only cookies.
"""

import base64
import hashlib
import json
import zlib
from flask import g, request, session, current_app
from itsdangerous import BadSignature, URLSafeSerializer


CHUNK_SIZE = 3500
MAX_CHUNKS = 12


def _serializer(secret_key, salt):
    return URLSafeSerializer(secret_key, salt=salt)


def encode_signed_chunks(secret_key, salt, payload, prefix):
    """Compress, sign, and split payload into HTTP cookie-safe chunks."""
    raw_json = json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
    compressed = zlib.compress(raw_json, level=9)
    b64 = base64.urlsafe_b64encode(compressed).decode('ascii')
    signed = _serializer(secret_key, salt).dumps(b64)
    chunks = [signed[i:i + CHUNK_SIZE] for i in range(0, len(signed), CHUNK_SIZE)]
    if len(chunks) > MAX_CHUNKS:
        return []
    return [(f'{prefix}{idx}', chunk) for idx, chunk in enumerate(chunks)]


def decode_signed_chunks(secret_key, salt, cookies, prefix):
    """Reassemble, verify HMAC signature, and decompress payload from cookies."""
    parts = []
    for idx in range(MAX_CHUNKS):
        val = cookies.get(f'{prefix}{idx}')
        if not val:
            break
        parts.append(val)
    if not parts:
        return None

    joined = ''.join(parts)
    try:
        b64 = _serializer(secret_key, salt).loads(joined)
        compressed = base64.urlsafe_b64decode(b64.encode('ascii'))
        raw_json = zlib.decompress(compressed).decode('utf-8')
        return json.loads(raw_json)
    except (BadSignature, ValueError, TypeError, zlib.error):
        return None


def workspace_cookie_prefix(workspace_id):
    """Compute stable cookie prefix for a workspace ID."""
    if workspace_id == 'demo':
        return 'ba_wd_'
    digest = hashlib.sha256(str(workspace_id).encode('utf-8')).hexdigest()[:8]
    return f'ba_wu_{digest}_'


def register_cookie_sync(app):
    """Attach before/after request hooks for stateless persistence & cache safety."""

    @app.before_request
    def _hydrate_from_signed_cookies():
        if request.endpoint == 'static':
            return
        if not current_app.config.get('USE_COOKIE_SYNC'):
            return

        secret = current_app.config['SECRET_KEY']
        store = current_app.finance_store

        accounts_payload = decode_signed_chunks(secret, 'ba-accounts', request.cookies, 'ba_acc_')
        if isinstance(accounts_payload, dict):
            store.merge_users_snapshot(accounts_payload)

        ws_id = session.get('workspace_id')
        if ws_id:
            prefix = workspace_cookie_prefix(ws_id)
            ws_payload = decode_signed_chunks(secret, 'ba-workspace', request.cookies, prefix)
            if isinstance(ws_payload, dict) and ws_payload.get('id') == ws_id:
                store.import_workspace_snapshot(ws_id, ws_payload.get('data'))

    @app.after_request
    def _sync_to_signed_cookies_and_headers(response):
        if request.endpoint == 'static':
            return response

        # Prevent browser or edge CDN from serving stale HTML/JSON across updates
        content_type = response.headers.get('Content-Type', '')
        if 'text/html' in content_type or 'application/json' in content_type:
            response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
            response.headers['Pragma'] = 'no-cache'

        if not current_app.config.get('USE_COOKIE_SYNC'):
            return response

        secret = current_app.config['SECRET_KEY']
        store = current_app.finance_store
        secure = bool(current_app.config.get('SESSION_COOKIE_SECURE', False))
        cookie_opts = {
            'httponly': True,
            'samesite': 'Lax',
            'secure': secure,
            'max_age': 60 * 60 * 24 * 30,
            'path': '/',
        }

        if getattr(g, 'sync_accounts', False):
            acc_chunks = encode_signed_chunks(secret, 'ba-accounts', store.export_users_snapshot(), 'ba_acc_')
            for name, val in acc_chunks:
                response.set_cookie(name, val, **cookie_opts)
            for idx in range(len(acc_chunks), MAX_CHUNKS):
                old_name = f'ba_acc_{idx}'
                if old_name in request.cookies:
                    response.delete_cookie(old_name, path='/')

        ws_id = session.get('workspace_id')
        should_sync_ws = getattr(g, 'sync_workspace', False) or (request.method == 'POST' and bool(ws_id))
        if should_sync_ws and ws_id:
            prefix = workspace_cookie_prefix(ws_id)
            payload = {'id': ws_id, 'data': store.export_workspace_snapshot(ws_id)}
            ws_chunks = encode_signed_chunks(secret, 'ba-workspace', payload, prefix)
            for name, val in ws_chunks:
                response.set_cookie(name, val, **cookie_opts)
            for idx in range(len(ws_chunks), MAX_CHUNKS):
                old_name = f'{prefix}{idx}'
                if old_name in request.cookies:
                    response.delete_cookie(old_name, path='/')

        return response
