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

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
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
