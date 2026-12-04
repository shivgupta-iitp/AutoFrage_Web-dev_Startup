import { apiFetch } from './api.js';
import { showToast } from './ui.js';

document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('checkout-form');
    if (!form) return;

    const idempotencyKey = (crypto?.randomUUID ? crypto.randomUUID() : `af_${Date.now()}_${Math.random()}`);

    // Apply coupon from checkout
    const couponForm = document.getElementById('checkout-coupon-form');
    if (couponForm) {
        couponForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const code = couponForm.querySelector('input[name="code"]')?.value || '';
            try {
                await apiFetch('/api/v1/coupons/validate', {
                    method: 'POST',
                    body: JSON.stringify({ code }),
                });
                window.location.reload();
            } catch (err) {
                showToast(err.message, 'error');
            }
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
