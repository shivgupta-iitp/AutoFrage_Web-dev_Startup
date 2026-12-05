import { apiFetch, escapeHtml, formatInr } from './api.js';
import { renderCartDrawer, showToast } from './ui.js';

function makeIdempotencyKey() {
    return crypto?.randomUUID ? crypto.randomUUID() : `af_${Date.now()}_${Math.random()}`;
}

function updateCheckoutSummaryUI(summary) {
    if (!summary) return;
    renderCartDrawer(summary);

    const rowsEl = document.getElementById('checkout-summary-rows');
    if (rowsEl) {
        const shipLabel = Number(summary.shipping_fee || 0) === 0 ? 'Complimentary' : formatInr(summary.shipping_fee);
        const gstLabel = `${summary.gst_inclusive ? 'Included GST' : 'GST'} (${summary.gst_rate_percent}%)`;
        rowsEl.innerHTML = `
            <div><span>Subtotal</span><strong>${formatInr(summary.subtotal)}</strong></div>
            ${Number(summary.discount_total || 0) > 0 ? `<div class="discount"><span>Discount</span><strong>-${formatInr(summary.discount_total)}</strong></div>` : ''}
            <div><span>Shipping</span><strong>${shipLabel}</strong></div>
            <div><span>${escapeHtml(gstLabel)}</span><strong>${formatInr(summary.tax_total)}</strong></div>
            <div class="total-row"><span>Grand Total</span><strong>${formatInr(summary.grand_total)}</strong></div>
        `;
    }

    const clearBtn = document.getElementById('checkout-coupon-clear');
    if (clearBtn) {
        if (summary.applied_coupon?.code) {
            clearBtn.textContent = `Remove coupon (${summary.applied_coupon.code})`;
            clearBtn.hidden = false;
        } else {
            clearBtn.hidden = true;
        }
    }

    const codContainer = document.getElementById('checkout-cod-container');
    const rzpRadio = document.querySelector('input[name="payment_method"][value="razorpay"]');
    const rzpEnabled = Boolean(rzpRadio && !rzpRadio.disabled);
    if (codContainer) {
        if (summary.cod_eligible) {
            const shouldCheckCod = !rzpEnabled || Boolean(document.querySelector('input[name="payment_method"][value="cod"]:checked'));
            codContainer.innerHTML = `
                <label class="payment-option">
                    <input type="radio" name="payment_method" value="cod" ${shouldCheckCod ? 'checked' : ''}>
                    <div>
                        <strong>Cash on Delivery (COD)</strong>
                        <span>Available for eligible orders up to ${formatInr(summary.cod_max_amount)}</span>
                    </div>
                </label>
            `;
        } else {
            codContainer.innerHTML = `<p class="muted-note">Cash on Delivery is unavailable for orders above ${formatInr(summary.cod_max_amount)}.</p>`;
        }
    }

    const placeBtn = document.getElementById('place-order-btn');
    if (placeBtn) {
        const canPay = rzpEnabled || Boolean(summary.cod_eligible);
        placeBtn.disabled = !canPay;
        placeBtn.textContent = (!rzpEnabled && summary.cod_eligible)
            ? `Place COD Order (${formatInr(summary.grand_total)})`
            : `Pay & Place Order (${formatInr(summary.grand_total)})`;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('checkout-form');
    if (!form) return;

    let idempotencyKey = makeIdempotencyKey();
    form.addEventListener('change', () => {
        idempotencyKey = makeIdempotencyKey();
    });

    // Apply / clear coupon from checkout without reloading and wiping form inputs
    const couponForm = document.getElementById('checkout-coupon-form');
    const clearCouponBtn = document.getElementById('checkout-coupon-clear');
    const couponBtn = couponForm?.querySelector('button[type="submit"]');
    async function applyCheckoutCoupon(code) {
        if (couponBtn) couponBtn.disabled = true;
        if (clearCouponBtn) clearCouponBtn.disabled = true;
        try {
            const res = await apiFetch('/api/v1/cart/coupon', {
                method: 'POST',
                body: JSON.stringify({ code }),
            });
            idempotencyKey = makeIdempotencyKey();
            updateCheckoutSummaryUI(res.data);
            showToast(res.message || 'Coupon updated.', 'success');
        } catch (err) {
            showToast(err.message, 'error');
        } finally {
            if (couponBtn) couponBtn.disabled = false;
            if (clearCouponBtn) clearCouponBtn.disabled = false;
        }
    }
    if (couponForm) {
        couponForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const code = couponForm.querySelector('input[name="code"]')?.value || '';
            await applyCheckoutCoupon(code);
        });
    }
    if (clearCouponBtn && couponForm) {
        clearCouponBtn.addEventListener('click', async () => {
            const input = couponForm.querySelector('input[name="code"]');
            if (input) input.value = '';
            await applyCheckoutCoupon('');
        });
    }

    // Inline client-side validation for mobile and PIN
    const phoneInput = form.querySelector('input[name="phone"]');
    const pinInput = form.querySelector('input[name="pincode"]');
    const phoneErr = form.querySelector('[data-field-error="phone"]');
    const pinErr = form.querySelector('[data-field-error="pincode"]');

    function validatePhoneField() {
        if (!phoneInput) return true;
        const raw = phoneInput.value.trim();
        const digits = raw.replace(/\D/g, '').replace(/^91(?=\d{10}$)/, '');
        const msg = /^[6-9]\d{9}$/.test(digits) ? '' : 'Enter a valid 10-digit Indian mobile number.';
        phoneInput.setCustomValidity(msg);
        if (phoneErr) {
            phoneErr.textContent = msg;
            phoneErr.hidden = !msg || !raw;
        }
        return !msg;
    }

    function validatePinField() {
        if (!pinInput) return true;
        const raw = pinInput.value.trim();
        const msg = /^[1-9]\d{5}$/.test(raw) ? '' : 'Enter a valid 6-digit Indian PIN code.';
        pinInput.setCustomValidity(msg);
        if (pinErr) {
            pinErr.textContent = msg;
            pinErr.hidden = !msg || !raw;
        }
        return !msg;
    }

    if (phoneInput) {
        phoneInput.addEventListener('input', validatePhoneField);
        phoneInput.addEventListener('blur', validatePhoneField);
    }
    if (pinInput) {
        pinInput.addEventListener('input', validatePinField);
        pinInput.addEventListener('blur', validatePinField);
    }

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        validatePhoneField();
        validatePinField();
        if (!form.reportValidity()) return;
        const btn = document.getElementById('place-order-btn');
        btn.disabled = true;

        const selectedPm = form.querySelector('input[name="payment_method"]:checked');
        if (!selectedPm) {
            showToast('No payment method is currently available for this order.', 'error');
            btn.disabled = false;
            return;
        }

        const fd = new FormData(form);
        const payload = {
            full_name: fd.get('full_name'),
            email: fd.get('email'),
            phone: fd.get('phone'),
            pincode: fd.get('pincode'),
            address_line1: fd.get('address_line1'),
            address_line2: fd.get('address_line2'),
            city: fd.get('city'),
            state: fd.get('state'),
            order_notes: fd.get('order_notes'),
            payment_method: selectedPm.value,
            idempotency_key: idempotencyKey,
        };

        try {
            const res = await apiFetch('/api/v1/checkout/orders', {
                method: 'POST',
                body: JSON.stringify(payload),
            });
            const data = res.data;

            if (data.payment_method === 'cod') {
                window.location.href = `/order-confirmation/${encodeURIComponent(data.order_number)}?token=${encodeURIComponent(data.confirmation_token)}`;
                return;
            }

            if (typeof window.Razorpay === 'undefined') {
                throw new Error('Razorpay Checkout script failed to load. Please check your connection.');
            }

            const rzpCfg = data.razorpay;
            const rzp = new window.Razorpay({
                key: rzpCfg.key_id,
                amount: rzpCfg.amount_paise,
                currency: rzpCfg.currency,
                name: 'AUTOFRAG',
                description: `Order ${data.order_number}`,
                order_id: rzpCfg.order_id,
                prefill: rzpCfg.prefill,
                theme: { color: '#171715' },
                handler: async (response) => {
                    try {
                        await apiFetch('/api/v1/payments/razorpay/verify', {
                            method: 'POST',
                            body: JSON.stringify({
                                razorpay_order_id: response.razorpay_order_id,
                                razorpay_payment_id: response.razorpay_payment_id,
                                razorpay_signature: response.razorpay_signature,
                            }),
                        });
                        window.location.href = `/order-confirmation/${encodeURIComponent(data.order_number)}?token=${encodeURIComponent(data.confirmation_token)}`;
                    } catch (err) {
                        window.location.href = `/checkout/payment-failed?order_number=${encodeURIComponent(data.order_number)}&reason=${encodeURIComponent(err.message)}`;
                    }
                },
                modal: {
                    ondismiss: () => {
                        idempotencyKey = makeIdempotencyKey();
                        btn.disabled = false;
                        showToast('Payment window closed before completion.', 'info');
                    },
                },
            });

            rzp.on('payment.failed', (resp) => {
                const reason = resp?.error?.description || 'Payment failed at gateway.';
                window.location.href = `/checkout/payment-failed?order_number=${encodeURIComponent(data.order_number)}&reason=${encodeURIComponent(reason)}`;
            });
            rzp.open();
        } catch (err) {
            showToast(err.message, 'error');
            btn.disabled = false;
        }
    });
});
