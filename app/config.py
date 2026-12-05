"""Environment-based configuration classes for the AUTOFRAG Flask application."""

from datetime import timedelta
import os
from dotenv import load_dotenv

load_dotenv()

_INSECURE_DEFAULTS = {'', 'dev', 'change_this_secret', 'replace_with_a_long_random_secret_key'}
_INSECURE_ADMIN_PASSWORDS = {
    '',
    'replace_with_a_strong_admin_password',
    'admin',
    'admin123',
    'password',
    'password123',
    '12345678',
    'changeme',
}


def _parse_bool(value, default=False):
    if value is None:
        return default
    return str(value).strip().lower() in {'1', 'true', 'yes', 'on'}


def _parse_float(value, field_name=None, default=None):
    # Support both config defaults and optional coercion
    try:
        return float(value)
    except (TypeError, ValueError):
        return field_name if default is None else default


def _parse_int(value, default):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _parse_list(value, default=None):
    if not value:
        return default or []
    return [item.strip() for item in str(value).split(',') if item.strip()]


class Config:
    """Base configuration shared across all environments."""

    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev')
    APP_BASE_URL = os.environ.get('APP_BASE_URL', 'http://127.0.0.1:5051').rstrip('/')

    # Supabase (supports both modern publishable/secret keys + JWKS and legacy anon/service_role keys)
    SUPABASE_URL = os.environ.get('SUPABASE_URL', '').rstrip('/')
    SUPABASE_PUBLISHABLE_KEY = (
        os.environ.get('SUPABASE_PUBLISHABLE_KEY')
        or os.environ.get('SUPABASE_ANON_KEY', '')
    )
    SUPABASE_SECRET_KEY = (
        os.environ.get('SUPABASE_SECRET_KEY')
        or os.environ.get('SUPABASE_SERVICE_ROLE_KEY', '')
    )
    SUPABASE_ANON_KEY = SUPABASE_PUBLISHABLE_KEY
    SUPABASE_SERVICE_ROLE_KEY = SUPABASE_SECRET_KEY
    SUPABASE_JWKS_URL = os.environ.get('SUPABASE_JWKS_URL') or (
        f'{SUPABASE_URL}/auth/v1/.well-known/jwks.json' if SUPABASE_URL else ''
    )
    SUPABASE_JWT_SECRET = os.environ.get('SUPABASE_JWT_SECRET', '')

    # Direct PostgreSQL & Automated Migrations
    DATABASE_MIGRATION = _parse_bool(os.environ.get('DATABASE_MIGRATION'), False)
    DATABASE_URL = os.environ.get('DATABASE_URL', '')
    MIGRATIONS_DIR = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', 'migrations')
    )

    # Razorpay
    RAZORPAY_KEY_ID = os.environ.get('RAZORPAY_KEY_ID', '')
    RAZORPAY_KEY_SECRET = os.environ.get('RAZORPAY_KEY_SECRET', '')
    RAZORPAY_WEBHOOK_SECRET = os.environ.get('RAZORPAY_WEBHOOK_SECRET', '')

    # Security & Cookies
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = False
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB request/upload limit
    TRUSTED_PROXY_COUNT = _parse_int(os.environ.get('TRUSTED_PROXY_COUNT'), 1)
    ALLOW_INDEXING = _parse_bool(os.environ.get('ALLOW_INDEXING'), False)
    CORS_ORIGINS = _parse_list(
        os.environ.get('CORS_ORIGINS'),
        ['http://127.0.0.1:5051', 'http://localhost:5051'],
    )
    GUEST_CART_COOKIE_NAME = 'af_cart_sid'
    GUEST_CART_COOKIE_MAX_AGE = 60 * 60 * 24 * 30  # 30 days

    # Commerce Defaults
    DEFAULT_GST_RATE = _parse_float(os.environ.get('DEFAULT_GST_RATE'), 0.18)
    DEFAULT_SHIPPING_FEE = _parse_float(os.environ.get('DEFAULT_SHIPPING_FEE'), 99.0)
    FREE_SHIPPING_THRESHOLD = _parse_float(os.environ.get('FREE_SHIPPING_THRESHOLD'), 1999.0)
    COD_ENABLED = _parse_bool(os.environ.get('COD_ENABLED'), False)
    COD_MAX_ORDER_AMOUNT = _parse_float(os.environ.get('COD_MAX_ORDER_AMOUNT'), 5000.0)

    # Standalone Admin Console Credentials (no Supabase Auth dependency)
    ADMIN_LOGIN_EMAIL = (
        os.environ.get('ADMIN_LOGIN_EMAIL')
        or os.environ.get('ADMIN_BOOTSTRAP_EMAIL')
        or 'admin@autofrag.example'
    ).strip().lower()
    ADMIN_LOGIN_PASSWORD = os.environ.get('ADMIN_LOGIN_PASSWORD', '')


class DevelopmentConfig(Config):
    """Local development configuration."""

    DEBUG = True
    TESTING = False


class TestingConfig(Config):
    """Automated test configuration."""

    DEBUG = False
    TESTING = True
    SECRET_KEY = 'test-secret-key-for-automated-suite'
    WTF_CSRF_ENABLED = False


class ProductionConfig(Config):
    """Hardened production configuration."""

    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True

    @classmethod
    def validate(cls):
        """Ensure mandatory production secrets are configured safely."""
        secret = os.environ.get('SECRET_KEY', '')
        if secret in _INSECURE_DEFAULTS or len(secret) < 24:
            raise RuntimeError(
                'Production requires a strong SECRET_KEY environment variable (at least 24 chars).'
            )
        if not os.environ.get('SUPABASE_URL') or not (
            os.environ.get('SUPABASE_SECRET_KEY') or os.environ.get('SUPABASE_SERVICE_ROLE_KEY')
        ):
            raise RuntimeError(
                'Production requires SUPABASE_URL and SUPABASE_SECRET_KEY (or SUPABASE_SERVICE_ROLE_KEY).'
            )
        admin_pw = os.environ.get('ADMIN_LOGIN_PASSWORD', '')
        if admin_pw.strip().lower() in _INSECURE_ADMIN_PASSWORDS or len(admin_pw) < 12:
            raise RuntimeError(
                'Production requires a strong ADMIN_LOGIN_PASSWORD (at least 12 chars, non-placeholder) for /admin access.'
            )
        app_base_url = os.environ.get('APP_BASE_URL', '').strip()
        if not app_base_url.startswith('https://'):
            raise RuntimeError(
                'Production requires APP_BASE_URL to use https://.'
            )
        cors_origins = _parse_list(os.environ.get('CORS_ORIGINS'), [])
        if not cors_origins or all('localhost' in o or '127.0.0.1' in o for o in cors_origins):
            raise RuntimeError(
                'Production requires CORS_ORIGINS to include your non-localhost production origin(s).'
            )


config_dict = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
}
