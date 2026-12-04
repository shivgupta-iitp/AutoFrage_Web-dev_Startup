"""Structured logging configuration for AUTOFRAG."""

from datetime import datetime, timezone
import json
import logging
import os
import sys
from flask import g, has_request_context, request


class RequestContextFilter(logging.Filter):
    """Attach request ID, method, and path to log records without leaking secrets."""

    def filter(self, record):
        if has_request_context():
            record.request_id = getattr(g, 'request_id', '-')
            record.method = request.method
            record.path = request.path
        else:
            record.request_id = '-'
            record.method = '-'
            record.path = '-'
        return True


class JsonFormatter(logging.Formatter):
    """Format log records as single-line JSON for production log aggregators."""

    def format(self, record):
        payload = {
            'ts': datetime.now(timezone.utc).isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'request_id': getattr(record, 'request_id', '-'),
            'method': getattr(record, 'method', '-'),
            'path': getattr(record, 'path', '-'),
            'message': record.getMessage(),
        }
        if record.exc_info:
            payload['exception'] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(app):
    """Configure structured stream logging on the Flask app."""
    level = logging.DEBUG if app.config.get('DEBUG') else logging.INFO
    log_format = (os.environ.get('LOG_FORMAT') or '').strip().lower()
    use_json = log_format == 'json' or (
        not log_format and not app.config.get('DEBUG') and not app.config.get('TESTING')
    )
    if use_json:
        formatter = JsonFormatter()
    else:
        formatter = logging.Formatter(
            '%(asctime)s | %(levelname)s | %(name)s | req=%(request_id)s | %(method)s %(path)s | %(message)s'
        )

    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    handler.setFormatter(formatter)
    handler.addFilter(RequestContextFilter())

    root_logger = logging.getLogger('autofrag')
    root_logger.handlers.clear()
    root_logger.setLevel(level)
    root_logger.addHandler(handler)
    root_logger.propagate = False

    app.logger.handlers.clear()
    app.logger.setLevel(level)
    app.logger.addHandler(handler)
    app.logger.propagate = False
