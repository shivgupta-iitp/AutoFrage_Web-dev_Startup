"""External service client initialization (Supabase DB/Storage & Razorpay)."""

import logging
import os

try:
    from supabase import create_client
except ImportError:  # pragma: no cover - guarded for environments without supabase installed
    create_client = None

try:
    import razorpay as razorpay_sdk
except ImportError:  # pragma: no cover
    razorpay_sdk = None

logger = logging.getLogger('autofrag.extensions')

supabase = None
supabase_admin = None
supabase_anon = None
razorpay_client = None


def _create_supabase_client(url, *candidate_keys):
    """Create a Supabase client using the first valid key accepted by the installed SDK."""
    last_err = None
    for key in candidate_keys:
        if not key or key.startswith('your_'):
            continue
        try:
            return create_client(url, key)
        except Exception as exc:  # fallback e.g. older supabase-py rejecting sb_secret_ keys
            last_err = exc
    if last_err is not None:
        logger.warning('Failed to initialize Supabase client with configured keys: %s', last_err)
    return None


def init_extensions(app):
    """Initialize Supabase (admin & anon) and Razorpay clients from app config."""
    global supabase, supabase_admin, supabase_anon, razorpay_client

    url = (app.config.get('SUPABASE_URL') or os.environ.get('SUPABASE_URL', '')).rstrip('/')
    admin_keys = [
        app.config.get('SUPABASE_SECRET_KEY'),
        app.config.get('SUPABASE_SERVICE_ROLE_KEY'),
        os.environ.get('SUPABASE_SECRET_KEY'),
        os.environ.get('SUPABASE_SERVICE_ROLE_KEY'),
    ]
    anon_keys = [
        app.config.get('SUPABASE_PUBLISHABLE_KEY'),
        app.config.get('SUPABASE_ANON_KEY'),
        os.environ.get('SUPABASE_PUBLISHABLE_KEY'),
        os.environ.get('SUPABASE_ANON_KEY'),
    ]

    supabase_admin = None
    supabase_anon = None
    supabase = None

    if create_client is None:
        logger.warning('supabase package is not installed; database clients remain uninitialized.')
    elif url:
        supabase_admin = _create_supabase_client(url, *admin_keys)
        supabase = supabase_admin
        if supabase_admin is None:
            logger.warning('SUPABASE_SERVICE_ROLE_KEY / SUPABASE_SECRET_KEY is missing or invalid.')

        supabase_anon = _create_supabase_client(url, *anon_keys)
        if supabase_anon is None:
            logger.warning('SUPABASE_ANON_KEY / SUPABASE_PUBLISHABLE_KEY is missing or invalid.')
    else:
        logger.warning('SUPABASE_URL is not configured.')

    app.extensions['supabase_admin'] = supabase_admin
    app.extensions['supabase_anon'] = supabase_anon

    rzp_id = app.config.get('RAZORPAY_KEY_ID') or os.environ.get('RAZORPAY_KEY_ID')
    rzp_secret = app.config.get('RAZORPAY_KEY_SECRET') or os.environ.get('RAZORPAY_KEY_SECRET')
    razorpay_client = None
    if razorpay_sdk is not None and rzp_id and rzp_secret and not rzp_secret.startswith('your_'):
        razorpay_client = razorpay_sdk.Client(auth=(rzp_id, rzp_secret))
    app.extensions['razorpay_client'] = razorpay_client


def get_supabase_admin():
    """Return the server-only privileged Supabase client or raise a clear error."""
    from flask import current_app

    client = current_app.extensions.get('supabase_admin') or supabase_admin
    if client is None:
        raise RuntimeError(
            'Supabase admin client is not configured. Check SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY.'
        )
    return client


def get_supabase_anon():
    """Return the public/anon Supabase client or raise a clear error."""
    from flask import current_app

    client = current_app.extensions.get('supabase_anon') or supabase_anon
    if client is None:
        raise RuntimeError(
            'Supabase anon client is not configured. Check SUPABASE_URL and SUPABASE_ANON_KEY.'
        )
    return client


def get_razorpay_client():
    """Return the configured Razorpay client, or None if test/live keys are not set."""
    from flask import current_app

    return current_app.extensions.get('razorpay_client') or razorpay_client
