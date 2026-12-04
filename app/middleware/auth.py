"""Guest session, CSRF, and standalone Admin RBAC middleware (no customer login required)."""

from functools import wraps
import logging
import secrets
from flask import current_app, g, redirect, request, session, url_for
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from app.extensions import get_supabase_admin
from app.utils.responses import ForbiddenError, UnauthorizedError

logger = logging.getLogger('autofrag.auth')


def _get_serializer():
    return URLSafeTimedSerializer(current_app.config['SECRET_KEY'], salt='autofrag-guest-cart')


def generate_guest_cart_token():
    """Create a cryptographically signed guest cart identifier."""
    raw_id = secrets.token_urlsafe(24)
    return raw_id, _get_serializer().dumps(raw_id)


def read_guest_cart_token():
    """Extract and verify the guest cart ID from the HTTP-only cookie."""
    cookie_name = current_app.config.get('GUEST_CART_COOKIE_NAME', 'af_cart_sid')
    signed = request.cookies.get(cookie_name)
    if not signed:
        return None
    max_age = current_app.config.get('GUEST_CART_COOKIE_MAX_AGE', 60 * 60 * 24 * 30)
    try:
        return _get_serializer().loads(signed, max_age=max_age)
    except (BadSignature, SignatureExpired):
        return None


def load_current_user():
    """Populate g.current_user, g.is_admin, and g.admin_role from admin session or test fixtures."""
    g.current_user = None
    g.is_admin = False
    g.admin_role = None

    if session.get('admin_authenticated'):
        email = session.get('admin_email') or current_app.config.get('ADMIN_LOGIN_EMAIL', 'admin@autofrag.example')
        g.current_user = {
            'id': None,
            'email': email,
            'full_name': 'Store Admin',
            'phone': '',
        }
        g.is_admin = True
        g.admin_role = session.get('admin_role', 'super_admin')
        return

    # Support explicit test session injection in automated tests
    if current_app.config.get('TESTING') and session.get('test_user'):
        user_info = session.get('test_user')
        g.current_user = {
            'id': user_info.get('id'),
            'email': user_info.get('email', ''),
            'full_name': user_info.get('full_name', ''),
            'phone': user_info.get('phone', ''),
        }
        if session.get('test_admin_role'):
            g.is_admin = True
            g.admin_role = session.get('test_admin_role')
            return
        try:
            sb = get_supabase_admin()
            role_res = sb.table('admin_roles').select('role').eq('user_id', user_info.get('id')).limit(1).execute()
            if role_res.data:
                g.is_admin = True
                g.admin_role = role_res.data[0]['role']
        except Exception:
            pass


def admin_required(roles=None):
    """Require an authenticated admin session."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not getattr(g, 'current_user', None):
                if request.path.startswith('/api/'):
                    raise UnauthorizedError('Admin authentication required.')
                next_target = request.full_path.rstrip('?')
                return redirect(url_for('admin.admin_login_page', next=next_target))
            if not getattr(g, 'is_admin', False):
                raise ForbiddenError('Administrator privileges are required.')
            if roles and getattr(g, 'admin_role', None) not in roles:
                raise ForbiddenError('Your admin role lacks permission for this action.')
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def csrf_protect(fn):
    """Verify CSRF token for browser cookie/session-authenticated state-changing requests."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if current_app.config.get('WTF_CSRF_ENABLED', True) is False:
            return fn(*args, **kwargs)
        expected = session.get('_csrf_token')
        provided = (
            request.headers.get('X-CSRF-Token')
            or request.form.get('csrf_token')
            or (request.get_json(silent=True) or {}).get('csrf_token')
        )
        if not expected or not provided or not secrets.compare_digest(str(expected), str(provided)):
            raise ForbiddenError('Invalid or missing security token. Please refresh and try again.')
        return fn(*args, **kwargs)

    return wrapper
