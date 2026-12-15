// Colour theme: "system" (follow the computer's setting), "light" or "dark".
// Loaded as a plain script in <head> so the saved theme applies before the page is drawn (no flash).
(() => {
  const KEY = 'celpip-theme';
  const root = document.documentElement;
  const saved = () => {
    try { return localStorage.getItem(KEY) || 'system'; } catch { return 'system'; }
  };
  const apply = (mode) => {
    if (mode === 'light' || mode === 'dark') root.dataset.theme = mode;
    else delete root.dataset.theme;
    document.querySelectorAll('[data-theme-choice]').forEach((b) => {
      b.setAttribute('aria-pressed', String(b.dataset.themeChoice === mode));
    });
  };
  apply(saved());
  document.addEventListener('DOMContentLoaded', () => {
    apply(saved());
    document.addEventListener('click', (e) => {
      const b = e.target.closest?.('[data-theme-choice]');
      if (!b) return;
      try { localStorage.setItem(KEY, b.dataset.themeChoice); } catch { /* private mode: still switch for now */ }
      apply(b.dataset.themeChoice);
    });
  });
  // Keep several open tabs in step.
  window.addEventListener('storage', (e) => { if (e.key === KEY) apply(saved()); });
})();
