/**
 * Global UI interactions: toasts, mobile drawer, search modal, cart drawer, newsletter, wishlist.
 */
import { apiFetch, escapeHtml, formatInr } from './api.js';

export function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    if (!container) return;
    while (container.children.length >= 3) {
        container.removeChild(container.firstElementChild);
    }
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    toast.setAttribute('role', 'status');
    toast.textContent = message;
    container.appendChild(toast);
    requestAnimationFrame(() => toast.classList.add('visible'));
    setTimeout(() => {
        toast.classList.remove('visible');
        setTimeout(() => toast.remove(), 300);
    }, 3600);
}

function updateCartBadges(count) {
    document.querySelectorAll('[data-cart-count]').forEach((el) => {
        el.textContent = String(count ?? 0);
    });
}

export function renderCartDrawer(summary) {
    const body = document.getElementById('cart-drawer-body');
    const footer = document.getElementById('cart-drawer-footer');
    if (!body || !footer) return;

    updateCartBadges(summary?.item_count || 0);
    const items = summary?.items || [];

    if (!items.length) {
        body.innerHTML = `
            <div class="empty-state">
                <p>Your shopping bag is currently empty.</p>
                <a href="/shop" class="btn-secondary">Explore Fragrances</a>
            </div>
        `;
        footer.innerHTML = '';
        return;
    }

    body.innerHTML = items.map((item) => `
        <div class="drawer-cart-item" data-variant-id="${escapeHtml(item.variant_id)}">
            <img src="${escapeHtml(item.image_url)}" alt="${escapeHtml(item.product_name)}" class="drawer-item-img">
            <div class="drawer-item-info">
                <a href="/product/${encodeURIComponent(item.product_slug || '')}" class="drawer-item-title">${escapeHtml(item.product_name)}</a>
                <div class="drawer-item-meta">${escapeHtml(item.size_label)} &middot; ${formatInr(item.unit_price)}</div>
                <div class="drawer-item-controls">
                    <div class="qty-stepper small">
                        <button type="button" class="qty-btn" data-cart-dec="${escapeHtml(item.variant_id)}" data-qty="${item.quantity - 1}" aria-label="Decrease quantity">-</button>
                        <span>${item.quantity}</span>
                        <button type="button" class="qty-btn" data-cart-inc="${escapeHtml(item.variant_id)}" data-qty="${item.quantity + 1}" aria-label="Increase quantity">+</button>
                    </div>
                    <button type="button" class="link-btn" data-cart-remove="${escapeHtml(item.variant_id)}">Remove</button>
                </div>
            </div>
        </div>
    `).join('');

    const freeShipRemaining = Number(summary.amount_for_free_shipping || 0);
    const shipMsg = freeShipRemaining > 0
        ? `Add ${formatInr(freeShipRemaining)} more for complimentary shipping`
        : 'Complimentary shipping unlocked';

    footer.innerHTML = `
        <div class="drawer-ship-note">${shipMsg}</div>
        <div class="drawer-summary-row"><span>Subtotal</span><strong>${formatInr(summary.subtotal)}</strong></div>
        ${summary.discount_total > 0 ? `<div class="drawer-summary-row discount"><span>Discount</span><strong>-${formatInr(summary.discount_total)}</strong></div>` : ''}
        <div class="drawer-summary-row total"><span>Estimated Total</span><strong>${formatInr(summary.grand_total)}</strong></div>
        <div class="drawer-actions">
            <a href="/cart" class="btn-secondary">View Bag</a>
            <a href="/checkout" class="btn-primary">Checkout</a>
        </div>
    `;
    document.dispatchEvent(new CustomEvent('autofrag:cart-updated', { detail: summary }));
}

export async function refreshCartDrawer() {
    const body = document.getElementById('cart-drawer-body');
    if (body && !body.innerHTML.trim()) {
        body.innerHTML = '<div class="empty-state"><p>Loading your bag...</p></div>';
    }
    try {
        const res = await apiFetch('/api/v1/cart');
        renderCartDrawer(res.data);
        return res.data;
    } catch {
        return null;
    }
}

let lastFocusedTrigger = null;

