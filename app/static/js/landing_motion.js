/**
 * AUTOFRAG Landing Page Motion Graphics & Interactive Olfactory Choreography
 * - GPU-composited scroll progress bar & reveal choreography
 * - Ambient warm gold-dust / olfactory mist canvas (pauses off-screen & on reduced motion)
 * - Subtle pointer parallax on hero flacon & magnetic CTA micro-interactions
 * - Interactive Top / Heart / Base Olfactory Evolution explorer
 */

document.addEventListener('DOMContentLoaded', () => {
    const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;',
    }[ch]));
    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    // 1. Top Scroll Progress Hairline
    const progressBar = document.getElementById('scroll-progress-bar');
    if (progressBar && !prefersReducedMotion) {
        let ticking = false;
        const updateProgress = () => {
            const docHeight = document.documentElement.scrollHeight - window.innerHeight;
            const ratio = docHeight > 0 ? Math.min(1, Math.max(0, window.scrollY / docHeight)) : 0;
            progressBar.style.transform = `scaleX(${ratio})`;
            ticking = false;
        };
        window.addEventListener('scroll', () => {
            if (!ticking) {
                requestAnimationFrame(updateProgress);
                ticking = true;
            }
        }, { passive: true });
        updateProgress();
    }

    // 2. IntersectionObserver Staggered Scroll Reveals
    const revealEls = document.querySelectorAll('.reveal-item');
    if (revealEls.length) {
        if (prefersReducedMotion || !('IntersectionObserver' in window)) {
            revealEls.forEach((el) => el.classList.add('is-visible'));
        } else {
            const observer = new IntersectionObserver((entries, obs) => {
                entries.forEach((entry) => {
                    if (entry.isIntersecting) {
                        entry.target.classList.add('is-visible');
                        obs.unobserve(entry.target);
                    }
                });
            }, { threshold: 0.01, rootMargin: '0px 0px 120px 0px' });
            revealEls.forEach((el) => observer.observe(el));

            // Guarantee sections already near/past viewport never stay blank
            setTimeout(() => {
                revealEls.forEach((el) => {
                    const rect = el.getBoundingClientRect();
                    if (rect.top < window.innerHeight + 160) {
                        el.classList.add('is-visible');
                    }
                });
            }, 450);
        }
    }

    // 3. Hero Flacon Subtle Pointer Parallax (desktop only)
    const flaconParallax = document.getElementById('hero-flacon-parallax');
    const heroStage = document.querySelector('.hero-stage');
    if (flaconParallax && heroStage && !prefersReducedMotion && window.matchMedia('(pointer: fine)').matches) {
        heroStage.addEventListener('mousemove', (e) => {
            const rect = heroStage.getBoundingClientRect();
            const nx = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
            const ny = ((e.clientY - rect.top) / rect.height - 0.5) * 2;
            flaconParallax.style.transform = `translate3d(${nx * 14}px, ${ny * 10}px, 0) rotate(${nx * 1.4}deg)`;
        });
        heroStage.addEventListener('mouseleave', () => {
            flaconParallax.style.transform = 'translate3d(0, 0, 0) rotate(0deg)';
        });
    }

    // 4. Magnetic CTA Micro-interactions
    if (!prefersReducedMotion && window.matchMedia('(pointer: fine)').matches) {
        document.querySelectorAll('.magnetic-btn').forEach((btn) => {
            btn.addEventListener('mousemove', (e) => {
                const rect = btn.getBoundingClientRect();
                const dx = e.clientX - rect.left - rect.width / 2;
                const dy = e.clientY - rect.top - rect.height / 2;
                btn.style.transform = `translate3d(${dx * 0.18}px, ${dy * 0.18}px, 0)`;
            });
            btn.addEventListener('mouseleave', () => {
                btn.style.transform = 'translate3d(0, 0, 0)';
            });
        });
    }

    // 5. Ambient Olfactory Mist / Gold-Dust Particle Canvas in Hero
    const canvas = document.getElementById('hero-mist-canvas');
    if (canvas && !prefersReducedMotion) {
        const ctx = canvas.getContext('2d');
        let width = 0;
        let height = 0;
        let animId = null;
        let visible = true;

        const resize = () => {
            const dpr = Math.min(window.devicePixelRatio || 1, 2);
            width = canvas.clientWidth;
            height = canvas.clientHeight;
            canvas.width = Math.floor(width * dpr);
            canvas.height = Math.floor(height * dpr);
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        };
        resize();
        window.addEventListener('resize', resize, { passive: true });

        const count = window.innerWidth < 768 ? 18 : 34;
        const particles = Array.from({ length: count }, () => ({
            x: Math.random() * (width || 1200),
            y: Math.random() * (height || 700),
            r: 0.9 + Math.random() * 2.2,
            vx: (Math.random() - 0.5) * 0.22,
            vy: -0.15 - Math.random() * 0.3,
            alpha: 0.15 + Math.random() * 0.42,
        }));

        if ('IntersectionObserver' in window) {
            new IntersectionObserver((entries) => {
                visible = entries[0]?.isIntersecting ?? true;
                if (visible && !animId) loop();
            }).observe(canvas);
        }

        const loop = () => {
            if (!visible) {
                animId = null;
                return;
            }
            ctx.clearRect(0, 0, width, height);
            for (const p of particles) {
                p.x += p.vx;
                p.y += p.vy;
                if (p.y < -12) {
                    p.y = height + 12;
                    p.x = Math.random() * width;
                }
                if (p.x < -12) p.x = width + 12;
                if (p.x > width + 12) p.x = -12;

                ctx.beginPath();
                ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
                ctx.fillStyle = `rgba(228, 204, 156, ${p.alpha})`;
                ctx.fill();
            }
            animId = requestAnimationFrame(loop);
        };
        loop();
    }

    // 6. Interactive Olfactory Evolution Stage (Top / Heart / Base)
    const tabs = document.querySelectorAll('.olfactory-tab');
    const rings = document.querySelectorAll('.pyramid-ring');
    const coreTitle = document.getElementById('olfactory-core-title');
    const coreSub = document.getElementById('olfactory-core-sub');
    const notesTray = document.getElementById('olfactory-notes-tray');

    if (tabs.length && notesTray) {
        const activateTier = (tab) => {
            const tier = tab.dataset.tier;
            const title = tab.dataset.title;
            const sub = tab.dataset.sub;
            let notes = [];
            try {
                notes = JSON.parse(tab.dataset.notes || '[]');
            } catch {
                notes = [];
            }

            tabs.forEach((t) => {
                t.classList.toggle('active', t === tab);
                t.setAttribute('aria-selected', t === tab ? 'true' : 'false');
            });
            rings.forEach((r) => {
                r.classList.toggle('active', r.dataset.ring === tier);
            });

            if (coreTitle) coreTitle.textContent = title;
            if (coreSub) coreSub.textContent = sub;

            if (notes.length) {
                notesTray.innerHTML = notes.map((n) => `
                    <a href="/shop?note=${encodeURIComponent(n.slug || '')}" class="olfactory-note-link">${escapeHtml(n.name)}</a>
                `).join('');
            } else {
                notesTray.innerHTML = '<a href="/shop" class="olfactory-note-link">Explore Full Catalogue</a>';
            }
        };

        tabs.forEach((tab) => {
            tab.addEventListener('click', () => activateTier(tab));
        });
    }
});
