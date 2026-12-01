/**
 * SZRT Quant — Unified Navigation Shell & Bankroll Status Hydrator
 * Renders or hydrates .szrt-topbar (desktop) and .szrt-bottom-nav (mobile 4-button dock).
 */
(function () {
  'use strict';

  const NAV_ITEMS = [
    { href: '/', label: 'Főoldal', icon: '🏠', match: (p) => p === '/' || p === '/index.html' },
    { href: '/player', label: 'Sport & Kassza', icon: '⚽', match: (p) => p.startsWith('/player') || p.startsWith('/lovi') },
    { href: '/lotto', label: 'Lottó', icon: '🎱', match: (p) => p.startsWith('/lotto') },
    { href: '/portfolio', label: 'Portfólió', icon: '⚖️', match: (p) => p.startsWith('/portfolio') || p.startsWith('/about') }
  ];

  function formatHuf(val) {
    const num = Number(val);
    if (!Number.isFinite(num)) return '— Ft';
    return Math.round(num).toLocaleString('hu-HU') + ' Ft';
  }

  function getActiveRoute(pathname) {
    const p = (pathname || '/').toLowerCase();
    for (const item of NAV_ITEMS) {
      if (item.match(p)) return item.href;
    }
    return '/';
  }

  function buildTopbarHtml(activeHref) {
    const linksHtml = NAV_ITEMS.map((item) => {
      const activeClass = item.href === activeHref ? ' is-active' : '';
      const ariaCurrent = item.href === activeHref ? ' aria-current="page"' : '';
      return `<a href="${item.href}" class="szrt-nav__link${activeClass}"${ariaCurrent}>${item.label}</a>`;
    }).join('');

    return `
      <div class="szrt-topbar__inner">
        <a href="/" class="szrt-brand" aria-label="SZRT Quant Főoldal">
          <span>SZRT QUANT</span>
          <span class="szrt-brand__badge">TIPPMIX &amp; LOTTÓ</span>
        </a>
        <nav class="szrt-nav" aria-label="Fő navigáció">
          ${linksHtml}
        </nav>
        <div class="szrt-topbar__meta">
          <a href="/portfolio" class="szrt-status-pill" title="Aktív Tippmix Tőke (0.25x Kelly védelem)">
            <span class="szrt-status-dot" aria-hidden="true"></span>
            <span id="szrtShellBankroll">Betöltés...</span>
          </a>
          <a href="/login" class="szrt-status-pill" title="Munkamenet / Belépés" style="text-decoration:none;">
            <span>🔐</span>
          </a>
        </div>
      </div>
    `;
  }

  function buildBottomNavHtml(activeHref) {
    return NAV_ITEMS.map((item) => {
      const activeClass = item.href === activeHref ? ' is-active' : '';
      const ariaCurrent = item.href === activeHref ? ' aria-current="page"' : '';
      return `
        <a href="${item.href}" class="szrt-bottom-nav__item${activeClass}"${ariaCurrent}>
          <span class="szrt-bottom-nav__icon" aria-hidden="true">${item.icon}</span>
          <span>${item.label}</span>
        </a>
      `;
    }).join('');
  }

  async function refreshBankroll() {
    const el = document.getElementById('szrtShellBankroll');
    if (!el) return;
    try {
      const res = await fetch('/api/bankroll/summary', { credentials: 'same-origin' });
      if (res.status === 401) {
        el.textContent = 'Belépés szükséges';
        return;
      }
      if (!res.ok) return;
      const data = await res.json();
      const amount = data.current_bankroll_huf ?? data.bankroll_huf ?? data.free_capital_huf;
      if (amount !== undefined && amount !== null) {
        el.textContent = formatHuf(amount);
      }
    } catch (_) {
      // Keep silent fallback on network error
    }
  }

  function initShell() {
    const body = document.body;
    if (!body) return;
    if (!body.classList.contains('szrt-app')) {
      body.classList.add('szrt-app');
    }

    const activeHref = getActiveRoute(window.location.pathname);

    // Hydrate or create .szrt-topbar
    let topbar = document.querySelector('header.szrt-topbar');
    if (!topbar) {
      topbar = document.createElement('header');
      topbar.className = 'szrt-topbar';
      body.insertBefore(topbar, body.firstChild);
    }
    topbar.innerHTML = buildTopbarHtml(activeHref);

    // Hydrate or create .szrt-bottom-nav
    let bottomNav = document.querySelector('nav.szrt-bottom-nav');
    if (!bottomNav) {
      bottomNav = document.createElement('nav');
      bottomNav.className = 'szrt-bottom-nav';
      bottomNav.setAttribute('aria-label', 'Mobil navigáció');
      body.appendChild(bottomNav);
    }
    bottomNav.innerHTML = buildBottomNavHtml(activeHref);

    refreshBankroll();
  }

  window.SZRTShell = {
    formatHuf,
    refreshBankroll,
    initShell
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initShell);
  } else {
    initShell();
  }
})();