export function openDrawer(id) {
    const el = document.getElementById(id);
    const backdrop = document.getElementById('drawer-backdrop');
    if (!el) return;
    const currentlyOpen = document.querySelectorAll('.drawer.open, .modal-overlay.open');
    if (!currentlyOpen.length) {
        lastFocusedTrigger = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    } else {
        currentlyOpen.forEach((openEl) => {
            if (openEl !== el) {
                openEl.classList.remove('open');
                openEl.setAttribute('aria-hidden', 'true');
            }
        });
    }
    el.classList.add('open');
    el.setAttribute('aria-hidden', 'false');
    document.querySelectorAll('[data-open-drawer]').forEach((trig) => {
        if (trig.hasAttribute('aria-expanded')) {
            trig.setAttribute('aria-expanded', trig.getAttribute('data-open-drawer') === id ? 'true' : 'false');
        }
    });
    if (backdrop) backdrop.classList.add('open');
    document.body.style.overflow = 'hidden';

    const focusTarget = id === 'search-modal'
        ? document.getElementById('global-search-input')
        : el.querySelector('input:not([type="hidden"]):not([disabled]), select:not([disabled]), textarea:not([disabled]), button:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])');
    if (focusTarget) {
        setTimeout(() => focusTarget.focus(), 60);
    } else {
        if (!el.hasAttribute('tabindex')) el.setAttribute('tabindex', '-1');
        setTimeout(() => el.focus(), 60);
    }
}

export function closeAllDrawers() {
    const hadOpen = document.querySelectorAll('.drawer.open, .modal-overlay.open').length > 0;
    document.querySelectorAll('.drawer.open, .modal-overlay.open').forEach((el) => {
        el.classList.remove('open');
        el.setAttribute('aria-hidden', 'true');
    });
    document.querySelectorAll('[data-open-drawer][aria-expanded]').forEach((trig) => {
        trig.setAttribute('aria-expanded', 'false');
    });
    const backdrop = document.getElementById('drawer-backdrop');
    if (backdrop) backdrop.classList.remove('open');
    document.body.style.overflow = '';
    if (hadOpen && lastFocusedTrigger && document.contains(lastFocusedTrigger)) {
        lastFocusedTrigger.focus();
    }
    lastFocusedTrigger = null;
}

export async function addToCart(variantId, quantity = 1, openCart = true) {
    const res = await apiFetch('/api/v1/cart/items', {
        method: 'POST',
        body: JSON.stringify({ variant_id: variantId, quantity }),
    });
    renderCartDrawer(res.data);
    showToast('Added to your shopping bag', 'success');
    if (openCart) openDrawer('cart-drawer');
    return res.data;
}

function getWishlistIds() {
    try {
        const list = JSON.parse(localStorage.getItem('af_wishlist') || '[]');
        return Array.isArray(list) ? list : [];
    } catch {
        return [];
    }
}

function syncWishlistButtons() {
    const saved = getWishlistIds();
    document.querySelectorAll('[data-wishlist-count]').forEach((el) => {
        el.textContent = String(saved.length);
    });
    document.querySelectorAll('[data-wishlist-toggle]').forEach((btn) => {
        const pid = btn.getAttribute('data-wishlist-toggle');
        const active = saved.includes(pid);
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
        if (btn.classList.contains('wishlist-fab') || btn.classList.contains('icon-square')) {
            btn.innerHTML = active ? '&#9829;' : '&#9825;';
            btn.setAttribute('aria-label', active ? 'Remove from saved fragrances' : 'Save to wishlist');
        }
    });
}

