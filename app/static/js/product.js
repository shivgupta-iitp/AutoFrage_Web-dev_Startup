/**
 * Product Detail Page interactions: variant switching, gallery zoom, cart/buy-now,
 * PIN code serviceability check, and read-only customer review rendering.
 */
import { apiFetch, escapeHtml, formatInr } from './api.js';
import { addToCart, openDrawer, showToast } from './ui.js';

document.addEventListener('DOMContentLoaded', () => {
    const root = document.getElementById('pdp-root');
    if (!root) return;

    const mainImage = document.getElementById('pdp-main-image');
    const zoomModal = document.getElementById('image-zoom-modal');
    const zoomImg = document.getElementById('zoom-modal-img');
    const priceEl = document.getElementById('pdp-price');
    const stickyPriceEl = document.getElementById('pdp-sticky-price');
    const compareEl = document.getElementById('pdp-compare-price');
    const stockEl = document.getElementById('pdp-stock-status');
    const skuEl = document.getElementById('pdp-sku');
    const qtyInput = document.getElementById('pdp-qty-input');
    const addBtn = document.getElementById('pdp-add-to-cart');
    const buyBtn = document.getElementById('pdp-buy-now');
    const stickyBtn = document.getElementById('pdp-sticky-add');

    let selectedVariant = null;
    const activeChip = root.querySelector('.variant-chip.active') || root.querySelector('.variant-chip');

    function applyVariant(chip) {
        if (!chip) return;
        root.querySelectorAll('.variant-chip').forEach((c) => c.classList.remove('active'));
        chip.classList.add('active');
        const stock = Number(chip.dataset.stock || 0);
        const price = Number(chip.dataset.price || 0);
        const compare = chip.dataset.compare ? Number(chip.dataset.compare) : null;
        selectedVariant = {
            id: chip.dataset.variantId,
            label: chip.dataset.label,
            price,
            stock,
        };

        if (priceEl) priceEl.textContent = formatInr(price);
        if (stickyPriceEl) stickyPriceEl.textContent = formatInr(price);
        if (skuEl) skuEl.textContent = chip.dataset.sku ? `SKU ${chip.dataset.sku}` : '';
        if (compareEl) {
            if (compare && compare > price) {
                const pct = Math.round(((compare - price) / compare) * 100);
                compareEl.textContent = `${formatInr(compare)} (${pct}% off)`;
                compareEl.style.display = 'inline';
            } else {
                compareEl.style.display = 'none';
            }
        }
        if (stockEl) {
            if (stock <= 0) {
                stockEl.textContent = 'Out of stock';
                stockEl.className = 'stock-badge out';
            } else if (stock <= 5) {
                stockEl.textContent = `Only ${stock} left in stock`;
                stockEl.className = 'stock-badge low';
            } else {
                stockEl.textContent = `In stock (${stock} available)`;
                stockEl.className = 'stock-badge in';
            }
        }
        [addBtn, buyBtn, stickyBtn].forEach((b) => {
            if (b) b.disabled = stock <= 0;
        });
    }

    if (activeChip) applyVariant(activeChip);

    root.querySelectorAll('.variant-chip').forEach((chip) => {
        chip.addEventListener('click', () => applyVariant(chip));
    });

    // Gallery thumbnails & zoom
    root.querySelectorAll('[data-gallery-thumb]').forEach((thumb) => {
        thumb.addEventListener('click', () => {
            root.querySelectorAll('[data-gallery-thumb]').forEach((t) => t.classList.remove('active'));
            thumb.classList.add('active');
            if (mainImage) mainImage.src = thumb.dataset.src;
        });
    });

    if (mainImage && zoomModal && zoomImg) {
        const openZoomModal = () => {
            zoomImg.src = mainImage.src;
            openDrawer('image-zoom-modal');
        };
        mainImage.addEventListener('click', openZoomModal);
        mainImage.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                openZoomModal();
            }
        });
    }

    // Quantity controls
    const decBtn = document.getElementById('pdp-qty-dec');
    const incBtn = document.getElementById('pdp-qty-inc');
    if (decBtn && qtyInput) {
        decBtn.addEventListener('click', () => {
            qtyInput.value = String(Math.max(1, Number(qtyInput.value || 1) - 1));
        });
    }
    if (incBtn && qtyInput) {
        incBtn.addEventListener('click', () => {
            const maxAllowed = selectedVariant ? Math.min(20, selectedVariant.stock || 1) : 20;
            qtyInput.value = String(Math.min(maxAllowed, Number(qtyInput.value || 1) + 1));
        });
    }

    async function handleAdd(redirectToCheckout = false) {
        if (!selectedVariant) {
            showToast('Please select a fragrance size.', 'error');
            return;
        }
        const qty = Math.max(1, Number(qtyInput?.value || 1));
        try {
            await addToCart(selectedVariant.id, qty, !redirectToCheckout);
            if (redirectToCheckout) window.location.href = '/checkout';
        } catch (err) {
            showToast(err.message, 'error');
        }
    }

    if (addBtn) addBtn.addEventListener('click', () => handleAdd(false));
    if (stickyBtn) stickyBtn.addEventListener('click', () => handleAdd(false));
    if (buyBtn) buyBtn.addEventListener('click', () => handleAdd(true));

    // PIN Code Checker
    const pinForm = document.getElementById('pincode-check-form');
    const pinResult = document.getElementById('pincode-check-result');
    if (pinForm && pinResult) {
        pinForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const pin = pinForm.querySelector('input[name="pincode"]')?.value.trim() || '';
            if (!/^[1-9]\d{5}$/.test(pin)) {
                pinResult.innerHTML = '<div class="pin-err">Please enter a valid 6-digit Indian PIN code.</div>';
                return;
            }
            try {
                const res = await apiFetch(`/api/v1/pincodes/${encodeURIComponent(pin)}/check`);
                const d = res.data;
                pinResult.innerHTML = `
                    <div class="pin-ok">
                        <strong>PIN ${escapeHtml(d.pincode)}:</strong> ${escapeHtml(d.delivery_estimate)}.
                        <br><small>${escapeHtml(d.note)}</small>
                    </div>
                `;
            } catch (err) {
                pinResult.innerHTML = `<div class="pin-err">${escapeHtml(err.message)}</div>`;
            }
        });
    }

    // Track recently viewed (pruning any unpublished/deleted items)
    (async () => {
        try {
            const id = root.dataset.productId;
            const slug = root.dataset.productSlug;
            const name = root.dataset.productName;
            const image = root.dataset.productImage;
            const price = root.dataset.productPrice;
            if (!slug || !name) return;

            const key = 'af_recently_viewed';
            let list = JSON.parse(localStorage.getItem(key) || '[]').filter((i) => i.slug !== slug && (!id || i.id !== id));
            list.unshift({ id, slug, name, image, price });
            list = list.slice(0, 4);

            const othersRaw = list.slice(1);
            const recentHost = document.getElementById('recently-viewed-grid');
            if (othersRaw.length) {
                const ids = othersRaw.map((i) => i.id).filter(Boolean);
                let validOthers = othersRaw;
                if (ids.length) {
                    const res = await apiFetch(`/api/v1/products?ids=${encodeURIComponent(ids.join(','))}&per_page=48`);
                    if (res && Array.isArray(res.data)) {
                        const validIds = new Set(res.data.map((p) => String(p.id)));
                        const validSlugs = new Set(res.data.map((p) => p.slug));
                        validOthers = othersRaw.filter((item) => (item.id ? validIds.has(String(item.id)) : validSlugs.has(item.slug)));
                    }
                }
                localStorage.setItem(key, JSON.stringify([list[0], ...validOthers]));
                if (recentHost && validOthers.length) {
                    document.getElementById('recently-viewed-section').style.display = 'block';
                    recentHost.innerHTML = validOthers.map((item) => `
                        <a href="/product/${encodeURIComponent(item.slug || '')}" class="product-card">
                            <div class="product-image"><img src="${escapeHtml(item.image)}" alt="${escapeHtml(item.name)}" loading="lazy"></div>
                            <div class="product-info">
                                <h3>${escapeHtml(item.name)}</h3>
                                <div class="product-price">${formatInr(item.price)}</div>
                            </div>
                        </a>
                    `).join('');
                }
            } else {
                localStorage.setItem(key, JSON.stringify(list));
            }
        } catch {
            // Ignore storage or network errors
        }
    })();

    // Customer review submission
    const toggleRevBtn = document.getElementById('pdp-toggle-review-form');
    const revForm = document.getElementById('pdp-review-form');
    const revFeedback = document.getElementById('pdp-review-feedback');
    if (toggleRevBtn && revForm) {
        toggleRevBtn.addEventListener('click', () => {
            const isHidden = revForm.hasAttribute('hidden');
            if (isHidden) {
                revForm.removeAttribute('hidden');
                toggleRevBtn.setAttribute('aria-expanded', 'true');
            } else {
                revForm.setAttribute('hidden', '');
                toggleRevBtn.setAttribute('aria-expanded', 'false');
            }
        });
        revForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const productId = root.dataset.productId;
            if (!productId) return;
            const submitBtn = revForm.querySelector('button[type="submit"]');
            if (submitBtn) submitBtn.disabled = true;
            if (revFeedback) revFeedback.hidden = true;
            const fd = new FormData(revForm);
            try {
                const res = await apiFetch(`/api/v1/products/${encodeURIComponent(productId)}/reviews`, {
                    method: 'POST',
                    body: JSON.stringify({
                        reviewer_name: fd.get('reviewer_name'),
                        reviewer_email: fd.get('reviewer_email'),
                        rating: Number(fd.get('rating')),
                        order_number: fd.get('order_number'),
                        title: fd.get('title'),
                        body: fd.get('body'),
                    }),
                });
                revForm.reset();
                if (revFeedback) {
                    revFeedback.textContent = res.message || 'Thank you! Your review has been submitted for moderation.';
                    revFeedback.className = 'pin-ok';
                    revFeedback.hidden = false;
                }
                showToast(res.message || 'Review submitted for moderation', 'success');
            } catch (err) {
                if (revFeedback) {
                    revFeedback.textContent = err.message;
                    revFeedback.className = 'pin-err';
                    revFeedback.hidden = false;
                }
                showToast(err.message, 'error');
            } finally {
                if (submitBtn) submitBtn.disabled = false;
            }
        });
    }
});
