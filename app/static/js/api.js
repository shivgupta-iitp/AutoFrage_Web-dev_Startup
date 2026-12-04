/**
 * Shared API client and INR currency formatting helpers for AUTOFRAG.
 */

export function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
}

export function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, (ch) => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;',
    }[ch]));
}

export function formatInr(amount) {
    const num = Number(amount || 0);
    return new Intl.NumberFormat('en-IN', {
        style: 'currency',
        currency: 'INR',
        maximumFractionDigits: num % 1 === 0 ? 0 : 2,
    }).format(num);
}

export async function apiFetch(url, options = {}) {
    const method = (options.method || 'GET').toUpperCase();
    const headers = new Headers(options.headers || {});
    headers.set('Accept', 'application/json');

    if (!(options.body instanceof FormData) && options.body !== undefined && !headers.has('Content-Type')) {
        headers.set('Content-Type', 'application/json');
    }
    if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
        const csrf = getCsrfToken();
        if (csrf) headers.set('X-CSRF-Token', csrf);
    }

    const response = await fetch(url, {
        ...options,
        method,
        headers,
        credentials: 'same-origin',
    });

    const payload = await response.json().catch(() => ({ ok: false, error: { message: 'Unexpected server response.' } }));
    if (!response.ok || payload.ok === false) {
        const err = new Error(payload?.error?.message || `Request failed (${response.status})`);
        err.status = response.status;
        err.details = payload?.error?.details;
        throw err;
    }
    return payload;
}
