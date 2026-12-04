/**
 * Fragrance Finder / Scent Quiz client logic.
 */
import { apiFetch, escapeHtml, formatInr } from './api.js';
import { showToast } from './ui.js';

document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('fragrance-quiz-form');
    const resultsWrap = document.getElementById('quiz-results');
    if (!form || !resultsWrap) return;

    let isSubmitting = false;
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (isSubmitting) return;
        isSubmitting = true;
        const submitBtn = form.querySelector('button[type="submit"]');
        if (submitBtn) submitBtn.disabled = true;
        const fd = new FormData(form);
        const notes = fd.getAll('notes');
        const payload = {
            family: fd.get('family') || '',
            intensity: fd.get('intensity') || '',
            occasion: fd.get('occasion') || '',
            budget: fd.get('budget') || 'any',
            gender: fd.get('gender') || 'any',
            notes,
        };

        resultsWrap.innerHTML = '<p class="muted-note">Curating fragrances from our atelier catalogue...</p>';
        try {
            const res = await apiFetch('/api/v1/fragrance-finder/recommend', {
                method: 'POST',
                body: JSON.stringify(payload),
            });
            const matches = res.data?.matches || [];
            if (!matches.length) {
                resultsWrap.innerHTML = `
                    <div class="empty-state">
                        <h3>No exact matches found</h3>
                        <p>Try broadening your budget or selecting additional fragrance notes, or explore our full collection.</p>
                        <a href="/shop" class="btn-secondary">Browse All Fragrances</a>
                    </div>
                `;
                return;
            }
            resultsWrap.innerHTML = `
                <h2 class="section-title">Your Tailored Matches</h2>
                <div class="quiz-results-grid">
                    ${matches.map((m) => `
                        <article class="quiz-match-card">
                            <a href="/product/${encodeURIComponent(m.product.slug || '')}" class="quiz-match-img">
                                <img src="${escapeHtml(m.product.image_url)}" alt="${escapeHtml(m.product.name)}">
                            </a>
                            <div class="quiz-match-body">
                                <span class="match-score">${escapeHtml(m.score)}% Match</span>
                                <span class="family-tag">${escapeHtml(m.product.fragrance_family)} &middot; ${escapeHtml(m.product.concentration)}</span>
                                <h3>${escapeHtml(m.product.name)}</h3>
                                <p>${escapeHtml(m.product.short_description)}</p>
                                <ul class="match-reasons">
                                    ${(m.reasons || []).map((r) => `<li>${escapeHtml(r)}</li>`).join('')}
                                </ul>
                                <div class="quiz-match-footer">
                                    <strong>From ${formatInr(m.product.min_price)}</strong>
                                    <a href="/product/${encodeURIComponent(m.product.slug || '')}" class="btn-primary">Discover</a>
                                </div>
                            </div>
                        </article>
                    `).join('')}
                </div>
            `;
            resultsWrap.scrollIntoView({ behavior: 'smooth', block: 'start' });
        } catch (err) {
            showToast(err.message, 'error');
            resultsWrap.innerHTML = `<p class="muted-note">${escapeHtml(err.message)}</p>`;
        } finally {
            isSubmitting = false;
            if (submitBtn) submitBtn.disabled = false;
        }
    });
});
