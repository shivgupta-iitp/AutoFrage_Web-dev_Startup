import { apiFetch, formatInr } from './api.js';
import { closeAllDrawers, openDrawer, showToast } from './ui.js';

function esc(value) {
    return String(value ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

async function withSubmitLock(form, fn) {
    const btn = form.querySelector('button[type="submit"], input[type="submit"]');
    if (btn) {
        if (btn.disabled) return;
        btn.disabled = true;
    }
    try {
        await fn();
    } finally {
        if (btn && document.contains(btn)) btn.disabled = false;
    }
}

async function withButtonLock(btn, fn) {
    if (!btn || btn.disabled) return;
    btn.disabled = true;
    try {
        await fn();
    } finally {
        if (document.contains(btn)) btn.disabled = false;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    // Tab switching (preserve active tab across mutations/reloads via URL hash)
    function activateAdminTab(target, updateUrl = true) {
        if (!target) return;
        const btn = document.querySelector(`.admin-tabs .tab-btn[data-tab="${CSS.escape(target)}"]`);
        const panel = document.querySelector(`.admin-panel[data-panel="${CSS.escape(target)}"]`);
        if (!btn || !panel) return;
        document.querySelectorAll('.admin-tabs .tab-btn').forEach((b) => {
            b.classList.remove('active');
            b.setAttribute('aria-selected', 'false');
        });
        document.querySelectorAll('.admin-panel').forEach((p) => p.classList.remove('active'));
        btn.classList.add('active');
        btn.setAttribute('aria-selected', 'true');
        panel.classList.add('active');
        if (updateUrl) {
            const nextUrl = target === 'overview'
                ? `${window.location.pathname}${window.location.search}`
                : `${window.location.pathname}${window.location.search}#${target}`;
            history.replaceState(null, '', nextUrl);
        }
    }

    const initialTab = window.location.hash.replace(/^#/, '');
    if (initialTab) {
        activateAdminTab(initialTab, false);
    }

    document.querySelectorAll('.admin-tabs .tab-btn').forEach((btn) => {
        btn.addEventListener('click', () => {
            activateAdminTab(btn.dataset.tab, true);
        });
    });

    window.addEventListener('hashchange', () => {
        const nextTab = window.location.hash.replace(/^#/, '') || 'overview';
        activateAdminTab(nextTab, false);
    });

    // Create product
    const prodForm = document.getElementById('admin-create-product-form');
    if (prodForm) {
        prodForm.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(prodForm, async () => {
                const fd = new FormData(prodForm);
                try {
                    await apiFetch('/api/v1/admin/products', {
                        method: 'POST',
                        body: JSON.stringify({
                            name: fd.get('name'),
                            fragrance_family: fd.get('fragrance_family'),
                            gender: fd.get('gender'),
                            concentration: fd.get('concentration'),
                            intensity: fd.get('intensity'),
                            category_id: fd.get('category_id') || null,
                            collection_id: fd.get('collection_id') || null,
                            base_price: Number(fd.get('base_price')),
                            compare_at_price: fd.get('compare_at_price') ? Number(fd.get('compare_at_price')) : null,
                            size_ml: Number(fd.get('size_ml')),
                            sku: fd.get('sku'),
                            stock_quantity: Number(fd.get('stock_quantity')),
                            short_description: fd.get('short_description'),
                            description: fd.get('description'),
                            is_published: Boolean(fd.get('is_published')),
                            is_featured: Boolean(fd.get('is_featured')),
                            is_best_seller: Boolean(fd.get('is_best_seller')),
                            is_new_arrival: Boolean(fd.get('is_new_arrival')),
                        }),
                    });
                    showToast('Product created.', 'success');
                    window.location.reload();
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });
        });
    }

    // Open Edit Product modal
    const editProdForm = document.getElementById('admin-edit-product-form');
    document.querySelectorAll('[data-edit-product]').forEach((btn) => {
        btn.addEventListener('click', () => {
            if (!editProdForm) return;
            const p = JSON.parse(btn.dataset.editProduct || '{}');
            editProdForm.elements.product_id.value = p.id || '';
            const textFields = [
                'name', 'subtitle', 'fragrance_family', 'scent_profile', 'concentration',
                'gender', 'intensity', 'category_id', 'collection_id', 'base_price',
                'compare_at_price', 'longevity', 'projection', 'short_description',
                'description', 'fragrance_story', 'how_it_smells', 'who_might_enjoy',
                'how_to_apply', 'ingredients_warnings',
            ];
            textFields.forEach((field) => {
                if (editProdForm.elements[field]) {
                    editProdForm.elements[field].value = p[field] ?? '';
                }
            });
            ['is_published', 'is_featured', 'is_best_seller', 'is_new_arrival', 'is_perfume_of_month', 'is_discovery_set', 'is_gift_set'].forEach((flag) => {
                if (editProdForm.elements[flag]) {
                    editProdForm.elements[flag].checked = Boolean(p[flag]);
                }
            });
            openDrawer('admin-product-modal');
        });
    });

    if (editProdForm) {
        editProdForm.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(editProdForm, async () => {
                const fd = new FormData(editProdForm);
                const pid = fd.get('product_id');
                try {
                    await apiFetch(`/api/v1/admin/products/${pid}`, {
                        method: 'PATCH',
                        body: JSON.stringify({
                            name: fd.get('name'),
                            subtitle: fd.get('subtitle'),
                            fragrance_family: fd.get('fragrance_family'),
                            scent_profile: fd.get('scent_profile'),
                            concentration: fd.get('concentration'),
                            gender: fd.get('gender'),
                            intensity: fd.get('intensity'),
                            category_id: fd.get('category_id') || null,
                            collection_id: fd.get('collection_id') || null,
                            base_price: Number(fd.get('base_price')),
                            compare_at_price: fd.get('compare_at_price') ? Number(fd.get('compare_at_price')) : null,
                            longevity: fd.get('longevity'),
                            projection: fd.get('projection'),
                            short_description: fd.get('short_description'),
                            description: fd.get('description'),
                            fragrance_story: fd.get('fragrance_story'),
                            how_it_smells: fd.get('how_it_smells'),
                            who_might_enjoy: fd.get('who_might_enjoy'),
                            how_to_apply: fd.get('how_to_apply'),
                            ingredients_warnings: fd.get('ingredients_warnings'),
                            is_published: Boolean(fd.get('is_published')),
                            is_featured: Boolean(fd.get('is_featured')),
                            is_best_seller: Boolean(fd.get('is_best_seller')),
                            is_new_arrival: Boolean(fd.get('is_new_arrival')),
                            is_perfume_of_month: Boolean(fd.get('is_perfume_of_month')),
                            is_discovery_set: Boolean(fd.get('is_discovery_set')),
                            is_gift_set: Boolean(fd.get('is_gift_set')),
                        }),
                    });
                    showToast('Product details updated.', 'success');
                    closeAllDrawers();
                    window.location.reload();
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });
        });

        const archiveBtn = document.getElementById('admin-archive-product-btn');
        if (archiveBtn) {
            archiveBtn.addEventListener('click', () => withButtonLock(archiveBtn, async () => {
                const pid = editProdForm.elements.product_id.value;
                if (!pid) return;
                try {
                    await apiFetch(`/api/v1/admin/products/${pid}`, { method: 'DELETE' });
                    showToast('Product archived.', 'success');
                    closeAllDrawers();
                    window.location.reload();
                } catch (err) {
                    showToast(err.message, 'error');
                }
            }));
        }

        const deleteProdBtn = document.getElementById('admin-delete-product-btn');
        if (deleteProdBtn) {
            deleteProdBtn.addEventListener('click', () => withButtonLock(deleteProdBtn, async () => {
                const pid = editProdForm.elements.product_id.value;
                if (!pid) return;
                if (!window.confirm('Permanently delete this product and its variants? This cannot be undone.')) return;
                try {
                    await apiFetch(`/api/v1/admin/products/${pid}?permanent=1`, { method: 'DELETE' });
                    showToast('Product permanently deleted.', 'success');
                    closeAllDrawers();
                    window.location.reload();
                } catch (err) {
                    showToast(err.message, 'error');
                }
            }));
        }
    }

    // Product search & status filter
    const prodSearch = document.getElementById('admin-product-search');
    const prodStatusFilter = document.getElementById('admin-product-status-filter');
    const prodEmptyFilterRow = document.getElementById('admin-products-empty-filter');
    function filterProducts() {
        const q = (prodSearch?.value || '').trim().toLowerCase();
        const st = prodStatusFilter?.value || 'active';
        const rows = document.querySelectorAll('[data-product-row]');
        let visibleCount = 0;
        rows.forEach((row) => {
            const nameMatch = !q || (row.dataset.productName || '').includes(q);
            const rowStatus = row.dataset.productStatus || 'draft';
            const statusMatch = st === 'all'
                ? true
                : (st === 'active' ? rowStatus !== 'archived' : rowStatus === st);
            row.hidden = !(nameMatch && statusMatch);
            if (!row.hidden) visibleCount += 1;
        });
        if (prodEmptyFilterRow) {
            prodEmptyFilterRow.hidden = !(rows.length > 0 && visibleCount === 0);
        }
    }
    prodSearch?.addEventListener('input', filterProducts);
    prodStatusFilter?.addEventListener('change', filterProducts);
    if (prodEmptyFilterRow && document.querySelectorAll('[data-product-row]').length > 0) {
        filterProducts();
    }

    // Open Add Variant modal
    const variantForm = document.getElementById('admin-add-variant-form');
    document.querySelectorAll('[data-open-add-variant]').forEach((btn) => {
        btn.addEventListener('click', () => {
            if (!variantForm) return;
            variantForm.reset();
            variantForm.elements.product_id.value = btn.dataset.openAddVariant;
            const title = document.getElementById('admin-variant-modal-title');
            if (title) title.textContent = `Add Size Variant — ${btn.dataset.productName || ''}`;
            openDrawer('admin-variant-modal');
        });
    });

    if (variantForm) {
        variantForm.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(variantForm, async () => {
                const fd = new FormData(variantForm);
                const pid = fd.get('product_id');
                try {
                    await apiFetch(`/api/v1/admin/products/${pid}/variants`, {
                        method: 'POST',
                        body: JSON.stringify({
                            size_ml: Number(fd.get('size_ml')),
                            sku: fd.get('sku'),
                            price: Number(fd.get('price')),
                            compare_at_price: fd.get('compare_at_price') ? Number(fd.get('compare_at_price')) : null,
                            stock_quantity: Number(fd.get('stock_quantity')),
                        }),
                    });
                    showToast('Variant added.', 'success');
                    window.location.reload();
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });
        });
    }

    // Save variant price
    document.querySelectorAll('[data-save-variant]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            const vid = btn.dataset.saveVariant;
            const priceInput = document.querySelector(`[data-variant-price="${vid}"]`);
            try {
                await apiFetch(`/api/v1/admin/variants/${vid}`, {
                    method: 'PATCH',
                    body: JSON.stringify({ price: Number(priceInput?.value || 0) }),
                });
                showToast('Variant price saved.', 'success');
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    // Open Assign Notes modal
    const notesForm = document.getElementById('admin-notes-form');
    document.querySelectorAll('[data-edit-notes]').forEach((btn) => {
        btn.addEventListener('click', () => {
            if (!notesForm) return;
            const p = JSON.parse(btn.dataset.editNotes || '{}');
            notesForm.elements.product_id.value = p.id || '';
            const title = document.getElementById('admin-notes-modal-title');
            if (title) title.textContent = `Fragrance Notes — ${p.name || ''}`;
            const selected = p.note_ids_by_layer || { top: [], heart: [], base: [] };
            ['top', 'heart', 'base'].forEach((layer) => {
                const set = new Set(selected[layer] || []);
                notesForm.querySelectorAll(`input[name="${layer}"]`).forEach((cb) => {
                    cb.checked = set.has(cb.value);
                });
            });
            openDrawer('admin-notes-modal');
        });
    });

    if (notesForm) {
        notesForm.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(notesForm, async () => {
                const pid = notesForm.elements.product_id.value;
                const payload = {};
                ['top', 'heart', 'base'].forEach((layer) => {
                    payload[layer] = Array.from(notesForm.querySelectorAll(`input[name="${layer}"]:checked`)).map((cb) => cb.value);
                });
                try {
                    await apiFetch(`/api/v1/admin/products/${pid}/notes`, {
                        method: 'PUT',
                        body: JSON.stringify(payload),
                    });
                    showToast('Fragrance notes saved.', 'success');
                    closeAllDrawers();
                    window.location.reload();
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });
        });
    }

    // Publish & Unarchive toggles
    document.querySelectorAll('[data-toggle-publish]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            const pid = btn.dataset.togglePublish;
            const nextState = btn.dataset.next === 'true';
            try {
                await apiFetch(`/api/v1/admin/products/${pid}`, {
                    method: 'PATCH',
                    body: JSON.stringify({ is_published: nextState }),
                });
                window.location.reload();
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    document.querySelectorAll('[data-unarchive-product]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            const pid = btn.dataset.unarchiveProduct;
            try {
                await apiFetch(`/api/v1/admin/products/${pid}`, {
                    method: 'PATCH',
                    body: JSON.stringify({ is_archived: false, is_published: false }),
                });
                showToast('Product restored to draft.', 'success');
                window.location.reload();
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    // Upload image & gallery management
    document.querySelectorAll('.inline-upload-form').forEach((form) => {
        form.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(form, async () => {
                const pid = form.dataset.uploadProduct;
                const fd = new FormData(form);
                if (!fd.get('is_primary')) fd.set('is_primary', 'false');
                else fd.set('is_primary', 'true');
                try {
                    await apiFetch(`/api/v1/admin/products/${pid}/upload-image`, {
                        method: 'POST',
                        body: fd,
                    });
                    showToast('Image uploaded to Supabase Storage.', 'success');
                    window.location.reload();
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });
        });
    });

    document.querySelectorAll('[data-set-primary-img]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            try {
                await apiFetch(`/api/v1/admin/images/${btn.dataset.setPrimaryImg}/primary`, { method: 'PATCH' });
                showToast('Primary image updated.', 'success');
                window.location.reload();
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    document.querySelectorAll('[data-del-img]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            if (!window.confirm('Delete this product image?')) return;
            try {
                await apiFetch(`/api/v1/admin/images/${btn.dataset.delImg}`, { method: 'DELETE' });
                showToast('Image deleted.', 'success');
                window.location.reload();
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    // Inventory adjustment
    document.querySelectorAll('[data-save-stock]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            const vid = btn.dataset.saveStock;
            const input = document.querySelector(`[data-stock-input="${vid}"]`);
            try {
                await apiFetch(`/api/v1/admin/inventory/${vid}`, {
                    method: 'PATCH',
                    body: JSON.stringify({ stock_quantity: Number(input.value) }),
                });
                showToast('Inventory updated.', 'success');
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    // Order status, search, filter, and detail modal
    function bindOrderRowEvents(root = document) {
        root.querySelectorAll('[data-save-order]').forEach((btn) => {
            btn.addEventListener('click', () => withButtonLock(btn, async () => {
                const oid = btn.dataset.saveOrder;
                const status = document.querySelector(`[data-order-status="${oid}"]`)?.value;
                const courier_name = document.querySelector(`[data-order-courier="${oid}"]`)?.value;
                const tracking_number = document.querySelector(`[data-order-tracking="${oid}"]`)?.value;
                if (status === 'cancelled' && !window.confirm('Cancel this order and restore reserved/deducted stock & coupon?')) {
                    return;
                }
                try {
                    await apiFetch(`/api/v1/admin/orders/${oid}/status`, {
                        method: 'PATCH',
                        body: JSON.stringify({ status, courier_name, tracking_number }),
                    });
                    showToast('Order updated.', 'success');
                    window.location.reload();
                } catch (err) {
                    showToast(err.message, 'error');
                }
            }));
        });

        root.querySelectorAll('[data-view-order]').forEach((btn) => {
            btn.addEventListener('click', () => {
                const o = JSON.parse(btn.dataset.viewOrder || '{}');
                const title = document.getElementById('admin-order-modal-title');
                const body = document.getElementById('admin-order-modal-body');
                if (title) title.textContent = `Order ${o.order_number || ''}`;
                if (body) {
                    const itemsHtml = (o.order_items || []).map((i) => (
                        `<li>${esc(i.product_name)} (${esc(i.size_label)}) &times; ${Number(i.quantity)} — ${formatInr(i.line_total)}</li>`
                    )).join('');
                    const eventsHtml = (o.shipment_events || []).map((ev) => (
                        `<li><strong>${esc(ev.status)}</strong> — ${esc(ev.note || '')} <small>${esc((ev.created_at || '').slice(0, 16))}</small></li>`
                    )).join('');
                    const addr = o.shipping_address_snapshot || {};
                    const addrLine = [addr.address_line1, addr.address_line2, addr.city, addr.state]
                        .map((part) => String(part || '').trim())
                        .filter(Boolean)
                        .join(', ');
                    const formattedAddress = [addrLine, String(addr.pincode || '').trim()]
                        .filter(Boolean)
                        .join(' — ');
                    body.innerHTML = `
                        <p><strong>Customer:</strong> ${esc(o.customer_name)} (${esc(o.guest_email)}, ${esc(o.customer_phone || '')})</p>
                        <p><strong>Shipping Address:</strong> ${esc(formattedAddress)}</p>
                        <p><strong>Payment:</strong> ${esc((o.payment_method || '').toUpperCase())} (${esc(o.payment_status)}) &middot; <strong>Total:</strong> ${formatInr(o.grand_total)}</p>
                        ${o.order_notes ? `<p><strong>Order Note:</strong> ${esc(o.order_notes)}</p>` : ''}
                        <h4>Items</h4>
                        <ul class="admin-detail-list">${itemsHtml || '<li>No items recorded.</li>'}</ul>
                        <h4>Timeline</h4>
                        <ul class="admin-detail-list">${eventsHtml || '<li>No events yet.</li>'}</ul>
                    `;
                }
                openDrawer('admin-order-modal');
            });
        });
    }
    bindOrderRowEvents(document);

    const orderSearch = document.getElementById('admin-order-search');
    const orderStatusFilter = document.getElementById('admin-order-status-filter');
    const ordersTbody = document.getElementById('admin-orders-tbody');
    let orderFilterSeq = 0;

    function filterOrderRowsClientSide() {
        if (!ordersTbody) return;
        const q = (orderSearch?.value || '').trim().toLowerCase();
        const st = (orderStatusFilter?.value || '').trim().toLowerCase();
        const rows = Array.from(ordersTbody.querySelectorAll('tr')).filter((r) => r.querySelector('[data-order-status]'));
        let visible = 0;
        rows.forEach((row) => {
            const rowText = (row.textContent || '').toLowerCase();
            const rowStatus = (row.querySelector('[data-order-status]')?.value || '').toLowerCase();
            const matchQ = !q || rowText.includes(q);
            const matchSt = !st || rowStatus === st;
            row.hidden = !(matchQ && matchSt);
            if (!row.hidden) visible += 1;
        });
        let emptyRow = document.getElementById('admin-orders-empty-filter');
        if (!emptyRow && rows.length > 0) {
            emptyRow = document.createElement('tr');
            emptyRow.id = 'admin-orders-empty-filter';
            emptyRow.innerHTML = '<td colspan="6" class="muted-note">No matching orders found.</td>';
            ordersTbody.appendChild(emptyRow);
        }
        if (emptyRow) emptyRow.hidden = visible > 0 || rows.length === 0;
    }

    async function refreshOrdersTable() {
        if (!ordersTbody) return;
        filterOrderRowsClientSide();
        const seq = ++orderFilterSeq;
        const params = new URLSearchParams();
        if (orderSearch?.value.trim()) params.set('q', orderSearch.value.trim());
        if (orderStatusFilter?.value) params.set('status', orderStatusFilter.value);
        try {
            const res = await apiFetch(`/api/v1/admin/orders?${params.toString()}`);
            if (seq !== orderFilterSeq) return;
            const orders = res.data || [];
            const statuses = ['pending', 'confirmed', 'packed', 'shipped', 'delivered', 'cancelled', 'refunded'];
            ordersTbody.innerHTML = orders.length ? orders.map((o) => `
                <tr>
                    <td><strong class="nowrap">${esc(o.order_number)}</strong><br><small>${esc((o.created_at || '').slice(0, 10))}</small></td>
                    <td>${esc(o.customer_name)}<br><small>${esc(o.guest_email)}${o.customer_phone ? ' &middot; ' + esc(o.customer_phone) : ''}</small></td>
                    <td>${formatInr(o.grand_total)}</td>
                    <td>${esc((o.payment_method || '').toUpperCase())}<br><small>${esc(o.payment_status)}</small></td>
                    <td>
                        <select data-order-status="${esc(o.id)}">
                            ${statuses.map((st) => `<option value="${st}" ${o.status === st ? 'selected' : ''}>${st.charAt(0).toUpperCase() + st.slice(1)}</option>`).join('')}
                        </select>
                        <input type="text" placeholder="Courier" value="${esc(o.courier_name || '')}" data-order-courier="${esc(o.id)}" class="xs-input">
                        <input type="text" placeholder="Tracking #" value="${esc(o.tracking_number || '')}" data-order-tracking="${esc(o.id)}" class="xs-input">
                    </td>
                    <td>
                        <div class="admin-action-stack">
                            <button type="button" class="btn-primary xs" data-save-order="${esc(o.id)}">Update</button>
                            <button type="button" class="btn-secondary xs" data-view-order="${esc(JSON.stringify(o))}">Details</button>
                        </div>
                    </td>
                </tr>
            `).join('') : '<tr><td colspan="6" class="muted-note">No matching orders found.</td></tr>';
            bindOrderRowEvents(ordersTbody);
        } catch (err) {
            if (seq === orderFilterSeq) showToast(err.message, 'error');
        }
    }
    if (orderSearch) {
        let timer = null;
        orderSearch.addEventListener('input', () => {
            filterOrderRowsClientSide();
            clearTimeout(timer);
            timer = setTimeout(refreshOrdersTable, 240);
        });
    }
    if (orderStatusFilter) {
        orderStatusFilter.addEventListener('change', refreshOrdersTable);
    }

    // Coupon save & toggle
    const couponForm = document.getElementById('admin-coupon-form');
    if (couponForm) {
        couponForm.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(couponForm, async () => {
                const fd = new FormData(couponForm);
                try {
                    await apiFetch('/api/v1/admin/coupons', {
                        method: 'POST',
                        body: JSON.stringify({
                            code: fd.get('code'),
                            description: fd.get('description'),
                            discount_type: fd.get('discount_type'),
                            discount_value: Number(fd.get('discount_value')),
                            min_purchase_amount: Number(fd.get('min_purchase_amount') || 0),
                            max_discount_amount: fd.get('max_discount_amount') ? Number(fd.get('max_discount_amount')) : null,
                            max_redemptions: fd.get('max_redemptions') ? Number(fd.get('max_redemptions')) : null,
                            per_customer_limit: fd.get('per_customer_limit') ? Number(fd.get('per_customer_limit')) : 1,
                            expires_at: fd.get('expires_at') ? new Date(String(fd.get('expires_at'))).toISOString() : null,
                        }),
                    });
                    showToast('Coupon saved.', 'success');
                    window.location.reload();
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });
        });
    }

    document.querySelectorAll('[data-toggle-coupon]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            try {
                await apiFetch(`/api/v1/admin/coupons/${btn.dataset.toggleCoupon}`, {
                    method: 'PATCH',
                    body: JSON.stringify({ is_active: btn.dataset.next === 'true' }),
                });
                window.location.reload();
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    document.querySelectorAll('[data-delete-coupon]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            if (!window.confirm('Delete this coupon permanently?')) return;
            try {
                await apiFetch(`/api/v1/admin/coupons/${btn.dataset.deleteCoupon}`, {
                    method: 'DELETE',
                });
                showToast('Coupon deleted.', 'success');
                window.location.reload();
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    // Review moderation
    document.querySelectorAll('[data-mod-review]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            try {
                await apiFetch(`/api/v1/admin/reviews/${btn.dataset.modReview}`, {
                    method: 'PATCH',
                    body: JSON.stringify({ status: btn.dataset.status }),
                });
                window.location.reload();
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    // Announcement CMS
    const annForm = document.getElementById('admin-announcement-form');
    if (annForm) {
        annForm.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(annForm, async () => {
                const fd = new FormData(annForm);
                try {
                    await apiFetch('/api/v1/admin/settings/announcement_bar', {
                        method: 'PUT',
                        body: JSON.stringify({
                            is_public: true,
                            value: {
                                enabled: Boolean(fd.get('enabled')),
                                text: fd.get('text'),
                                highlight: fd.get('highlight'),
                                link: fd.get('link'),
                            },
                        }),
                    });
                    showToast('Announcement bar updated.', 'success');
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });
        });
    }

    // Homepage banners CRUD
    const bannerForm = document.getElementById('admin-banner-form');
    if (bannerForm) {
        bannerForm.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(bannerForm, async () => {
                const fd = new FormData(bannerForm);
                try {
                    await apiFetch('/api/v1/admin/banners', {
                        method: 'POST',
                        body: JSON.stringify({
                            placement: fd.get('placement'),
                            eyebrow: fd.get('eyebrow'),
                            title: fd.get('title'),
                            subtitle: fd.get('subtitle'),
                            cta_label: fd.get('cta_label'),
                            cta_url: fd.get('cta_url'),
                            image_url: fd.get('image_url'),
                            sort_order: Number(fd.get('sort_order') || 0),
                        }),
                    });
                    showToast('Banner added.', 'success');
                    window.location.reload();
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });
        });
    }

    document.querySelectorAll('[data-toggle-banner]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            const nextActive = btn.dataset.next === 'true';
            try {
                await apiFetch(`/api/v1/admin/banners/${btn.dataset.toggleBanner}`, {
                    method: 'PATCH',
                    body: JSON.stringify({ is_active: nextActive }),
                });
                const row = btn.closest('tr');
                const statusCell = row?.querySelector('[data-banner-status]');
                if (statusCell) statusCell.textContent = nextActive ? 'Active' : 'Inactive';
                btn.dataset.next = nextActive ? 'false' : 'true';
                btn.textContent = nextActive ? 'Deactivate' : 'Activate';
                showToast(`Banner ${nextActive ? 'activated' : 'deactivated'}.`, 'success');
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    document.querySelectorAll('[data-delete-banner]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            if (!window.confirm('Delete this homepage banner?')) return;
            try {
                await apiFetch(`/api/v1/admin/banners/${btn.dataset.deleteBanner}`, { method: 'DELETE' });
                const row = btn.closest('tr');
                const tbody = row?.parentElement;
                row?.remove();
                if (tbody && !tbody.querySelector('tr')) {
                    tbody.innerHTML = '<tr><td colspan="5" class="muted-note">No homepage banners configured yet.</td></tr>';
                }
                showToast('Banner deleted.', 'success');
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    // Commerce rules
    const commForm = document.getElementById('admin-commerce-form');
    if (commForm) {
        commForm.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(commForm, async () => {
                const fd = new FormData(commForm);
                try {
                    await apiFetch('/api/v1/admin/settings/commerce_rules', {
                        method: 'PUT',
                        body: JSON.stringify({
                            is_public: true,
                            value: {
                                gst_rate: Number(fd.get('gst_rate')),
                                shipping_fee: Number(fd.get('shipping_fee')),
                                free_shipping_threshold: Number(fd.get('free_shipping_threshold')),
                                cod_max_amount: Number(fd.get('cod_max_amount') || 5000),
                                estimated_delivery_days: fd.get('estimated_delivery_days'),
                                gst_inclusive: Boolean(fd.get('gst_inclusive')),
                                cod_enabled: Boolean(fd.get('cod_enabled')),
                            },
                        }),
                    });
                    showToast('Commerce rules saved.', 'success');
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });
        });
    }

    // Grievance officer settings
    const grievForm = document.getElementById('admin-grievance-form');
    if (grievForm) {
        grievForm.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(grievForm, async () => {
                const fd = new FormData(grievForm);
                try {
                    await apiFetch('/api/v1/admin/settings/grievance_officer', {
                        method: 'PUT',
                        body: JSON.stringify({
                            is_public: true,
                            value: {
                                company_legal_name: fd.get('company_legal_name'),
                                officer_name: fd.get('officer_name'),
                                email: fd.get('email'),
                                phone: fd.get('phone'),
                                address: fd.get('address'),
                                response_sla: fd.get('response_sla'),
                            },
                        }),
                    });
                    showToast('Grievance officer details saved.', 'success');
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });
        });
    }

    // Policy overrides
    const policiesForm = document.getElementById('admin-policies-form');
    if (policiesForm) {
        policiesForm.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(policiesForm, async () => {
                const fd = new FormData(policiesForm);
                try {
                    await apiFetch('/api/v1/admin/settings/policies', {
                        method: 'PUT',
                        body: JSON.stringify({
                            is_public: true,
                            value: {
                                shipping: fd.get('shipping'),
                                returns: fd.get('returns'),
                                cancellation: fd.get('cancellation'),
                                privacy: fd.get('privacy'),
                                terms: fd.get('terms'),
                                grievance: fd.get('grievance'),
                            },
                        }),
                    });
                    showToast('Policy content saved.', 'success');
                } catch (err) {
                    showToast(err.message, 'error');
                }
            });
        });
    }

    // FAQs JSON save
    const faqsForm = document.getElementById('admin-faqs-form');
    if (faqsForm) {
        faqsForm.addEventListener('submit', (e) => {
            e.preventDefault();
            withSubmitLock(faqsForm, async () => {
                const fd = new FormData(faqsForm);
                try {
                    const parsed = JSON.parse(String(fd.get('faqs_json') || '[]'));
                    if (!Array.isArray(parsed)) throw new Error('FAQs must be a JSON array.');
                    await apiFetch('/api/v1/admin/settings/faqs', {
                        method: 'PUT',
                        body: JSON.stringify({ is_public: true, value: parsed }),
                    });
                    showToast('FAQs saved.', 'success');
                } catch (err) {
                    showToast(err.message || 'Invalid JSON for FAQs.', 'error');
                }
            });
        });
    }

    // Contact message status updates
    document.querySelectorAll('[data-save-msg]').forEach((btn) => {
        btn.addEventListener('click', () => withButtonLock(btn, async () => {
            const mid = btn.dataset.saveMsg;
            const status = document.querySelector(`[data-msg-status="${mid}"]`)?.value;
            try {
                await apiFetch(`/api/v1/admin/messages/${mid}`, {
                    method: 'PATCH',
                    body: JSON.stringify({ status }),
                });
                showToast('Message status updated.', 'success');
            } catch (err) {
                showToast(err.message, 'error');
            }
        }));
    });

    // Customer & Audit Log client-side search
    const customerSearch = document.getElementById('admin-customer-search');
    if (customerSearch) {
        customerSearch.addEventListener('input', () => {
            const q = customerSearch.value.trim().toLowerCase();
            document.querySelectorAll('[data-customer-row]').forEach((row) => {
                row.hidden = Boolean(q) && !(row.dataset.customerSearch || '').includes(q);
            });
        });
    }

    const auditSearch = document.getElementById('admin-audit-search');
    if (auditSearch) {
        auditSearch.addEventListener('input', () => {
            const q = auditSearch.value.trim().toLowerCase();
            document.querySelectorAll('[data-audit-row]').forEach((row) => {
                row.hidden = Boolean(q) && !(row.dataset.auditSearch || '').includes(q);
            });
        });
    }
});
