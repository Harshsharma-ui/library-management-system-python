"""
Monthly Budget and Savings Advisor - Vercel Serverless Function Entrypoint
Routes all HTTP requests to Flask using VercelPathFixer for ?__vercel_path=$1 rewrites.
"""

import os
import sys
from urllib.parse import parse_qs, urlencode
from werkzeug.middleware.proxy_fix import ProxyFix

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from run import app


class VercelPathFixer:
    """WSGI middleware normalizing rewritten URLs from vercel.json (?__vercel_path=$1)."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        qs = environ.get('QUERY_STRING', '')
        params = parse_qs(qs, keep_blank_values=True)

        if '__vercel_path' in params:
            raw_path = params.pop('__vercel_path')[0]
            clean_pairs = []
            for k, vs in params.items():
                for v in vs:
                    clean_pairs.append((k, v))
            environ['QUERY_STRING'] = urlencode(clean_pairs)
            environ['PATH_INFO'] = '/' + raw_path.lstrip('/')
            environ['SCRIPT_NAME'] = ''
        else:
            path_info = environ.get('PATH_INFO', '')
            for prefix in ['/api/index.py', '/api/index']:
                if path_info == prefix or path_info == prefix + '/':
                    path_info = '/'
                    break
                elif path_info.startswith(prefix + '/'):
                    path_info = path_info[len(prefix):]
                    break
            environ['PATH_INFO'] = path_info or '/'
            environ['SCRIPT_NAME'] = ''

        clean_qs = environ.get('QUERY_STRING', '')
        raw_uri = environ['PATH_INFO'] + (('?' + clean_qs) if clean_qs else '')
        environ['RAW_URI'] = raw_uri
        environ['REQUEST_URI'] = raw_uri

        return self.wsgi_app(environ, start_response)


app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
app.wsgi_app = VercelPathFixer(app.wsgi_app)
