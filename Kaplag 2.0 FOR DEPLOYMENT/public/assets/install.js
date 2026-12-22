(() => {
  if ('serviceWorker' in navigator && window.isSecureContext) {
    navigator.serviceWorker.register('/sw.js').catch(() => {
      // A browser that blocks workers can still use the site online.
    });
  }

  const guide = document.querySelector('#install-guide');
  if (!guide || navigator.userAgent.includes('KaplagDesktop/')) return;

  let offer;
  const standalone = window.matchMedia('(display-mode: standalone)');
  const triggers = document.querySelectorAll('[data-install]');
  function setInstalled(installed) {
    triggers.forEach(button => { button.hidden = installed; });
    document.querySelectorAll('[data-install-band]').forEach(el => { el.hidden = installed; });
  }
  setInstalled(standalone.matches || !!navigator.standalone);
  standalone.addEventListener?.('change', () => setInstalled(standalone.matches));

  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault();
    offer = event;
  });
  window.addEventListener('appinstalled', () => {
    offer = null;
    guide.close();
    setInstalled(true);
  });
  triggers.forEach(button => button.addEventListener('click', async () => {
    if (offer) {
      const current = offer;
      offer = null;
      try {
        await current.prompt();
        return;
      } catch {
        // Some browsers withdraw an earlier installation offer.
      }
    }
    guide.showModal();
  }));
})();
