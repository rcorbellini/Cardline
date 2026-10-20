// Service worker do cardline: os avisos no celular (Web Push) e o "Compartilhar" do sistema. Não guarda a página em
// cache: ela sempre vem do servidor, como sem ele.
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

// "Compartilhar" um vídeo da galeria para o cardline (share_target do manifest.json): o sistema manda um POST com o
// arquivo, que nenhuma rota do servidor recebe (o Cloudflare recusa mais de 100 MB). Aqui o vídeo fica guardado e a
// página o pega ao abrir, na Nova pipeline (`takeSharedVideo` no app.js).
const SHARED = 'cardline-compartilhado', SHARED_KEY = '/compartilhado';
self.addEventListener('fetch', ev => {
  const req = ev.request;
  if (req.method !== 'POST' || new URL(req.url).pathname !== '/compartilhar') return;
  ev.respondWith((async () => {
    try {
      const file = (await req.formData()).get('video');
      if (!(file instanceof File) || !file.size) throw new Error('sem vídeo');
      const cache = await caches.open(SHARED);
      await cache.put(SHARED_KEY, new Response(file, { headers: {
        'Content-Type': file.type || 'video/mp4', 'X-Nome': encodeURIComponent(file.name || 'video.mp4'), 'X-Hora': String(Date.now()) } }));
      return Response.redirect('/?compartilhado=1', 303);
    } catch {
      return Response.redirect('/?compartilhado=erro', 303);
    }
  })());
});
