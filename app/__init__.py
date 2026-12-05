"""Flask application factory for AUTOFRAG."""

from datetime import datetime, timezone
import os
import secrets
import uuid
from flask import Flask, g, render_template, request, session
from werkzeug.middleware.proxy_fix import ProxyFix
from app.config import config_dict
from app.extensions import init_extensions
from app.middleware.auth import load_current_user, read_guest_cart_token
from app.services.cart_service import get_cart_summary
from app.services.content_service import get_public_site_settings
from app.utils.formatting import format_inr
from app.utils.logging_config import configure_logging
from app.utils.responses import AppError, api_error


def _is_api_request():
    return request.path.startswith('/api/') or request.accept_mimetypes.best == 'application/json'


def create_app(config_name=None, config_overrides=None):
    """Create and configure the AUTOFRAG Flask application."""
    if config_name is None:
        config_name = os.environ.get('APP_ENV') or os.environ.get('FLASK_ENV', 'development')
    if config_name not in config_dict:
        config_name = 'development'

    app = Flask(__name__, template_folder='templates', static_folder='static')
    config_cls = config_dict[config_name]
    app.config.from_object(config_cls)
    if config_overrides:
        app.config.update(config_overrides)

    if config_name == 'production' and hasattr(config_cls, 'validate') and not config_overrides:
        config_cls.validate()

    proxy_count = int(app.config.get('TRUSTED_PROXY_COUNT', 0) or 0)
    if config_name == 'production' and proxy_count > 0:
        app.wsgi_app = ProxyFix(
            app.wsgi_app,
            x_for=proxy_count,
            x_proto=proxy_count,
            x_host=proxy_count,
            x_prefix=proxy_count,
        )

    configure_logging(app)
    init_extensions(app)

    from app.services.migration_service import (
        get_migration_status,
        run_migrations,
        run_pending_migrations_if_enabled,
    )

    run_pending_migrations_if_enabled(app)

    @app.cli.command('db-migrate')
    def db_migrate_cmd():
        """Apply pending SQL migrations in migrations/ to PostgreSQL."""
        summary = run_migrations(app.config.get('DATABASE_URL', ''), app.config.get('MIGRATIONS_DIR'))
        print(f"Applied: {summary['applied'] or 'none'} | Skipped: {summary['skipped'] or 'none'}")

    @app.cli.command('db-status')
    def db_status_cmd():
        """Show applied and pending SQL migrations."""
        rows = get_migration_status(app.config.get('DATABASE_URL', ''), app.config.get('MIGRATIONS_DIR'))
        for r in rows:
            print(f"[{'APPLIED' if r['applied'] else 'PENDING'}] {r['filename']} ({r['applied_at'] or '-'})")

    @app.url_defaults
    def _add_static_cache_buster(endpoint, values):
        if endpoint == 'static' and 'filename' in values and 'v' not in values:
            filename = str(values['filename'] or '')
            if filename.endswith(('.css', '.js')) and app.static_folder:
                file_path = os.path.join(app.static_folder, filename)
                if os.path.isfile(file_path):
                    values['v'] = int(os.path.getmtime(file_path))

    @app.before_request
    def _attach_request_context():
        g.request_id = request.headers.get('X-Request-ID') or uuid.uuid4().hex[:12]
        if '_csrf_token' not in session:
            session['_csrf_token'] = secrets.token_urlsafe(32)

        if request.path.startswith('/static/'):
            g.current_user = None
            g.is_admin = False
            g.cart_count = 0
            g.site_settings = {}
            return

        load_current_user()
        if not request.path.startswith('/api/') and request.path not in {'/health', '/health/ready', '/robots.txt', '/sitemap.xml'}:
            g.site_settings = get_public_site_settings()
            try:
                from app.services.catalog_service import list_filter_facets
                g.nav_collections = list_filter_facets().get('collections', [])[:6]
            except Exception:
                g.nav_collections = []
            guest_token = read_guest_cart_token()
            if guest_token:
                g.cart_count = get_cart_summary(user_id=None, guest_token=guest_token).get('item_count', 0)
            else:
                g.cart_count = 0
        else:
            g.site_settings = {}
            g.nav_collections = []
            g.cart_count = 0

    @app.after_request
    def _apply_security_and_cors_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response.headers['Permissions-Policy'] = 'geolocation=(), microphone=(), camera=()'
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' https://checkout.razorpay.com; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com data:; "
            "img-src 'self' data: https://*.supabase.co https://checkout.razorpay.com; "
            "connect-src 'self' https://api.razorpay.com https://checkout.razorpay.com https://lumberjack.razorpay.com https://*.supabase.co; "
            "frame-src 'self' https://api.razorpay.com https://checkout.razorpay.com; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "form-action 'self';"
        )
        response.headers['X-Request-ID'] = getattr(g, 'request_id', '-')
        if request.is_secure or (not app.debug and not app.testing):
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        if request.path.startswith('/static/'):
            response.headers['Cache-Control'] = 'public, max-age=3600'
        elif request.path.startswith('/admin') or request.path.startswith('/api/v1/admin'):
            response.headers['Cache-Control'] = 'no-store'

        if request.path.startswith('/api/'):
            origin = request.headers.get('Origin')
            allowed = app.config.get('CORS_ORIGINS', [])
            if origin and origin in allowed:
                response.headers['Access-Control-Allow-Origin'] = origin
                response.headers['Vary'] = 'Origin'
                response.headers['Access-Control-Allow-Credentials'] = 'true'
                response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-CSRF-Token'
                response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, PATCH, DELETE, OPTIONS'
        return response

    @app.context_processor
    def _inject_template_globals():
        return {
            'format_inr': format_inr,
            'now_year': datetime.now(timezone.utc).year,
            'csrf_token': session.get('_csrf_token', ''),
            'current_user': getattr(g, 'current_user', None),
            'is_admin': getattr(g, 'is_admin', False),
            'cart_count': getattr(g, 'cart_count', 0),
            'site_settings': getattr(g, 'site_settings', {}),
            'nav_collections': getattr(g, 'nav_collections', []),
            'allow_indexing': app.config.get('ALLOW_INDEXING', False),
        }

    app.jinja_env.filters['inr'] = format_inr

    # Centralized Error Handlers
    @app.errorhandler(AppError)
    def handle_app_error(err):
        if _is_api_request():
            return api_error(err.message, status_code=err.status_code, code=err.code, details=err.details)
        return render_template(
            'errors/error.html',
            status_code=err.status_code,
            title=err.code.replace('_', ' ').title(),
            message=err.message,
        ), err.status_code

    @app.errorhandler(404)
    def handle_not_found(_err):
        if _is_api_request():
            return api_error('The requested resource could not be found.', status_code=404, code='not_found')
        return render_template(
            'errors/error.html',
            status_code=404,
            title='Page Not Found',
            message='The fragrance or page you are looking for could not be found.',
        ), 404

    @app.errorhandler(413)
    def handle_payload_too_large(_err):
        if _is_api_request():
            return api_error('Uploaded file or payload exceeds the 5 MB limit.', status_code=413, code='payload_too_large')
        return render_template(
            'errors/error.html',
            status_code=413,
            title='Payload Too Large',
            message='The uploaded file exceeds the 5 MB maximum size limit.',
        ), 413

    @app.errorhandler(500)
    def handle_internal_error(err):
        app.logger.exception('Unhandled server error: %s', err)
        if _is_api_request():
            return api_error('An unexpected error occurred. Please try again.', status_code=500, code='internal_error')
        return render_template(
            'errors/error.html',
            status_code=500,
            title='Something Went Wrong',
            message='We encountered an unexpected error. Please try again shortly.',
        ), 500

    @app.errorhandler(Exception)
    def handle_unexpected_api_exception(err):
        if isinstance(err, AppError):
            return handle_app_error(err)
        from werkzeug.exceptions import HTTPException
        if isinstance(err, HTTPException):
            if _is_api_request():
                return api_error(err.description or err.name, status_code=err.code or 500, code=err.name.lower().replace(' ', '_'))
            return err
        pg_code = getattr(err, 'code', None) or (err.args[0].get('code') if err.args and isinstance(err.args[0], dict) else None)
        if pg_code == '22P02':
            status = 404 if request.method in {'GET', 'DELETE'} else 422
            code = 'not_found' if status == 404 else 'validation_error'
            msg = 'The requested resource could not be found.' if status == 404 else 'Invalid identifier format.'
            if _is_api_request():
                return api_error(msg, status_code=status, code=code)
            return render_template('errors/error.html', status_code=status, title='Not Found' if status == 404 else 'Invalid Request', message=msg), status
        if pg_code == '23505':
            msg = 'A record with this unique value already exists.'
            if _is_api_request():
                return api_error(msg, status_code=409, code='conflict')
            return render_template('errors/error.html', status_code=409, title='Conflict', message=msg), 409
        if pg_code in {'23503', '22007', '22008'}:
            msg = 'Invalid reference or date/time value supplied.'
            if _is_api_request():
                return api_error(msg, status_code=422, code='validation_error')
            return render_template('errors/error.html', status_code=422, title='Validation Error', message=msg), 422
        app.logger.exception('Unhandled exception: %s', err)
        if _is_api_request():
            return api_error('An unexpected server error occurred. Please try again.', status_code=500, code='internal_error')
        if app.debug:
            raise err
        return render_template(
            'errors/error.html',
            status_code=500,
            title='Something Went Wrong',
            message='We encountered an unexpected error. Please try again shortly.',
        ), 500

    # Register Blueprints (direct guest storefront + standalone admin)
    from app.blueprints.store.routes import store_bp
    from app.blueprints.products.routes import products_bp
    from app.blueprints.reviews.routes import reviews_bp
    from app.blueprints.cart.routes import cart_bp
    from app.blueprints.coupons.routes import coupons_bp
    from app.blueprints.checkout.routes import checkout_bp
    from app.blueprints.payments.routes import payments_bp
    from app.blueprints.content.routes import content_bp
    from app.blueprints.admin.routes import admin_bp

    for bp in (
        store_bp,
        products_bp,
        reviews_bp,
        cart_bp,
        coupons_bp,
        checkout_bp,
        payments_bp,
        content_bp,
        admin_bp,
    ):
        app.register_blueprint(bp)

    @app.get('/health')
    def health_check():
        return {'ok': True, 'status': 'healthy'}, 200

    @app.get('/health/ready')
    def readiness_check():
        try:
            from app.extensions import get_supabase_admin
            sb = get_supabase_admin()
            sb.table('categories').select('id').limit(1).execute()
            return {'ok': True, 'status': 'ready', 'database': 'connected'}, 200
        except Exception as exc:
            app.logger.warning('Readiness check failed: %s', exc)
            return {'ok': False, 'status': 'degraded', 'database': 'unavailable'}, 503

    return app
