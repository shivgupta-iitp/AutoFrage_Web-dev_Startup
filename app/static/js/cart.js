import { apiFetch, formatInr } from './api.js';
import { renderCartDrawer, showToast } from './ui.js';

function updateCartPageSummary(summary) {
    renderCartDrawer(summary);
    const rows = document.getElementById('cart-summary-rows');
    const errEl = document.getElementById('cart-coupon-error');
    const clearBtn = document.getElementById('cart-coupon-clear');
    const shipNoteEl = document.getElementById('cart-ship-note');
    if (errEl) {
        if (summary.coupon_error) {
            errEl.textContent = summary.coupon_error;
            errEl.hidden = false;
        } else {
            errEl.textContent = '';
            errEl.hidden = true;
        }
    }
    if (clearBtn) {
        if (summary.applied_coupon?.code) {
            clearBtn.textContent = `Remove coupon (${summary.applied_coupon.code})`;
            clearBtn.hidden = false;
        } else {
            clearBtn.hidden = true;
        }
    }
    if (shipNoteEl) {
        const freeShipRemaining = Number(summary.amount_for_free_shipping || 0);
        shipNoteEl.textContent = freeShipRemaining > 0
            ? `Add ${formatInr(freeShipRemaining)} more for complimentary shipping`
            : 'Complimentary shipping unlocked';
    }
    if (!rows) return;
    const shipLabel = Number(summary.shipping_fee || 0) === 0 ? 'Complimentary' : formatInr(summary.shipping_fee);
    const gstLabel = `${summary.gst_inclusive ? 'Included GST' : 'Estimated GST'} (${summary.gst_rate_percent}%)`;
    rows.innerHTML = `
        <div><span>Subtotal</span><strong>${formatInr(summary.subtotal)}</strong></div>
        ${Number(summary.discount_total || 0) > 0 ? `<div class="discount"><span>Coupon Discount</span><strong>-${formatInr(summary.discount_total)}</strong></div>` : ''}
        <div><span>Estimated Shipping</span><strong>${shipLabel}</strong></div>
        <div><span>${gstLabel}</span><strong>${formatInr(summary.tax_total)}</strong></div>
        <div class="total-row"><span>Total</span><strong>${formatInr(summary.grand_total)}</strong></div>
    `;
}

function syncCartLinesFromSummary(root, summary) {
    if (!root || !summary) return;
    const items = summary.items || [];
    if (!items.length) {
        window.location.reload();
        return;
    }
    const byId = new Map(items.map((i) => [String(i.variant_id), i]));
    root.querySelectorAll('.cart-line-card').forEach((card) => {
        const vid = card.getAttribute('data-variant-id');
        const updatedItem = byId.get(String(vid));
        if (!updatedItem) {
            card.remove();
            return;
        }
        const qtySpan = card.querySelector('.qty-stepper span');
        const decBtn = card.querySelector('.qty-stepper button:first-child');
        const incBtn = card.querySelector('.qty-stepper button:last-child');
        const lineTotalEl = card.querySelector('.cart-line-controls > strong');
        if (qtySpan) qtySpan.textContent = String(updatedItem.quantity);
        if (decBtn) decBtn.setAttribute('data-next', String(updatedItem.quantity - 1));
        if (incBtn) incBtn.setAttribute('data-next', String(updatedItem.quantity + 1));
        if (lineTotalEl) lineTotalEl.textContent = formatInr(updatedItem.line_total);
        const infoEl = card.querySelector('.cart-line-info');
        let stockWarn = infoEl?.querySelector('.pin-err');
        if (updatedItem.available_stock < updatedItem.quantity) {
            if (!stockWarn && infoEl) {
                stockWarn = document.createElement('p');
                stockWarn.className = 'pin-err';
                infoEl.appendChild(stockWarn);
            }
            if (stockWarn) stockWarn.textContent = `Only ${updatedItem.available_stock} available in stock.`;
        } else if (stockWarn) {
            stockWarn.remove();
        }
    });
}

document.addEventListener('DOMContentLoaded', () => {
    const root = document.getElementById('cart-page-root');
    if (!root) return;

    let isPageSync = false;
    document.addEventListener('autofrag:cart-updated', (ev) => {
        if (isPageSync || !ev.detail) return;
        syncCartLinesFromSummary(root, ev.detail);
        isPageSync = true;
        try {
            updateCartPageSummary(ev.detail);
        } finally {
            isPageSync = false;
        }
    });

    root.addEventListener('click', async (e) => {
        const qtyBtn = e.target.closest('[data-page-qty]');
        const remBtn = e.target.closest('[data-page-remove]');
        const actionBtn = qtyBtn || remBtn;
        if (!actionBtn || actionBtn.disabled) return;
        actionBtn.disabled = true;
        try {
            if (qtyBtn) {
                const vid = qtyBtn.getAttribute('data-page-qty');
                const nextQty = Number(qtyBtn.getAttribute('data-next'));
                const res = await apiFetch(`/api/v1/cart/items/${vid}`, {
                    method: 'PATCH',
                    body: JSON.stringify({ quantity: nextQty }),
                });
                if (!res.data?.items?.length || nextQty <= 0) {
                    window.location.reload();
                    return;
                }
                syncCartLinesFromSummary(root, res.data);
                isPageSync = true;
                try {
                    updateCartPageSummary(res.data);
                } finally {
                    isPageSync = false;
                }
            } else if (remBtn) {
                const vid = remBtn.getAttribute('data-page-remove');
                const res = await apiFetch(`/api/v1/cart/items/${vid}`, { method: 'DELETE' });
                if (!res.data?.items?.length) {
                    window.location.reload();
                    return;
                }
                root.querySelector(`.cart-line-card[data-variant-id="${CSS.escape(vid)}"]`)?.remove();
                isPageSync = true;
                try {
                    updateCartPageSummary(res.data);
                } finally {
                    isPageSync = false;
                }
            }
        } catch (err) {
            showToast(err.message, 'error');
        } finally {
            if (document.contains(actionBtn)) actionBtn.disabled = false;
        }
    });

    const couponForm = document.getElementById('cart-coupon-form');
    const clearCouponBtn = document.getElementById('cart-coupon-clear');
    const couponSubmitBtn = couponForm?.querySelector('button[type="submit"]');
    async function submitCouponCode(code) {
        const errEl = document.getElementById('cart-coupon-error');
        if (errEl) {
            errEl.textContent = '';
            errEl.hidden = true;
        }
        if (couponSubmitBtn) couponSubmitBtn.disabled = true;
        if (clearCouponBtn) clearCouponBtn.disabled = true;
        try {
            const res = await apiFetch('/api/v1/cart/coupon', {
                method: 'POST',
                body: JSON.stringify({ code }),
            });
            isPageSync = true;
            try {
                updateCartPageSummary(res.data);
            } finally {
                isPageSync = false;
            }
            showToast(res.message || 'Coupon updated.', 'success');
        } catch (err) {
            if (errEl) {
                errEl.textContent = err.message;
                errEl.hidden = false;
            }
            showToast(err.message, 'error');
        } finally {
            if (couponSubmitBtn) couponSubmitBtn.disabled = false;
            if (clearCouponBtn) clearCouponBtn.disabled = false;
        }
    }
    if (couponForm) {
        couponForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const code = couponForm.querySelector('input[name="code"]')?.value || '';
            await submitCouponCode(code);
        });
    }
    if (clearCouponBtn && couponForm) {
        clearCouponBtn.addEventListener('click', async () => {
            const input = couponForm.querySelector('input[name="code"]');
            if (input) input.value = '';
            await submitCouponCode('');
        });
    }
});
