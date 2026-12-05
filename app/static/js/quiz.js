/**
 * Fragrance Finder / Scent Quiz client logic.
 */
import { apiFetch, escapeHtml, formatInr } from './api.js';
import { showToast } from './ui.js';

document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('fragrance-quiz-form');
    const resultsWrap = document.getElementById('quiz-results');
    if (!form || !resultsWrap) return;

    const bindRetakeButton = () => {
        document.getElementById('quiz-retake-btn')?.addEventListener('click', () => {
            form.reset();
            resultsWrap.innerHTML = '';
            form.scrollIntoView({ behavior: 'smooth', block: 'start' });
        });
    };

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
                        <div style="display:flex; justify-content:center; gap:0.8rem; flex-wrap:wrap;">
                            <button type="button" id="quiz-retake-btn" class="btn-primary">Retake Quiz</button>
                            <a href="/shop" class="btn-secondary">Browse All Fragrances</a>
                        </div>
                    </div>
                `;
                bindRetakeButton();
                resultsWrap.scrollIntoView({ behavior: 'smooth', block: 'start' });
                return;
            }
            resultsWrap.innerHTML = `
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.8rem; margin:2rem 0 1.2rem;">
                    <h2 style="margin:0; font-size: clamp(1.9rem, 3.5vw, 2.8rem);">Your Tailored Matches</h2>
                    <button type="button" id="quiz-retake-btn" class="btn-secondary xs">Retake Quiz</button>
                </div>
                <div class="quiz-results-grid">
                    ${matches.map((m) => {
                        const defVar = m.product.default_variant;
                        return `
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
                                <div class="quiz-match-footer" style="flex-wrap:wrap; gap:0.6rem;">
                                    <strong>From ${formatInr(m.product.min_price)}</strong>
                                    <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
                                        ${defVar && m.product.in_stock ? `<button type="button" class="btn-secondary xs" data-quick-add="${escapeHtml(defVar.id)}">Add &middot; ${escapeHtml(defVar.size_label)}</button>` : ''}
                                        <a href="/product/${encodeURIComponent(m.product.slug || '')}" class="btn-primary xs">Discover</a>
                                    </div>
                                </div>
                            </div>
                        </article>
                    `;
                    }).join('')}
                </div>
            `;
            bindRetakeButton();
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
