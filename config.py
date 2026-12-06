"""
Monthly Budget and Savings Advisor - Configuration Module
Manages environment configuration and File I/O paths for local & Vercel serverless runs.
"""

import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, '.env'))


class Config:
    """Base configuration for Monthly Budget and Savings Advisor."""
    SECRET_KEY = os.getenv('SECRET_KEY', 'budget-advisor-dev-secret-key')
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = bool(os.getenv('VERCEL'))
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)
    SHORT_SESSION_HOURS = int(os.getenv('SHORT_SESSION_HOURS', 4))

    MAX_LOGIN_ATTEMPTS = int(os.getenv('MAX_LOGIN_ATTEMPTS', 5))
    LOCKOUT_DURATION_MINUTES = int(os.getenv('LOCKOUT_DURATION_MINUTES', 15))
    USE_COOKIE_SYNC = bool(os.getenv('VERCEL'))

    # Interconnected Admin App & Optional Cloud KV Persistence
    ADMIN_SYNC_URL = os.getenv('ADMIN_SYNC_URL', '').strip().rstrip('/')
    SYNC_SHARED_SECRET = os.getenv('SYNC_SHARED_SECRET', 'budget-admin-sync-secret')
    UPSTASH_REDIS_REST_URL = os.getenv('UPSTASH_REDIS_REST_URL', '').strip().rstrip('/')
    UPSTASH_REDIS_REST_TOKEN = os.getenv('UPSTASH_REDIS_REST_TOKEN', '').strip()
    BLOB_READ_WRITE_TOKEN = os.getenv('BLOB_READ_WRITE_TOKEN', '').strip()
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', '').strip()

    SAMPLE_DATA_PATH = os.path.join(BASE_DIR, 'data', 'sample_data.json')

    # On Vercel serverless, /tmp is the writable filesystem for File I/O
    if os.getenv('VERCEL'):
        DATA_FILE_PATH = os.getenv('DATA_FILE_PATH', '/tmp/finance_data.json')
    else:
        DATA_FILE_PATH = os.getenv('DATA_FILE_PATH', os.path.join(BASE_DIR, 'data', 'finance_data.json'))

    CURRENCY_SYMBOL = '₹'


class DevelopmentConfig(Config):
    """Local development settings."""
    DEBUG = True


class TestingConfig(Config):
    """Isolated testing settings using temporary JSON persistence."""
    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = False
    SESSION_COOKIE_SECURE = False
    USE_COOKIE_SYNC = False
    ADMIN_SYNC_URL = ''
    UPSTASH_REDIS_REST_URL = ''
    UPSTASH_REDIS_REST_TOKEN = ''
    BLOB_READ_WRITE_TOKEN = ''
    GEMINI_API_KEY = ''


class ProductionConfig(Config):
    """Production / Vercel serverless settings."""
    DEBUG = False
    TESTING = False


config_map = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
