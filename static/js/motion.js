/**
 * AFTERFRAMES Motion Signature Engine
 * Unified system: Theme switcher, word-split reveals, shutter clip-path reveals,
 * scroll-progress bar, 3D tilt cards + glint, pointer ripples, counter roll-up,
 * editorial aperture page transitions, and FLIP shared-element lightbox transitions.
 */
(function () {
  const docEl = document.documentElement;
  docEl.classList.add('af-js');

  const prefersReducedMotion =
    window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const isCoarsePointer =
    window.matchMedia && window.matchMedia('(pointer: coarse)').matches;

  const THEME_KEY = 'af_theme';

  // ------------------------------------------------------------------
  // 0. Theme Toggle with Animated Icon Overshoot
  // ------------------------------------------------------------------
  function applyThemeUI(isDark, animateSpin) {
    docEl.classList.toggle('dark', isDark);
    document.querySelectorAll('[data-theme-toggle]').forEach((btn) => {
      btn.setAttribute('aria-pressed', isDark ? 'true' : 'false');
      btn.setAttribute('title', isDark ? 'Switch to Light Mode' : 'Switch to Dark Mode');
      const sunIcon = btn.querySelector('.theme-icon-sun');
      const moonIcon = btn.querySelector('.theme-icon-moon');
      const label = btn.querySelector('.theme-label');
      if (sunIcon) sunIcon.classList.toggle('hidden', !isDark);
      if (moonIcon) moonIcon.classList.toggle('hidden', isDark);
      if (label) label.textContent = isDark ? 'Light' : 'Dark';
      if (animateSpin && !prefersReducedMotion) {
        btn.classList.remove('is-switching');
        void btn.offsetWidth;
        btn.classList.add('is-switching');
        setTimeout(() => btn.classList.remove('is-switching'), 450);
      }
    });
  }

  window.afToggleTheme = function () {
    const nextDark = !docEl.classList.contains('dark');
    try {
      localStorage.setItem(THEME_KEY, nextDark ? 'dark' : 'light');
    } catch (e) {}
    applyThemeUI(nextDark, true);
  };

  applyThemeUI(docEl.classList.contains('dark'), false);
  document.querySelectorAll('[data-theme-toggle]').forEach((btn) => {
    btn.addEventListener('click', window.afToggleTheme);
  });

  // ------------------------------------------------------------------
  // 1. Header Scroll Compression & Film Scroll Progress Bar
  // ------------------------------------------------------------------
  const header = document.getElementById('siteHeader');
  const scrollBar = document.getElementById('afScrollProgress');

  function syncScrollUI() {
    const scrollY = window.scrollY || window.pageYOffset || 0;
    if (header) {
      header.classList.toggle('is-scrolled', scrollY > 14);
    }
    if (scrollBar) {
      const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      const ratio = Math.min(1, Math.max(0, scrollY / maxScroll));
      scrollBar.style.transform = `scaleX(${ratio.toFixed(4)})`;
    }
  }

  if (header || scrollBar) {
    let ticking = false;
    syncScrollUI();
    window.addEventListener(
      'scroll',
      () => {
        if (!ticking) {
          ticking = true;
          requestAnimationFrame(() => {
            syncScrollUI();
            ticking = false;
          });
        }
      },
      { passive: true }
    );
  }

  // ------------------------------------------------------------------
  // 2. Editorial Aperture Curtain Page Transitions
  // ------------------------------------------------------------------
  const curtain = document.getElementById('afPageCurtain');
  window.addEventListener('pageshow', () => {
    if (curtain) curtain.classList.remove('is-active');
  });

  if (curtain && !prefersReducedMotion) {
    document.addEventListener('click', (e) => {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) {
        return;
      }
      const link = e.target.closest('a[href]');
      if (!link) return;
      if (link.hasAttribute('download') || link.getAttribute('target') === '_blank') return;

      const rawHref = link.getAttribute('href') || '';
      if (!rawHref || rawHref.startsWith('#') || rawHref.startsWith('mailto:') || rawHref.startsWith('javascript:')) {
        return;
      }

      let dest;
      try {
        dest = new URL(link.href, window.location.href);
      } catch (err) {
        return;
      }
      if (dest.origin !== window.location.origin) return;
      if (dest.pathname === window.location.pathname && dest.search === window.location.search && dest.hash) {
        return;
      }

      e.preventDefault();
      curtain.classList.add('is-active');
      setTimeout(() => {
        window.location.href = dest.href;
      }, 210);
    });
  }

  // ------------------------------------------------------------------
  // 3. Masked Split-Text Word Choreography ([data-split-reveal])
  // ------------------------------------------------------------------
  function runSplitReveal(el) {
    if (prefersReducedMotion || el.dataset.splitDone === '1') return;
    el.dataset.splitDone = '1';

    const wordInners = [];
    function wrapTextNodes(node) {
      if (node.nodeType === Node.TEXT_NODE) {
        const text = node.nodeValue;
        if (!text || !text.trim()) return;
        const frag = document.createDocumentFragment();
        const parts = text.split(/(\s+)/);
        parts.forEach((part) => {
          if (!part) return;
          if (/^\s+$/.test(part)) {
            frag.appendChild(document.createTextNode(part));
          } else {
            const mask = document.createElement('span');
            mask.className = 'af-word-mask';
            const inner = document.createElement('span');
            inner.className = 'af-word-inner';
            inner.textContent = part;
            inner.style.transform = 'translateY(112%)';
            inner.style.opacity = '0';
            mask.appendChild(inner);
            frag.appendChild(mask);
            wordInners.push(inner);
          }
        });
        node.parentNode.replaceChild(frag, node);
      } else if (node.nodeType === Node.ELEMENT_NODE && !node.classList.contains('af-word-mask')) {
        Array.from(node.childNodes).forEach(wrapTextNodes);
      }
    }

    wrapTextNodes(el);
    const baseDelay = Number(el.getAttribute('data-delay') || 40);
    wordInners.forEach((inner, idx) => {
      if (inner.animate) {
        const anim = inner.animate(
          [
            { transform: 'translateY(112%) rotate(1.5deg)', opacity: 0 },
            { transform: 'translateY(0) rotate(0deg)', opacity: 1 },
          ],
          {
            duration: 540,
            delay: baseDelay + idx * 45,
            easing: 'cubic-bezier(0.16, 1, 0.3, 1)',
            fill: 'forwards',
          }
        );
        anim.onfinish = () => {
          inner.style.transform = '';
          inner.style.opacity = '1';
        };
      } else {
        inner.style.transform = '';
        inner.style.opacity = '1';
      }
    });
  }

  window.afSplitReveal = runSplitReveal;

  document.querySelectorAll('[data-split-reveal]').forEach((el) => {
    runSplitReveal(el);
  });

  // ------------------------------------------------------------------
  // 4. Staggered Scroll & Contact-Sheet Cascade Reveals
  // ------------------------------------------------------------------
  const revealTargets = Array.from(
    document.querySelectorAll('[data-reveal], .af-divider-draw, .af-step-connector')
  );

  // Compute smart cascade staggers inside grids
  document.querySelectorAll('[data-cascade-grid]').forEach((grid) => {
    const items = grid.querySelectorAll('[data-reveal]');
    items.forEach((item, i) => {
      if (!item.hasAttribute('data-delay')) {
        item.setAttribute('data-delay', String(Math.min(i, 8) * 55));
      }
    });
  });

  if (revealTargets.length) {
    if (prefersReducedMotion || !('IntersectionObserver' in window)) {
      revealTargets.forEach((el) => el.classList.add('is-visible'));
    } else {
      const revealElement = (target) => {
        if (target.classList.contains('is-visible')) return;
        target.classList.remove('af-pre-reveal');
        target.classList.add('is-visible');
        if (target.getAttribute('data-reveal') === 'image') {
          const shutter = target.querySelector('.af-shutter-reveal') || target;
          if (shutter && shutter.animate) {
            shutter.animate(
              [
                { clipPath: 'inset(12% 0% 100% 0% round 4px)' },
                { clipPath: 'inset(0% 0% 0% 0% round 4px)' },
              ],
              { duration: 600, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' }
            );
          }
          const img = target.querySelector('img');
          if (img && img.animate) {
            img.animate(
              [{ transform: 'scale(1.08)' }, { transform: 'scale(1)' }],
              { duration: 660, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' }
            );
          }
        }
      };

      const observer = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (!entry.isIntersecting) return;
            const target = entry.target;
            const delay = Number(target.getAttribute('data-delay') || 0);
            observer.unobserve(target);
            if (delay > 0) {
              setTimeout(() => revealElement(target), delay);
            } else {
              requestAnimationFrame(() => revealElement(target));
            }
          });
        },
        { threshold: 0.02, rootMargin: '80px 0px -10px 0px' }
      );

      revealTargets.forEach((el) => {
        const rect = el.getBoundingClientRect();
        if (rect.top < window.innerHeight + 40 && rect.bottom > -40) {
          // Already in initial viewport: reveal cleanly with delay
          el.classList.add('af-pre-reveal');
          const delay = Number(el.getAttribute('data-delay') || 0);
          setTimeout(() => revealElement(el), delay + 20);
        } else {
          el.classList.add('af-pre-reveal');
          observer.observe(el);
        }
      });

      // Failsafe: never leave any element invisible if IO misses it
      setTimeout(() => {
        revealTargets.forEach((el) => {
          if (!el.classList.contains('is-visible')) {
            const rect = el.getBoundingClientRect();
            if (rect.top < window.innerHeight + 120) {
              revealElement(el);
            }
          }
        });
      }, 950);
    }
  }

  // ------------------------------------------------------------------
  // 5. Animated Metric Counters ([data-count-to])
  // ------------------------------------------------------------------
  function formatCount(val, pad) {
    return pad > 0 ? String(val).padStart(pad, '0') : String(val);
  }

  window.afAnimateCounter = function (el, newVal, padDigits) {
    if (!el) return;
    const pad = padDigits != null ? padDigits : Number(el.getAttribute('data-pad') || 0);
    el.textContent = formatCount(newVal, pad);
    if (!prefersReducedMotion) {
      el.classList.remove('af-digit-flip');
      void el.offsetWidth;
      el.classList.add('af-digit-flip');
    }
  };

  const counters = Array.from(document.querySelectorAll('[data-count-to]'));
  if (counters.length && !prefersReducedMotion && 'IntersectionObserver' in window) {
    const countObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const el = entry.target;
          countObserver.unobserve(el);
          const targetVal = Number(el.getAttribute('data-count-to') || 0);
          const pad = Number(el.getAttribute('data-pad') || 0);
          if (targetVal <= 0) {
            el.textContent = formatCount(0, pad);
            return;
          }
          const duration = 640;
          const start = performance.now();
          function step(now) {
            const t = Math.min(1, (now - start) / duration);
            const eased = 1 - Math.pow(1 - t, 3);
            const cur = Math.round(targetVal * eased);
            el.textContent = formatCount(cur, pad);
            if (t < 1) requestAnimationFrame(step);
          }
          requestAnimationFrame(step);
        });
      },
      { threshold: 0.2 }
    );
    counters.forEach((el) => countObserver.observe(el));
  }

  // ------------------------------------------------------------------
  // 6. Tactile 3D Perspective Tilt + Specular Glint + Inner Parallax
  // ------------------------------------------------------------------
  if (!prefersReducedMotion && !isCoarsePointer) {
    document.querySelectorAll('[data-tilt-card]').forEach((card) => {
      if (!card.querySelector('.af-card-glint')) {
        const glint = document.createElement('div');
        glint.className = 'af-card-glint';
        card.appendChild(glint);
      }

      const depthItems = card.querySelectorAll('[data-depth]');
      card.addEventListener('mousemove', (e) => {
        const rect = card.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const nx = (e.clientX - rect.left) / rect.width;
        const ny = (e.clientY - rect.top) / rect.height;
        const rotY = (nx - 0.5) * 4.2;
        const rotX = (0.5 - ny) * 3.8;

        card.style.setProperty('--glint-x', `${(nx * 100).toFixed(1)}%`);
        card.style.setProperty('--glint-y', `${(ny * 100).toFixed(1)}%`);
        card.style.transform = `perspective(1100px) rotateX(${rotX.toFixed(2)}deg) rotateY(${rotY.toFixed(2)}deg) translateY(-3px)`;

        depthItems.forEach((child) => {
          const factor = Number(child.getAttribute('data-depth') || 6);
          const dx = (0.5 - nx) * factor;
          const dy = (0.5 - ny) * factor;
          child.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0)`;
        });
      });

      card.addEventListener('mouseleave', () => {
        card.style.transform = '';
        depthItems.forEach((child) => {
          child.style.transform = '';
        });
      });
    });

    // Subtle magnetic attraction on CTAs
    document.querySelectorAll('[data-magnetic]').forEach((btn) => {
      btn.addEventListener('mousemove', (e) => {
        const rect = btn.getBoundingClientRect();
        const relX = (e.clientX - rect.left - rect.width / 2) / (rect.width / 2);
        const relY = (e.clientY - rect.top - rect.height / 2) / (rect.height / 2);
        btn.style.transform = `translate3d(${(relX * 5).toFixed(1)}px, ${(relY * 3.5).toFixed(1)}px, 0)`;
      });
      btn.addEventListener('mouseleave', () => {
        btn.style.transform = '';
      });
    });
  }

  // ------------------------------------------------------------------
  // 7. Tactile Pointer Ripples & Form Submit Loading State
  // ------------------------------------------------------------------
  if (!prefersReducedMotion) {
    document.addEventListener('pointerdown', (e) => {
      const btn = e.target.closest('.af-btn-primary, .af-btn-secondary, .af-btn-danger, .select-btn, .fav-btn');
      if (!btn || btn.disabled) return;
      const rect = btn.getBoundingClientRect();
      const size = Math.max(rect.width, rect.height);
      const ripple = document.createElement('span');
      ripple.className = 'af-ripple-circle';
      ripple.style.width = `${size}px`;
      ripple.style.height = `${size}px`;
      ripple.style.left = `${e.clientX - rect.left - size / 2}px`;
      ripple.style.top = `${e.clientY - rect.top - size / 2}px`;
      btn.appendChild(ripple);
      setTimeout(() => ripple.remove(), 550);
    });
  }

  document.querySelectorAll('form').forEach((form) => {
    form.addEventListener('submit', () => {
      const submitBtn = form.querySelector('button[type="submit"]');
      if (submitBtn && !submitBtn.hasAttribute('data-no-loading')) {
        submitBtn.classList.add('is-loading');
      }
    });
  });

  // ------------------------------------------------------------------
  // 8. Signature Shared Modals & FLIP Shared-Element Lightbox
  // ------------------------------------------------------------------
  window.afOpenModal = function (el) {
    if (!el) return;
    if (el.parentElement !== document.body) {
      document.body.appendChild(el);
    }
    el.classList.remove('hidden');
    requestAnimationFrame(() => {
      el.classList.add('is-open');
    });
  };

  window.afCloseModal = function (el) {
    if (!el) return;
    el.classList.remove('is-open');
    if (prefersReducedMotion) {
      el.classList.add('hidden');
      return;
    }
    setTimeout(() => {
      if (!el.classList.contains('is-open')) {
        el.classList.add('hidden');
      }
    }, 240);
  };

  window.afOpenLightboxFlip = function (modalEl, imgEl, sourceThumbEl) {
    if (!modalEl) return;
    if (modalEl.parentElement !== document.body) {
      document.body.appendChild(modalEl);
    }
    const sourceRect = sourceThumbEl ? sourceThumbEl.getBoundingClientRect() : null;

    modalEl.classList.remove('hidden');
    requestAnimationFrame(() => {
      modalEl.classList.add('is-open');
      if (
        !prefersReducedMotion &&
        sourceRect &&
        sourceRect.width > 10 &&
        imgEl &&
        imgEl.animate
      ) {
        requestAnimationFrame(() => {
          const destRect = imgEl.getBoundingClientRect();
          if (!destRect.width || !destRect.height) return;
          const dx = sourceRect.left + sourceRect.width / 2 - (destRect.left + destRect.width / 2);
          const dy = sourceRect.top + sourceRect.height / 2 - (destRect.top + destRect.height / 2);
          const sx = Math.max(0.15, sourceRect.width / destRect.width);
          const sy = Math.max(0.15, sourceRect.height / destRect.height);
          imgEl.animate(
            [
              { transform: `translate3d(${dx}px, ${dy}px, 0) scale(${sx}, ${sy})`, opacity: 0.55 },
              { transform: 'translate3d(0, 0, 0) scale(1, 1)', opacity: 1 },
            ],
            { duration: 340, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' }
          );
        });
      }
    });
  };

  window.afStepLightboxSlide = function (imgEl, direction) {
    if (!imgEl || prefersReducedMotion) return;
    const cls = direction >= 0 ? 'af-lightbox-next' : 'af-lightbox-prev';
    imgEl.classList.remove('af-lightbox-next', 'af-lightbox-prev');
    void imgEl.offsetWidth;
    imgEl.classList.add(cls);
  };

  let activeFlipToken = 0;
  window.afFlipPhotoCard = function (stageEl, flipTargetEl, imgEl, newSrc, newAlt, direction, onMidpoint) {
    if (!flipTargetEl || !imgEl) {
      if (onMidpoint) onMidpoint();
      return;
    }

    if (prefersReducedMotion || !flipTargetEl.animate) {
      imgEl.src = newSrc;
      imgEl.alt = newAlt || '';
      if (onMidpoint) onMidpoint();
      return;
    }

    const token = ++activeFlipToken;
    const dir = direction >= 0 ? 1 : -1;
    const preloader = new Image();
    preloader.src = newSrc;

    if (stageEl) {
      stageEl.classList.add('is-flipping');
    }

    const outAnim = flipTargetEl.animate(
      [
        { transform: 'perspective(1200px) rotateY(0deg) scale(1)', opacity: 1 },
        { transform: `perspective(1200px) rotateY(${dir * 78}deg) scale(0.94)`, opacity: 0.3 },
      ],
      { duration: 175, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' }
    );

    outAnim.onfinish = () => {
      if (token !== activeFlipToken) {
        flipTargetEl.style.transform = '';
        flipTargetEl.style.opacity = '';
        return;
      }

      const finishFlipIn = () => {
        if (token !== activeFlipToken) return;
        imgEl.src = newSrc;
        imgEl.alt = newAlt || '';
        if (onMidpoint) onMidpoint();

        const inAnim = flipTargetEl.animate(
          [
            { transform: `perspective(1200px) rotateY(${-dir * 78}deg) scale(0.94)`, opacity: 0.3 },
            { transform: 'perspective(1200px) rotateY(0deg) scale(1)', opacity: 1 },
          ],
          { duration: 320, easing: 'cubic-bezier(0.16, 1, 0.3, 1)', fill: 'forwards' }
        );
        inAnim.onfinish = () => {
          flipTargetEl.style.transform = '';
          flipTargetEl.style.opacity = '';
          if (stageEl) stageEl.classList.remove('is-flipping');
        };
      };

      if (preloader.complete) {
        finishFlipIn();
      } else {
        let settled = false;
        const done = () => {
          if (settled) return;
          settled = true;
          finishFlipIn();
        };
        preloader.onload = done;
        preloader.onerror = done;
        setTimeout(done, 160);
      }
    };
  };

  window.afCloseLightboxFlip = function (modalEl, imgEl, sourceThumbEl) {
    if (!modalEl) return;
    const sourceRect = sourceThumbEl ? sourceThumbEl.getBoundingClientRect() : null;
    if (
      !prefersReducedMotion &&
      sourceRect &&
      sourceRect.width > 10 &&
      imgEl &&
      imgEl.animate
    ) {
      const destRect = imgEl.getBoundingClientRect();
      if (destRect.width && destRect.height) {
        const dx = sourceRect.left + sourceRect.width / 2 - (destRect.left + destRect.width / 2);
        const dy = sourceRect.top + sourceRect.height / 2 - (destRect.top + destRect.height / 2);
        const sx = Math.max(0.15, sourceRect.width / destRect.width);
        const sy = Math.max(0.15, sourceRect.height / destRect.height);
        imgEl.animate(
          [
            { transform: 'translate3d(0, 0, 0) scale(1, 1)', opacity: 1 },
            { transform: `translate3d(${dx}px, ${dy}px, 0) scale(${sx}, ${sy})`, opacity: 0.1 },
          ],
          { duration: 220, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' }
        );
      }
    }
    window.afCloseModal(modalEl);
  };
})();
