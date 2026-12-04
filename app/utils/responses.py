"""Consistent JSON API response builders and domain exception types."""

from flask import jsonify


class AppError(Exception):
    """Base application exception with safe HTTP status and user-facing message."""

    def __init__(self, message, status_code=400, code='bad_request', details=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details


class ValidationError(AppError):
    """Raised when request input fails validation."""

    def __init__(self, message='Validation failed', details=None):
        super().__init__(message, status_code=422, code='validation_error', details=details)


class UnauthorizedError(AppError):
    """Raised when authentication is required or invalid."""

    def __init__(self, message='Authentication required'):
        super().__init__(message, status_code=401, code='unauthorized')


class ForbiddenError(AppError):
    """Raised when the authenticated user lacks permission."""

    def __init__(self, message='You do not have permission to perform this action'):
        super().__init__(message, status_code=403, code='forbidden')


class NotFoundError(AppError):
    """Raised when a requested resource does not exist."""

    def __init__(self, message='Resource not found'):
        super().__init__(message, status_code=404, code='not_found')


class ConflictError(AppError):
    """Raised on stock conflicts, duplicate submissions, or state mismatches."""

    def __init__(self, message='Conflict with current resource state', details=None):
        super().__init__(message, status_code=409, code='conflict', details=details)


def api_ok(data=None, message=None, status_code=200, meta=None):
    """Return a consistent success JSON response."""
    payload = {'ok': True, 'data': data if data is not None else {}}
    if message:
        payload['message'] = message
    if meta is not None:
        payload['meta'] = meta
    return jsonify(payload), status_code


def api_error(message, status_code=400, code='error', details=None):
    """Return a consistent error JSON response."""
    err = {'code': code, 'message': message}
    if details is not None:
        err['details'] = details
    return jsonify({'ok': False, 'error': err}), status_code
