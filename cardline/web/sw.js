// Service worker do cardline: só os avisos no celular (Web Push). Não guarda a página em cache: ela sempre vem do
// servidor, como sem ele.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', ev => ev.waitUntil(self.clients.claim()));

// o aviso chega cifrado pelo serviço de push do navegador; o mesmo `tag` (a negociação, a pipeline) substitui o anterior
self.addEventListener('push', ev => {
  let d = {};
  try { d = ev.data ? ev.data.json() : {}; } catch { d = { body: ev.data?.text() }; }
  ev.waitUntil(self.registration.showNotification(d.title || 'Cardline', {
    body: d.body || 'Há um aviso novo no cardline.', tag: d.tag, renotify: !!d.tag,
    icon: '/icon-192.png', badge: '/badge-96.png', data: { url: d.url || '/' },
  }));
});

// tocar no aviso abre a tela dele: numa aba do cardline que já esteja aberta, ou numa nova
self.addEventListener('notificationclick', ev => {
  ev.notification.close();
  const url = new URL(ev.notification.data?.url || '/', self.location.origin).href;
  ev.waitUntil((async () => {
    const tabs = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    const tab = tabs.find(c => c.url.startsWith(self.location.origin));
    if (tab) { await tab.focus(); tab.postMessage({ open: url }); return; }
    await self.clients.openWindow(url);
  })());
});