async function renderWishlistDrawer() {
    const body = document.getElementById('wishlist-drawer-body');
    if (!body) return;

    const savedIds = getWishlistIds();
    if (!savedIds.length) {
        body.innerHTML = `
            <div class="empty-state">
                <p>No fragrances saved yet.</p>
                <a href="/shop" class="btn-secondary">Explore Fragrances</a>
            </div>
        `;
        return;
    }

    body.innerHTML = '<p class="muted-note">Loading saved fragrances...</p>';
    try {
        const res = await apiFetch(`/api/v1/products?ids=${encodeURIComponent(savedIds.join(','))}&per_page=48`);
        const catalog = res.data || [];
        const savedProducts = catalog.filter((p) => savedIds.includes(String(p.id)));
        const validIds = savedProducts.map((p) => String(p.id));
        if (Array.isArray(res.data) && validIds.length !== savedIds.length) {
            localStorage.setItem('af_wishlist', JSON.stringify(validIds));
            syncWishlistButtons();
        }
        if (!savedProducts.length) {
            body.innerHTML = `
                <div class="empty-state">
                    <p>No fragrances saved yet.</p>
                    <a href="/shop" class="btn-secondary">Explore Fragrances</a>
                </div>
            `;
            return;
        }
        body.innerHTML = savedProducts.map((p) => {
            const firstVar = (p.variants || [])[0];
            return `
                <div class="drawer-cart-item">
                    <img src="${escapeHtml(p.image_url)}" alt="${escapeHtml(p.name)}" class="drawer-item-img">
                    <div class="drawer-item-info">
                        <a href="/product/${encodeURIComponent(p.slug || '')}" class="drawer-item-title">${escapeHtml(p.name)}</a>
                        <div class="drawer-item-meta">${escapeHtml(p.fragrance_family || p.concentration || '')} &middot; From ${formatInr(p.min_price)}</div>
                        <div class="drawer-item-controls">
                            ${firstVar && p.in_stock ? `<button type="button" class="btn-secondary xs" data-quick-add="${escapeHtml(firstVar.id)}">Add to Bag</button>` : ''}
                            <button type="button" class="link-btn" data-wishlist-toggle="${escapeHtml(p.id)}">Remove</button>
                        </div>
                    </div>
                </div>
            `;
        }).join('');
    } catch (err) {
        body.innerHTML = `<p class="muted-note">${escapeHtml(err.message)}</p>`;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    syncWishlistButtons();
    if (window.__autofragUiInitialized) return;
    window.__autofragUiInitialized = true;

    // Drawer triggers (fetch cart drawer contents on open rather than every page load)
    document.querySelectorAll('[data-open-drawer]').forEach((btn) => {
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            const target = btn.getAttribute('data-open-drawer');
            if (target === 'cart-drawer') refreshCartDrawer();
            if (target === 'wishlist-drawer') renderWishlistDrawer();
            openDrawer(target);
        });
    });

    document.querySelectorAll('[data-close-drawer]').forEach((btn) => {
        btn.addEventListener('click', closeAllDrawers);
    });

    const backdrop = document.getElementById('drawer-backdrop');
    if (backdrop) backdrop.addEventListener('click', closeAllDrawers);

    document.querySelectorAll('.modal-overlay').forEach((overlay) => {
        overlay.addEventListener('click', (e) => {
            if (e.target === overlay) closeAllDrawers();
        });
    });

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            closeAllDrawers();
            return;
        }
        if (e.key === 'Tab') {
            const activeContainer = document.querySelector('.modal-overlay.open, .drawer.open');
            if (!activeContainer) return;
            const focusables = Array.from(
                activeContainer.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')
            ).filter((node) => node.offsetParent !== null);
            if (!focusables.length) return;
            const first = focusables[0];
            const last = focusables[focusables.length - 1];
            if (e.shiftKey && document.activeElement === first) {
                e.preventDefault();
                last.focus();
            } else if (!e.shiftKey && document.activeElement === last) {
                e.preventDefault();
                first.focus();
            }
        }
    });

    const dropdown = document.querySelector('.nav-item-dropdown');
    const dropdownTrigger = dropdown?.querySelector('.nav-dropdown-trigger');
    if (dropdown && dropdownTrigger) {
        dropdown.addEventListener('mouseenter', () => dropdownTrigger.setAttribute('aria-expanded', 'true'));
        dropdown.addEventListener('mouseleave', () => dropdownTrigger.setAttribute('aria-expanded', 'false'));
        dropdown.addEventListener('focusin', () => dropdownTrigger.setAttribute('aria-expanded', 'true'));
        dropdown.addEventListener('focusout', (e) => {
            if (!dropdown.contains(e.relatedTarget)) {
                dropdownTrigger.setAttribute('aria-expanded', 'false');
            }
        });
    }

    // Cart drawer quantity / remove delegation
    const cartBody = document.getElementById('cart-drawer-body');
    if (cartBody) {
        cartBody.addEventListener('click', async (e) => {
            const dec = e.target.closest('[data-cart-dec], [data-cart-inc]');
            const rem = e.target.closest('[data-cart-remove]');
            const actionBtn = dec || rem;
            if (!actionBtn || actionBtn.disabled) return;
            actionBtn.disabled = true;
            try {
                if (dec) {
                    const vid = dec.getAttribute('data-cart-dec') || dec.getAttribute('data-cart-inc');
                    const qty = Number(dec.getAttribute('data-qty'));
                    const res = await apiFetch(`/api/v1/cart/items/${vid}`, {
                        method: 'PATCH',
                        body: JSON.stringify({ quantity: qty }),
                    });
                    renderCartDrawer(res.data);
                } else if (rem) {
                    const vid = rem.getAttribute('data-cart-remove');
                    const res = await apiFetch(`/api/v1/cart/items/${vid}`, { method: 'DELETE' });
                    renderCartDrawer(res.data);
                }
            } catch (err) {
                showToast(err.message, 'error');
            } finally {
                if (document.contains(actionBtn)) actionBtn.disabled = false;
            }
        });
    }

    // Quick add buttons on product cards
    document.body.addEventListener('click', async (e) => {
        const quickBtn = e.target.closest('[data-quick-add]');
        if (quickBtn) {
            e.preventDefault();
            const vid = quickBtn.getAttribute('data-quick-add');
            quickBtn.disabled = true;
            try {
                await addToCart(vid, 1, true);
            } catch (err) {
                showToast(err.message, 'error');
            } finally {
                quickBtn.disabled = false;
            }
        }

        const wishBtn = e.target.closest('[data-wishlist-toggle]');
        if (wishBtn) {
            e.preventDefault();
            const pid = wishBtn.getAttribute('data-wishlist-toggle');
            try {
                const key = 'af_wishlist';
                const list = JSON.parse(localStorage.getItem(key) || '[]');
                const exists = list.includes(pid);
                const updated = exists ? list.filter((id) => id !== pid) : [...list, pid];
                localStorage.setItem(key, JSON.stringify(updated));
                syncWishlistButtons();
                const wishlistDrawer = document.getElementById('wishlist-drawer');
                if (wishlistDrawer && wishlistDrawer.classList.contains('open')) {
                    renderWishlistDrawer();
                }
                showToast(exists ? 'Removed from saved fragrances' : 'Saved to your favourites', 'success');
            } catch {
                showToast('Saved to your favourites', 'success');
            }
        }
    });

    // Live Search Modal
    const searchInput = document.getElementById('global-search-input');
    const searchResults = document.getElementById('global-search-results');
    let searchTimer = null;
    if (searchInput && searchResults) {
        const runLiveSearch = async () => {
            const q = searchInput.value.trim();
            if (q.length < 2) {
                searchResults.innerHTML = '<p class="muted-note">Type at least 2 characters to search fragrances or notes.</p>';
                return;
            }
            searchResults.innerHTML = '<p class="muted-note">Searching fragrances...</p>';
            try {
                const res = await apiFetch(`/api/v1/products?q=${encodeURIComponent(q)}&per_page=6`);
                const items = res.data || [];
                if (!items.length) {
                    searchResults.innerHTML = `<p class="muted-note">No fragrances matched "${escapeHtml(q)}".</p>`;
                    return;
                }
                searchResults.innerHTML = items.map((p) => `
                    <a href="/product/${encodeURIComponent(p.slug || '')}" class="search-result-row">
                        <img src="${escapeHtml(p.image_url)}" alt="${escapeHtml(p.name)}">
                        <div>
                            <strong>${escapeHtml(p.name)}</strong>
                            <span>${escapeHtml(p.fragrance_family)} &middot; From ${formatInr(p.min_price)}</span>
                        </div>
                    </a>
                `).join('');
            } catch (err) {
                searchResults.innerHTML = `<p class="muted-note">${escapeHtml(err.message)}</p>`;
            }
        };

        searchInput.addEventListener('input', () => {
            clearTimeout(searchTimer);
            searchTimer = setTimeout(runLiveSearch, 140);
        });
    }

    // Newsletter subscription forms
    document.querySelectorAll('[data-newsletter-form]').forEach((form) => {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            const emailInput = form.querySelector('input[type="email"]');
            const btn = form.querySelector('button[type="submit"]');
            if (!emailInput) return;
            btn.disabled = true;
            try {
                const res = await apiFetch('/api/v1/newsletter/subscribe', {
                    method: 'POST',
                    body: JSON.stringify({ email: emailInput.value, consent_source: form.dataset.source || 'footer' }),
                });
                showToast(res.message || 'Subscribed to AUTOFRAG dispatches.', 'success');
                form.reset();
            } catch (err) {
                showToast(err.message, 'error');
            } finally {
                btn.disabled = false;
            }
        });
    });

    // Restrained DPDP privacy/session notice acknowledgement
    const dpdpBanner = document.getElementById('dpdp-consent-banner');
    const dpdpBtn = document.getElementById('dpdp-consent-accept');
    if (dpdpBanner && dpdpBtn) {
        try {
            if (!localStorage.getItem('af_privacy_ack')) {
                dpdpBanner.hidden = false;
            }
            dpdpBtn.addEventListener('click', () => {
                localStorage.setItem('af_privacy_ack', '1');
                dpdpBanner.hidden = true;
            });
        } catch {
            // Ignore restricted storage environments
        }
    }
});
