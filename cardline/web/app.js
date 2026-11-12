'use strict';
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const norm = s => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem('cardline:' + k)) ?? d; } catch { return d; } },
  set(k, v) { try { localStorage.setItem('cardline:' + k, JSON.stringify(v)); } catch {} },
};
// o alerta do cardline, no lugar do confirm() e do alert() do navegador (Apple, HIG Alerts): o título curto diz a
// situação, o texto vem só quando ajuda, e o botão diz o verbo da ação (nunca "OK" para confirmar). O Cancelar fica à
// esquerda, sem ser o padrão; Esc e o toque fora também cancelam. Abre por cima de outro diálogo (é outro <dialog>).
// `danger` só quando a ação apaga algo. Resolve true quando a pessoa escolhe a ação.
function ask(title, { text = '', ok = 'OK', cancel = 'Cancelar', danger = false } = {}) {
  return new Promise(resolve => {
    const d = document.createElement('dialog');
    let value = false;
    d.className = 'dlg ask';
    d.setAttribute('aria-labelledby', 'ask-title');
    d.innerHTML = `<div class="askbody"><h2 id="ask-title">${esc(title)}</h2>${[].concat(text).filter(Boolean).map(t => `<p>${esc(t)}</p>`).join('')}
      <div class="actions">${cancel ? `<button type="button" class="btn ghost" data-ask="">${esc(cancel)}</button>` : ''}
        <button type="button" class="btn${danger ? ' danger' : ''}" data-ask="1">${esc(ok)}</button></div></div>`;
    d.addEventListener('click', ev => {
      const b = ev.target.closest('[data-ask]');
      if (b) value = !!b.dataset.ask;
      if (b || ev.target === d) d.close();  // o toque fora (no fundo: o conteúdo todo está no .askbody) cancela
    });
    d.addEventListener('close', () => { d.remove(); resolve(value); });
    document.body.append(d);
    d.showModal();
  });
}
const notice = (title, text = '') => ask(title, { text, cancel: null });  // só informa: um botão, o OK
// atualiza o HTML de um container só quando mudou (não reinicia vídeo, foco, <details>...)
const patch = (el, html) => { if (el._html === html) return false; el.innerHTML = html; el._html = html; return true; };

const S = { meta: null, col: { cards: {}, owned: [] }, runs: [], runsAll: [], run: null, runId: null, cur: 'USD', files: [],
            xhr: null, me: null, viewAs: null, game: 'lorcana', trades: [], trade: null, tradeId: null };
const RO = () => !!S.viewAs;  // vendo o perfil de outra pessoa (público ou compartilhado com você): só visualização
const RORUN = () => RO() && !S.me?.admin;  // na pipeline, o administrador faz tudo, mesmo vendo a de outra pessoa
// cardline.com.br/@handle: o servidor diz na página de quem é o perfil; o endereço (com "@" ou "%40") é a reserva
const PROFILE = document.body.dataset.profile
  || (decodeURIComponent(location.pathname).match(/^\/@([^/]+)/) || [])[1] || '';
if (PROFILE && location.pathname !== `/@${PROFILE}`) history.replaceState(null, '', `/@${PROFILE}${location.hash}`);
const profileUrl = h => `${location.host}/@${h}`;

const OWN = /^\/api\/(runs\/\d+\/(admin-rerun|cards\/[^/]+(\/options)?$)|auth\/|shares\/|trades|people|notifications|push|profile(?!s)|my-lists|templates|feed|follow|events|comments|rankings|pet\/|lists\/\d+\/(cards\/|copy))/;  // a conta, os compartilhamentos, as negociações, pôr uma carta nas suas listas e copiar uma lista são sempre de quem entrou
async function api(path, opts = {}) {
  // o administrador mexe na pipeline de outra pessoa: o que muda vai como ele (sem o cabeçalho de "ver como"), o resto vai com ele
  const own = OWN.test(path) || (S.me?.admin && /^(POST|PUT|PATCH|DELETE)$/i.test(opts.method || 'GET') && /^\/api\/runs\/\d+/.test(path));
  if (S.viewAs && !own) opts = { ...opts, headers: { ...opts.headers, 'X-Cardline-Owner': String(S.viewAs.id) } };
  const r = await fetch(path, opts);
  const body = await r.json().catch(() => null);
  if (!r.ok) {
    if (r.status === 401 && !own && !(PROFILE && !S.me)) showLogin();  // a sessão venceu ou foi encerrada em outra aba
    const d = body?.detail;
    const err = new Error(typeof d === 'string' ? d : d?.message || r.statusText);
    err.detail = d;
    throw err;
  }
  return body;
}

// ---- formatação ----
const nf = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const sym = cur => cur === 'BRL' ? 'R$' : 'US$';
function money(usd, sign = false) {
  if (usd == null) return '—';
  const v = usd * (S.meta.rates[S.cur] ?? 1);
  const s = `${sym(S.cur)} ${nf.format(Math.abs(v))}`;
  return sign ? `${v >= 0 ? '+' : '−'}${s}` : `${v < 0 ? '−' : ''}${s}`;
}
const pctTxt = (now, base) => base ? `${now >= base ? '+' : '−'}${Math.abs((now - base) / base * 100).toFixed(0)}%` : '';
const cls = v => v > 0.004 ? 'up' : v < -0.004 ? 'down' : '';
const dt = s => s ? new Date(s).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—';
const dtShort = s => new Date(s).toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
const localInput = d => new Date(d - d.getTimezoneOffset() * 60e3).toISOString().slice(0, 16);  // valor de <input type=datetime-local>
function dur(a, b) {
  if (!a) return '';
  const s = Math.max(0, Math.round(((b ? new Date(b) : new Date()) - new Date(a)) / 1000));
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}min ${s % 60}s`;
}
const TRASH = '<svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/></svg>';
const BROOM = '<svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 10V4a2 2 0 0 1 4 0v6"/><path d="M5 14v-1a3 3 0 0 1 3-3h8a3 3 0 0 1 3 3v1"/><path d="M5 14h14l1.5 6.5a1 1 0 0 1-1 1.5h-15a1 1 0 0 1-1-1.5Z"/><path d="M9 22l.8-4M15 22l-.8-4"/></svg>';  // a vassoura do Sanitizar
const PENCIL = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/></svg>';
const STATUS = { queued: 'Na fila', running: 'Rodando', done: 'Concluída', failed: 'Falhou', interrupted: 'Interrompida', stale: 'Desatualizada',
  held: 'Aguardando limite' };
const STEP_ICON = { pending: '', running: '•', done: '✓', skipped: '–', failed: '!', stale: '↻' };
const active = r => r.status === 'queued' || r.status === 'running';
// ---- jogos: Lorcana, Magic e Pokémon; raridades, cores e rótulos de cada um vêm de /api/meta ----
let GAMES = {};
// o detalhe aberto numa negociação: {t, i} (só leitura, com o exemplar que está nela). A carta pode ser de outro jogo que o
// escolhido na coleção, então os rótulos do detalhe (raridade, cor, foil) vêm do jogo dela
let tradeView = null;
const curGame = () => tradeView?.game || S.game;
const G = (g = curGame()) => GAMES[g] || GAMES.lorcana;
const gameOf = code => /^mtg-/.test(code || '') ? 'magic' : /^pkm-/.test(code || '') ? 'pokemon' : 'lorcana';
const ofGame = r => (r.game || 'lorcana') === S.game;
const rar = (r, g = curGame()) => G(g).rar[r] || { label: r || '?', color: '#999', rank: -1 };
const inkLabel = (ink, g = curGame()) => (ink || '—').split('/').map(i => G(g).ink[i]?.label || i).join(' / ');
const foilTag = (g = curGame()) => G(g).foil_label === 'Foil' ? 'FOIL' : 'REVERSE';
// o selo do acabamento: a foil (ou o reverse holo) da cópia, ou a holo que a carta do Pokémon tem de nascença
const finishTag = (e, cls = 'foiltag') => e.foil ? `<span class="${cls}">${foilTag()}</span>` : e.c?.finish === 'holo' ? `<span class="${cls} holo">HOLO</span>` : '';
// o acabamento que a impressão tem no catálogo (`db.finish_of`): a que só existe foil fica com a chave ligada, a que nunca é foil
// (no Pokémon, a que não tem reverse holo) com a chave desligada, e a nota diz por quê
function finishRule(c, game) {
  const g = G(game), fl = g.foil_label.toLowerCase();
  if (c.finish === 'foil' || g.foil_only.includes(c.rarity))
    return { fixed: true, on: true, note: g.foil_only.includes(c.rarity) ? `${rar(c.rarity, game).label} é sempre ${fl}.` : `Esta impressão só existe em ${fl}.` };
  if (c.finish === 'holo') return { fixed: true, on: false, note: `Esta carta só sai holo: o brilho é dela, e ela não existe em ${fl}.` };
  if (c.finish === 'normal') return { fixed: true, on: false, note: `Esta impressão não existe em ${fl}.` };
  return { fixed: false, on: false, note: '' };
}
const finishSwitch = (id, c, game, foil) => { const f = finishRule(c, game); return formSwitch(id, esc(G(game).foil_label), f.fixed ? f.on : foil, f.fixed); };
const cardName = (c, lang) => lang === 'pt' && c.name_pt ? c.name_pt : c.name;  // a cópia em português, com o nome dela
const langLabel = lang => lang === 'pt' ? 'Português' : 'Inglês';  // a cópia sem idioma é a inglesa
const yearOf = code => (S.meta.sets.find(x => x.code === code)?.released_at || '').slice(0, 4);  // o ano em que o set saiu
const LANG_PT = '<span class="langtag" title="Cópia em português">PT</span>';
// o estado de conservação do exemplar (NM, LP...) e quanto do mercado ele vale nele; sem estado, vale como NM
const condOf = code => S.meta.conditions.find(k => k.code === code);
const condFactor = code => condOf(code)?.factor ?? 1;
const condPill = code => code ? `<span class="condpill" title="${esc(condOf(code)?.label || code)}">${esc(code)}</span>` : '';
const TYPE_PT = { Pokemon: 'Pokémon', Trainer: 'Treinador', Energy: 'Energia', Basic: 'Básico', Stage1: 'Estágio 1', Stage2: 'Estágio 2',
  Supporter: 'Apoiador', Tool: 'Ferramenta', Stadium: 'Estádio', Special: 'Especial', Normal: 'Básica', MEGA: 'Mega', VMAX: 'VMAX', VSTAR: 'VSTAR' };
const typeLabel = t => (t || '—').split(' · ').map(x => curGame() === 'pokemon' ? TYPE_PT[x] || x : x).join(' · ');
function img(c, large, lang) {
  const pt = lang === 'pt' && (c.img_pt || c.local_pt);
  const src = pt ? (c.img_pt || c.local_pt) : large ? (c.img_large || c.img) : c.img;
  const local = pt ? c.local_pt : c.local;
  const fb = local ? ` data-fallback="${esc(local)}" onerror="if(this.dataset.fallback){this.src=this.dataset.fallback;delete this.dataset.fallback}"` : '';
  return `<img loading="lazy" src="${esc(src)}" alt="${esc(cardName(c, lang))}${c.version ? ' - ' + esc(c.version) : ''}"${fb}>`;
}

// ---- tema e moeda: quem entrou escolhe no menu da foto (Preferências); quem visita sem conta, no topo ----
const applyTheme = t => {
  if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme;
  renderBrand();
};
// a marca do topo segue o jogo e o tema que estão na tela: brand/<jogo>-<tema>-icon.png e -word.png
const shownTheme = () => document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
function renderBrand() {
  const game = GAMES?.[S.game] ? S.game : 'lorcana', theme = shownTheme();
  document.documentElement.dataset.game = game;  // o fundo do estilo vidro usa as cores do jogo
  for (const part of ['icon', 'word']) {
    const el = $(`#brand-${part}`), src = `/brand/${game}-${theme}-${part}.png`;
    if (el && el.getAttribute('src') !== src) el.src = src;
  }
}
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', renderBrand);  // o tema automático mudou no aparelho

// a barra de baixo do celular: rolando para baixo, a ação principal se recolhe; rolando para cima, ela volta
(function dockScroll() {
  let last = scrollY;
  addEventListener('scroll', () => {
    const y = scrollY;
    if (Math.abs(y - last) < 8) return;
    $('#dock').classList.toggle('min', y > last && y > 80);
    last = y;
  }, {passive: true});
})();

// a lente que escorre: nos seletores, nas abas e no menu de baixo, a opção marcada fica numa lente só (.glider), que vai
// de uma opção para a outra como líquido (a borda da frente sai na frente, o vidro estica e afina no caminho, passa um
// pouco do ponto e assenta). Segue o aria-pressed/aria-current, mude o atributo ou redesenhe o grupo; só com o glass.css.
// A posição fica guardada pelo nome do grupo (aria-label e o id mais perto), não pelo elemento: um grupo redesenhado
// pelo patch() (o filtro das pipelines, as opções do vídeo) é um elemento novo e escorre do lugar do antigo
(function glide() {
  if (!getComputedStyle(document.documentElement).getPropertyValue('--lens').trim()) return;
  const GROUPS = '.seg, .docktabs, nav.tabs';
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  const isOn = el => el.getAttribute('aria-pressed') === 'true' || el.getAttribute('aria-current') === 'page';
  const last = new Map(), watched = new WeakSet();
  const key = group => `${group.closest('[id]')?.id || ''}|${group.getAttribute('aria-label') || group.className}`;
  const sizes = new ResizeObserver(entries => entries.forEach(e => sync(e.target, false)));
  const place = (g, b) => Object.assign(g.style, { left: `${b.x}px`, top: `${b.y}px`, width: `${b.w}px`, height: `${b.h}px` });
  function liquid(from, to) {
    const right = to.x > from.x, mix = (a, b, t) => a + (b - a) * t;
    const edges = (front, back) => {  // a posição das duas bordas (0 = de onde sai, 1 = aonde chega)
      const fl = from.x, fr = from.x + from.w, tl = to.x, tr = to.x + to.w;
      const [l, r] = right ? [mix(fl, tl, back), mix(fr, tr, front)] : [mix(fl, tl, front), mix(fr, tr, back)];
      return { left: `${l}px`, width: `${Math.max(r - l, 8)}px` };
    };
    return [
      { ...edges(0, 0), transform: 'scaleY(1)', offset: 0 },
      { ...edges(.8, .2), transform: 'scaleY(.84)', offset: .4 },
      { ...edges(1.06, .9), transform: 'scaleY(.95)', offset: .72 },
      { ...edges(1, 1), transform: 'scaleY(1)', offset: 1 },
    ];
  }
  function sync(group, animate) {
    const on = [...group.children].find(isOn);
    let g = group.querySelector(':scope > .glider');
    if (!on) { g?.remove(); group.classList.remove('glides'); last.delete(key(group)); return; }
    const to = { x: on.offsetLeft, y: on.offsetTop, w: on.offsetWidth, h: on.offsetHeight };
    if (!to.w) return;  // escondido (o menu de baixo no computador): ajeita quando aparecer
    if (!g) {
      g = document.createElement('i');
      g.className = 'glider';
      g.setAttribute('aria-hidden', 'true');
      group.prepend(g);
    }
    if (!watched.has(group)) { watched.add(group); sizes.observe(group); }
    group.classList.add('glides');
    const from = last.get(key(group));
    last.set(key(group), to);
    place(g, to);
    if (animate && from && from.x !== to.x && !still.matches) {
      g.getAnimations().forEach(a => a.cancel());
      g.animate(liquid(from, to), { duration: 850, easing: 'cubic-bezier(.35, .6, .3, 1)' });
    }
  }
  new MutationObserver(records => {
    const groups = new Set();
    for (const r of records) {
      const el = r.type === 'attributes' ? r.target.parentElement : r.target;
      if (el?.matches?.(GROUPS)) groups.add(el);
      for (const n of r.addedNodes || []) {  // um trecho redesenhado: os grupos que vieram nele
        if (n.nodeType !== 1) continue;
        if (n.matches(GROUPS)) groups.add(n);
        n.querySelectorAll(GROUPS).forEach(gr => groups.add(gr));
      }
    }
    groups.forEach(gr => sync(gr, true));
  }).observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['aria-pressed', 'aria-current'] });
  addEventListener('load', () => document.querySelectorAll(GROUPS).forEach(gr => sync(gr, false)));
})();
applyTheme(store.get('theme', null));
const setTheme = t => { applyTheme(t); store.set('theme', t); };  // null: o do sistema
$('#theme').onclick = () => {
  const cur = document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  setTheme(cur === 'dark' ? 'light' : 'dark');
};
function setCurrency(cur) { S.cur = cur; store.set('currency', cur); renderAll(); }
function renderCurrency() {
  const curs = Object.keys(S.meta.rates);
  $('#currency').hidden = curs.length < 2;
  $('#currency').innerHTML = curs.map(c => `<button data-cur="${c}" aria-pressed="${c === S.cur}">${sym(c)}</button>`).join('');
}
$('#currency').onclick = e => {
  const b = e.target.closest('[data-cur]'); if (b) setCurrency(b.dataset.cur);
};
// uma linha de grupo nos ajustes: o rótulo à esquerda e o valor ou o controle à direita (como os Ajustes do iPhone)
const setRow = (k, v, cls = '') => `<div${cls ? ` class="${cls}"` : ''}><span class="k">${k}</span><span class="v">${v}</span></div>`;
const setNote = text => `<p class="kvnote">${text}</p>`;
// o "i" ao lado de um rótulo ou título: abre um popover curto, com a seta no botão (docs/design.md, "O botão de informação")
const INFO = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v6"/><circle class="dot" cx="12" cy="7.6" r=".6"/></svg>';
const ALERT = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4.2 3.4 19h17.2z"/><path d="M12 10v4.4"/><circle class="dot" cx="12" cy="16.9" r=".9"/></svg>';
const infoBtn = (text, label = 'Mais informações') => `<button type="button" class="infobtn" data-info="${esc(text)}" aria-label="${esc(label)}" aria-expanded="false">${INFO}</button>`;
// o card de explicação de uma tela (docs/design.md, "Card de explicação"): o ícone "i", um título, uma ou mais linhas de
// texto (todas do mesmo tamanho e cor) e o ✕, que guarda no navegador (localStorage) que a pessoa já leu: fechar o
// navegador não traz o card de volta.
// Mais de uma explicação na tela são cards separados, juntos num `tipGroup`, cada um com o seu ✕.
// `lines` são HTML: escape o que vem de fora
const tipClosed = id => store.get('tip:' + id, false) === true;
const tipCard = (id, title, ...lines) => tipClosed(id) ? '' : `<aside class="tipcard" data-tip="${esc(id)}" aria-label="${esc(title)}">
  <span class="tipicon">${INFO}</span>
  <div><b class="tiptitle">${esc(title)}</b>${lines.filter(Boolean).map(x => `<p>${x}</p>`).join('')}</div>
  <button type="button" class="tipclose" data-tip-close aria-label="Fechar: ${esc(title)}">✕</button></aside>`;
const tipGroup = (...cards) => cards.join('') ? `<div class="tipgroup">${cards.join('')}</div>` : '';
document.addEventListener('click', ev => {
  const card = ev.target.closest('[data-tip-close]')?.closest('.tipcard');
  if (!card) return;
  store.set('tip:' + card.dataset.tip, true);
  const group = card.parentElement;
  card.classList.add('out');
  setTimeout(() => { card.remove(); if (group.classList.contains('tipgroup') && !group.children.length) group.remove(); }, 220);
});
let infoOpen = null, infoAt = 0;  // o botão do popover aberto: só um por vez
function closeInfo() {
  const old = document.querySelector('.infopop:not(.out)');
  if (old) { old.id = ''; old.classList.add('out'); setTimeout(() => old.remove(), 200); }  // some encolhendo, como abriu
  if (infoOpen) infoOpen.setAttribute('aria-expanded', 'false');
  infoOpen = null;
}
function openInfo(btn) {
  const same = infoOpen === btn;
  closeInfo(); closeMenu();
  if (same) return;
  const pop = document.createElement('div');  // na camada superior (popover nativo): ali o vidro desfoca o que passa atrás
  pop.className = 'infopop'; pop.setAttribute('role', 'note'); pop.id = 'infopop'; pop.setAttribute('popover', 'manual');
  pop.textContent = btn.dataset.info;
  (btn.closest('dialog') || document.body).append(pop);
  pop.showPopover();
  const b = btn.getBoundingClientRect(), w = Math.min(300, innerWidth - 24), cx = b.left + b.width / 2;
  const left = Math.max(12, Math.min(innerWidth - w - 12, cx - w / 2));
  const up = b.bottom + 8 + pop.offsetHeight > innerHeight - 12 && b.top - 8 - pop.offsetHeight > 12;  // sem espaço embaixo: abre para cima
  Object.assign(pop.style, { width: `${w}px`, left: `${left}px`, top: `${up ? b.top - 8 - pop.offsetHeight : b.bottom + 8}px` });
  pop.style.setProperty('--ax', `${cx - left}px`); pop.style.setProperty('--ay', up ? 'calc(100% + 8px)' : '-8px');
  btn.setAttribute('aria-expanded', 'true'); btn.setAttribute('aria-describedby', 'infopop');
  infoOpen = btn; infoAt = Date.now();
}
document.querySelectorAll('[data-infotext]').forEach(el => {  // o "i" dos textos fixos do index.html: o texto fica no atributo
  const row = document.createElement('span');
  row.className = 'rowtitle';
  el.replaceWith(row);
  row.append(el);
  row.insertAdjacentHTML('beforeend', infoBtn(el.dataset.infotext, `Sobre: ${el.textContent}`));
});
document.addEventListener('click', ev => {  // toca no "i" abre; toca fora fecha
  const b = ev.target.closest('.infobtn');
  if (b) { ev.preventDefault(); openInfo(b); } else if (infoOpen && !ev.target.closest('.infopop')) closeInfo();
});
document.addEventListener('scroll', () => { if (infoOpen && Date.now() - infoAt > 400) closeInfo(); }, true);  // o botão sai do lugar: o popover fecha
document.addEventListener('keydown', ev => {  // Esc fecha só o popover, e o diálogo fica
  if (ev.key === 'Escape' && infoOpen) { ev.preventDefault(); ev.stopPropagation(); const b = infoOpen; closeInfo(); b.focus(); }
}, true);
// o menu de um botão (docs/design.md, "Menu do botão"): o botão `data-menu="nome"` abre as opções de `MENUS[nome]()`, cada
// uma com o título (um verbo) e uma linha que explica o que acontece. A opção é um link (`href`) ou uma ação (`run`).
// Mesmo vidro do popover do "i", um aberto por vez; fecha com o toque fora, o Esc, a rolagem e a escolha de uma opção
const MENU_CHEVRON = '<svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>';  // o chevron do botão que abre um menu
const MENUS = {};
let menuOpen = null, menuAt = 0;
function closeMenu(focus = false) {
  const old = document.querySelector('.menupop:not(.out)');
  if (old) { old.id = ''; old.classList.add('out'); setTimeout(() => old.remove(), 200); }
  if (menuOpen) { menuOpen.setAttribute('aria-expanded', 'false'); if (focus) menuOpen.focus(); }
  menuOpen = null;
}
function openMenu(btn) {
  const same = menuOpen === btn;
  closeMenu(); closeInfo();
  if (same) return;
  const items = MENUS[btn.dataset.menu](btn);
  const pop = document.createElement('div');
  pop.className = 'menupop'; pop.setAttribute('role', 'menu'); pop.id = 'menupop'; pop.setAttribute('popover', 'manual');
  pop.setAttribute('aria-label', btn.textContent.trim());
  const choices = items.filter(x => !x.head).length;
  pop.innerHTML = (choices > 12 ? '<input type="search" class="menusearch" placeholder="Buscar" aria-label="Buscar nas opções">' : '') + items.map((x, i) => {
    if (x.head) return `<div class="menuhead" role="presentation">${esc(x.head)}</div>`;
    const inner = `<b>${esc(x.title)}</b>${x.text ? `<small>${esc(x.text)}</small>` : ''}`;
    const body = x.icon ? `${x.icon}<span>${inner}</span>` : inner, cls = x.icon ? ' withicon' : '';
    if (x.on != null) return `<button type="button" class="menuitem${cls}${x.on ? ' on' : ''}" role="menuitemradio" aria-checked="${x.on}" data-run="${i}">${body}</button>`;
    return x.href ? `<a class="menuitem${cls}" role="menuitem" href="${esc(x.href)}">${body}</a>`
      : `<button type="button" class="menuitem${cls}" role="menuitem" data-run="${i}">${body}</button>`;
  }).join('');
  pop._items = items;
  pop.classList.toggle('long', items.length > 7);  // muitas opções (os sets): o menu rola por dentro
  const search = pop.querySelector('.menusearch');
  if (search) search.oninput = () => {  // com muitas opções, o campo de cima filtra pelo texto (como digitar no select)
    const q = norm(search.value.trim());
    pop.querySelectorAll('.menuitem').forEach(el => { el.hidden = !!q && !norm(el.textContent).includes(q); });
    pop.querySelectorAll('.menuhead').forEach(h => {  // o título do grupo some junto com as opções dele
      let n = h.nextElementSibling, any = false;
      for (; n && !n.classList.contains('menuhead'); n = n.nextElementSibling) any ||= !n.hidden;
      h.hidden = !any;
    });
  };
  (btn.closest('dialog') || document.body).append(pop);
  pop.showPopover();
  // o seletor (e o jogo) abre a partir do começo do botão, com pelo menos a largura dele; os outros menus, alinhados ao fim
  const b = btn.getBoundingClientRect(), fromStart = btn.dataset.menu === 'select' || btn.dataset.menuStart != null;
  const w = Math.min(fromStart ? Math.max(b.width, 240) : 300, 400, innerWidth - 24);
  const left = Math.max(12, Math.min(innerWidth - w - 12, fromStart ? b.left : b.right - w));
  const up = b.bottom + 8 + pop.offsetHeight > innerHeight - 12 && b.top - 8 - pop.offsetHeight > 12;
  Object.assign(pop.style, { width: `${w}px`, left: `${left}px`, top: `${up ? b.top - 8 - pop.offsetHeight : b.bottom + 8}px` });
  pop.style.setProperty('--ax', `${fromStart ? Math.max(24, b.left + 24 - left) : Math.min(w - 24, b.right - 24 - left)}px`); pop.style.setProperty('--ay', up ? 'calc(100% + 8px)' : '-8px');
  btn.setAttribute('aria-expanded', 'true'); btn.setAttribute('aria-controls', 'menupop');
  menuOpen = btn; menuAt = Date.now();
  if (!menuByPointer) (search || pop.querySelector('.menuitem.on') || pop.querySelector('.menuitem')).focus();  // pelo teclado, o foco cai na busca, na escolhida ou na primeira
  pop.querySelector('.menuitem.on')?.scrollIntoView({ block: 'nearest' });
}
let menuByPointer = true;
document.addEventListener('click', ev => {
  const b = ev.target.closest('[data-menu]');
  const item = ev.target.closest('.menupop .menuitem');
  if (b) { ev.preventDefault(); menuByPointer = ev.detail > 0; openMenu(b); return; }
  if (item) {
    const run = item.dataset.run != null ? item.closest('.menupop')._items[+item.dataset.run].run : null;
    closeMenu();
    if (run) run();
  } else if (menuOpen && !ev.target.closest('.menupop')) closeMenu();
});
document.addEventListener('keydown', ev => {
  if (!menuOpen) return;
  const items = [...document.querySelectorAll('.menupop:not(.out) .menuitem:not([hidden])')], i = items.indexOf(document.activeElement);
  if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); closeMenu(true); }
  else if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
    ev.preventDefault();
    if (items.length) items[i < 0 && ev.key === 'ArrowUp' ? items.length - 1 : (i + (ev.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length].focus();
  } else if (ev.key === 'Tab') closeMenu();
}, true);
document.addEventListener('scroll', ev => { if (menuOpen && Date.now() - menuAt > 400 && !ev.target.closest?.('.menupop')) closeMenu(); }, true);
// o seletor em menu (docs/design.md, "Seletor em menu"): em todo o app, cada <select> vira um botão no estilo do "+ Adicionar"
// (o escolhido e o chevron) que abre as opções no mesmo menu, com a escolhida marcada; nada do seletor do sistema. O select fica
// escondido e continua dono do valor: ler e mudar `.value`, trocar as opções, o `hidden`, o `input` e o `change` funcionam como
// antes. A opção de valor vazio é uma escolha ("Todos os sets"), menos no select com `data-ph`, onde ela só dá o nome ao botão
const SELECT_VALUE = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value');
let menuSelectN = 0;
const menuChoice = (sel, o) => !o.disabled && !o.hidden && !(o.value === '' && sel.dataset.ph != null);
MENUS.select = btn => {
  const sel = btn._select, items = [];
  const opt = o => ({ title: o.textContent.trim(), text: o.dataset.text || '', on: o.selected && menuChoice(sel, o),
    run: () => {
      SELECT_VALUE.set.call(sel, o.value); syncMenuSelect(sel);
      sel.dispatchEvent(new Event('input', { bubbles: true })); sel.dispatchEvent(new Event('change', { bubbles: true }));
    } });
  for (const el of sel.children) {
    if (el.tagName === 'OPTGROUP') {
      const os = [...el.children].filter(o => menuChoice(sel, o));
      if (os.length) items.push({ head: el.label }, ...os.map(opt));
    } else if (menuChoice(sel, el)) items.push(opt(el));
  }
  return items;
};
function syncMenuSelect(sel) {
  const btn = sel._menuBtn, o = sel.selectedOptions[0];
  if (!btn) return;
  btn.querySelector('span').textContent = o ? o.textContent.trim() : sel.options[0]?.textContent.trim() || 'Escolher';
  btn.disabled = sel.disabled || ![...sel.options].some(x => menuChoice(sel, x));
  btn.hidden = sel.hidden;
}
function menuSelect(sel) {
  if (sel._menuBtn || sel.multiple) return;
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = `fieldbtn menusel ${sel.className}`.trim();  // as classes do select (grow, cur) valem no botão
  btn.id = sel.id ? `${sel.id}-menu` : `menusel-${++menuSelectN}`;
  btn.dataset.menu = 'select';
  btn.setAttribute('aria-haspopup', 'menu'); btn.setAttribute('aria-expanded', 'false');
  const label = sel.getAttribute('aria-label') || (sel.id && document.querySelector(`label[for="${CSS.escape(sel.id)}"]`)?.textContent.trim());
  if (label) btn.setAttribute('aria-label', label);
  btn.innerHTML = `<span></span>${MENU_CHEVRON}`;
  btn._select = sel; sel._menuBtn = btn;
  sel.classList.add('menusrc');  // escondido pela classe: o `hidden` do select é de quem o usa, e o botão o segue
  sel.after(btn);
  if (sel.id) document.querySelectorAll(`label[for="${CSS.escape(sel.id)}"]`).forEach(l => { l.htmlFor = btn.id; });
  Object.defineProperty(sel, 'value', { configurable: true, get() { return SELECT_VALUE.get.call(this); },
    set(v) { SELECT_VALUE.set.call(this, v); syncMenuSelect(this); } });
  new MutationObserver(() => syncMenuSelect(sel)).observe(sel, { childList: true, subtree: true, attributes: true, attributeFilter: ['disabled', 'hidden'] });
  syncMenuSelect(sel);
}
new MutationObserver(muts => {
  for (const m of muts) for (const n of m.addedNodes) {
    if (n.nodeType !== 1) continue;
    for (const sel of n.matches('select') ? [n] : n.querySelectorAll('select')) menuSelect(sel);
  }
}).observe(document.body, { childList: true, subtree: true });
document.querySelectorAll('select').forEach(menuSelect);  // os da página (os filtros da coleção, a nova pipeline)
function prefsSection() {  // a moeda e o tema, no menu da foto: valem neste aparelho
  const curs = Object.keys(S.meta.rates), theme = store.get('theme', null);
  const curName = { USD: 'US$', BRL: 'R$' };
  return `<section class="prefs">${kvHead('Preferências' + infoBtn('Valem neste aparelho. Os valores em real usam a cotação do dia; o tema automático segue o do aparelho.'))}<div class="kv">
    ${curs.length > 1 ? setRow('Moeda', `<span class="seg" role="group" aria-label="Moeda">${curs.map(c =>
      `<button type="button" data-pref-cur="${c}" aria-pressed="${c === S.cur}">${curName[c] || sym(c)}</button>`).join('')}</span>`) : ''}
    ${setRow('Tema', `<span class="seg" role="group" aria-label="Tema">${[[null, 'Automático'], ['light', 'Claro'], ['dark', 'Escuro']].map(([k, label]) =>
      `<button type="button" data-pref-theme="${k || ''}" aria-pressed="${(theme || '') === (k || '')}">${label}</button>`).join('')}</span>`)}
  </div></section>`;
}
document.addEventListener('click', ev => {  // as escolhas do menu da foto
  const cur = ev.target.closest('[data-pref-cur]'), theme = ev.target.closest('[data-pref-theme]');
  if (!cur && !theme) return;
  if (cur) setCurrency(cur.dataset.prefCur);
  if (theme) setTheme(theme.dataset.prefTheme || null);
  const box = ev.target.closest('section');
  box.outerHTML = prefsSection();
});

// ---- dados da coleção ----
let entries = [];
function buildEntries() {
  entries = S.col.owned.filter(o => (S.col.cards[o.card].game || 'lorcana') === S.game).map(o => {
    const c = S.col.cards[o.card], code = shortCode(c.set);
    return { ...o, c, value: o.copies.reduce((s, x) => s + (o.price ?? 0) * condFactor(x.condition), 0), last: o.copies.reduce((m, x) => x.added > m ? x.added : m, ''),
             text: norm(`${c.name} ${c.name_pt || ''} ${c.version || ''} ${code}/${c.number} ${code}-${c.number}`) };
  });
}

// o cartão de um número (Estatísticas, Admin): rótulo em caixa alta, o número e o detalhe cinza, em grade de duas colunas no celular
const statCard = (label, value, sub, cls = '') => `<div class="stat ${cls}"><small>${label}</small><b class="num">${value}</b>${sub ? `<span class="breakdown">${sub}</span>` : ''}</div>`;
function renderStats() {
  const total = entries.reduce((s, e) => s + e.value, 0);
  const qty = entries.reduce((s, e) => s + e.qty, 0);
  const paidRuns = S.runs.filter(r => r.kind === 'abertura' && r.paid_usd != null && r.value_now != null);
  const invested = paidRuns.reduce((s, r) => s + r.paid_usd, 0);
  const result = paidRuns.reduce((s, r) => s + r.value_now, 0) - invested;
  // de onde vem o valor da coleção: aberturas, cadastros ou cartas avulsas
  const kindOf = Object.fromEntries(S.runs.map(r => [r.id, r.kind]));
  const origin = { abertura: 0, cadastro: 0, avulsa: 0 };
  for (const e of entries) for (const x of e.copies) origin[x.run ? kindOf[x.run] || 'abertura' : 'avulsa'] += e.price ?? 0;
  const parts = [['abertura', 'de aberturas'], ['cadastro', 'de cadastros'], ['avulsa', 'avulsas']].filter(([k]) => origin[k] > 0);
  const breakdown = parts.length > 1 ? parts.map(([k, label]) => `${money(origin[k])} ${label}`).join(' · ') : '';
  const cards = list => list.map(([c, k, v, sub]) => statCard(k, v, sub, c)).join('');
  patch($('#stats'), cards([  // a aba Coleção
    ['main', 'Valor das cartas', money(total), breakdown], ['', 'Cartas', qty], ['', 'Únicas', new Set(entries.map(e => e.card)).size],
    ['', G().foil_label === 'Foil' ? 'Foils' : 'Reverse holos', entries.filter(e => e.foil).reduce((s, e) => s + e.qty, 0)]]));
  patch($('#stats-open'), cards([  // a aba Aberturas
    ['main', 'Investido em boosters', paidRuns.length ? money(invested) : '—'],
    ['', 'Resultado das aberturas', paidRuns.length ? `<span class="${cls(result)}">${money(result, true)}</span>` : '—'],
    ['', 'Aberturas com valor pago', paidRuns.length]]));
  const brl = S.meta.rates.BRL;
  const source = { lorcana: 'Lorcast', magic: 'Scryfall', pokemon: 'TCGdex' }[S.game];
  $('#updated').textContent = `Preços de mercado TCGplayer via ${source}, atualizados em ${dt(G().prices_updated_at || S.meta.prices_updated_at)}` +
    (brl ? ` · US$ 1 = R$ ${nf.format(brl)} (${S.meta.rate_day.split('-').reverse().join('/')})` : '') + '.';
  const n = S.runsAll.filter(active).length + S.jobs.filter(active).length;
  $('#active-badge').hidden = !n;
  $('#active-badge').textContent = n ? `${n} rodando` : '';
  $('#dock-active-badge').hidden = !n;
}

// ---- o Início: o feed de quem você segue, os rankings e os seus números (docs/decisoes.md, "Início, seguir e rankings") ----
// No seu endereço: Feed | Rankings | Seus números. No perfil de outra pessoa: a atividade dela (o cartão do perfil com o
// Seguir e os cards dela) e os números dela. O feed e os rankings são sempre de quem entrou (as rotas ficam no OWN).
let homeTab = store.get('hometab', 'feed');
const HOME_TABS = ['feed', 'rankings', 'bichinho', 'numeros'];
let feedScope = store.get('feedscope', 'seguindo'), rankScope = store.get('rankscope', 'seguindo');
S.feed = null; S.ranks = null; S.youRank = null; S.follows = null; S.suggested = null; S.feedAt = 0;
const pageOwner = () => RO() ? S.viewAs.id : S.me?.user?.id;
// o link de algo de outra conta abre no endereço dela; o da própria página, aqui mesmo
const userHref = (u, hash = '') => u.id === pageOwner() ? (hash || '#/inicio') : `/@${encodeURIComponent(u.handle)}${hash}`;
const gameShort = key => S.meta.games.find(g => g.key === key)?.short || key;
const gameIcon = key => `<img class="gameicon" src="/brand/${esc(key)}-${shownTheme()}-icon.png" alt="${esc(gameShort(key))}" title="${esc(gameShort(key))}">`;
const plural = (n, one, many) => `${nint(n)} ${n === 1 ? one : many}`;

function renderHomeTabs() {
  if (RO() && homeTab === 'rankings') homeTab = 'feed';
  const tight = matchMedia('(max-width: 359px)').matches;  // com quatro abas, "Seus números" saía cortado no celular estreito
  const labels = RO() ? { feed: 'Atividade', numeros: 'Números' } : { feed: 'Feed', numeros: tight ? 'Números' : 'Seus números' };
  document.querySelectorAll('#home-tabs [data-hometab]').forEach(b => {
    b.setAttribute('aria-pressed', String(b.dataset.hometab === homeTab));
    if (labels[b.dataset.hometab]) b.textContent = labels[b.dataset.hometab];
  });
  document.querySelectorAll('#view-resumo [data-home]').forEach(el => { el.hidden = el.dataset.home !== homeTab; });
  $('#home-title').textContent = RO() ? 'Perfil' : 'Início';
  const n = RO() ? 0 : S.follows?.requests?.length || 0;  // os pedidos para seguir esperando o seu aceite
  $('#home-badge').hidden = !n; $('#home-badge').textContent = n || '';
  $('#dock-home-badge').hidden = !n;
}
function setHomeTab(tab) {
  homeTab = HOME_TABS.includes(tab) ? tab : 'feed';
  if (!RO()) store.set('hometab', homeTab);
  renderHomeTabs(); syncUrl(); loadHome();
}
async function loadHome() {  // o que a aba do Início precisa: o feed (e quem segue), os rankings ou os números
  if (currentView() !== 'resumo') return;
  if (homeTab === 'numeros') { refreshSocialStats(1800); pollTasks(); loadHistory(); return; }
  if (homeTab === 'rankings') return loadRankings();
  if (homeTab === 'bichinho') return loadPet();
  if (RO()) loadHistory();  // a linha do valor no cartão do perfil da pessoa
  return loadFeed();
}
async function loadFeed(more = false) {
  S.feedAt = Date.now();
  try {
    const offset = more && S.feed?.next ? S.feed.next : 0;
    const page = await api(RO() ? `/api/activity?offset=${offset}` : `/api/feed?scope=${feedScope}&offset=${offset}`);
    S.feed = { key: RO() ? `u${S.viewAs.id}` : feedScope, items: more ? [...(S.feed?.items || []), ...page.items] : page.items, next: page.next };
    if (S.me?.user && !RO()) {
      S.follows = await api('/api/follows');
      Object.assign(S.me.user, { followers: S.follows.followers.length, following: S.follows.following.length });
      S.suggested = S.follows.following.length < 3 ? await api('/api/people/suggested') : [];
      S.youRank = S.follows.following.length ? (await api(`/api/rankings?game=${S.game}&scope=seguindo&board=valor`)).boards[0] : null;
    }
  } catch (e) { S.feed = { key: '', items: [], next: null, error: e.message }; }
  renderHome();
}
async function loadRankings() {
  try { S.ranks = await api(`/api/rankings?game=${S.game}&scope=${rankScope}`); }
  catch (e) { S.ranks = { error: e.message }; }
  renderHome();
}
function renderHome() {
  renderHomeTabs();
  if (currentView() !== 'resumo' || !S.meta) return;
  if (homeTab === 'feed' && !feedPlaying()) renderFeed();  // com um vídeo tocando, o redesenho do polling o pararia
  if (homeTab === 'rankings') renderRankings();
  if (homeTab === 'bichinho') renderPet();
}

// o valor de hoje, a mudança em 7 dias e a linha dos últimos 30 dias (do mesmo histórico do "Valor da coleção por data")
function valueTrend() {
  const rows = (S.history?.value || []).map(p => ({ day: p.day, v: (p.cards_usd || 0) + (p.sealed_usd || 0) }));
  if (!rows.length) return null;
  const last = rows.at(-1), week = new Date(Date.now() - 7 * 864e5).toISOString().slice(0, 10);
  const base = rows.filter(r => r.day <= week).at(-1) || rows[0];
  return { now: last.v, change: last.v - base.v, since: base.day <= week ? null : base.day, rows: rows.slice(-30) };
}
// a linha pequena do valor, sem eixos (como a da lista de ações do iPhone): o desenho mostra a tendência, o número está ao lado
function sparkline(rows, id) {
  if (rows.length < 2) return '';
  const W = 120, H = 40, min = Math.min(...rows.map(r => r.v)), max = Math.max(...rows.map(r => r.v)), span = max - min || 1;
  const pts = rows.map((r, i) => [i / (rows.length - 1) * (W - 4) + 2, H - 4 - (r.v - min) / span * (H - 8)]);
  return `<svg class="spark" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true">${areaUnder(id, pts, 'var(--s-now)', H)}
    <polyline points="${pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' ')}" fill="none" stroke="var(--s-now)" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
    <circle cx="${pts.at(-1)[0].toFixed(1)}" cy="${pts.at(-1)[1].toFixed(1)}" r="3" fill="var(--s-now)"/></svg>`;
}
function valueBlock(label) {  // o valor da coleção do jogo com a mudança da semana e a linha
  const t = valueTrend();
  if (!t) return `<div class="youvalue"><small>${label}</small><b class="num">${money(0)}</b><span class="muted">Nenhuma carta de ${esc(G().short)} ainda.</span></div>`;
  const ch = `<span class="${cls(t.change)}">${money(t.change, true)}</span> ${t.since ? `desde ${dayShort(t.since)}` : 'em 7 dias'}`;
  return `<div class="youvalue"><small>${label}</small><b class="num">${money(t.now)}</b><span>${ch}</span></div>${sparkline(t.rows, 'spark-value')}`;
}
const followCounts = (followers, following, own) => {
  const txt = `<b>${nint(followers || 0)}</b> ${followers === 1 ? 'seguidor' : 'seguidores'} · <b>${nint(following || 0)}</b> seguindo`;
  return own ? `<button type="button" class="linkbtn followcounts" data-follows-open>${txt}</button>` : `<span class="followcounts">${txt}</span>`;
};
function youCard() {  // o seu resumo no topo do feed: quem segue, a sua posição e os selos (o valor fica em Seus números)
  const u = S.me.user, r = S.youRank?.me;
  const rank = r && S.youRank.count > 1 ? `<span class="yourank">${r.rank}º no valor entre quem você segue${r.hidden ? ' (só você vê)' : ''}</span>` : '';
  return `<section class="panel youcard">
    ${S.prof?.champions?.length ? `<div class="champs">${champBadges(S.prof.champions)}</div>` : ''}
    <div class="youfoot">${followCounts(u.followers, u.following, true)}${rank}
      <button type="button" class="linkbtn" data-hometab="numeros">Seus números ›</button></div></section>`;
}
function followButton(p) {  // o Seguir do perfil: segue, pedido enviado (perfil privado) ou seguindo
  if (!S.me?.user) return `<a class="btn" href="/" data-return="/@${esc(p.handle)}${esc(location.hash)}">Entrar para seguir</a>`;
  if (p.follow === 'ok') return '<button type="button" class="btn ghost" data-follow="off">Seguindo</button>';
  if (p.follow === 'pending') return '<button type="button" class="btn ghost" data-follow="off">Pedido enviado</button>';
  return '<button type="button" class="btn" data-follow="on">Seguir</button>';
}
const CHAMP_MONTHS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
const champBadges = list => (list || []).map(c => `<span class="kindchip champ" title="Primeiro lugar no ranking “${esc(c.title)}” de ${esc(gameShort(c.game))}">🏆 ${esc(c.title)} · ${CHAMP_MONTHS[+c.month.slice(5) - 1]}</span>`).join('');
function renderHomeValue() {  // o topo de Seus números: o valor da coleção do jogo (cartas e selados), a semana e a linha
  const box = $('#home-value');
  if (box) patch(box, S.history ? `<section class="panel youcard"><div class="youtop">${valueBlock(`Valor da coleção de ${esc(G().short)}`)}</div></section>` : '');
}
function profileCard() {  // o perfil de outra pessoa: a foto, o nome, quem segue, os selos e o Seguir
  const p = S.prof, v = S.viewAs;
  return `<section class="panel profilecard">
    <div class="proftop">${avatar(v, 'big')}<div class="profwho"><b>${esc(v.name || '@' + v.handle)}</b>
      <span class="muted">@${esc(v.handle)}${p.follows_me ? ' · segue você' : ''}</span>${followCounts(p.followers, p.following, false)}</div>
      <div class="profact">${followButton(p)}</div></div>
    ${p.champions?.length ? `<div class="champs">${champBadges(p.champions)}</div>` : ''}
    <div class="youtop">${valueBlock(`Valor da coleção de ${esc(G().short)}`)}</div></section>`;
}
function requestsCard() {  // os pedidos para seguir o seu perfil privado, no topo do feed
  const reqs = S.follows?.requests || [];
  if (!reqs.length) return '';
  return `<section class="panel tradegroup"><div class="blockhead"><h3>Pedidos para seguir</h3><span class="kindchip">${reqs.length}</span></div>
    <ul class="slist listrows">${reqs.map(p => `<li>${personRow(p, `pediu ${ago(p.since)}`)}
      <span class="rowacts"><button type="button" class="btn ghost small" data-accept="${p.id}">Aceitar</button>
      <button type="button" class="linkbtn" data-refuse="${p.id}">Recusar</button></span></li>`).join('')}</ul>
    <p class="kvnote">Quem você aceitar vê o seu perfil, como num compartilhamento. Dá para tirar depois, em seguidores.</p></section>`;
}
const personRow = (p, sub) => `<a class="runrow userrow personrow" href="/@${encodeURIComponent(p.handle)}">${avatar(p, 'row')}
  <span class="rinfo"><span class="rtitle"><b>${esc(p.name || '@' + p.handle)}</b></span><small><span>@${esc(p.handle)}</span>${sub ? ` · <span>${esc(sub)}</span>` : ''}</small></span></a>`;
function suggestionsCard() {
  const list = S.suggested || [];
  if (!list.length) return '';
  return `<section class="panel tradegroup"><div class="blockhead"><h3>Quem seguir</h3></div>
    <ul class="slist listrows">${list.map(p => `<li>${personRow(p, plural(p.cards, 'carta', 'cartas'))}
      <span class="rowacts"><button type="button" class="btn ghost small" data-follow-id="${esc(p.handle)}">Seguir</button></span></li>`).join('')}</ul></section>`;
}

// ---- o vídeo publicado nas redes, embutido: o player da rede só carrega quando a pessoa toca (até lá, a capa com o
// play), então quem só rola o feed não recebe cookies das redes. Sem autoplay: o play dentro do player da rede é o que
// conta como visualização no YouTube (o que começa sozinho não conta) ----
const NETS_ORDER = ['youtube', 'instagram', 'tiktok'];
function embedOf(p) {
  if (!p || p.privacy === 'private') return null;
  const url = p.url || '';
  if (p.network === 'youtube') {
    const id = /^[\w-]{11}$/.test(p.post_id || '') ? p.post_id : url.match(/(?:v=|youtu\.be\/|shorts\/|embed\/)([\w-]{11})/)?.[1];
    return id ? { net: 'youtube', label: 'YouTube', src: `https://www.youtube-nocookie.com/embed/${id}?playsinline=1&rel=0` } : null;
  }
  if (p.network === 'instagram') {
    const code = url.match(/instagram\.com\/(?:[\w.]+\/)?(?:reels?|p|tv)\/([\w-]+)/)?.[1];
    return code ? { net: 'instagram', label: 'Instagram', src: `https://www.instagram.com/p/${code}/embed/`, tall: true } : null;
  }
  if (p.network === 'tiktok') {
    const id = url.match(/video\/(\d+)/)?.[1] || (/^\d+$/.test(p.post_id || '') ? p.post_id : null);
    return id ? { net: 'tiktok', label: 'TikTok', src: `https://www.tiktok.com/embed/v2/${id}`, tall: true } : null;
  }
  return null;
}
const embedsOf = posts => NETS_ORDER.map(n => embedOf(posts?.[n])).filter(Boolean);
S.playing = new Map();  // onde a pessoa tocou para assistir: o card (ou a pipeline) → a rede
S.playRatio = new Map();  // a proporção da capa (vídeo em pé ou deitado), para o player do YouTube
S.slideAt = new Map();  // o story → o slide à vista (o redesenho do feed volta a ele)
const feedPlaying = () => [...S.playing.keys()].some(k => k.startsWith('ev'));
function netFrame(e, ratio) {
  const style = e.tall ? '' : ` style="--ar:${ratio || 16 / 9}"`;
  return `<div class="netframe${e.tall ? ' tall' : ratio && ratio < 1 ? ' upright' : ''}"${style}><iframe src="${esc(e.src)}" title="Vídeo no ${e.label}"
    allow="encrypted-media; picture-in-picture; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>`;
}
function netMedia(key, embeds, poster) {  // a capa com o play (ou o player, depois do toque) e, com mais redes, a escolha
  const on = embeds.find(e => e.net === S.playing.get(key));
  const first = embeds[0];
  const main = on ? netFrame(on, S.playRatio.get(key)) : `<button type="button" class="netplay" data-netplay="${esc(key)}" data-net="${first.net}" aria-label="Assistir no ${first.label}">
      ${poster ? `<img loading="lazy" src="${esc(poster)}" alt="">` : ''}<span class="playbtn" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M8 5.5v13l11-6.5z"/></svg></span>
      <span class="netname">Assistir no ${first.label}</span></button>`;
  const others = embeds.length > 1 ? `<div class="netpick">${embeds.filter(e => e !== (on || first)).map(e =>
    `<button type="button" class="btn ghost small" data-netplay="${esc(key)}" data-net="${e.net}">▶ ${e.label}</button>`).join('')}</div>` : '';
  return main + others;
}
document.addEventListener('click', ev => {  // tocar para assistir: carrega o player da rede no lugar da capa
  const b = ev.target.closest('[data-netplay]');
  if (!b) return;
  const img = b.querySelector('img');
  if (img?.naturalWidth) S.playRatio.set(b.dataset.netplay, img.naturalWidth / img.naturalHeight);
  S.playing.set(b.dataset.netplay, b.dataset.net);
  if (currentView() === 'run') renderRun(); else renderFeed();
});

// um card do feed: quem, quando e o jogo em cima; o que aconteceu (título, a capa ou o leque); os números em colunas, como
// a atividade do Strava; e a reação de um toque embaixo
function feedTitle(x) {
  const sets = (x.sets || []).map(setTitle).join(', ');
  if (x.kind === 'run' && x.run_kind === 'abertura') return x.packs ? `Abriu ${plural(x.packs, 'booster', 'boosters')}${sets ? ` de ${esc(sets)}` : ''}` : `Abriu boosters${sets ? ` de ${esc(sets)}` : ''}`;
  if (x.kind === 'run' && x.run_kind === 'cadastro' && x.lists?.length === 1) {  // direto numa lista: "cadastrou o deck “X” com 60 cartas"
    const l = x.lists[0];
    return `Cadastrou ${l.kind === 'deck' ? 'o deck' : 'a coleção'} “${esc(l.name)}” com ${plural(x.cards, 'carta', 'cartas')}`;
  }
  if (x.kind === 'run' && x.run_kind === 'cadastro' && x.lists?.length) return `Cadastrou ${plural(x.cards, 'carta', 'cartas')} em ${x.lists.map(l => `“${esc(l.name)}”`).join(', ').replace(/, ([^,]*)$/, ' e $1')}`;
  if (x.kind === 'run' && x.run_kind === 'deck') return `${({ video: 'O vídeo', carousel: 'O carrossel' })[x.output] || 'A imagem'} ${x.list_kind === 'colecao' ? 'da coleção' : 'do deck'} “${esc(x.list_name || '')}”`;
  if (x.kind === 'run' && x.run_kind === 'cadastro') return `Cadastrou ${plural(x.cards, 'carta', 'cartas')}${sets ? ` de ${esc(sets)}` : ''}`;
  if (x.kind === 'run') return `Registrou ${plural(x.items, 'selado', 'selados')}${x.names?.length ? `: ${x.names.map(([n, k]) => `${k}× ${esc(n)}`).join(', ')}` : ''}`;
  const what = x.list_kind === 'deck' ? 'o deck' : 'a lista';
  if (x.kind === 'list') return x.pct >= 100 ? `Completou ${what} “${esc(x.name)}”` : `${what[0].toUpperCase()}${what.slice(1)} “${esc(x.name)}” chegou a ${x.pct}%`;
  if (x.kind === 'cards') return `A coleção de ${esc(gameShort(x.game))} passou de ${plural(x.n, 'carta', 'cartas')}`;
  if (x.kind === 'value') return `A coleção de ${esc(gameShort(x.game))} passou de US$ ${nint(x.usd)}`;
  if (x.kind === 'trade') { const o = x.sides.find(sd => sd.user.id !== x.user.id)?.user; return `Fechou uma troca com ${esc(o ? o.name || '@' + o.handle : '?')}`; }
  return '';
}
const feedStat = (label, value, sub = '') => `<div><small>${label}</small><b class="num">${value}</b>${sub ? `<span>${sub}</span>` : ''}</div>`;
function feedBody(x, href) {
  if (x.kind === 'run') {
    const media = x.poster ? `<img class="fcposter" loading="lazy" src="${esc(x.poster)}" alt="">`
      : x.cover?.length ? `<span class="runfan n${x.cover.length}${x.run_kind === 'lacrados' ? ' packs' : ''}">${x.cover.map(t => `<img loading="lazy" src="${esc(t)}" alt=""${x.run_kind === 'lacrados' ? ' class="pack"' : ''}>`).reverse().join('')}</span>` : '';
    const best = x.best ? feedStat('Melhor carta', money(x.best.price), `${esc(x.best.name)}${x.best.foil ? ` (${esc(G().foil_label)})` : ''}`) : '';
    const stats = x.run_kind === 'abertura'
      ? feedStat('Pago', x.paid_usd != null ? money(x.paid_usd) : '—', x.paid_market ? 'preço de mercado' : '')
        + feedStat('Saiu', money(x.value_open), x.paid_usd ? `<span class="${cls(x.value_open - x.paid_usd)}">${money(x.value_open - x.paid_usd, true)}</span>` : '') + best
      : x.run_kind === 'cadastro' ? feedStat('Cartas', nint(x.cards)) + feedStat('Valor hoje', money(x.value_now)) + best
      : feedStat('Itens', nint(x.items)) + feedStat('Valor no registro', money(x.value_open));
    const nets = embedsOf(x.posts);  // publicado nas redes: a capa vira o player da rede (tocar para assistir)
    const body = nets.length ? `<div class="fcmedia poster">${netMedia(`ev${x.id}`, nets, x.poster)}</div>`
      : `<a class="fcbody" href="${href}">${media ? `<div class="fcmedia${x.poster ? ' poster' : ''}">${media}</div>` : ''}</a>`;
    return `${body}<div class="fcstats">${stats}</div>`;
  }
  if (x.kind === 'trade') {  // as duas pessoas lado a lado: o leque do que cada uma entregou, o total e os nomes
    return `<div class="fctrade">${x.sides.map(sd => {
      const imgs = sd.gives.filter(i => i.img).slice(0, 3);
      const names = sd.gives.slice(0, 3).map(i => `${esc(i.name)}${i.foil ? ` (${esc(G().foil_label)})` : ''}`).join(', ') + (sd.gives.length > 3 ? ` e mais ${sd.gives.length - 3}` : '');
      return `<div><small>${esc(sd.user.name || '@' + sd.user.handle)} entregou</small>
        ${imgs.length ? `<span class="runfan n${imgs.length}">${imgs.map(i => `<img loading="lazy" src="${esc(i.img)}" alt=""${i.sealed ? ' class="pack"' : ''}>`).reverse().join('')}</span>` : ''}
        <b class="num">${money(sd.usd)}</b><span>${plural(sd.gives.length, 'item', 'itens')}: ${names || 'nada'}</span></div>`;
    }).join('')}</div>`;
  }
  if (x.kind === 'list') {
    const p = Math.min(100, Math.round(x.have / x.total * 100));
    return `<a class="fcbody fclist" href="${href}"><div class="bar"><i style="width:${p}%"></i></div><small class="muted">${nint(x.have)} de ${plural(x.total, 'carta', 'cartas')}</small></a>`;
  }
  return '';
}
// ---- o card de uma pipeline como um story (Reels, Shorts, TikTok): o conteúdo ocupa o card, em pé; quem e o que vão por
// cima, em cima e embaixo, e as ações numa coluna à direita. O conteúdo é um carrossel das cartas, da que mais vale para a
// que menos vale (como o leque), em 2,5D como as cartas da capa do vídeo, e o vídeo das redes, quando publicado, no fim ----
const reactBtn = x => `<button type="button" class="react${x.ignite ? ' ignite' : ''}" data-react="${x.id}" aria-pressed="${x.reacted}"
  aria-label="${x.reacted ? 'Tirar a sua reação' : 'Reagir com fogo'}${x.reactions ? ` (${x.reactions})` : ''}" ${S.me?.user ? '' : 'disabled'}><span class="fire" aria-hidden="true">🔥</span>${x.reactions ? `<span class="n">${nint(x.reactions)}</span>` : ''}</button>`;
function slideInterest(x, sl, i) {  // o "Tenho interesse" da carta, no estado que o servidor mandou
  if (sl.state === 'free') return `<button type="button" class="btn ghost small" data-feed-interest="${x.id}:${i}">Tenho interesse</button>`;
  if (sl.state === 'trade') { const t = openTradeWith(x.user.id); return `<a class="btn ghost small on" href="${t ? tradeHref(t.id) : myHome() + '#/negociacoes'}">✓ Na negociação</a>`; }
  if (sl.state === 'locked') return `<span class="slidelock">${LOCK} Reservada</span>`;
  return '';
}
function cardSlide(x, sl, i) {
  if (sl.sealed) return `<div class="slide pack">${sl.crop ? `<img loading="lazy" src="${esc(sl.crop)}" alt="">` : ''}
    <div class="slidecap"><b>${esc(sl.name)}</b><span>${money(sl.price)}</span></div></div>`;
  const img = sl.img || sl.crop;
  // o toque na carta abre o detalhe dela ali mesmo, no Início (sem sair do feed)
  return `<div class="slide">${img ? `<button type="button" class="c3d${sl.foil ? ' foil' : ''}" data-feed-card="${x.id}:${i}" aria-label="Ver ${esc(sl.name)}"><img loading="lazy" src="${esc(img)}" alt="">${sl.qty > 1 ? `<span class="slideqty num" aria-label="${sl.qty} cópias">${sl.qty}</span>` : ''}</button>` : ''}
    <div class="slidecap"><b>${esc(sl.name)}</b><span>${money(sl.price)}${sl.foil ? ` · ${esc(G().foil_label)}` : ''}</span>${slideInterest(x, sl, i)}</div></div>`;
}
function storyMeta(x) {  // a linha dos números embaixo do título
  if (x.run_kind === 'abertura') {
    const res = x.paid_usd && x.value_open != null ? ` <span class="${cls(x.value_open - x.paid_usd)}">(${money(x.value_open - x.paid_usd, true)})</span>` : '';
    return `${x.paid_usd != null ? `Pago ${money(x.paid_usd)} · ` : ''}Saiu ${money(x.value_open)}${res}`;
  }
  if (x.run_kind === 'cadastro') return `${plural(x.cards, 'carta', 'cartas')} · ${money(x.value_now)} hoje`;
  if (x.run_kind === 'deck') return `${plural(x.cards, 'carta', 'cartas')} · vale ${money(x.value_open ?? x.value_now)}`;
  return `${plural(x.items, 'item', 'itens')}${x.value_open != null ? ` · ${money(x.value_open)}` : ''}`;
}
const RAIL_OPEN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5.5 15.5 12 9 18.5" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>';
const BUBBLE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 5.5h14a1.5 1.5 0 0 1 1.5 1.5v8.5A1.5 1.5 0 0 1 19 17h-8l-4.5 3.5V17H5a1.5 1.5 0 0 1-1.5-1.5V7A1.5 1.5 0 0 1 5 5.5z" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round"/></svg>';
// o botão dos comentários (abre a lista e o campo) e os balões que sobem por cima do story, como os comentários de uma live
const talkBtn = x => `<button type="button" class="react talk" data-comments="${x.id}" aria-label="Comentários${x.comments ? ` (${x.comments})` : ''}">
  <span class="fire" aria-hidden="true">${BUBBLE}</span>${x.comments ? `<span class="n">${nint(x.comments)}</span>` : ''}</button>`;
// a bolinha dos comentários (como as cabeças de conversa): a foto de quem comentou e a fala ao lado, trocando de pessoa a
// cada 6 s. A pessoa arrasta a bolinha para onde quiser; ela gruda na borda esquerda ou direita e fica naquela altura em
// todos os cards (o lugar fica guardado neste aparelho). Tocar abre os comentários
const HEAD_EVERY = 6000;
S.headAt = new Map();  // o card → o comentário à vista na bolinha
const headPlace = () => { const p = store.get('chathead', null); return { side: p?.side === 'right' ? 'right' : 'left', y: Math.min(1, Math.max(0, +p?.y || .55)) }; };
function chatHead(x) {
  const list = x.recent || [];
  if (!list.length) return '';
  const key = `ev${x.id}`, at = (S.headAt.get(key) || 0) % list.length, pos = headPlace();
  return `<div class="chathead" data-head="${key}" data-ev="${x.id}" data-side="${pos.side}" style="--y:${pos.y.toFixed(3)}">
    <button type="button" class="headface" aria-label="Comentários (${x.comments}): abrir">${list.map((c, k) =>
      `<span class="face${k === at ? ' on' : ''}">${avatar(c.user, 'head')}</span>`).join('')}</button>
    <span class="saying" aria-hidden="true">${list.map((c, k) => `<span class="say${k === at ? ' on' : ''}"><b>${esc(c.user.handle)}</b> ${esc(c.text)}</span>`).join('')}</span></div>`;
}
setInterval(() => {  // a próxima pessoa em cada bolinha à vista (parada enquanto é arrastada ou com a aba escondida)
  if (document.hidden) return;
  document.querySelectorAll('.chathead:not(.dragging)').forEach(head => {
    const faces = head.querySelectorAll('.face'), says = head.querySelectorAll('.say');
    if (faces.length < 2) return;
    const r = head.getBoundingClientRect();
    if (r.bottom < 0 || r.top > innerHeight) return;
    const k = ((S.headAt.get(head.dataset.head) || 0) + 1) % faces.length;
    S.headAt.set(head.dataset.head, k);
    faces.forEach((f, i) => f.classList.toggle('on', i === k));
    says.forEach((f, i) => f.classList.toggle('on', i === k));
  });
}, HEAD_EVERY);
document.addEventListener('pointerdown', ev => {  // arrastar a bolinha: solta, ela desliza com uma mola até a borda
  const head = ev.target.closest('.chathead');
  if (!head || ev.button > 0) return;
  const story = head.closest('.story'), sr = story.getBoundingClientRect(), hr = head.getBoundingClientRect();
  const fr = head.querySelector('.headface').getBoundingClientRect();
  // o limite é o da foto, não o da bolinha com a fala (que some no arraste): com a fala comprida, ela não passava do meio
  const start = { x: ev.clientX, y: ev.clientY, face: fr.left - sr.left, offset: fr.left - hr.left, top: hr.top - sr.top };
  const TOP = 56, BOTTOM = 200, GAP = { left: 10, right: 70 };  // fora do topo (quem), do rodapé e da coluna das ações
  head._stopSettle?.();  // pegou de novo no meio da mola: continua de onde está
  let moved = false, last = { x: ev.clientX, t: ev.timeStamp }, vx = 0;
  head.setPointerCapture(ev.pointerId);
  const move = e => {
    const dx = e.clientX - start.x, dy = e.clientY - start.y;
    if (!moved && Math.hypot(dx, dy) < 6) return;
    moved = true;
    head.style.width = `${hr.width}px`;  // a largura de antes: perto da borda direita, a fala espremida mudaria a bolinha
    head.classList.add('dragging');
    if (e.timeStamp > last.t) vx = .6 * vx + .4 * (e.clientX - last.x) / (e.timeStamp - last.t);  // px/ms, suavizada
    last = { x: e.clientX, t: e.timeStamp };
    head.style.left = `${Math.max(4, Math.min(sr.width - fr.width - 4, start.face + dx)) - start.offset}px`;
    head.style.right = 'auto';
    head.style.top = `${Math.max(TOP, Math.min(sr.height - BOTTOM, start.top + dy))}px`;
  };
  const up = () => {
    head.removeEventListener('pointermove', move);
    head.removeEventListener('pointerup', up);
    head.removeEventListener('pointercancel', up);
    if (!moved) return;
    head._dragged = true;  // o clique que vem logo depois do soltar não abre os comentários (o próximo toque, sim)
    setTimeout(() => { head._dragged = false; }, 80);
    const r = head.getBoundingClientRect(), face = head.querySelector('.headface').getBoundingClientRect();
    // o lado: onde a bolinha estaria um pouco depois, com o embalo do dedo (jogar para o outro lado funciona)
    const aim = face.left + face.width / 2 - sr.left + vx * 180;
    const place = { side: aim > sr.width / 2 ? 'right' : 'left',
      y: Math.min(1, Math.max(0, (r.top - sr.top - TOP) / Math.max(1, sr.height - TOP - BOTTOM))) };
    store.set('chathead', place);
    // troca o lado sem a foto sair do lugar (a fala passa para o outro lado dela) e desliza com a mola até a borda
    const faceLeft = face.left - sr.left;
    head.dataset.side = place.side;
    head.style.left = `${place.side === 'right' ? faceLeft - (r.width - face.width) : faceLeft}px`;
    head.classList.remove('dragging');
    void head.offsetWidth;  // o lugar de partida da mola
    head.classList.add('settling');
    head.style.left = `${place.side === 'right' ? sr.width - GAP.right - r.width : GAP.left}px`;
    const ended = e => { if (e.target === head && e.propertyName === 'left') done(); };
    const stop = () => {
      head.removeEventListener('transitionend', ended);
      clearTimeout(timer);
      head._stopSettle = null;
    };
    const done = () => {
      stop();
      head.classList.remove('settling');
      head.style.left = head.style.right = head.style.top = head.style.width = '';
      head.style.setProperty('--y', place.y.toFixed(3));
    };
    const timer = setTimeout(done, 700);  // com o "reduzir movimento" não há transição
    head.addEventListener('transitionend', ended);
    head._stopSettle = () => {
      stop();
      const now = head.getBoundingClientRect(), box = story.getBoundingClientRect();
      head.style.left = `${now.left - box.left}px`;
      head.style.top = `${now.top - box.top}px`;
      head.classList.remove('settling');
    };
    document.querySelectorAll('.chathead').forEach(h => {  // vale para todas as bolinhas da página
      if (h === head) return;
      h.dataset.side = place.side;
      h.style.setProperty('--y', place.y.toFixed(3));
    });
  };
  head.addEventListener('pointermove', move);
  head.addEventListener('pointerup', up);
  head.addEventListener('pointercancel', up);
});
// a moldura do story: o conteúdo (os slides), quem e quando em cima, o título e os números embaixo, as ações à direita
function storyShell(x, { slides, label, meta, href, hrefLabel, extra = '', nets = [] }) {
  const key = `ev${x.id}`, playing = nets.some(e => e.net === S.playing.get(key));
  const total = slides.length, at = Math.min(S.slideAt.get(key) || 0, total - 1);
  return `<article class="feedcard storycard" data-ev="${x.id}">
    <div class="story${playing ? ' playing' : ''}" data-story="${key}">
      <div class="slides" tabindex="0" aria-label="${esc(label)}">${slides.join('')}</div>
      <header class="ov top"><a class="fcwho" href="${esc(userHref(x.user))}">${avatar(x.user, 'small')}<span><b>${esc(x.user.name || '@' + x.user.handle)}</b>
        <small>@${esc(x.user.handle)} · ${ago(x.at)}</small></span></a>
        ${total > 1 ? `<span class="count" aria-hidden="true">${at + 1}/${total}</span>` : ''}${gameIcon(x.game)}</header>
      ${chatHead(x)}
      <div class="ov bot"><h3 class="fctitle">${feedTitle(x)}</h3>${meta ? `<p class="storymeta">${meta}</p>` : ''}</div>
      <div class="rail">${reactBtn(x)}${talkBtn(x)}${href ? `<a class="railbtn" href="${href}" aria-label="${hrefLabel}" title="${hrefLabel}">${RAIL_OPEN}</a>` : ''}${extra}</div>
      ${total > 1 ? `<button type="button" class="slnav prev" data-slnav="-1" aria-label="Anterior">‹</button><button type="button" class="slnav next" data-slnav="1" aria-label="Próxima">›</button>` : ''}
    </div></article>`;
}
function storyCard(x, href) {
  const key = `ev${x.id}`, nets = embedsOf(x.posts);
  let slides;
  if (x.binder?.pages?.length) {  // o cadastro do fichário: o próprio fichário, fechado na capa, para folhear (no lugar do carrossel)
    const bk = { ...x.binder, cover: x.binder.cover || { name: 'Fichário', color: '#1c1c1e' } }, bkey = `feed${x.id}`;
    const act = i => `data-feed-card="${x.id}:b${i}"`;
    bindBook(null, bkey, bk, act, renderFeed);
    slides = [`<div class="slide bookslide">${bookHtml(bk, bkey, act, { bar: false, story: true })}</div>`];
  } else {
    slides = (x.slides || []).map((sl, i) => cardSlide(x, sl, i));
    // a exportação: a imagem (ou o vídeo, que toca ali mesmo) é o primeiro slide; as cartas vêm depois
    if (x.video) slides.unshift(`<div class="slide export"><video src="${esc(x.video)}" poster="${esc(x.poster || '')}" controls playsinline preload="none"></video></div>`);
    else if (x.image) slides.unshift(`<div class="slide export"><a href="${esc(x.image)}" target="_blank" rel="noopener"><img loading="lazy" src="${esc(x.image)}" alt="A imagem de “${esc(x.list_name || '')}”"></a></div>`);
    if (x.more) slides.push(`<a class="slide more" href="${href}"><b>+${nint(x.more)}</b><span>${x.more === 1 ? 'carta' : 'cartas'}: ver a pipeline</span></a>`);
  }
  if (nets.length) slides.push(`<div class="slide video">${netMedia(key, nets, x.poster)}</div>`);
  return storyShell(x, { slides, nets, href, hrefLabel: 'Ver a pipeline', meta: storyMeta(x),
    label: x.run_kind === 'deck' ? `${x.video ? 'O vídeo' : 'A imagem'} e as cartas, da que mais vale para a que menos vale`
      : `${x.run_kind === 'lacrados' ? 'Os selados' : 'As cartas'}, da que mais vale para a que menos vale`,
    extra: nets.length ? `<button type="button" class="railbtn" data-story-video="${key}" aria-label="Ir para o vídeo no ${nets[0].label}">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l11-6.5z"/></svg></button>` : '' });
}
// o monte de cartas ao fundo de um story (o marco, a lista); `miss` apaga a carta que falta. Cada carta balança no seu
// ritmo (a duração e o começo saem do lugar dela, sem repetir entre vizinhas), para o monte não mexer todo junto
const sway = i => `--t:${(6 + (i * 37) % 17 / 4).toFixed(2)}s;--d:-${((i * 53) % 29 / 3).toFixed(2)}s`;
const cardPile = list => `<div class="pile" aria-hidden="true">${list.map((c, i) => {
  const src = typeof c === 'string' ? c : c.img, miss = typeof c === 'object' && !c.have;
  return `<span class="c3d still${miss ? ' miss' : ''}" style="--k:${i};${sway(i)}"><img src="${esc(src)}" alt=""></span>`;  // sem lazy: girado e fora da borda, o monte não carregava
}).join('')}</div>`;
// o leque na frente do story da lista: as cartas dela que a pessoa já tem e que mais valem (até três), em 2,5D
const listFront = list => {
  const got = list.filter(c => c.have).slice(0, 3);
  return got.length ? `<div class="msfan n${got.length}" aria-hidden="true">${got.map((c, i) =>
    `<span class="fanslot"><span class="c3d" style="${sway(i + 3)}"><img src="${esc(c.img)}" alt=""></span></span>`).reverse().join('')}</div>` : '';
};
// a lista que avançou: a porcentagem e a barra por cima das cartas dela (as que a pessoa tem, e apagadas as que faltam)
function listStory(x, href) {
  const deck = x.list_kind === 'deck', done = x.pct >= 100, p = Math.min(100, Math.round(x.have / x.total * 100));
  const slide = `<div class="slide milestone">${cardPile(x.bg || [])}
    <div class="msfront">${listFront(x.bg || [])}<small>${deck ? 'Deck' : 'Coleção'} “${esc(x.name)}”</small><b class="num">${done ? (deck ? 'Completo' : 'Completa') : `${x.pct}%`}</b>
      <div class="msbar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${p}"><i style="width:${p}%"></i></div>
      <span class="msnow">${nint(x.have)} de ${plural(x.total, 'carta', 'cartas')}</span></div></div>`;
  return storyShell(x, { slides: [slide], label: `A lista ${x.name}`, href, hrefLabel: 'Ver a lista' });
}
// o marco da coleção: o gráfico do valor (ou das cartas) por cima de um monte das cartas da pessoa, em 2,5D e paradas
function milestoneStory(x) {
  const value = x.kind === 'value', rows = x.chart || [];
  const fmtv = v => value ? money(v) : nint(Math.round(v));
  const W = 300, H = 120, vs = rows.map(r => r.v), min = Math.min(...vs, value ? x.usd : x.n) * .9, max = Math.max(...vs, 1);
  const pts = rows.map((r, i) => [rows.length > 1 ? i / (rows.length - 1) * (W - 8) + 4 : W / 2, H - 6 - (r.v - min) / ((max - min) || 1) * (H - 16)]);
  const goal = H - 6 - ((value ? x.usd : x.n) - min) / ((max - min) || 1) * (H - 16);
  const chart = pts.length > 1 ? `<svg class="mschart" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
      ${areaUnder(`ms-${x.id}`, pts, 'var(--story-ink)', H)}
      <line x1="0" x2="${W}" y1="${goal.toFixed(1)}" y2="${goal.toFixed(1)}" class="msgoal"/>
      <polyline points="${pts.map(([a, b]) => `${a.toFixed(1)},${b.toFixed(1)}`).join(' ')}" fill="none" stroke="var(--story-ink)" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>` : '';
  const pile = cardPile(x.bg || []);
  const big = value ? `US$ ${nint(x.usd)}` : plural(x.n, 'carta', 'cartas');
  const slide = `<div class="slide milestone">${pile}
    <div class="msfront"><small>${value ? 'Valor da coleção' : 'Cartas na coleção'}</small><b class="num">${big}</b>${chart}
      ${rows.length ? `<span class="msnow">${fmtv(rows.at(-1).v)} em ${dayShort(rows.at(-1).day)}</span>` : ''}</div></div>`;
  return storyShell(x, { slides: [slide], label: 'O marco da coleção', href: esc(userHref(x.user, `#/colecao?jogo=${x.game}`)), hrefLabel: 'Ver a coleção' });
}
// o carrossel: o slide à vista anima a carta (só ele, para não animar o feed inteiro), o contador acompanha, e o redesenho
// do feed (o polling, uma reação) volta ao mesmo slide
function storyAt(el) {
  const slides = el.querySelector('.slides'), w = slides.clientWidth || 1, i = Math.round(slides.scrollLeft / w);
  S.slideAt.set(el.dataset.story, i);
  const count = el.querySelector('.count');
  if (count) count.textContent = `${i + 1}/${slides.children.length}`;
  [...slides.children].forEach((sl, k) => sl.classList.toggle('live', k === i));
}
function syncStories(box) {
  box.querySelectorAll('.story').forEach(el => {
    const slides = el.querySelector('.slides'), want = (S.slideAt.get(el.dataset.story) || 0) * slides.clientWidth;
    if (Math.abs(slides.scrollLeft - want) > 2) slides.scrollTo({ left: want, behavior: 'instant' });
    storyAt(el);
  });
}
document.addEventListener('scroll', ev => {  // o scroll não sobe: o ouvinte de captura pega o de cada carrossel
  if (ev.target.classList?.contains('slides')) storyAt(ev.target.closest('.story'));
}, true);
function feedItem(x) {
  const hash = x.kind === 'run' ? `#/pipelines/${x.run}` : x.kind === 'list' ? `#/colecao/listas/${x.list}` : '';
  const href = esc(hash ? userHref(x.user, `${hash}${hash.includes('?') ? '&' : '?'}jogo=${x.game}`) : userHref(x.user));
  // a troca abre só para quem participou (as negociações ficam no seu endereço)
  const mine = x.kind === 'trade' && S.me?.user && x.sides.some(sd => sd.user.id === S.me.user.id);
  if (x.kind === 'run' && (x.slides?.length || x.binder?.pages?.length)) return storyCard(x, href);
  if (x.kind === 'cards' || x.kind === 'value') return milestoneStory(x);
  if (x.kind === 'list') return listStory(x, href);
  const link = x.kind === 'run' ? `<a class="linkbtn" href="${href}">Ver a pipeline</a>` : x.kind === 'list' ? `<a class="linkbtn" href="${href}">Ver a lista</a>`
    : mine ? `<a class="linkbtn" href="/@${esc(S.me.user.handle)}#/negociacoes/${x.trade}">Ver a troca</a>` : '';
  return `<article class="panel feedcard" data-ev="${x.id}">
    <header class="fchead"><a class="fcwho" href="${esc(userHref(x.user))}">${avatar(x.user, 'row')}<span><b>${esc(x.user.name || '@' + x.user.handle)}</b>
      <small class="muted">@${esc(x.user.handle)} · ${ago(x.at)}</small></span></a>${gameIcon(x.game)}${talkBtn(x)}${reactBtn(x)}</header>
    <h3 class="fctitle">${feedTitle(x)}</h3>
    ${feedBody(x, href)}
    ${link ? `<footer class="fcfoot">${link}</footer>` : ''}</article>`;
}
function renderFeed() {
  const box = $('#home-feed'), f = S.feed;
  const ready = f && f.key === (RO() ? `u${S.viewAs.id}` : feedScope);
  const items = ready ? f.items.map(feedItem).join('') : '<p class="empty">Carregando…</p>';
  const more = ready && f.next != null ? '<p class="center fcmore"><button type="button" class="btn ghost" data-feed-more>Carregar mais</button></p>' : '';
  if (RO()) {
    const empty = ready && !f.items.length ? `<p class="empty">Nada por aqui ainda: as aberturas, os cadastros, as listas e os marcos de @${esc(S.viewAs.handle)} aparecem aqui.</p>` : '';
    patch(box, `${profileCard()}<div class="feed">${items}${empty}</div>${more}`);
    syncStories(box);
    return;
  }
  const tip = tipCard('inicio-feed', 'Feed', 'Aqui aparecem as aberturas, os cadastros, as trocas, as listas e os marcos de quem você segue, de todos os jogos.',
    'Toque em 🔥 para reagir: a pessoa recebe um aviso.');
  const following = S.follows?.following.length || 0;
  const empty = !ready || f.items.length ? '' : feedScope === 'seguindo' && !following
    ? '<p class="empty">Você ainda não segue ninguém. Siga colecionadores (abaixo, ou em “Todos”) para ver as aberturas deles aqui.</p>'
    : '<p class="empty">Nada por aqui ainda.</p>';
  patch(box, `${tipGroup(tip)}${requestsCard()}${youCard()}
    <div class="toolbar feedbar"><div class="seg" role="group" aria-label="De quem é o feed">
      <button data-feedscope="seguindo" aria-pressed="${feedScope === 'seguindo'}">Seguindo</button><button data-feedscope="todos" aria-pressed="${feedScope === 'todos'}">Todos</button></div>
      <button type="button" class="linkbtn" data-people-find>Encontrar pessoas</button></div>
    ${following < 3 ? suggestionsCard() : ''}<div class="feed">${items}${empty}</div>${more}`);
  syncStories(box);
}

// ---- os rankings: um bloco por ranking, com o seu lugar marcado (e "só você vê" se você não ligou a chave) ----
const RANK_EMPTY = {
  valor: 'Ninguém com cartas deste jogo ainda.',
  sorte: 'Ninguém abriu 3 boosters com valor pago este mês ainda.',
  puxada: 'Nenhuma abertura este mês ainda.',
  valorizacao: 'Sem preços de uma semana atrás para comparar ainda.',
  set: 'Ninguém tem cartas de um set de booster ainda.',
};
function rankValue(b, r) {  // o número da direita e a linha de baixo, em cada ranking
  if (b.key === 'valor') return [money(r.score), [plural(r.cards || 0, 'carta', 'cartas')]];
  if (b.key === 'sorte') return [`${r.score.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}×`, [plural(r.packs, 'booster', 'boosters'), `pagou ${money(r.paid)}`, `saiu ${money(r.value)}`]];
  if (b.key === 'puxada') return [money(r.score), [`${r.name}${r.foil ? ` (${G().foil_label})` : ''}`]];
  if (b.key === 'valorizacao') return [`<span class="${cls(r.score)}">${r.score >= 0 ? '+' : '−'}${Math.abs(r.score * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%</span>`, [`${money(r.change, true)} em 7 dias`]];
  return [`${Math.round(r.score * 100)}%`, [r.name, `${nint(r.have)} de ${nint(r.total)}`]];
}
function rankBoard(b) {
  const rows = b.rows.map((r, i) => {
    const [value, sub] = rankValue(b, r), gap = i && r.rank > b.rows[i - 1].rank + 1 ? '<li class="rankgap" aria-hidden="true">⋯</li>' : '';
    return `${gap}<li class="${r.me ? 'me' : ''}"><a class="runrow rankrow" href="${esc(userHref(r.user, r.me ? '#/inicio' : ''))}">
      <b class="rank num">${r.rank}º</b>${avatar(r.user, 'row')}<span class="rinfo"><span class="rtitle"><b>${r.me ? 'Você' : esc(r.user.name || '@' + r.user.handle)}</b></span>
      <small>${[...sub, ...(r.me && b.me?.hidden ? ['só você vê'] : [])].map(x => `<span>${esc(x)}</span>`).join(' · ')}</small></span><span class="sval"><b class="num">${value}</b></span></a></li>`;
  }).join('');
  return `<section class="panel tradegroup rankboard"><div class="blockhead"><h3>${esc(b.title)}</h3><span class="kindchip">${esc(b.period)}</span></div>
    ${rows ? `<ol class="slist listrows">${rows}</ol>` : `<p class="kvnote">${RANK_EMPTY[b.key]}</p>`}</section>`;
}
function renderRankings() {
  const box = $('#home-rankings'), d = S.ranks;
  const tip = tipCard('inicio-rankings', 'Rankings', `Os rankings de ${esc(G().short)} entre você e quem você segue, ou entre todos os perfis que você vê.`,
    'Os do mês e da semana recomeçam: dá para chegar ao topo.');
  // a chave "Aparecer nos rankings" fica no menu da foto (Perfil); desligada, a tela lembra onde ligar
  const off = S.me?.user && !S.me.user.ranked ? `<p class="kvnote rankoff">Você não aparece nos rankings: só você vê onde ficaria.
    <button type="button" class="linkbtn" data-account-open>Mudar no perfil</button></p>` : '';
  const head = `${tipGroup(tip)}${off}<div class="toolbar feedbar"><div class="seg" role="group" aria-label="Quem entra nos rankings">
      <button data-rankscope="seguindo" aria-pressed="${rankScope === 'seguindo'}">Seguindo</button><button data-rankscope="todos" aria-pressed="${rankScope === 'todos'}">Todos</button></div></div>`;
  if (!d || d.game !== S.game || d.scope !== rankScope) { patch(box, `${head}<p class="empty">${d?.error ? esc(d.error) : 'Carregando…'}</p>`); return; }
  const lonely = rankScope === 'seguindo' && !d.following ? '<p class="kvnote">Você ainda não segue ninguém: aqui só aparece você. Veja “Todos” ou siga colecionadores no Feed.</p>' : '';
  patch(box, `${head}${lonely}<div class="rankboards">${d.boards.map(rankBoard).join('')}</div>`);
}

// ---- o bichinho: o mascote da conta (docs/decisoes.md, "O bichinho") ----
// Nasce de uma pipeline (as cores das cartas dão o primeiro elemento), pede cuidado, adoece e morre, treina seis forças
// em mini jogos, muda de forma e de elemento, viaja entre os lugares e encontra neles os bichinhos das outras contas.
// Quem decide o que ele faz é uma rede pequena de neurônios, que roda no servidor (petbrain.py): a página só mostra a
// atividade dela. O desenho dele também vem pronto, em quadros de 16×16 (petart.py); o cenário de cada lugar é desenhado
// aqui, pixel a pixel. As cores do bichinho e do cenário são conteúdo, como a imagem de uma carta.
const PET_TABS = { ficha: 'Ficha', treino: 'Treino', lugares: 'Lugares', reserva: 'Reserva', diario: 'Diário' };
let petTab = store.get('pettab', 'ficha');
if (!(petTab in PET_TABS)) petTab = 'ficha';
S.pet = null; S.ranch = null;
// `say`, `pose` e `brain` são o que o último cuidado respondeu (valem por um tempo); `disc` e `name`, a escolha de quem
// choca; `menu`, a lista de tipos aberta (comer, carinho…); `pick`, o bichinho de outra conta tocado na cena
const PET = { at: 0, say: null, sayAt: 0, pose: null, until: 0, brain: null, did: null, timer: null, tick: 0, all: false,
              disc: undefined, name: null, busy: false, wantFight: null, menu: null, solo: store.get('petsolo', false), pick: null,
              actors: new Map(), ground: null, layout: null };
const PET_H = 108;  // a altura da cena, em pixels do desenho; a largura acompanha a tela (o CSS amplia 2 ou 3 vezes)
const PET_S = 24;  // o bichinho é um quadro de 24×24 (petart.py)
const PET_GLYPHS = {  // o que aparece no balão ou em volta do bichinho
  z: ['####', '..#.', '.#..', '####'], zs: ['###', '.#.', '###'],
  heart: ['.#.#.', '#####', '#####', '.###.', '..#..'],
  cross: ['#.#', '.#.', '#.#'], drop: ['.#.', '.#.', '###', '###'],
  bowl: ['..##..', '#....#', '######', '.####.'],
  screen: ['#######', '#.....#', '#.....#', '#######', '..###..'],
  plus: ['.#.', '###', '.#.'], bang: ['#', '#', '#', '.', '#'],
  note: ['..##', '..#.', '..#.', '###.', '##..'], q: ['.##.', '#..#', '..#.', '.#..', '....', '.#..'],
  sweat: ['.#.', '##.', '###', '.#.'], vein: ['#.#', '...', '#.#'], dots: ['#.#.#'],
  eye: ['.###.', '#.#.#', '.###.'],
  d0: ['###', '#.#', '#.#', '#.#', '###'], d1: ['.#.', '##.', '.#.', '.#.', '###'], d2: ['###', '..#', '###', '#..', '###'],
  d3: ['###', '..#', '.##', '..#', '###'], d4: ['#.#', '#.#', '###', '..#', '..#'], d5: ['###', '#..', '###', '..#', '###'],
  d6: ['###', '#..', '###', '#.#', '###'], d7: ['###', '..#', '.#.', '.#.', '.#.'], d8: ['###', '#.#', '###', '#.#', '###'],
  d9: ['###', '#.#', '###', '..#', '###'], 'd+': ['...', '.#.', '###', '.#.', '...'], dX: ['#.#', '#.#', '.#.', '#.#', '#.#'],
  dP: ['###', '#.#', '###', '#..', '#..'], 'd-': ['...', '...', '###', '...', '...'], dN: ['#..#', '##.#', '#.##', '#..#', '#..#'], dV: ['#.#', '#.#', '#.#', '#.#', '.#.'], bolt: ['..###', '..##.', '.##..', '#####', '..##.', '.##..', '.#...'], star: ['..#..', '#####', '.###.', '#...#'], bulb: ['.###.', '#####', '#####', '.###.', '..#..', '.###.'],
};
const PET_ICONS = {  // os botões redondos, em pixels
  comer: ['....##...', '...#.....', '.###.###.', '#########', '#########', '#########', '.#######.', '..##.##..'],
  carinho: ['.##...##.', '####.####', '#########', '#########', '.#######.', '..#####..', '...###...', '....#....'],
  brincar: ['..#####..', '.##...##.', '#.#...#.#', '#..###..#', '#..###..#', '#.#...#.#', '.##...##.', '..#####..'],
  bronca: ['...###...', '...###...', '...###...', '...###...', '...###...', '.........', '...###...', '...###...'],
  dormir: ['...####..', '..###....', '.###.....', '.###.....', '.###.....', '..###...#', '...#####.', '....###..'],
  acordar: ['....#....', '.#.....#.', '...###...', '..#####..', '#.#####.#', '..#####..', '...###...', '.#.....#.', '....#....'],
  moeda: ['..#####..', '.#######.', '####.####', '####.####', '####.####', '.#######.', '..#####..'],
};
const petIcon = (name, rows = PET_ICONS[name]) => {  // o ícone como SVG, na cor do texto: um retângulo por trecho de pixels
  const w = rows[0].length;
  const rects = rows.map((row, y) => [...row.matchAll(/#+/g)].map(m => `<rect x="${m.index}" y="${y}" width="${m[0].length}" height="1"/>`).join('')).join('');
  return `<svg class="petico" viewBox="0 0 ${w} ${rows.length}" shape-rendering="crispEdges" fill="currentColor" aria-hidden="true">${rects}</svg>`;
};
const petInk = () => getComputedStyle(document.documentElement).getPropertyValue('--lcd-ink').trim() || '#2b3424';
const petLcd = () => getComputedStyle(document.documentElement).getPropertyValue('--lcd-bg').trim() || '#cdd6b4';
const PET_IDX = Object.fromEntries(Array.from({ length: 35 }, (_, i) => [(i + 1).toString(36), i]));  // '1' é a primeira cor, 'a' a décima
function petPaint(ctx, frame, palette, x, y, flip = false) {  // um quadro: '.' é vazio, o resto é o índice da cor (base 36)
  frame.forEach((row, r) => {
    for (let c = 0; c < row.length; c++) {
      if (row[c] === '.') continue;
      ctx.fillStyle = palette[PET_IDX[row[c]]];
      ctx.fillRect(x + (flip ? row.length - 1 - c : c), y + r, 1, 1);
    }
  });
}
const PET_FRAMES = new WeakMap();  // cada quadro pintado uma vez numa tela pequena, por paleta: desenhar vira um drawImage
function petBlit(ctx, frame, palette, x, y, flip = false, rows = 0) {
  let byPal = PET_FRAMES.get(frame);
  if (!byPal) PET_FRAMES.set(frame, byPal = new Map());
  const key = palette.join();
  let cv = byPal.get(key);
  if (!cv) {
    cv = document.createElement('canvas');
    cv.width = frame[0].length; cv.height = frame.length;
    petPaint(cv.getContext('2d'), frame, palette, 0, 0);
    byPal.set(key, cv);
  }
  x = Math.round(x); y = Math.round(y);
  const h = rows || cv.height;
  if (!flip) { ctx.drawImage(cv, 0, 0, cv.width, h, x, y, cv.width, h); return; }
  ctx.save(); ctx.translate(x + cv.width, y); ctx.scale(-1, 1); ctx.drawImage(cv, 0, 0, cv.width, h, 0, 0, cv.width, h); ctx.restore();
}
function petGlyph(ctx, rows, x, y, ink) {
  ctx.fillStyle = ink;
  rows.forEach((row, r) => { for (let c = 0; c < row.length; c++) if (row[c] === '#') ctx.fillRect(Math.round(x) + c, Math.round(y) + r, 1, 1); });
}
function petText(c, text, x, y, color) {  // uma palavra curta em letras de pixel (3×5), com contorno escuro para ler em qualquer chão
  const glyphs = [...text].map(ch => PET_GLYPHS['d' + ch]).filter(Boolean);
  let cx = Math.round(x - (glyphs.reduce((w, g) => w + g[0].length + 1, 0) - 1) / 2);
  for (const g of glyphs) {
    for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) petGlyph(c, g, cx + dx, y + dy, '#1d1f27');
    petGlyph(c, g, cx, y, color);
    cx += g[0].length + 1;
  }
}
function petBalloon(c, glyph, cx, top, W, color = '#1d2027') {  // o balão branco com o desenho dentro; a ponta aponta para baixo, no meio
  const rows = PET_GLYPHS[glyph], w = rows[0].length + 4, h = rows.length + 4, bx = Math.min(Math.max(Math.round(cx - w / 2), 1), W - w - 1), by = Math.max(1, Math.round(top - h - 2));
  const ink = '#1d2027';
  petPx(c, ink, bx + 1, by, w - 2, h); petPx(c, ink, bx, by + 1, w, h - 2); petPx(c, '#fff', bx + 1, by + 1, w - 2, h - 2); petPx(c, ink, Math.round(cx), by + h, 1, 1);
  petGlyph(c, rows, bx + 2, by + 2, color);
}
const petUrls = new Map();
function petImg(sprite, cls = 'petmini') {  // o bichinho parado (ou o ovo) como imagem, para as linhas de lista
  const frame = Array.isArray(sprite.frames) ? sprite.frames[0] : sprite.frames.idle[0];
  const key = sprite.palette.join() + frame.join('');
  if (!petUrls.has(key)) {
    const cv = document.createElement('canvas');
    cv.width = frame[0].length; cv.height = frame.length;
    petPaint(cv.getContext('2d'), frame, sprite.palette, 0, 0);
    petUrls.set(key, cv.toDataURL());
  }
  return `<img class="${cls}" src="${petUrls.get(key)}" alt="" width="48" height="48">`;
}
const petEgg = d => d.discs?.find(x => x.run_id === PET.disc)?.egg || d.egg;  // o ovo escolhido na tela de chocar

// -- as comidas: cada uma com o desenho dela (12×12), na lista, na loja e na boca do bichinho
const PET_FOODS = {
  racao: { crumb: '#a8743f', c: { o: '#2b2f3a', b: '#9fb2cc', B: '#6b7f9e', k: '#a8743f', K: '#d6a265' }, rows: ['............', '............', '............', '....K.K.....', '..kKkkKkK...', '.okkKkkkKko.', '.obbbbbbbbo.', '.oBbbbbbbBo.', '..oBBbbBBo..', '...oooooo...', '............', '............'] },
  biscoito: { crumb: '#b07a3a', c: { o: '#4a2c14', d: '#d9a05b', D: '#b07a3a', h: '#f0c486', c: '#5a3620' }, rows: ['............', '....oooo....', '...ohhddo...', '..ohdddcdo..', '.ohdcdddddo.', '.odddddcddo.', '.ocdddddddo.', '.oddddcdDDo.', '..odddddDo..', '...oDDDDo...', '....oooo....', '............'] },
  pimenta: { crumb: '#e23b2e', c: { o: '#4a0f0b', r: '#e23b2e', R: '#a8221b', l: '#ff9b80', g: '#4caf50', G: '#2e7d32' }, rows: ['........G...', '.......gG...', '......ogo...', '.....orro...', '....olrRo...', '...olrrRo...', '..olrrRro...', '..orrrRo....', '.orrRRo.....', '.orRRo......', '..oo........', '............'] },
  alga: { crumb: '#2a7d68', c: { o: '#103a30', g: '#4cc39c', G: '#2a7d68' }, rows: ['...o....o...', '..ogo..ogo..', '..ogGo.oGgo.', '...ogGoGgo..', '...oGgGgo...', '....ogGgo...', '...oggGo....', '...ogGgo....', '....oGgGo...', '...ogGgo....', '...oooo.....', '............'] },
  fruta: { crumb: '#e8453c', c: { o: '#4a1210', r: '#e8453c', R: '#a92a24', h: '#ffb3a8', b: '#6b4226', L: '#5cb85c' }, rows: ['......b.....', '.....bLL....', '.....b.L....', '..oorroorro.', '.orhhrrrrro.', '.orhrrrrrro.', '.orrrrrrRro.', '.orrrrrrRro.', '..orrrrRRo..', '...orRRro...', '....oooo....', '............'] },
  mel: { crumb: '#f2b43a', c: { o: '#6b3d0f', y: '#f2b43a', h: '#ffe08a', d: '#c98a1e', w: '#c9a36b', W: '#8f6a3a' }, rows: ['............', '...oooooo...', '...owwwWo...', '..oooooooo..', '..ohyyyyyo..', '.ohhyyyyydo.', '.ohyyyyyydo.', '.oyyyyyyydo.', '.oyyyyyyddo.', '..oyyyyddo..', '...oooooo...', '............'] },
  amora: { crumb: '#6a2c91', c: { o: '#26102f', p: '#6a2c91', P: '#a35ad6', g: '#4caf50' }, rows: ['............', '.....gg.....', '....gg......', '...oooooo...', '..oPpPpPpo..', '.oPpPpPpPpo.', '.opPpPpPppo.', '.oPpPpPpPpo.', '..opPpPppo..', '...oPpPpo...', '....oooo....', '............'] },
  castanha: { crumb: '#8a5a2b', c: { o: '#2e1a08', b: '#8a5a2b', B: '#5e3a17', h: '#c08850', t: '#d9c6a0' }, rows: ['............', '.....oo.....', '....otto....', '...obbbbo...', '..ohbbbbbo..', '.ohhbbbbbBo.', '.ohbbbbbbBo.', '.obbbbbbBBo.', '..obbbbBBo..', '...oBBBBo...', '....oooo....', '............'] },
  iguaria: { crumb: '#f0d9b5', rare: 1, c: { o: '#3a1d2a', w: '#fff6e6', W: '#f0d9b5', k: '#c47a3a', K: '#8f4f22', r: '#e83a4f', h: '#ffc4c4' }, rows: ['......r.....', '.....rrr....', '.....rhr....', '...oowwwoo..', '..owwWwwwwo.', '.owwwwwwWwo.', '.okkkkkkkko.', '.oWWWWWWWWo.', '.okkkkkkkko.', '.oKKKKKKKKo.', '..oooooooo..', '............'] },
  pimenta_dragao: { crumb: '#c2185b', rare: 1, c: { o: '#3a0a1e', r: '#c2185b', R: '#7b1040', l: '#ff7fb0', g: '#4caf50', G: '#2e7d32', y: '#ffb300', Y: '#ffe066' }, rows: ['........G...', '.......gG...', '......ogo...', '.....orro...', '....olrRo...', '...olrrRo...', '..olrrRro...', '..orrrRo....', '.orrRRo.....', 'yorRRo......', 'Yyoo........', '.Y..........'] },
  alga_lunar: { crumb: '#9fd8ff', rare: 1, c: { o: '#1a2a4a', g: '#9fd8ff', G: '#5a8fc8', w: '#ffffff' }, rows: ['...o....o...', '..owo..owo..', '..ogGo.oGgo.', '...ogGoGgo..', '...oGwGgo...', '....ogGgo...', '...oggGo....', '...ogGwo....', '....oGgGo...', '...ogGgo....', '...oooo.....', '............'] },
  fruta_estrela: { crumb: '#f5c518', rare: 1, c: { o: '#6b4a00', y: '#f5c518', h: '#fff3a0' }, rows: ['............', '.....oo.....', '....oyyo....', '....oyho....', '.ooooyhyoooo', '.oyyyhhyyyyo', '..oyyyhyyyo.', '...oyyyyyo..', '..oyyyoyyyo.', '..oyyo.oyyo.', '..ooo...ooo.', '............'] },
  mel_trovao: { crumb: '#4fc3f7', rare: 1, c: { o: '#0d3b66', y: '#4fc3f7', h: '#b3ecff', d: '#1e88c8', w: '#ffd54f', W: '#c9a227', b: '#ffeb3b' }, rows: ['............', '...oooooo...', '...owwwWo...', '..oooooooo..', '..ohyyyyyo..', '.ohhyybyydo.', '.ohyybbyydo.', '.oyyyybbydo.', '.oyyyybyddo.', '..oyyyyddo..', '...oooooo...', '............'] },
  amora_noite: { crumb: '#5a3a9a', rare: 1, c: { o: '#120a24', p: '#2a1a4a', P: '#5a3a9a', s: '#fff6b0', g: '#4caf50' }, rows: ['............', '.....gg.....', '....gg......', '...oooooo...', '..oPpPpPpo..', '.oPpsPpPpPo.', '.opPpPpPspo.', '.oPpPpPpPpo.', '..opsPpppo..', '...oPpPpo...', '....oooo....', '............'] },
  castanha_ferro: { crumb: '#8a95a5', rare: 1, c: { o: '#1e242c', b: '#8a95a5', B: '#56606e', h: '#d0d8e4', t: '#b0bac8' }, rows: ['............', '.....oo.....', '....otto....', '...obbbbo...', '..ohbbbbbo..', '.ohhbbbbbBo.', '.ohbbbbbbBo.', '.obbbbbbBBo.', '..obbbbBBo..', '...oBBBBo...', '....oooo....', '............'] },
  bolo: { crumb: '#f3c27a', rare: 2, c: { o: '#4a2a1a', y: '#ffb300', Y: '#ffe066', c: '#4fc3f7', w: '#fff6f0', p: '#f48fb1', k: '#f3c27a', K: '#c98a3a', P: '#e91e63' }, rows: ['.....y......', '.....Y......', '.....c......', '..ooocooo...', '.owwwwwwwo..', '.opwpwpwpwo.', '.okkkkkkkko.', '.okkkkkkkko.', '.oPPPPPPPPo.', '.okkkkkkkKo.', '..oooooooo..', '............'] },
  nectar: { crumb: '#ffca28', rare: 3, c: { o: '#5d4037', K: '#8d6e63', g: '#e0f7fa', y: '#ffca28', h: '#fff59d', d: '#ff8f00' }, rows: ['.....oo.....', '....oKKo....', '....oggo....', '...oggggo...', '..oyhyyyyo..', '.oyhhyyyyyo.', '.oyhyyyyyyo.', '.oyyyyyyydo.', '.oyyyyyyddo.', '..oyyyyddo..', '...oooooo...', '............'] },
  guarana: { crumb: '#f0a030', sip: 1, c: { o: '#3a1a0a', g: '#bfe3ee', y: '#f0a030', Y: '#c4741c', b: '#ffe08a', r: '#d8322f', R: '#8f1c1a', w: '#f6f4ec', k: '#1d1b1b', h: '#ffffff' }, rows: ['.......ooo..', '......orrRo.', '......orwko.', '.oooooorwwo.', '.ohgbgggoRo.', '.ohyyyyyyo..', '.ohyybyyyo..', '.ohyyyyyYo..', '..ohybyYo...', '..ohyyyYo...', '..oyyyYYo...', '...oooooo...'] },
  acai: { crumb: '#4a1a5c', sip: 1, rare: 1, c: { o: '#2a1020', p: '#4a1a5c', P: '#7b3a96', y: '#ffe066', Y: '#e0b030', k: '#b0793a', w: '#e8a76a', b: '#c97b3d', B: '#8f4f22' }, rows: ['............', '............', '.....oo.....', '....oyYo.k..', '..ookYYkoko.', '.oPpPkpPpPpo', '.opPppkpPppo', '.owwwwwwwwwo', '.obbbbbbbbbo', '..obbbbbbbo.', '...oBBBBBo..', '....ooooo...'] },
  remedio: { crumb: '#c8ccd4', c: { o: '#1e2a3a', r: '#e8453c', R: '#a92a24', w: '#f4f4f4', W: '#c8ccd4', h: '#ffb3a8' }, rows: ['............', '............', '............', '...oooooo...', '..ohrrwwwo..', '.ohrrrwwwWo.', '.orrrrwwwWo.', '.oRRRrwWWWo.', '..oRRRWWWo..', '...oooooo...', '............', '............'] },
};
const petFoodUrls = new Map();
function petFoodCanvas(key) {
  const f = PET_FOODS[key] || PET_FOODS.biscoito, cv = document.createElement('canvas'), c = cv.getContext('2d');
  cv.width = cv.height = 12;
  f.rows.forEach((row, y) => [...row].forEach((ch, x) => { if (f.c[ch]) { c.fillStyle = f.c[ch]; c.fillRect(x, y, 1, 1); } }));
  for (const [x, y] of [[10, 1], [1, 9], [11, 6]].slice(0, f.rare || 0)) { c.fillStyle = '#ffffff'; c.fillRect(x, y, 1, 1); }  // a faísca da rara: uma, duas ou três
  return cv;
}
const petFoodCv = new Map();
const petFood = key => { if (!petFoodCv.has(key)) petFoodCv.set(key, petFoodCanvas(key)); return petFoodCv.get(key); };
function petFoodImg(key) {  // a comida como imagem (24 px: o desenho em 2 vezes), na lista de comer e na loja
  if (!petFoodUrls.has(key)) petFoodUrls.set(key, petFood(key).toDataURL());
  return `<img class="petfood" src="${petFoodUrls.get(key)}" alt="" width="24" height="24">`;
}

// -- o equipamento: o ícone de cada tipo e desenho (12×12, em 4 vezes na lista), nas cores do material: [escura, cor, clara, pedra]
const G_O = '#1d1f27', petG = k => [G_O, k[0], k[1], k[2]];
const PET_GEAR_ART = {
  elmo: [
    (c, k) => { petBlob(c, 6, 9, 5, 6, petG(k)); petPx(c, G_O, 0, 8, 12, 4); petPx(c, k[0], 1, 9, 10, 2); petPx(c, k[2], 1, 9, 10, 1); petBlob(c, 6, 2, 1, 1, petG(k)); },
    (c, k) => { petBlob(c, 6, 7, 5, 5, petG(k)); petPx(c, G_O, 3, 8, 6, 4); petPx(c, k[0], 5, 8, 2, 4); petPx(c, k[3], 5, 4, 2, 2); petPx(c, '#fff', 5, 4); },
    (c, k) => { petPx(c, G_O, 0, 5, 12, 6); petPx(c, k[1], 1, 6, 10, 4); petPx(c, k[2], 1, 6, 10, 1); petPx(c, k[0], 1, 9, 10, 1);
                for (const x of [1, 5, 9]) { petPx(c, G_O, x - 1, 2, 3 + (x === 5), 4); petPx(c, k[2], x, 3, 1 + (x === 5), 3); }
                petPx(c, k[3], 5, 7, 2, 2); petPx(c, '#fff', 5, 7); },
  ],
  oculos: [
    (c, k) => { for (const x of [3, 8]) { petDisc(c, G_O, x, 6, 3, 3); petDisc(c, k[1], x, 6, 2, 2); petDisc(c, '#bfe6ff', x, 6, 1, 1); petPx(c, '#fff', x - 1, 5); } petPx(c, k[1], 5, 5, 2, 1); },
    (c, k) => { petPx(c, G_O, 0, 3, 12, 6); petPx(c, k[3], 1, 4, 10, 4); petPx(c, '#fff', 2, 4, 3, 1); petPx(c, k[0], 1, 7, 10, 1); petPx(c, k[1], 0, 5, 1, 2); petPx(c, k[1], 11, 5, 1, 2); },
    (c, k) => { petDisc(c, G_O, 5, 5, 4, 4); petDisc(c, k[1], 5, 5, 3, 3); petDisc(c, '#bfe6ff', 5, 5, 2, 2); petPx(c, '#fff', 4, 4); for (let i = 0; i < 4; i++) petPx(c, k[2], 8 + (i >> 1), 8 + i); },
  ],
  lenco: [
    (c, k) => { petPx(c, G_O, 0, 2, 12, 4); petPx(c, k[1], 1, 3, 10, 2); petPx(c, k[2], 1, 3, 10, 1);
                for (let r = 0; r < 5; r++) { const h = 4 - r; petPx(c, G_O, 5 - h, 6 + r, 2 * h + 2, 1); if (h > 0) petPx(c, k[r < 2 ? 1 : 0], 6 - h, 6 + r, 2 * h, 1); } },
    (c, k) => { petPx(c, G_O, 0, 2, 12, 5); petPx(c, k[1], 1, 3, 10, 3); petPx(c, k[2], 1, 3, 10, 1); for (let x = 2; x < 11; x += 3) petPx(c, k[0], x, 3, 1, 3);
                petPx(c, G_O, 7, 6, 4, 6); petPx(c, k[1], 8, 6, 2, 5); petPx(c, k[0], 8, 10, 2, 1); },
    (c, k) => { for (let r = 0; r < 10; r++) { const h = 2 + Math.round(r * .4); petPx(c, G_O, 5 - h, 1 + r, 2 * h + 2, 1); petPx(c, r < 2 ? k[2] : k[1], 6 - h, 1 + r, 2 * h, 1); petPx(c, k[0], 5 + h, 1 + r, 1, 1); }
                petPx(c, k[3], 5, 2, 2, 1); },
  ],
  amuleto: [
    (c, k) => { for (let i = 0; i < 5; i++) { petPx(c, k[i % 2 ? 1 : 2], 1 + i, Math.round(i * 1.4), 2, 2); petPx(c, k[i % 2 ? 1 : 2], 9 - i, Math.round(i * 1.4), 2, 2); } petBlob(c, 6, 9, 2, 2, [G_O, k[3], k[3], '#fff']); },
    (c, k) => { for (let i = 0; i < 5; i++) { petPx(c, k[1], 1 + i, i); petPx(c, k[1], 10 - i, i); } petBlob(c, 6, 8, 3, 3, petG(k)); petBlob(c, 6, 8, 1, 1, [k[0], k[3], k[3], '#fff']); },
    (c, k) => { petPx(c, G_O, 3, 0, 6, 5); petPx(c, '#c0302a', 4, 0, 2, 4); petPx(c, '#2a6ac0', 6, 0, 2, 4); petBlob(c, 6, 8, 3, 3, petG(k)); petPx(c, k[3], 5, 7, 2, 2); },
  ],
  luvas: [
    (c, k) => { petBlob(c, 6, 5, 4, 4, petG(k)); petBlob(c, 2, 6, 1, 2, petG(k)); petPx(c, G_O, 2, 9, 9, 3); petPx(c, k[0], 3, 9, 7, 2); petPx(c, k[2], 3, 9, 7, 1); for (const x of [4, 6, 8]) petPx(c, k[0], x, 2, 1, 2); },
    (c, k) => { petPx(c, G_O, 2, 1, 8, 10); petPx(c, k[1], 3, 1, 6, 9); petPx(c, k[2], 3, 1, 2, 9); petPx(c, k[0], 8, 1, 1, 9); for (const y of [3, 7]) petPx(c, k[2], 3, y, 6, 1); petPx(c, k[3], 5, 5, 2, 1); },
    (c, k) => { petBlob(c, 6, 6, 5, 4, petG(k)); petPx(c, G_O, 1, 9, 10, 3); petPx(c, k[0], 2, 9, 8, 2); for (const x of [3, 6, 9]) { petPx(c, k[2], x, 1, 1, 2); petPx(c, G_O, x, 0); } petPx(c, k[3], 5, 5, 2, 2); },
  ],
  botas: [
    (c, k) => { petPx(c, G_O, 2, 0, 6, 10); petPx(c, k[1], 3, 0, 4, 9); petPx(c, k[2], 3, 0, 1, 9); petPx(c, G_O, 2, 7, 10, 5); petPx(c, k[1], 3, 8, 8, 2); petPx(c, k[0], 3, 10, 8, 1); petPx(c, k[2], 3, 8, 6, 1); },
    (c, k) => { petPx(c, G_O, 1, 9, 11, 3); petPx(c, k[0], 2, 10, 9, 1); for (const x of [3, 6, 9]) { petPx(c, G_O, x - 1, 3, 3, 7); petPx(c, k[1], x, 4, 1, 6); } petPx(c, k[2], 2, 5, 8, 1); },
    (c, k) => { petPx(c, G_O, 2, 0, 7, 10); petPx(c, k[1], 3, 0, 5, 9); for (const y of [1, 4]) petPx(c, k[2], 3, y, 5, 1); petPx(c, G_O, 2, 7, 10, 5); petPx(c, k[1], 3, 8, 8, 2); petPx(c, k[0], 3, 10, 8, 1); petPx(c, k[3], 5, 2, 2, 1); },
  ],
};
const petGearUrls = new Map();
function petGearImg(g) {  // o ícone do item, num quadradinho como a miniatura do bichinho
  const key = `${g.kind}:${g.shape}:${g.colors.join()}`;
  if (!petGearUrls.has(key)) {
    const cv = document.createElement('canvas');
    cv.width = cv.height = 12;
    (PET_GEAR_ART[g.kind]?.[g.shape] || PET_GEAR_ART.amuleto[1])(cv.getContext('2d'), g.colors);
    petGearUrls.set(key, cv.toDataURL());
  }
  return `<img class="petmini petgearimg" src="${petGearUrls.get(key)}" alt="" width="48" height="48">`;
}
const petPow = v => v.toLocaleString('pt-BR', { maximumFractionDigits: v >= 100 ? 0 : 2 });

// -- o cenário: cada lugar tem o chão, as rampas de cor (da sombra ao claro) e as coisas dele; a posição de cada coisa
//    sai de uma semente (o nome do lugar e a largura), então a cena é a mesma a cada visita. A luz vem de cima e da
//    esquerda, como no bichinho
const petRng = seed => () => {  // mulberry32
  seed = seed + 0x6D2B79F5 | 0;
  let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
  t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
  return ((t ^ t >>> 14) >>> 0) / 4294967296;
};
const petHash = s => [...s].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619) >>> 0, 2166136261);
const petPx = (ctx, color, x, y, w = 1, h = 1) => { ctx.fillStyle = color; ctx.fillRect(Math.round(x), Math.round(y), w, h); };
function petDisc(ctx, color, cx, cy, rx, ry = rx) {  // uma elipse cheia, linha a linha
  ctx.fillStyle = color;
  for (let dy = -ry; dy <= ry; dy++) {
    const half = Math.round(rx * Math.sqrt(1 - (dy / (ry + .5)) ** 2));
    ctx.fillRect(Math.round(cx) - half, Math.round(cy) + dy, 2 * half + 1, 1);
  }
}
function petBlob(c, cx, cy, rx, ry, ramp, line = ramp[0]) {  // um volume com contorno: a borda de cima e da esquerda clara, a de baixo escura
  const n = ramp.length - 1;  // ramp[0] é o contorno; o resto vai da sombra ao claro
  for (let y = -ry - 1; y <= ry; y++) for (let x = -rx - 1; x <= rx; x++) {
    const ox = (x + .5) / (rx + 1), oy = (y + .5) / (ry + 1);
    if (ox * ox + oy * oy > 1) continue;
    const ix = (x + .5) / rx, iy = (y + .5) / ry, d = ix * ix + iy * iy;
    if (d > 1) { petPx(c, line, cx + x, cy + y); continue; }
    const v = -.55 * ix - .7 * iy + .35 * Math.sqrt(1 - d);
    petPx(c, ramp[1 + Math.max(0, Math.min(n - 1, Math.floor((v + 1) / 2 * n)))], cx + x, cy + y);
  }
}
function petTrunk(c, x, y, w, h, wood) {  // um tronco: o lado da luz claro, o outro escuro
  petPx(c, wood[0], x - (w >> 1) - 1, y - h, w + 2, h);
  petPx(c, wood[2], x - (w >> 1), y - h, w, h);
  petPx(c, wood[3], x - (w >> 1), y - h, 1, h);
  petPx(c, wood[1], x - (w >> 1) + w - 1, y - h, 1, h);
  for (let k = 2; k < h - 1; k += 3) petPx(c, wood[1], x - (w >> 1) + 1, y - h + k, 1, 1);  // a casca
}
const PET_SCENES = {  // o chão, as rampas (da sombra ao claro), o fundo (backdrop), as coisas de cada fileira e a vida do lugar
  rancho: { ground: ['#6aad4c', '#5b9a40', '#7dc25a'], leaf: ['#1d3b22', '#2f6b38', '#3f8f4a', '#5cb05a', '#8ad46c'], wood: ['#3a2414', '#5c3a1f', '#7a5230', '#9c6e43'],
            stone: ['#3c4048', '#70757d', '#9aa0a8', '#c3c8ce', '#e2e6ea'], bloom: ['#f4f1e6', '#f2c14e', '#e8798c', '#a98be8'],
            back: ['tree', 'tree', 'bush', 'tree'], side: ['bush', 'haystack', 'tree', 'rock'], decor: ['flower', 'tuft', 'clover', 'flower', 'mushroom'],
            features: [['hut', .2, 42], ['well', .88, 70], ['garden', .3, 100], ['pond', .64, 96], ['pethouse', .44, 50], ['mailbox', .1, 60]],
            fence: true, life: 'butterfly', backdrop: 'mata' },
  praca: { ground: ['#86c062', '#76b054', '#9bd474'], leaf: ['#1f4127', '#34743f', '#4b9a55', '#72c067', '#9fdc84'], wood: ['#3e2716', '#6b4a2c', '#8a5f3a', '#a97c50'],
           stone: ['#4a463f', '#8b867b', '#b9b3a6', '#dcd7cb', '#f1ede4'], bloom: ['#f25f5c', '#f2c14e', '#b08be8', '#f4f1e6'],
           back: ['tree', 'lamp', 'bush', 'tree', 'kiosk'], side: ['bench', 'planter', 'lamp'], decor: ['flower', 'planter', 'tuft', 'flower'],
           features: [['fountain', .36, 40], ['statue', .66, 36], ['sign', .94, 46]], life: 'butterfly', backdrop: 'casas', tiles: [.36, 40] },
  vulcao: { ground: ['#5a4444', '#4a3636', '#6e5656'], leaf: ['#1c1414', '#2a2020', '#3c2f2f', '#574444', '#6e5858'], wood: ['#1a1212', '#2e2424', '#463636', '#5a4646'],
            stone: ['#1a181c', '#2a262a', '#3f3a3f', '#5d565d', '#7a727a'], bloom: ['#f08a2c'], back: ['spike', 'deadtree', 'boulder', 'obsidian'],
            side: ['rock', 'vent', 'obsidian'], decor: ['ember', 'rock', 'bones', 'ember'], features: [['lava', .38, 36], ['lava', .66, 104], ['vent', .9, 100]],
            dark: .08, life: 'ember', backdrop: 'penhasco', cracks: true },
  praia: { ground: ['#ecd9a0', '#dcc78a', '#f6e8bc'], leaf: ['#173d24', '#2b7343', '#3f9a5a', '#6cc47a', '#9ee0a0'], wood: ['#4a3420', '#7a5a34', '#9a7446', '#bb9460'],
           stone: ['#4a463f', '#8b867b', '#b9b3a6', '#dcd7cb', '#f1ede4'], bloom: ['#f08a5d', '#f6e9d8'], back: ['palm', 'palm', 'rock', 'umbrella'],
           side: ['rock', 'palm', 'umbrella'], decor: ['shell', 'star', 'crab', 'shell', 'sandcastle'], features: [['pier', .72, 24], ['boat', .3, 14]],
           water: 24, backY: 40, life: 'gull', ripples: true },
  bosque: { ground: ['#4f8f45', '#437d3a', '#62a554'], leaf: ['#10301a', '#1f5a30', '#2f7a3f', '#4fa055', '#7cc66e'], wood: ['#2a1a0e', '#4a3220', '#5f4126', '#7e5a38'],
            stone: ['#3a3e36', '#666c62', '#8c9288', '#b3b9ae', '#d4d9cf'], bloom: ['#e85d5d', '#f2c14e', '#f4f1e6'], back: ['tree', 'pine', 'tree', 'tree', 'pine'],
            side: ['tree', 'berrybush', 'pine', 'log', 'stump'], decor: ['mushroom', 'fern', 'flower', 'tuft', 'fern'], features: [['pond', .64, 104], ['stump', .9, 60]],
            life: 'leaf', backdrop: 'floresta', litter: true },
  pico: { ground: ['#c9d1d8', '#b3bcc5', '#e3e8ec'], leaf: ['#18302a', '#2a4d41', '#3d6b5a', '#5e8f7c', '#f4f7fa'], wood: ['#2e241c', '#4a3a2c', '#5a4636', '#76604c'],
          stone: ['#3e444c', '#69717b', '#8f98a3', '#c5ccd4', '#eef1f4'], bloom: ['#f2d14e'], back: ['pine', 'spike', 'pine', 'boulder'], side: ['rock', 'pine', 'snowman'],
          decor: ['snow', 'icecrystal', 'rock', 'snow'], features: [['cabin', .14, 46], ['frozenpond', .62, 104]], storm: true, life: 'snow', backdrop: 'montanhas', drifts: true },
  gruta: { ground: ['#3d3554', '#322b46', '#4b4266'], leaf: ['#15122a', '#2a2440', '#4b4266', '#6a5f8c', '#8c80b0'], wood: ['#120f20', '#2a2440', '#3a3254', '#4e4570'],
           stone: ['#1c182a', '#35304a', '#514869', '#73698f', '#968cb4'], bloom: ['#8be8e0', '#c79bf2', '#7fb4ff'], back: ['spike', 'crystal', 'spike', 'boulder'],
           side: ['crystal', 'torch', 'rock'], decor: ['glowshroom', 'rock', 'puddle', 'glowshroom'], features: [['cavepool', .64, 104], ['torch', .9, 58]],
           dark: .12, life: 'glow', backdrop: 'teto', moss: true },
  pedreira: { ground: ['#c2b08c', '#ae9c78', '#d6c7a6'], leaf: ['#3a4a22', '#5f773c', '#7f9a52', '#a3bd6f', '#c8dc94'], wood: ['#3a2814', '#5a3e22', '#6b4a2c', '#8a6640'],
              stone: ['#3e3830', '#6b6358', '#948a7c', '#bcb3a5', '#ddd6ca'], bloom: ['#f2c14e'], back: ['boulder', 'blocks', 'spike', 'bush'],
              side: ['boulder', 'pile', 'crate'], decor: ['pile', 'rock', 'tuft', 'pickaxe'], features: [['minecart', .66, 40], ['crate', .9, 100], ['blocks', .12, 104]],
              life: 'dust', backdrop: 'paredao', gravel: true },
};
const PET_PROPS = {  // cada coisa do cenário, desenhada a partir do pé dela (x no meio, y embaixo); as paradas ficam guardadas em tela
  tree(c, x, y, s, r) {
    petTrunk(c, x, y, 4, 9, s.wood);
    petBlob(c, x - 5, y - 15, 6, 5, s.leaf); petBlob(c, x + 5, y - 14, 6, 5, s.leaf); petBlob(c, x, y - 20, 7, 6, s.leaf);
    if (r > .6) for (const [dx, dy] of [[-3, -18], [4, -16], [-6, -13]]) petPx(c, s.bloom[Math.floor(r * 7) % s.bloom.length], x + dx, y + dy, 2, 2);  // as frutas
  },
  pine(c, x, y, s) {
    petTrunk(c, x, y, 3, 5, s.wood);
    for (let i = 0; i < 3; i++) for (let k = 0; k < 7; k++) {
      const half = 2 + k + i, row = y - 25 + i * 6 + k;
      petPx(c, s.leaf[0], x - half - 1, row, 2 * half + 3, 1);
      petPx(c, k > 4 ? s.leaf[1] : s.leaf[2], x - half, row, 2 * half + 1, 1);
      petPx(c, s.leaf[3], x - half, row, Math.max(1, half), 1);
      if (k === 0) petPx(c, s.leaf[4], x - half + 1, row, Math.max(1, half - 1), 1);
    }
  },
  palm(c, x, y, s) {
    for (let i = 0; i < 14; i++) { const bend = i > 9 ? 2 : i > 5 ? 1 : 0; petPx(c, s.wood[0], x - 1 + bend, y - 1 - i, 4, 1); petPx(c, i % 3 ? s.wood[2] : s.wood[3], x + bend, y - 1 - i, 2, 1); }
    const top = y - 15;
    for (const [dx, len, up] of [[-1, 9, 1], [1, 9, 1], [-1, 6, -1], [1, 6, -1]]) for (let k = 0; k < len; k++) {
      const yy = top + Math.round(k * k / (up > 0 ? 14 : -10)) - (up > 0 ? 2 : 0);
      petPx(c, s.leaf[0], x + 2 + dx * k, yy - 1, 2, 3); petPx(c, k % 2 ? s.leaf[2] : s.leaf[3], x + 2 + dx * k, yy, 2, 1);
    }
    petBlob(c, x + 1, top + 2, 2, 2, ['#3a2414', '#5c3a1f', '#7a5230', '#9c6e43']);
  },
  deadtree(c, x, y, s) {
    petTrunk(c, x, y, 3, 13, s.wood);
    for (const [dx, dy, len] of [[-1, -10, -5], [1, -8, 5], [-1, -5, -3]]) for (let k = 0; k < Math.abs(len); k++) petPx(c, s.wood[k % 2 ? 1 : 2], x + dx + Math.sign(len) * k, y + dy - (k >> 1), 1, 1);
  },
  bush(c, x, y, s, r) {
    petBlob(c, x - 3, y - 4, 4, 3, s.leaf); petBlob(c, x + 3, y - 4, 4, 3, s.leaf); petBlob(c, x, y - 6, 4, 4, s.leaf);
    if (r > .7) petPx(c, s.bloom[0], x - 1, y - 7, 2, 1);
  },
  rock(c, x, y, s) { petBlob(c, x, y - 3, 5, 3, s.stone); petPx(c, s.stone[1], x + 1, y - 4, 1, 2); },
  boulder(c, x, y, s) { petBlob(c, x, y - 6, 9, 6, s.stone); petPx(c, s.stone[1], x + 2, y - 8, 1, 3); petPx(c, s.stone[1], x + 3, y - 6, 2, 1); },
  pile(c, x, y, s) { petBlob(c, x - 3, y - 2, 3, 2, s.stone); petBlob(c, x + 3, y - 2, 3, 2, s.stone); petBlob(c, x, y - 4, 3, 2, s.stone); },
  spike(c, x, y, s) {
    for (let k = 0; k < 13; k++) {
      const half = 1 + (k >> 1), row = y - 13 + k;
      petPx(c, s.stone[0], x - half - 1, row, 2 * half + 3, 1);
      petPx(c, s.stone[2], x - half, row, 2 * half + 1, 1);
      petPx(c, s.stone[3], x - half, row, Math.max(1, half - 1), 1);
      petPx(c, s.stone[1], x + half - 1, row, 2, 1);
    }
    petPx(c, s.stone[0], x - 1, y - 14, 2, 1);
  },
  flower(c, x, y, s, r) {
    const b = s.bloom[Math.floor(r * s.bloom.length)];
    petPx(c, s.leaf[1], x, y - 3, 1, 3); petPx(c, s.leaf[3], x + 1, y - 2);
    petPx(c, b, x - 1, y - 5, 3, 1); petPx(c, b, x, y - 6, 1, 3); petPx(c, '#f6e58d', x, y - 5);
  },
  tuft(c, x, y, s) { for (const [dx, h] of [[-2, 2], [-1, 3], [0, 4], [1, 3], [2, 2]]) { petPx(c, s.leaf[1], x + dx, y - h, 1, h); petPx(c, s.leaf[3], x + dx, y - h, 1, 1); } },
  shell(c, x, y) { petPx(c, '#8a6a52', x - 2, y - 1, 5, 1); petPx(c, '#f6e9d8', x - 2, y - 2, 5, 1); petPx(c, '#e8b9a0', x - 1, y - 3, 3, 1); petPx(c, '#fff', x - 1, y - 2); },
  star(c, x, y) { petPx(c, '#b8542c', x - 2, y - 3, 5, 1); petPx(c, '#f08a5d', x - 1, y - 3, 3, 1); petPx(c, '#f08a5d', x, y - 5, 1, 4); petPx(c, '#f08a5d', x - 1, y - 2); petPx(c, '#f08a5d', x + 1, y - 2); },
  mushroom(c, x, y, s, r) {
    const b = s.bloom[Math.floor(r * s.bloom.length)];
    petPx(c, '#5a4a3a', x - 1, y - 4, 3, 4); petPx(c, '#efe6d5', x, y - 4, 1, 4);
    petBlob(c, x, y - 6, 4, 2, ['#2a1a20', b, b, '#fff']);
    petPx(c, '#fff', x - 2, y - 7); petPx(c, '#fff', x + 1, y - 6);
  },
  crystal(c, x, y, s, r, t) {
    const b = s.bloom[Math.floor(r * s.bloom.length)];
    for (const [dx, h, w] of [[-3, 6, 2], [0, 11, 3], [3, 7, 2]]) {
      petPx(c, '#15122a', x + dx - 1, y - h - 1, w + 2, h + 1);
      petPx(c, b, x + dx, y - h, w, h);
      petPx(c, '#ffffff', x + dx, y - h, 1, h - 1);
      petPx(c, '#00000033', x + dx + w - 1, y - h + 1, 1, h - 1);
    }
    if (t != null) petPx(c, '#ffffff', x, y - 10 + (Math.floor(t / 6 + r * 9) % 7), 2, 1);
  },
  lava(c, x, y, s, r, t) {
    petDisc(c, '#3a1410', x, y - 3, 11, 4); petDisc(c, '#b8361a', x, y - 3, 10, 3); petDisc(c, '#f08a2c', x, y - 3, 7, 2);
    if (t != null) { const k = Math.floor(t / 3 + r * 7) % 9; petPx(c, '#ffd24a', x - 5 + k, y - 4); petPx(c, '#ffe9a0', x + 4 - (k >> 1), y - 3); }
  },
  ember(c, x, y, s, r, t) { if (t == null) return; const k = Math.floor(t / 4 + r * 5); petPx(c, k % 3 ? '#f08a2c' : '#ffd24a', x, y - 1 - (k % 4)); },
  snow(c, x, y) { petDisc(c, '#b8c4ce', x, y - 1, 6, 2); petDisc(c, '#f4f7fa', x, y - 2, 5, 1); },
  puddle(c, x, y) { petDisc(c, '#2f4f99', x, y - 2, 5, 2); petDisc(c, '#5f7fc9', x, y - 2, 4, 1); petPx(c, '#cfe0ff', x - 2, y - 3, 2, 1); },
  hut(c, x, y) {
    petPx(c, '#3a2414', x - 11, y - 12, 22, 12); petPx(c, '#c9a36b', x - 10, y - 11, 20, 11); petPx(c, '#e2c08a', x - 10, y - 11, 2, 11);
    for (let k = 1; k < 11; k += 3) petPx(c, '#a8834f', x - 10, y - 11 + k, 20, 1);
    petPx(c, '#3a2414', x - 2, y - 8, 5, 8); petPx(c, '#6b4226', x - 1, y - 7, 3, 7); petPx(c, '#ffd75e', x + 1, y - 4);
    petPx(c, '#3a2414', x + 4, y - 9, 5, 4); petPx(c, '#f6e58d', x + 5, y - 8, 3, 2);
    for (let r = 0; r < 8; r++) { petPx(c, '#5e1c18', x - 9 - r, y - 20 + r, 18 + 2 * r, 1); petPx(c, r % 2 ? '#c0453d' : '#a8382f', x - 8 - r, y - 20 + r, 16 + 2 * r, 1); petPx(c, '#e06a5c', x - 8 - r, y - 20 + r, 3, 1); }
  },
  fence(c, x, y, s) {
    petPx(c, s.wood[0], x - 6, y - 7, 12, 3); petPx(c, s.wood[0], x - 6, y - 3, 12, 3);
    petPx(c, s.wood[2], x - 6, y - 6, 12, 1); petPx(c, s.wood[2], x - 6, y - 2, 12, 1);
    petPx(c, s.wood[0], x - 6, y - 9, 3, 9); petPx(c, s.wood[3], x - 5, y - 8, 1, 8);
  },
  fountain(c, x, y, s, r, t) {
    petDisc(c, s.stone[0], x, y - 4, 13, 5); petDisc(c, s.stone[2], x, y - 5, 12, 4); petDisc(c, s.stone[3], x - 1, y - 6, 11, 3);
    petDisc(c, '#3f84b8', x, y - 5, 10, 2); petDisc(c, '#6fb7e6', x, y - 5, 8, 1);
    petPx(c, s.stone[0], x - 2, y - 14, 4, 9); petPx(c, s.stone[2], x - 1, y - 14, 2, 9); petPx(c, s.stone[3], x - 1, y - 14, 1, 9);
    if (t != null) { const k = Math.floor(t / 3) % 2; petPx(c, '#d5eefb', x - 1, y - 17, 2, 3); petPx(c, '#d5eefb', x - 4 - k, y - 14 + k, 1, 2); petPx(c, '#d5eefb', x + 3 + k, y - 14 + k, 1, 2); petPx(c, '#ffffff', x - 3 + 6 * k, y - 6); }
  },
  bench(c, x, y, s) {
    petPx(c, s.wood[0], x - 7, y - 8, 14, 3); petPx(c, s.wood[2], x - 6, y - 7, 12, 1);
    petPx(c, s.wood[0], x - 7, y - 4, 14, 2); petPx(c, s.wood[3], x - 6, y - 4, 12, 1);
    petPx(c, '#2e2016', x - 6, y - 2, 2, 2); petPx(c, '#2e2016', x + 4, y - 2, 2, 2);
  },
  lamp(c, x, y, s, r, t) {
    petPx(c, '#23252c', x - 1, y - 17, 3, 17); petPx(c, '#4a4e5a', x, y - 17, 1, 17);
    petPx(c, '#23252c', x - 3, y - 21, 7, 5); petPx(c, t != null && petNight() ? '#fff3b0' : '#f6e58d', x - 2, y - 20, 5, 3);
  },
  clover(c, x, y, s) { for (const [dx, dy] of [[-1, -2], [1, -2], [0, -3]]) petPx(c, s.leaf[3], x + dx, y + dy, 2, 1); petPx(c, s.leaf[1], x, y - 1, 1, 2); },
  haystack(c, x, y) { petBlob(c, x, y - 6, 8, 6, ['#5a4210', '#b88a2a', '#dcb04a', '#f2d47a']); for (let i = -6; i < 7; i += 3) petPx(c, '#8a6a1a', x + i, y - 8 + (i & 3), 1, 3); },
  well(c, x, y, s) {
    petBlob(c, x, y - 4, 7, 4, s.stone); petDisc(c, '#14243a', x, y - 5, 4, 1); petPx(c, '#2a4a6a', x - 2, y - 6, 3, 1);
    petPx(c, s.wood[0], x - 7, y - 18, 2, 13); petPx(c, s.wood[0], x + 6, y - 18, 2, 13); petPx(c, s.wood[2], x - 6, y - 18, 1, 12); petPx(c, s.wood[2], x + 7, y - 18, 1, 12);
    for (let r = 0; r < 4; r++) petPx(c, r === 3 ? '#5e1c18' : '#a8382f', x - 9 + r, y - 22 + r, 19 - 2 * r, 1);
    petPx(c, '#3a2a1a', x - 1, y - 17, 1, 6); petPx(c, '#6b4a2c', x - 2, y - 11, 3, 2);
  },
  garden(c, x, y, s) {
    petPx(c, '#3a2414', x - 14, y - 12, 28, 12); petPx(c, '#6b4a2c', x - 13, y - 11, 26, 10);
    for (let r = 0; r < 3; r++) for (let i = 0; i < 6; i++) {
      const px = x - 11 + i * 4, py = y - 9 + r * 3;
      petPx(c, '#4e341c', px - 1, py + 1, 3, 1); petPx(c, s.leaf[3], px, py - 1, 1, 2); petPx(c, s.leaf[4], px - 1, py - 1); petPx(c, s.leaf[2], px + 1, py - 2);
      if ((r + i) % 4 === 0) petPx(c, r === 1 ? '#e05a3a' : '#f08a2c', px, py, 1, 1);
    }
  },
  pond(c, x, y, s, r, t) {
    petDisc(c, '#3a6a3a', x, y - 4, 12, 4); petDisc(c, '#2f6fae', x, y - 4, 11, 3); petDisc(c, '#4a92d0', x - 1, y - 5, 9, 2);
    petPx(c, '#9fd3f2', x - 6, y - 6, 4, 1);
    for (const [dx, dy] of [[-5, -3], [4, -5], [6, -2]]) { petDisc(c, '#3f8f4a', x + dx, y + dy, 2, 1); petPx(c, '#5cb05a', x + dx - 1, y + dy - 1, 2, 1); }
    petPx(c, '#f2a0c0', x + 4, y - 6, 2, 1);
    if (t != null) { const k = Math.floor(t / 4) % 8; petPx(c, '#cfeaff', x - 3 + k, y - 4 + (k % 3 ? 0 : 1), 2, 1); }
  },
  pethouse(c, x, y) {
    petPx(c, '#3a2414', x - 7, y - 9, 14, 9); petPx(c, '#c9a36b', x - 6, y - 8, 12, 8); petPx(c, '#e2c08a', x - 6, y - 8, 2, 8);
    petBlob(c, x, y - 3, 3, 3, ['#1a1010', '#2a1a14', '#2a1a14', '#3a2a20']); petPx(c, '#1a1010', x - 3, y - 3, 7, 3);
    for (let r = 0; r < 5; r++) petPx(c, r === 4 ? '#5e1c18' : r % 2 ? '#c0453d' : '#a8382f', x - 4 - r, y - 14 + r, 8 + 2 * r, 1);
    petPx(c, '#f2c14e', x - 2, y - 11, 4, 1);
  },
  mailbox(c, x, y) { petPx(c, '#3a2414', x, y - 9, 2, 9); petPx(c, '#1d1f27', x - 3, y - 13, 8, 5); petPx(c, '#3a6ac0', x - 2, y - 12, 6, 3); petPx(c, '#e0344d', x + 4, y - 15, 1, 4); },
  statue(c, x, y, s) {
    petPx(c, s.stone[0], x - 6, y - 6, 12, 6); petPx(c, s.stone[2], x - 5, y - 5, 10, 4); petPx(c, s.stone[3], x - 5, y - 5, 10, 1);
    petBlob(c, x, y - 12, 4, 5, s.stone); petBlob(c, x, y - 18, 3, 3, s.stone); petPx(c, s.stone[1], x - 3, y - 22, 1, 2); petPx(c, s.stone[1], x + 2, y - 22, 1, 2);
    petPx(c, s.stone[0], x - 1, y - 18); petPx(c, s.stone[0], x + 1, y - 18);
  },
  planter(c, x, y, s, r) {
    petPx(c, s.stone[0], x - 7, y - 5, 14, 5); petPx(c, s.stone[2], x - 6, y - 4, 12, 3); petPx(c, '#5a3a20', x - 6, y - 5, 12, 1);
    for (let i = 0; i < 5; i++) { const b = s.bloom[(i + Math.floor(r * 4)) % s.bloom.length]; petPx(c, s.leaf[2], x - 5 + i * 2.5, y - 7, 1, 2); petPx(c, b, x - 6 + i * 2.5, y - 8, 2, 1); }
  },
  kiosk(c, x, y, s) {
    petPx(c, '#2a2020', x - 8, y - 9, 16, 9); petPx(c, '#e8d8b8', x - 7, y - 8, 14, 7); petPx(c, '#8a5f3a', x - 7, y - 4, 14, 1);
    for (let i = 0; i < 8; i++) petPx(c, i % 2 ? '#f4f1e6' : '#e0344d', x - 9 + i * 2.25, y - 13, 2, 4);
    petPx(c, '#2a2020', x - 9, y - 14, 18, 1); petPx(c, '#f2c14e', x - 4, y - 7, 2, 2); petPx(c, '#6fb7e6', x, y - 7, 2, 2); petPx(c, '#f25f5c', x + 3, y - 7, 2, 2);
  },
  sign(c, x, y, s) { petPx(c, s.wood[0], x - 1, y - 10, 2, 10); petPx(c, s.wood[0], x - 6, y - 15, 12, 7); petPx(c, s.wood[2], x - 5, y - 14, 10, 5); petPx(c, s.wood[1], x - 4, y - 12, 8, 1); },
  vent(c, x, y, s, r, t) {
    petBlob(c, x, y - 3, 5, 3, s.stone); petDisc(c, '#1a0a08', x, y - 4, 2, 1); petPx(c, '#f08a2c', x - 1, y - 4, 2, 1);
    if (t != null) for (let i = 0; i < 3; i++) { const k = (Math.floor(t / 2) + i * 6) % 18; c.globalAlpha = 1 - k / 18; petDisc(c, '#d8d0d0', x + Math.round(Math.sin((k + i) / 3) * 2), y - 6 - k, 1 + (k >> 3), 1); c.globalAlpha = 1; }
  },
  obsidian(c, x, y) { for (const [dx, h] of [[-2, 6], [1, 9], [3, 5]]) { petPx(c, '#0a080c', dx + x - 1, y - h - 1, 3, h + 1); petPx(c, '#2a2030', dx + x, y - h, 1, h); petPx(c, '#8a6aa0', dx + x, y - h, 1, 2); } },
  bones(c, x, y) { petPx(c, '#e8dcc0', x - 4, y - 2, 8, 1); petPx(c, '#e8dcc0', x - 5, y - 3, 2, 3); petPx(c, '#e8dcc0', x + 3, y - 3, 2, 3); petPx(c, '#b8a888', x - 4, y - 1, 8, 1); },
  umbrella(c, x, y) {
    petPx(c, '#5a4a3a', x, y - 16, 1, 16);
    for (let r = 0; r < 4; r++) for (let i = -8 + r; i < 9 - r; i++) petPx(c, (i + 20) % 4 < 2 ? '#e0344d' : '#f4f1e6', x + i, y - 20 + 3 - r, 1, 1);
    petPx(c, '#2a2020', x - 9, y - 17, 19, 1); petDisc(c, '#c8b07a', x, y, 6, 1);
  },
  sandcastle(c, x, y) {
    petPx(c, '#8a6a3a', x - 7, y - 7, 14, 7); petPx(c, '#d9bc80', x - 6, y - 6, 12, 6); petPx(c, '#e8d4a0', x - 6, y - 6, 12, 1);
    for (const dx of [-6, 3]) { petPx(c, '#8a6a3a', x + dx - 1, y - 11, 5, 5); petPx(c, '#d9bc80', x + dx, y - 10, 3, 4); petPx(c, '#8a6a3a', x + dx, y - 12, 1, 1); petPx(c, '#8a6a3a', x + dx + 2, y - 12, 1, 1); }
    petPx(c, '#5a4a3a', x, y - 16, 1, 6); petPx(c, '#e0344d', x + 1, y - 16, 3, 2); petPx(c, '#3a2a1a', x - 1, y - 3, 3, 3);
  },
  crab(c, x, y, s, r, t) {
    const k = t == null ? 0 : Math.round(Math.sin(t / 6 + r * 9) * 6), cx = x + k;
    petBlob(c, cx, y - 3, 3, 2, ['#5a1008', '#c0301a', '#e8502a', '#ff9070']); petPx(c, '#fff', cx - 2, y - 6); petPx(c, '#fff', cx + 1, y - 6);
    petPx(c, '#c0301a', cx - 5, y - 4, 2, 2); petPx(c, '#c0301a', cx + 4, y - 4, 2, 2);
    if (t != null && (t >> 1) % 2) { petPx(c, '#5a1008', cx - 3, y - 1); petPx(c, '#5a1008', cx + 2, y - 1); } else { petPx(c, '#5a1008', cx - 4, y - 1); petPx(c, '#5a1008', cx + 3, y - 1); }
  },
  pier(c, x, y, s) {
    for (let i = 0; i < 22; i++) { petPx(c, s.wood[0], x - 8, y - 2 - i, 16, 1); petPx(c, i % 3 === 2 ? s.wood[1] : s.wood[2], x - 7, y - 2 - i, 14, 1); }
    for (const dx of [-8, 7]) { petPx(c, '#2a1a10', x + dx, y - 24, 2, 23); }
  },
  boat(c, x, y, s, r, t) {
    const bob = t == null ? 0 : Math.round(Math.sin(t / 8) * 1);
    petPx(c, '#2a1a10', x - 8, y - 3 + bob, 16, 3); petPx(c, '#a8382f', x - 7, y - 3 + bob, 14, 2); petPx(c, '#2a1a10', x - 6, y + bob, 12, 1);
    petPx(c, '#3a2a1a', x, y - 14 + bob, 1, 11); for (let i = 0; i < 9; i++) petPx(c, '#f4f1e6', x + 1, y - 13 + i + bob, Math.max(1, 6 - Math.abs(i - 4)), 1);
  },
  log(c, x, y, s) {
    petPx(c, s.wood[0], x - 10, y - 6, 20, 6); petPx(c, s.wood[2], x - 9, y - 5, 18, 4); petPx(c, s.wood[3], x - 9, y - 5, 18, 1);
    petDisc(c, s.wood[0], x + 9, y - 3, 2, 3); petDisc(c, '#c9a36b', x + 9, y - 3, 1, 2); petPx(c, s.leaf[3], x - 6, y - 7, 3, 1);
  },
  stump(c, x, y, s) {
    petPx(c, s.wood[0], x - 5, y - 6, 10, 6); petPx(c, s.wood[2], x - 4, y - 5, 8, 5); petPx(c, s.wood[3], x - 4, y - 5, 2, 5);
    petDisc(c, '#c9a36b', x, y - 7, 4, 1); petPx(c, '#9a7446', x - 1, y - 7, 2, 1); petPx(c, s.wood[0], x - 6, y - 1, 2, 1); petPx(c, s.wood[0], x + 4, y - 1, 2, 1);
  },
  fern(c, x, y, s) { for (const [dx, len] of [[-1, 6], [1, 5], [0, 7]]) for (let i = 0; i < len; i++) { petPx(c, s.leaf[i % 2 ? 2 : 3], x + dx * i * .6 - 1, y - i - 1, 2, 1); } },
  berrybush(c, x, y, s, r) {
    PET_PROPS.bush(c, x, y, s, .1);
    for (const [dx, dy] of [[-3, -5], [2, -6], [0, -3], [4, -3]]) petPx(c, r > .5 ? '#3a4ae0' : '#e0344d', x + dx, y + dy, 1, 1);
  },
  cabin(c, x, y, s) {
    petPx(c, '#2a1a10', x - 12, y - 13, 24, 13);
    for (let i = 0; i < 6; i++) { petPx(c, i % 2 ? s.wood[2] : s.wood[3], x - 11, y - 12 + i * 2, 22, 2); petPx(c, s.wood[1], x - 11, y - 11 + i * 2, 22, 1); }
    petPx(c, '#2a1a10', x - 2, y - 8, 5, 8); petPx(c, '#f6e58d', x + 5, y - 9, 3, 3);
    for (let r = 0; r < 6; r++) { petPx(c, '#5a6670', x - 10 - r, y - 19 + r, 20 + 2 * r, 1); petPx(c, '#f4f7fa', x - 9 - r, y - 19 + r, 18 + 2 * r - 3, 1); }
    petPx(c, '#5a4636', x + 6, y - 24, 3, 6);
  },
  snowman(c, x, y) {
    const k = ['#6a7a8a', '#c8d4de', '#e8eef2', '#ffffff'];
    petBlob(c, x, y - 5, 5, 4, k); petBlob(c, x, y - 12, 4, 3, k);
    petPx(c, '#1d1f27', x - 2, y - 13); petPx(c, '#1d1f27', x + 1, y - 13); petPx(c, '#f08a2c', x, y - 12, 3, 1);
    petPx(c, '#1d1f27', x - 3, y - 18, 7, 2); petPx(c, '#1d1f27', x - 2, y - 21, 5, 3); petPx(c, '#e0344d', x - 4, y - 9, 8, 1);
  },
  icecrystal(c, x, y) { for (const [dx, h] of [[-2, 5], [0, 8], [2, 4]]) { petPx(c, '#3a6a9a', x + dx - 1, y - h - 1, 3, h + 1); petPx(c, '#bfe6ff', x + dx, y - h, 1, h); petPx(c, '#ffffff', x + dx, y - h, 1, 1); } },
  frozenpond(c, x, y) { petDisc(c, '#7aa0c0', x, y - 4, 12, 4); petDisc(c, '#bfe6ff', x, y - 4, 11, 3); petPx(c, '#ffffff', x - 7, y - 5, 5, 1); petPx(c, '#ffffff', x + 2, y - 3, 4, 1); petPx(c, '#9ac0dc', x - 2, y - 6, 1, 3); },
  glowshroom(c, x, y, s, r, t) {
    const b = s.bloom[Math.floor(r * s.bloom.length)], on = t == null || Math.floor(t / 6 + r * 8) % 4 !== 0;
    petPx(c, '#cfc8e8', x, y - 3, 1, 3);
    if (on) { c.globalAlpha = .3; petDisc(c, b, x, y - 4, 4, 3); c.globalAlpha = 1; }
    petDisc(c, b, x, y - 4, 2, 1); petPx(c, '#ffffff', x - 1, y - 5);
  },
  torch(c, x, y, s, r, t) {
    petPx(c, '#2a1a10', x - 1, y - 12, 3, 12); petPx(c, '#5a3a20', x, y - 12, 1, 12); petPx(c, '#3a3a40', x - 2, y - 13, 5, 2);
    const k = t == null ? 0 : (t + Math.floor(r * 5)) % 3;
    c.globalAlpha = .25; petDisc(c, '#ffb040', x, y - 16, 6, 5); c.globalAlpha = 1;
    petPx(c, '#e0501a', x - 1, y - 17 - k, 3, 4 + k); petPx(c, '#ffd24a', x, y - 16 - k, 1, 3); petPx(c, '#fff3b0', x, y - 15, 1, 1);
  },
  cavepool(c, x, y) { petDisc(c, '#0a0a1a', x, y - 4, 13, 4); petDisc(c, '#1a2a5a', x, y - 4, 12, 3); petDisc(c, '#2a4a8a', x - 2, y - 5, 8, 1); petPx(c, '#8be8e0', x - 6, y - 5, 2, 1); petPx(c, '#c79bf2', x + 5, y - 3, 2, 1); },
  minecart(c, x, y, s) {
    for (let i = -14; i < 15; i += 4) petPx(c, '#5a3e22', x + i, y - 1, 2, 2);
    petPx(c, '#5a5a62', x - 16, y - 2, 32, 1); petPx(c, '#5a5a62', x - 16, y + 1, 32, 1);
    petPx(c, '#1d1f27', x - 8, y - 11, 16, 9); petPx(c, '#6a6e7a', x - 7, y - 10, 14, 7); petPx(c, '#8a8e9a', x - 7, y - 10, 14, 1);
    petBlob(c, x - 2, y - 12, 3, 2, s.stone); petBlob(c, x + 3, y - 12, 2, 2, ['#3a2a10', '#b88a2a', '#f2c14e', '#fff0a0']);
    for (const dx of [-5, 4]) { petDisc(c, '#1d1f27', x + dx, y - 2, 2, 2); petPx(c, '#8a8e9a', x + dx, y - 2); }
  },
  crate(c, x, y, s) {
    petPx(c, s.wood[0], x - 6, y - 11, 12, 11); petPx(c, s.wood[2], x - 5, y - 10, 10, 9); petPx(c, s.wood[3], x - 5, y - 10, 10, 1);
    for (let i = 0; i < 9; i++) petPx(c, s.wood[1], x - 5 + i, y - 10 + i, 1, 1); petPx(c, s.wood[1], x - 5, y - 6, 10, 1);
  },
  pickaxe(c, x, y, s) { petBlob(c, x, y - 3, 4, 3, s.stone); petPx(c, s.wood[2], x - 1, y - 12, 2, 8); petPx(c, '#3a3e48', x - 5, y - 13, 10, 2); petPx(c, '#9aa0a8', x - 4, y - 13, 8, 1); },
  blocks(c, x, y, s) {
    for (const [dx, dy, w, h] of [[-9, -6, 9, 6], [0, -6, 9, 6], [-5, -12, 9, 6]]) { petPx(c, s.stone[0], x + dx, y + dy, w, h); petPx(c, s.stone[2], x + dx + 1, y + dy + 1, w - 2, h - 2); petPx(c, s.stone[3], x + dx + 1, y + dy + 1, w - 2, 1); }
  },
  grave(c, x, y, s) {
    petPx(c, s.stone[0], x - 5, y - 12, 10, 12); petPx(c, s.stone[0], x - 4, y - 13, 8, 1);
    petPx(c, s.stone[2], x - 4, y - 12, 8, 12); petPx(c, s.stone[3], x - 4, y - 12, 2, 12);
    petPx(c, s.stone[1], x - 1, y - 10, 2, 6); petPx(c, s.stone[1], x - 3, y - 8, 6, 2);
    petDisc(c, s.leaf[2], x, y, 6, 1);
  },
};
const PET_LIVE = new Set(['crystal', 'lava', 'ember', 'fountain', 'lamp', 'pond', 'vent', 'crab', 'boat', 'glowshroom', 'torch']);  // o que mexe: desenhado a cada quadro
const petPropUrls = new Map();
function petPropCanvas(kind, key, s, r) {  // a coisa parada, pintada uma vez (64×64, com o pé em 32, 60)
  const id = `${key}:${kind}:${Math.floor(r * 4)}`;
  if (!petPropUrls.has(id)) {
    const cv = document.createElement('canvas');
    cv.width = cv.height = 64;
    PET_PROPS[kind](cv.getContext('2d'), 32, 60, s, Math.floor(r * 4) / 4 + .1, null);
    petPropUrls.set(id, cv);
  }
  return petPropUrls.get(id);
}
function petLayout(key, W, grave = false) {  // as coisas do lugar, do fundo para a frente
  const s = PET_SCENES[key] || PET_SCENES.rancho, rnd = petRng(petHash(key) + W), props = [];
  const pick = list => list[Math.floor(rnd() * list.length)];
  const add = (kind, x, y) => { const r = rnd(); if (key === 'rancho' || !petNearRoad(W, x, y)) props.push({ kind, x: Math.round(x), y: Math.round(y), r }); };
  const backY = s.backY || 30;
  for (let x = 6 + rnd() * 8; x < W + 6; x += 18 + rnd() * 10) add(pick(s.back), x, backY + rnd() * 7);  // a fileira do fundo
  for (const side of [0, 1]) for (let y = backY + 26 + rnd() * 10; y < PET_H - 4; y += 22 + rnd() * 14) add(pick(s.side), side ? W - 5 - rnd() * 5 : 5 + rnd() * 5, y);
  for (let i = 0; i < W / 10; i++) add(pick(s.decor), 12 + rnd() * (W - 24), backY + 16 + rnd() * (PET_H - backY - 18));
  for (const [kind, fx, y] of s.features || []) add(kind, fx * W, y);
  if (s.fence) for (let x = W * .5; x < W - 14; x += 12) add('fence', x, 44);
  if (grave) add('grave', W * .5 - 22, 70);
  return props;
}
const PET_BACKDROPS = {  // o fundo de cada lugar, na faixa de cima: dá profundidade (a cena é vista de cima e de um pouco de frente)
  mata(c, W, s, rnd) {  // a mata fechada atrás do rancho
    for (let x = -6; x < W + 10; x += 8 + Math.floor(rnd() * 5)) petBlob(c, x, 5 + Math.floor(rnd() * 4), 7 + Math.floor(rnd() * 3), 6, s.leaf);
    for (let x = 4; x < W; x += 13 + Math.floor(rnd() * 9)) petPx(c, s.wood[1], x, 13, 2, 5);
  },
  casas(c, W, s, rnd) {  // as casinhas em volta da praça
    for (let x = -4; x < W;) {
      const w = 16 + Math.floor(rnd() * 10), h = 12 + Math.floor(rnd() * 6), base = 22;
      const wall = ['#f2e2c4', '#e8c8b0', '#cfe0e8', '#f0d0d8', '#e0e8c8'][Math.floor(rnd() * 5)], roof = ['#b84a3a', '#4a6ab8', '#7a5a3a', '#3a8a6a'][Math.floor(rnd() * 4)];
      petPx(c, '#3a3030', x, base - h, w, h + 1); petPx(c, wall, x + 1, base - h + 1, w - 2, h - 1); petPx(c, '#00000022', x + w - 3, base - h + 1, 2, h - 1);
      for (let r = 0; r < 5; r++) petPx(c, r === 4 ? '#2a2020' : roof, x - 2 + r, base - h - 5 + r, w + 4 - 2 * r, 1);
      for (let wx = x + 3; wx < x + w - 4; wx += 6) { petPx(c, '#3a3030', wx, base - h + 3, 4, 4); petPx(c, '#9fd3f2', wx + 1, base - h + 4, 2, 2); }
      petPx(c, '#5a3a2a', x + Math.floor(w / 2) - 1, base - 5, 3, 5);
      x += w + 2;
    }
  },
  penhasco(c, W, s, rnd) {  // o paredão de rocha escura, com o vulcão no meio
    for (let x = 0; x < W; x++) { const h = 14 + Math.round(Math.sin(x / 7) * 2 + rnd() * 2); petPx(c, s.stone[1], x, 0, 1, h); petPx(c, s.stone[0], x, h, 1, 2); if (x % 4 === 0) petPx(c, s.stone[2], x, Math.floor(rnd() * h), 1, 2); }
    const cx = Math.round(W * .55);
    for (let r = 0; r < 16; r++) { const half = 4 + r; petPx(c, s.stone[0], cx - half - 1, r, 2 * half + 2, 1); petPx(c, r < 3 ? '#e0501a' : s.stone[2], cx - half, r, 2 * half, 1); petPx(c, s.stone[3], cx - half, r, 2, 1); }
  },
  floresta(c, W, s, rnd) {  // a floresta fechada: as copas escuras e os troncos
    for (let x = -6; x < W + 10; x += 6 + Math.floor(rnd() * 4)) petBlob(c, x, 4 + Math.floor(rnd() * 5), 6 + Math.floor(rnd() * 3), 6, [s.leaf[0], s.leaf[0], s.leaf[1], s.leaf[2], s.leaf[2]]);
    for (let x = 2; x < W; x += 7 + Math.floor(rnd() * 6)) { petPx(c, s.wood[0], x, 10, 3, 9); petPx(c, s.wood[1], x + 1, 10, 1, 9); }
    for (let x = 10; x < W; x += 31) { c.globalAlpha = .12; for (let r = 0; r < 30; r++) petPx(c, '#fff3b0', x + r * .6, 12 + r, 4, 1); c.globalAlpha = 1; }  // a luz entre as folhas
  },
  montanhas(c, W, s, rnd) {  // os picos nevados ao fundo
    for (let x = 0; x < W; x++) {
      const h = 6 + Math.round(Math.abs(((x * 7 + 20) % 46) - 23) * .55 + rnd() * 2);
      petPx(c, s.stone[1], x, 20 - h, 1, h); petPx(c, s.stone[2], x, 20 - h, 1, Math.max(1, h >> 1));
      if (h > 12) petPx(c, '#f4f7fa', x, 20 - h, 1, Math.round((h - 12) * .8) + 1);
    }
    petPx(c, s.stone[0], 0, 20, W, 1);
  },
  teto(c, W, s, rnd) {  // o teto da gruta, com as pedras que pingam
    petPx(c, s.stone[0], 0, 0, W, 10);
    for (let x = 0; x < W; x += 2 + Math.floor(rnd() * 3)) { const h = 3 + Math.floor(rnd() * 9); for (let r = 0; r < h; r++) petPx(c, r === h - 1 ? s.stone[3] : s.stone[1], x + (r >> 2), 9 + r, Math.max(1, 3 - (r >> 1)), 1); }
    for (let i = 0; i < W / 9; i++) petPx(c, s.bloom[i % s.bloom.length], Math.floor(rnd() * W), 2 + Math.floor(rnd() * 7));
  },
  paredao(c, W, s, rnd) {  // a parede cortada da pedreira, em camadas, com a escada
    const bands = [s.stone[2], s.stone[1], s.stone[3], s.stone[2], '#a08a64'];
    for (let r = 0; r < 18; r++) petPx(c, bands[Math.floor(r / 4) % bands.length], 0, r, W, 1);
    for (let x = 0; x < W; x += 9 + Math.floor(rnd() * 6)) petPx(c, s.stone[0], x, Math.floor(rnd() * 14), 1, 4);
    petPx(c, s.stone[0], 0, 18, W, 1);
    const lx = Math.round(W * .82);
    for (let r = 0; r < 18; r += 3) petPx(c, s.wood[2], lx, r, 6, 1);
    petPx(c, s.wood[1], lx, 0, 1, 19); petPx(c, s.wood[1], lx + 5, 0, 1, 19);
  },
};
const PET_FLOORS = {  // o chão de cada lugar, além do pontilhado: o que dá a textura dele
  rancho(c, W, s, rnd) { for (let i = 0; i < W / 4; i++) { const x = Math.floor(rnd() * W), y = 24 + Math.floor(rnd() * (PET_H - 24)); petPx(c, '#f4f1e6', x, y); petPx(c, '#f2c14e', x + 1, y); } },
  tiles(c, W, s, rnd, [fx, fy]) {  // as pedras do chão em volta da fonte
    const cx = Math.round(fx * W), cy = fy - 2;
    for (let y = -10; y <= 10; y += 3) for (let x = -22; x <= 22; x += 4) {
      if ((x / 22) ** 2 + (y / 10) ** 2 > 1) continue;
      petPx(c, s.stone[1], cx + x + (y % 2 ? 2 : 0), cy + y, 4, 3); petPx(c, s.stone[3], cx + x + (y % 2 ? 2 : 0), cy + y, 3, 2);
    }
  },
  cracks(c, W, s, rnd) {  // as rachaduras com brilho de lava
    for (let i = 0; i < W / 18; i++) { let x = Math.floor(rnd() * W), y = 24 + Math.floor(rnd() * (PET_H - 30));
      for (let k = 0; k < 8; k++) { petPx(c, '#2a1414', x, y, 2, 1); if (k % 3 === 1) petPx(c, '#f08a2c', x, y); x += 1 + Math.floor(rnd() * 2); y += Math.floor(rnd() * 3) - 1; } }
  },
  ripples(c, W, s, rnd) {  // a areia molhada perto da água e as marcas do vento
    petPx(c, '#d8c088', 0, s.water + 3, W, 3);
    for (let i = 0; i < W / 6; i++) { const x = Math.floor(rnd() * W), y = 34 + Math.floor(rnd() * (PET_H - 36)); petPx(c, s.ground[2], x, y, 5, 1); petPx(c, s.ground[1], x + 1, y + 1, 4, 1); }
  },
  litter(c, W, s, rnd) {  // as folhas secas e o musgo
    for (let i = 0; i < W * 1.4; i++) petPx(c, ['#a8743f', '#c9a33a', '#8a5a2a', '#2f6a35'][i % 4], Math.floor(rnd() * W), 20 + Math.floor(rnd() * (PET_H - 20)), 1 + (i % 3 === 0), 1);
  },
  drifts(c, W, s, rnd) {  // os montes de neve e as pegadas
    for (let i = 0; i < W / 14; i++) petDisc(c, '#f4f7fa', Math.floor(rnd() * W), 26 + Math.floor(rnd() * (PET_H - 30)), 3 + Math.floor(rnd() * 4), 1);
    for (let k = 0, x = Math.floor(rnd() * W * .3), y = 70; k < 16; k++, x += 5) { petPx(c, '#a8b4c0', x, y + (k % 2) * 2, 2, 1); }
  },
  moss(c, W, s, rnd) { for (let i = 0; i < W / 3; i++) petPx(c, rnd() < .5 ? '#3a8a7a' : '#6a4a9a', Math.floor(rnd() * W), 20 + Math.floor(rnd() * (PET_H - 20))); },
  gravel(c, W, s, rnd) {
    for (let i = 0; i < W; i++) petPx(c, rnd() < .5 ? s.stone[1] : s.stone[3], Math.floor(rnd() * W), 22 + Math.floor(rnd() * (PET_H - 22)));
    for (let i = 0; i < W / 30; i++) { const x = Math.floor(rnd() * W), y = 30 + Math.floor(rnd() * (PET_H - 40)); petPx(c, s.stone[1], x, y, 10, 1); petPx(c, s.stone[1], x, y, 1, 6); }
  },
};
function petGround(key, W) {  // o chão parado (o pontilhado, a grama, o caminho, a água), guardado numa tela à parte
  if (PET.ground?.key === key && PET.ground.W === W) return PET.ground.cv;
  const s = PET_SCENES[key] || PET_SCENES.rancho, cv = document.createElement('canvas'), rnd = petRng(petHash(key) * 3 + W);
  cv.width = W; cv.height = PET_H;
  const c = cv.getContext('2d'), [base, dark, light] = s.ground;
  petPx(c, base, 0, 0, W, PET_H);
  for (let i = 0; i < W * PET_H / 40; i++) {  // manchas largas, para o chão não ficar liso
    const x = Math.floor(rnd() * W), y = Math.floor(rnd() * PET_H);
    petDisc(c, i % 2 ? dark : light, x, y, 2 + Math.floor(rnd() * 4), 1);
  }
  for (let i = 0; i < W * PET_H / 9; i++) petPx(c, i % 3 ? dark : light, Math.floor(rnd() * W), Math.floor(rnd() * PET_H));
  for (let i = 0; i < W * PET_H / 160; i++) {  // os tufinhos do chão
    const x = Math.floor(rnd() * W), y = Math.floor(rnd() * PET_H);
    petPx(c, dark, x, y, 1, 2); petPx(c, dark, x + 2, y, 1, 2); petPx(c, light, x + 1, y - 1, 1, 2);
  }
  for (const k of ['cracks', 'ripples', 'litter', 'drifts', 'moss', 'gravel']) if (s[k]) PET_FLOORS[k](c, W, s, rnd);
  if (key === 'rancho') PET_FLOORS.rancho(c, W, s, rnd);
  if (s.tiles) PET_FLOORS.tiles(c, W, s, rnd, s.tiles);
  if (key !== 'rancho') petRoadPaint(c, key, W, rnd);  // o caminho da defesa
  if (s.backdrop) PET_BACKDROPS[s.backdrop](c, W, s, rnd);
  if (s.water) {
    petPx(c, '#2f7fc0', 0, 0, W, s.water); petPx(c, '#4aa3df', 0, 0, W, s.water - 4); petPx(c, '#6dbbe8', 0, s.water - 7, W, 2);
    petPx(c, '#c8b27a', 0, s.water + 1, W, 2); petPx(c, '#f6ecc8', 0, s.water, W, 1);
  }
  PET.ground = { key, W, cv };
  return cv;
}
function petFit(cv) {  // a cena ocupa a largura da caixa, num número inteiro de vezes o desenho
  const box = cv.parentElement.clientWidth, zoom = box >= 640 ? 3 : 2, W = Math.max(90, Math.floor(box / zoom));
  if (cv.width !== W || cv.height !== PET_H) { cv.width = W; cv.height = PET_H; }
  cv.style.width = `${W * zoom}px`; cv.style.height = `${PET_H * zoom}px`;
  return { W, zoom };
}
const petNight = () => { const h = new Date().getHours(); return h >= 19 || h < 6; };
const PET_FLOOR = { top: 44, bottom: PET_H - 26 };  // onde os pés podem pisar (a linha de cima do desenho fica 24 acima)
function petCast(d, W) {  // quem aparece: o seu (ou o do perfil) e os que estão no mesmo lugar; cada um guarda onde estava
  const p = d.pet, cast = new Map(), rnd = Math.random;
  const list = [...(p.trip ? [] : [{ id: 'me', me: true, sprite: p.sprite, asleep: p.asleep, habits: p.habits, element: p.element }]),  // na expedição, ele não está aqui
    ...p.scene.others.map(o => ({ id: o.id, sprite: o.sprite, asleep: o.asleep, card: o, habits: o.habits, element: o.element }))];
  for (const a of list) {
    const old = PET.actors.get(a.id) || { x: 14 + rnd() * (W - 52), y: PET_FLOOR.top + rnd() * (PET_FLOOR.bottom - PET_FLOOR.top), plan: null, wait: Math.floor(rnd() * 20), flip: rnd() < .5 };
    cast.set(a.id, Object.assign(old, a));
  }
  if (PET.enter && cast.has('me')) {  // chegou de viagem: entra pela borda
    const me = cast.get('me');
    me.x = PET.enter < 0 ? -PET_S : W; me.plan = { act: 'passear', phase: 'go', x: W * .4, y: me.y, dur: 0 }; PET.enter = 0;
  }
  PET.actors = cast;
}
// -- a vida à toa: sem nada para fazer, cada bichinho escolhe uma atividade pelos hábitos dele (a personalidade, o
//    elemento, o corpo e como ele está, que vêm do servidor: `habits`) e pelo que tem no lugar, e às vezes chama outro
//    bichinho para brincar, lutar de brincadeira, dividir comida ou cochilar junto. Só desenho: nada disso muda o estado
const PET_ACT_SPOTS = {  // onde cada atividade acontece (null: em qualquer canto)
  passear: null, brincar: null, correr: null, voar: null, flutuar: null, pular: null, poder: null,
  explorar: ['crystal', 'statue', 'sign', 'mailbox', 'sandcastle', 'snowman', 'well', 'kiosk', 'minecart', 'boat', 'pier', 'cabin', 'hut', 'pethouse',
             'obsidian', 'bones', 'blocks', 'pickaxe', 'crate', 'shell', 'star', 'fountain', 'icecrystal', 'umbrella'],
  cheirar: ['flower', 'bush', 'berrybush', 'tuft', 'clover', 'garden', 'planter', 'fern', 'mushroom', 'glowshroom'],
  forragear: ['tuft', 'garden', 'haystack', 'pile', 'berrybush', 'mushroom', 'clover', 'fern'],
  cochilar: ['tree', 'pine', 'palm', 'hut', 'pethouse', 'cabin', 'haystack', 'umbrella'],
  agua: ['pond', 'fountain', 'puddle', 'well', 'cavepool', 'frozenpond'],
  aquecer: ['lava', 'vent', 'torch', 'lamp'],
  escalar: ['rock', 'boulder', 'pile', 'blocks', 'log', 'stump'],
  esconder: ['bush', 'tree', 'pine', 'berrybush', 'boulder', 'crate', 'haystack'],
  treinar: ['rock', 'boulder', 'spike', 'log', 'stump', 'crate'],
  sentar: ['bench', 'stump', 'log', 'rock'],
};
const PET_ACT_LEN = { passear: 0, explorar: 36, cheirar: 28, forragear: 34, cochilar: 96, brincar: 36, agua: 44, aquecer: 40, escalar: 48, esconder: 44,
                      correr: 0, treinar: 36, sentar: 64, voar: 28, flutuar: 40, pular: 32, poder: 36 };
const PET_HEIGHT = { rock: 5, boulder: 10, pile: 5, blocks: 11, log: 6, stump: 7 };  // a altura de onde ele sobe
const petPickW = list => {  // um sorteio com pesos: [[valor, peso], ...]
  const total = list.reduce((n, [, w]) => n + w, 0);
  let r = Math.random() * total;
  for (const [v, w] of list) if ((r -= w) <= 0) return v;
  return list.at(-1)?.[0];
};
const petClampX = (x, W) => Math.min(Math.max(x, 2), W - PET_S - 2);
const petClampY = y => Math.min(Math.max(y, PET_FLOOR.top - 6), PET_FLOOR.bottom);
function petFree(o) { return !o.plan && !o.asleep && !o.post && !o.busy; }
function petPlan(a, W) {  // escolhe o que fazer agora
  const acts = a.habits?.acts || { passear: 1 }, props = PET.layout?.props || [], s = PET_SCENES[PET.layout?.key] || PET_SCENES.rancho;
  const mates = [...PET.actors.values()].filter(o => o !== a && petFree(o));
  const options = [];
  for (const [act, w] of Object.entries(acts)) {
    if (act === 'social') { if (mates.length) options.push([act, w]); continue; }
    const spots = PET_ACT_SPOTS[act];
    if (spots === null || (spots && props.some(o => spots.includes(o.kind))) || (act === 'agua' && s.water)) options.push([act, w]);
  }
  const act = petPickW(options) || 'passear';
  if (act === 'social') { petPair(a, petPickW(mates.map(o => [o, 1 / (1 + Math.hypot(o.x - a.x, o.y - a.y) / 40)])), W); return; }
  let x = 8 + Math.random() * (W - PET_S - 16), y = PET_FLOOR.top + Math.random() * (PET_FLOOR.bottom - PET_FLOOR.top), plan = { act, dur: PET_ACT_LEN[act] ?? 30 };
  const spots = PET_ACT_SPOTS[act];
  if (spots) {
    const near = props.filter(o => spots.includes(o.kind));
    if (act === 'agua' && s.water && (!near.length || Math.random() < .6)) { x = 8 + Math.random() * (W - PET_S - 16); y = s.water - 10; plan.swim = true; }
    else if (near.length) {
      const o = near[Math.floor(Math.random() * near.length)];
      const at = { esconder: [o.x - 12, o.y - 26], sentar: [o.x - 12, o.y - 26 - (o.kind === 'bench' ? 2 : 4)], escalar: [o.x - 12, o.y - 24], cochilar: [o.x - 6, o.y - 20],
                   aquecer: [o.x + 6, o.y - 22], agua: [o.x - 12, o.y - 26], treinar: [o.x - 30, o.y - 24], cheirar: [o.x - 20, o.y - 22], forragear: [o.x - 16, o.y - 22] }[act] || [o.x - 6, o.y - 18];
      [x, y] = at;
      plan.prop = o;
      plan.height = PET_HEIGHT[o.kind] || 4;
      plan.face = o.x < x + 12;  // olha para a coisa
      if (act === 'sentar' || act === 'escalar' || act === 'esconder') y = Math.max(y, PET_FLOOR.top - 14);  // o banco e a pedra do fundo também valem
    }
  }
  if (act === 'correr') { x = a.x < W / 2 ? W - PET_S - 6 : 6; plan.speed = 3; }
  if (act === 'forragear') plan.found = Math.random() < .35;
  a.plan = Object.assign(plan, { x: petClampX(x, W), y: act === 'agua' && plan.swim ? y : spots ? Math.max(4, Math.min(y, PET_FLOOR.bottom)) : petClampY(y), phase: 'go' });
}
function petPair(a, b, W) {  // um encontro: o tipo sai do jeito dos dois (a personalidade e os elementos)
  if (!b) return;
  const ta = a.habits?.traits || {}, tb = b.habits?.traits || {}, n = k => (ta[k] || 0), m = k => (tb[k] || 0);
  const tie = (a.me ? b.card?.bond : b.me ? a.card?.bond : 0) || 0, rival = !!(a.me ? b.card?.rival : b.me && a.card?.rival);  // o laço com o seu
  const rivals = a.element && b.element && PET_WHEEL_EDGE(a.element, b.element) !== 0;
  const kind = petPickW([
    ['cumprimentar', .5 + n('carinhoso') + m('carinhoso') + .8 * tie],
    ['provocar', rival ? 2.5 : 0],
    ['pegapega', .3 + .7 * (n('curioso') + m('curioso'))],
    ['luta', 2 * n('valente') * m('valente') + (rivals ? .4 : 0) + .2 * n('teimoso')],
    ['cochilo', .6 * (n('dorminhoco') + m('dorminhoco'))],
    ['dividir', .6 * n('carinhoso') + .6 * m('guloso')],
    ['danca', .2 + .4 * (n('curioso') + m('carinhoso'))],
    ['fugir', 1.5 * m('sensivel') * (n('valente') + n('teimoso'))],
    ['combo', .25 + .7 * (n('valente') + m('valente')) + .3 * (n('curioso') + m('curioso')) + (a.element !== b.element ? .3 : 0) + .6 * tie],
  ]);
  const len = { cumprimentar: 34, pegapega: 56, luta: 42, cochilo: 90, dividir: 40, danca: 36, fugir: 34, combo: 46, provocar: 40 }[kind];
  const side = a.x < b.x ? -1 : 1;
  a.plan = { pair: true, kind, role: 0, partner: b, dur: len, phase: 'go', x: petClampX(b.x + side * 20, W), y: b.y };
  b.plan = { pair: true, kind, role: 1, partner: a, dur: len, phase: 'wait', x: b.x, y: b.y };
}
const PET_WHEEL = ['brasa', 'folha', 'rocha', 'raio', 'mare', 'sombra'];
const PET_WHEEL_EDGE = (a, b) => { const i = PET_WHEEL.indexOf(a), j = PET_WHEEL.indexOf(b); if (i < 0 || j < 0) return 0; const g = (j - i + 6) % 6; return g === 1 || g === 2 ? 1 : g >= 4 ? -1 : 0; };
function petMove(a, tx, ty, speed = 1) {  // um passo em direção a (tx, ty); devolve se chegou
  const dx = tx - a.x, dy = ty - a.y;
  if (Math.abs(dx) < 1 && Math.abs(dy) < 1) { a.x = tx; a.y = ty; return true; }
  const sx = Math.sign(dx) * Math.min(Math.abs(dx), speed), sy = (PET.tick % 2 || speed > 1) ? Math.sign(dy) * Math.min(Math.abs(dy), speed) : 0;
  a.x += sx; a.y += sy; a.moving = true;
  if (Math.abs(sx) >= 1) a.flip = sx < 0;
  return false;
}
function petStep(a, W, free) {  // um quadro da vida à toa: anda até onde o plano manda e faz a atividade; devolve o que muda no desenho
  a.moving = false;
  if (!free || calmMotion()) {
    if (a.plan?.partner?.plan?.partner === a) a.plan.partner.plan = null;
    a.plan = null;
    return null;
  }
  const P = a.plan;
  if (!P) { if (a.wait > 0) a.wait--; else petPlan(a, W); return null; }
  if (P.phase === 'wait') return P.pair ? { pose: 'watch', flip: P.partner.x < a.x } : null;
  if (P.phase === 'go') {
    if (P.pair && P.partner.plan?.partner !== a) { a.plan = null; return null; }  // o outro desistiu
    if (petMove(a, P.x, P.y, (P.speed || 1) * (a.habits?.rhythm?.pace || 1))) {
      P.phase = 'do'; P.t0 = PET.tick;
      if (P.face != null) a.flip = !P.face;
      if (P.pair && P.partner.plan) { P.partner.plan.phase = 'do'; P.partner.plan.t0 = PET.tick; }
      if (!P.dur) { a.plan = null; a.wait = 10 + Math.floor(Math.random() * 40); }
    }
    return null;
  }
  const k = PET.tick - P.t0;
  if (k >= P.dur) {
    a.plan = null; a.wait = 12 + Math.floor(Math.random() * 40);
    return null;
  }
  if (P.pair) {
    const b = P.partner;
    if (P.kind === 'pegapega') {  // quem pega corre atrás; na metade, trocam
      const chaser = (P.role === 0) === (k < P.dur / 2);
      if (chaser) petMove(a, b.x, b.y, 2); else petMove(a, petClampX(a.x + (a.x < b.x ? -6 : 6), W), petClampY(a.y + (k % 20 < 10 ? -2 : 2)), 2);
      return { pose: 'walk', over: (c, x, y, W2, top) => chaser && k % 28 < 6 && petBalloon(c, 'bang', x + 12, top, W2, '#e8b020') };
    }
    if (P.kind === 'fugir' && P.role === 1) {  // o sensível foge para trás de alguma coisa
      const hide = (PET.layout?.props || []).find(o => PET_ACT_SPOTS.esconder.includes(o.kind));
      if (hide) petMove(a, petClampX(hide.x - 12, W), Math.max(PET_FLOOR.top - 14, hide.y - 26), 2);
      return { pose: a.moving ? 'walk' : 'watch' };
    }
    return PET_PAIRS[P.kind](P.role, k, a, b);
  }
  return PET_ACTS[P.act]?.(a, k, P) || null;
}
const PET_ACTS = {  // cada atividade: a pose e o que aparece em volta, quadro a quadro (k)
  poder(a, k) {  // ele treina o poder: arma, solta na frente dele e fica olhando
    const fwd = a.flip ? -1 : 1;
    return { pose: k < 8 ? 'watch' : k < 16 ? 'attack' : k < 30 ? 'idle' : 'happy',
             front: (c, x, y) => { if (k >= 8 && k < 30) petPowerFx(a.element)(c, x + 12 + fwd * 24, y + 23, (k - 8) / 22, PET.tick, .55); } };
  },
  explorar(a, k) {
    return { pose: k % 12 < 6 ? 'watch' : 'idle', flip: Math.floor(k / 10) % 2 ? !a.flip : a.flip,
             over: (c, x, y, W, top) => { if (k > 6 && k < 32) petBalloon(c, k < 22 ? 'q' : 'bang', x + 12, top, W, k < 22 ? '#1d1f27' : '#e8b020'); } };
  },
  cheirar(a, k) {
    return { pose: k % 8 < 4 ? 'eat' : 'idle', dy: 1,
             front: (c, x, y, W, top) => { for (let i = 0; i < 3; i++) petPx(c, '#fff3a0', x + (a.flip ? 2 : 20) - ((k + i * 5) % 7), top + 8 - ((k * 2 + i * 7) % 10)); } };
  },
  forragear(a, k, P) {
    if (k < 24) return { pose: k % 4 < 2 ? 'attack' : 'idle', dy: 1, front: (c, x, y) => { for (let i = 0; i < 4; i++) petPx(c, '#6b4a2c', x + 8 + ((k * 3 + i * 5) % 9), y + 22 - ((k + i * 3) % 6)); } };
    return { pose: P.found ? 'happy' : 'idle', over: (c, x, y, W, top) => { if (P.found) petBalloon(c, 'star', x + 12, top, W, '#e8b020'); } };
  },
  cochilar(a, k) { return { pose: 'sleep', over: (c, x, y, W, top) => petGlyph(c, PET_GLYPHS.zs, x + 18, top - 4 - ((k >> 3) % 3), '#ffffff') }; },
  brincar(a, k) { return { pose: 'happy', dy: petArc(k, 8, 5), dx: Math.round(Math.sin(k / 5) * 6), flip: Math.floor(k / 8) % 2 === 0 }; },
  agua(a, k, P) {
    return { pose: k % 16 < 8 ? 'happy' : 'idle', clip: P.swim ? 15 : 0,
             front: (c, x, y) => {
               for (let i = 0; i < 4; i++) { const u = (k + i * 4) % 12; petPx(c, '#bfe6ff', x + 4 + i * 5, y + (P.swim ? 14 : 20) - Math.round(Math.sin(u / 12 * Math.PI) * 6)); }
               if (P.swim) { petPx(c, '#e8f6ff', x + 1 + (k % 6), y + 15, 5, 1); petPx(c, '#e8f6ff', x + 18 - (k % 6), y + 15, 5, 1); }
             } };
  },
  aquecer(a, k) {
    return { pose: k % 20 < 14 ? 'happy' : 'blink', frame: 1,
             front: (c, x, y, W, top) => { for (let i = 0; i < 3; i++) { const u = (k + i * 7) % 20; petPx(c, i % 2 ? '#ffb040' : '#ffd24a', x + 6 + i * 6, top + 14 - u); } } };
  },
  escalar(a, k, P) {
    const h = P.height || 5, up = k < 8 ? Math.round(h * k / 8) : k > P.dur - 8 ? Math.round(h * (P.dur - k) / 8) : h;
    return { pose: k >= 8 && k < P.dur - 8 ? (k % 20 < 10 ? 'watch' : 'happy') : 'walk', dy: -up, shadow: true };
  },
  esconder(a, k) { const peek = k % 16 < 6; return { pose: peek ? 'watch' : 'idle', dy: peek ? 0 : 4 }; },
  treinar(a, k) {
    const hit = k % 6 < 3;
    return { pose: hit ? 'attack' : 'guard', dx: hit ? (a.flip ? -2 : 2) : 0,
             front: (c, x, y) => { if (k % 6 === 1) petGlyph(c, PET_GLYPHS.star, x + (a.flip ? -4 : 24), y + 8, '#ffffff'); } };
  },
  sentar(a, k) { return { pose: k % 40 === 39 ? 'blink' : 'idle', frame: 1, dy: 1 }; },
  voar(a, k) { return { pose: 'walk', dy: -Math.round(Math.abs(Math.sin(k / 28 * Math.PI)) * 10), shadow: true }; },
  flutuar(a, k) { return { pose: 'idle', dy: -4 - Math.round(Math.sin(k / 6) * 3), alpha: k % 20 < 10 ? 1 : .7, shadow: true }; },
  pular(a, k) { return { pose: k % 8 < 4 ? 'walk' : 'idle', dy: petArc(k, 8, 6) }; },
};
const PET_PAIRS = {  // os encontros: o papel (0, quem chamou; 1, quem foi chamado), o quadro e os dois
  cumprimentar(role, k, a, b) {
    return { pose: k % 12 < 8 ? 'happy' : 'idle', flip: a.x > b.x,
             over: (c, x, y, W, top) => { if ((k + role * 6) % 12 < 6) petGlyph(c, PET_GLYPHS.heart, x + 9, top - 6 - ((k % 6) >> 1), '#e0344d'); } };
  },
  luta(role, k, a, b) {
    const hit = (k + role * 3) % 6 < 3;
    return { pose: hit ? 'attack' : 'guard', flip: a.x > b.x, dx: hit ? (a.x > b.x ? -2 : 2) : 0,
             over: (c, x, y, W, top) => { if (role === 0 && k % 6 === 1) petGlyph(c, PET_GLYPHS.star, Math.round((a.x + b.x) / 2) + 10, top + 6, '#ffffff'); } };
  },
  cochilo(role, k) { return { pose: 'sleep', over: (c, x, y, W, top) => { if (role === 0) petGlyph(c, PET_GLYPHS.zs, x + 22, top - 6 - ((k >> 3) % 3), '#ffffff'); } }; },
  dividir(role, k, a, b) {
    return { pose: k < 30 ? (k % 8 < 4 ? 'eat' : 'idle') : 'happy', flip: a.x > b.x,
             front: c => { if (role === 0 && k < 30) { const bites = Math.floor(k / 10), mx = Math.round((a.x + b.x) / 2) + 6; c.drawImage(petFood('biscoito'), 0, 0, 12 - bites * 4, 12, mx, Math.round((a.y + b.y) / 2) + 12, 12 - bites * 4, 12); } } };
  },
  danca(role, k) {
    return { pose: 'happy', dy: petArc(k + role * 2, 4, 3), flip: Math.floor((k + role * 4) / 4) % 2 === 0,
             over: (c, x, y, W, top) => { if (role === 0) petGlyph(c, PET_GLYPHS.note, x + 26, top - (k % 18), '#e8b020'); } };
  },
  fugir(role, k) { return role === 0 ? { pose: k > 12 ? 'sad' : 'watch', over: (c, x, y, W, top) => petBalloon(c, 'q', x + 12, top, W) } : { pose: 'watch' }; },
  provocar(role, k, a, b) {  // os rivais se encaram: bufam, batem o pé e cada um mostra a veia
    return { pose: k % 10 < 6 ? 'angry' : 'idle', flip: a.x > b.x, dy: (k + role * 3) % 8 < 2 ? -1 : 0,
             over: (c, x, y, W, top) => { if ((k + role * 8) % 16 < 8) petBalloon(c, 'vein', x + 12, top, W, '#c0302a'); } };
  },
  combo(role, k, a, b) {  // os dois soltam o poder no mesmo ponto: o combo estoura no meio, e o nome dele aparece embaixo
    const mx = Math.round((a.x + b.x) / 2) + 12, my = Math.round(Math.max(a.y, b.y)) + 21;
    if (role === 0 && k === 18) { petBanner(`Combo: ${petComboLabel(a.element, b.element)}!`); petScreen(b.element || a.element); }
    return { pose: k < 6 ? 'watch' : k < 18 ? 'attack' : k < 40 ? 'idle' : 'happy', flip: a.x > b.x,
             front: c => {
               if (k >= 6 && k < 26) petPowerFx(a.element)(c, mx + (role ? 3 : -3), my, (k - 6) / 20, PET.tick, .7);
               if (role === 0 && k >= 18 && k < 42) petComboFx(c, mx, my, (k - 18) / 24, PET.tick, a.element, b.element, 1.1);
             } };
  },
};

// -- os poderes: cada elemento com o seu desenho (`PET_POWER_FX`), na defesa, na luta e à toa; os efeitos que ficam em
//    cada monstrinho (`PET_STATUS_FX`) e o combo, quando dois soltam juntos. p vai de 0 a 1; (x, y) é o chão no meio do
//    efeito; s é o tamanho (1 o poder, mais no combo, menos na arena da luta). A regra mora no servidor (`petpower.py`)
function petRay(c, x0, y0, x1, y1, color) {  // uma linha de pixels (o raio, os feixes do combo)
  const n = Math.max(1, Math.round(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0))));
  for (let i = 0; i <= n; i++) petPx(c, color, x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n);
}
function petGlyphZ(c, rows, x, y, color, z) {  // um desenho de PET_GLYPHS em z vezes (o olho grande da Maldição)
  c.fillStyle = color;
  rows.forEach((row, r) => { for (let i = 0; i < row.length; i++) if (row[i] === '#') c.fillRect(Math.round(x) + i * z, Math.round(y) + r * z, z, z); });
}
function petBolt(c, x0, y0, x1, y1, tk, thick = 1) {  // o raio em zigue-zague, com o brilho amarelo em volta e o miolo branco
  const n = Math.max(2, Math.round(Math.hypot(x1 - x0, y1 - y0) / 5));
  let px = x0, py = y0;
  for (let i = 1; i <= n; i++) {
    const nx = x0 + (x1 - x0) * i / n + (i < n ? ((i * 7 + tk * 3) % 7) - 3 : 0), ny = y0 + (y1 - y0) * i / n;
    for (let d = -thick; d <= thick; d++) petRay(c, px + d, py, nx + d, ny, d ? '#f0c820' : '#fff8c0');
    if (i % 3 === 1 && i < n) petRay(c, nx, ny, nx + ((i * 5 + tk) % 9) - 4, ny + 4, '#f0c820');  // um galho
    px = nx; py = ny;
  }
}
const PET_POWER_FX = {  // o poder grande: (x, y) é o chão no meio dele; s, o tamanho (1 na defesa, menos à toa e na luta)
  brasa(c, x, y, p, tk, s = 1) {  // a Labareda: o chão em brasa, a coluna de fogo que sobe e as fagulhas
    const k = PET_EL.brasa, rise = Math.min(1, p / .25), fall = p > .65 ? (1 - p) / .35 : 1;
    const w = Math.max(2, Math.round(9 * s)), h = Math.round(56 * s * rise * (p > .65 ? .3 + .7 * fall : 1));
    c.globalAlpha = .7 * fall;
    petDisc(c, k[1], x, y, Math.round((6 + 20 * rise) * s), Math.max(1, Math.round((2 + 5 * rise) * s)));
    petDisc(c, '#ffb04a', x, y, Math.round((3 + 12 * rise) * s), Math.max(1, Math.round((1 + 3 * rise) * s)));
    c.globalAlpha = fall;
    for (let j = 0; j < h; j++) {  // a coluna: vermelho por fora, laranja, e o miolo amarelo; cada linha balança
      const taper = 1 - (j / Math.max(1, h)) ** 2 * .6, ww = Math.max(1, Math.round(w * taper)), wob = ((j * 7 + tk * 3) % 5) - 2;
      petPx(c, k[1], x - ww + wob, y - 2 - j, ww * 2 + 1, 1);
      petPx(c, k[2], x - Math.round(ww * .65) + wob, y - 2 - j, Math.round(ww * 1.3) + 1, 1);
      petPx(c, '#ffd27a', x - Math.round(ww * .3) + wob, y - 2 - j, Math.max(1, Math.round(ww * .6)), 1);
    }
    for (let i = 0; i < 16 * s; i++) {
      const a = i * 2.4, r = (6 + (i * 5) % 20) * s * rise, up = ((tk * 2 + i * 9) % 34) * s;
      petPx(c, i % 3 ? '#ffd27a' : '#fff6d0', x + Math.round(Math.cos(a) * r), y - 6 - up);
    }
    c.globalAlpha = 1;
  },
  mare(c, x, y, p, tk, s = 1) {  // a Onda: a parede de água cresce, corre para a toca e quebra em espuma
    const k = PET_EL.mare, w = Math.max(4, Math.round(26 * s)), cx = x + Math.round((14 - 40 * p) * s);
    const h = Math.round(34 * s * Math.sin(Math.min(1, p * 1.15) * Math.PI)), fade = p > .8 ? (1 - p) / .2 : 1;
    c.globalAlpha = .35 * fade; petDisc(c, k[2], x, y + 1, Math.round(30 * s), Math.max(1, Math.round(4 * s)));
    c.globalAlpha = fade;
    for (let i = -w; i <= w; i++) {
      const u = i / w, hh = Math.max(1, Math.round(h * (1 - u * u) * (u < 0 ? 1 : .55 + .45 * (1 - u))));
      petPx(c, k[0], cx + i, y - hh, 1, hh); petPx(c, k[1], cx + i, y - hh, 1, Math.max(1, hh - 2));
      petPx(c, k[2], cx + i, y - hh, 1, Math.max(1, Math.round(hh * .45))); petPx(c, '#e8f6ff', cx + i, y - hh - 1);
      if (i % 4 === 0 && hh > 6) petPx(c, '#bfe6ff', cx + i, y - hh + 3);
    }
    for (let j = 0; j < 9 * s; j++) {  // a crista que enrola na frente, branca de espuma
      const hx = cx - Math.round(w * .55) - j, hy = y - h - 1 + Math.round((j / (9 * s)) ** 2 * h * .55) - Math.round(Math.sin(j / (9 * s) * Math.PI) * 3 * s);
      petPx(c, '#ffffff', hx, hy, 2, 2); petPx(c, '#bfe6ff', hx, hy + 2, 2, 1);
    }
    for (let i = 0; i < 14 * s; i++) petPx(c, '#bfe6ff', cx - w - 4 + ((i * 7 + tk * 2) % (2 * w + 4)), y - h - 2 - ((i * 3 + tk) % 7));
    c.globalAlpha = 1;
  },
  folha(c, x, y, p, tk, s = 1) {  // o Cipó: as raízes rasgam o chão, os ramos grossos sobem enrolando e as folhas voam
    const k = PET_EL.folha, grow = Math.min(1, p / .3), fade = p > .75 ? (1 - p) / .25 : 1, n = Math.max(3, Math.round(7 * s));
    c.globalAlpha = fade;
    for (let r = 0; r < 4; r++) for (let j = 0; j < 20 * s * grow; j++) petPx(c, '#3a2a14', x + (r < 2 ? -1 : 1) * j, y + ((j + r) % 3) - 1);
    for (let v = 0; v < n; v++) {
      const vx = x - Math.round(20 * s) + Math.round(v * 40 * s / (n - 1)), hgt = Math.round((14 + (v * 7) % 18) * s * grow), ph = v * 1.7;
      const at = j => vx + Math.round(Math.sin(j * .35 + ph + tk * .2) * 2.2 * s);
      for (let j = 0; j < hgt; j++) {
        petPx(c, k[0], at(j) - 1, y - j, 3, 1); petPx(c, j % 4 === 1 ? k[3] : k[1], at(j), y - j);
        if (j % 6 === 3) { petPx(c, k[2], at(j) + 1, y - j - 1, 2, 1); petPx(c, k[3], at(j) + 2, y - j - 2); }
      }
      if (hgt > 3) petBlob(c, at(hgt), y - hgt, 2, 2, [k[0], k[1], k[2], k[3]]);
    }
    for (let i = 0; i < 9; i++) { const a = tk * .3 + i * .8; petPx(c, i % 2 ? k[3] : k[2], x + Math.round(Math.cos(a) * (14 + i) * s), y - 10 - Math.round(Math.sin(a) * 8 * s) - i * 2, 2, 1); }
    c.globalAlpha = 1;
  },
  raio(c, x, y, p, tk, s = 1, from = null, hops = []) {  // a Corrente: os raios caem do céu, e o raio salta de um em um
    if (!(p < .6 || (p < .85 && tk % 2))) return;
    const top = Math.max(0, y - Math.round(80 * s));
    petBolt(c, from ? from[0] : x + 4, from ? from[1] : top, x, y - 4, tk, s >= .9 ? 1 : 0);
    if (!from) petBolt(c, x + Math.round(14 * s), top, x + 3, y - 3, tk + 5, 0);
    let prev = [x, y - 6];
    for (const h of hops) { petBolt(c, prev[0], prev[1], h[0], h[1] - 6, tk + 2, 0); prev = [h[0], h[1] - 6]; }
    c.globalAlpha = .55 * (1 - p); petDisc(c, '#fff090', x, y - 3, Math.round(9 * s), Math.max(1, Math.round(3 * s))); c.globalAlpha = 1;
    for (let i = 0; i < 12 * s; i++) { const a = i * .55 + tk; petPx(c, i % 2 ? '#fff8c0' : '#f0c820', x + Math.round(Math.cos(a) * (4 + p * 16) * s), y - 2 + Math.round(Math.sin(a) * 3 * s)); }
  },
  sombra(c, x, y, p, tk, s = 1) {  // a Maldição: o poço escuro se abre no chão, com o anel de runas, os tentáculos e o olho grande
    const k = PET_EL.sombra, open = Math.min(1, p / .3), fade = p > .75 ? (1 - p) / .25 : 1;
    const rx = Math.max(2, Math.round(26 * s * open)), ry = Math.max(1, Math.round(7 * s * open));
    c.globalAlpha = .85 * fade; petDisc(c, '#1a0f2a', x, y, rx, ry); petDisc(c, k[0], x, y, Math.max(1, rx - 3), Math.max(1, ry - 1));
    for (let i = 0; i < 40; i++) { const a = i / 40 * 6.283 + p * 4; petPx(c, i % 4 ? k[2] : k[3], x + Math.round(Math.cos(a) * rx), y + Math.round(Math.sin(a) * ry)); }
    for (let v = 0; v < 6 * s; v++) {
      const vx = x - rx + Math.round((v + .5) * 2 * rx / (6 * s)), hgt = Math.round((10 + (v * 5) % 14) * s * open);
      for (let j = 0; j < hgt; j++) petPx(c, j % 3 ? k[1] : k[0], vx + Math.round(Math.sin(j * .5 + v + tk * .4) * 2), y - j, 2, 1);
    }
    c.globalAlpha = fade;
    const z = Math.max(1, Math.round(3 * s));  // o olho grande, que abre em cima do poço
    if (p > .15 && p < .85) { petGlyphZ(c, PET_GLYPHS.eye, x - Math.round(5 * z / 2) + 1, y - Math.round(38 * s) + 1, '#1a0f2a', z); petGlyphZ(c, PET_GLYPHS.eye, x - Math.round(5 * z / 2), y - Math.round(38 * s), k[3], z); }
    c.globalAlpha = 1;
  },
  rocha(c, x, y, p, tk, s = 1) {  // o Tremor: a rachadura corre pelo chão, os espinhos de pedra sobem um a um e a poeira abre
    const k = PET_EL.rocha, reach = Math.round(34 * s * Math.min(1, p / .25)), fade = p > .75 ? (1 - p) / .25 : 1;
    c.globalAlpha = .45 * fade; petDisc(c, '#d8c8a8', x, y, reach + 4, Math.max(2, Math.round(reach * .22)));
    c.globalAlpha = fade;
    for (const dir of [-1, 1]) for (let j = 0; j < reach; j++) petPx(c, '#2a2018', x + dir * j, y + ((j * 7) % 5 === 0 ? -1 : 0) + ((j * 3) % 7 === 0 ? 1 : 0), 1, 2);
    for (let i = 0; i < Math.max(3, Math.round(7 * s)); i++) {
      const n = Math.max(3, Math.round(7 * s)), sx = x + Math.round((i - (n - 1) / 2) * 9 * s), when = Math.abs(i - (n - 1) / 2) * .05;
      const q = Math.max(0, Math.min(1, (p - when) / .2)), hgt = Math.round((8 + (i * 5) % 10) * s * q * (p > .7 ? fade : 1));
      for (let j = 0; j < hgt; j++) {
        const ww = Math.max(1, Math.round((1 - j / hgt) * 3 * s));
        petPx(c, k[0], sx - ww - 1, y - j, ww * 2 + 3, 1); petPx(c, k[1], sx - ww, y - j, ww * 2 + 1, 1); petPx(c, k[3], sx - ww, y - j);
      }
    }
    for (let i = 0; i < 10 * s; i++) { const up = Math.round(Math.sin(Math.min(1, p * 1.4) * Math.PI) * (10 + (i % 4) * 4) * s); petPx(c, k[2], x + Math.round((i - 5) * 4 * s), y - 3 - up, 2, 2); }
    c.globalAlpha = 1;
  },
  neutro(c, x, y, p, tk, s = 1) {  // a Estrela: a estrela de oito pontas que abre em luz
    const r = Math.round((6 + 26 * p) * s), cy = y - Math.round(12 * s);
    c.globalAlpha = 1 - p;
    for (let i = 0; i < 8; i++) { const a = i / 8 * 6.283 + p; petRay(c, x, cy, x + Math.round(Math.cos(a) * r), cy + Math.round(Math.sin(a) * r * .7), i % 2 ? '#fff6c0' : '#ffffff'); }
    petDisc(c, '#fff6c0', x, cy, Math.max(1, Math.round(5 * s)), Math.max(1, Math.round(4 * s)));
    c.globalAlpha = 1;
    if (p < .7) petGlyph(c, PET_GLYPHS.star, x - 2, cy - 2, '#ffffff');
  },
};
const PET_SCREEN = {  // o que o poder faz na cena inteira: o tremor (px, ms) e o clarão (cor, força, ms)
  brasa: { shake: [2, 260], flash: ['#ff9a40', .28, 200] }, mare: { shake: [1, 200], flash: ['#7fc4ff', .22, 220] },
  folha: { shake: [1, 240] }, raio: { flash: ['#ffffff', .5, 140] }, sombra: { flash: ['#1a0a2a', .35, 450] },
  rocha: { shake: [3, 520], flash: ['#d8c8a8', .2, 140] }, neutro: { flash: ['#fff6c0', .3, 160] },
};
function petScreen(el, big = false) {  // o tremor e o clarão do poder (no combo, mais fortes); com "reduzir movimento", nada
  if (calmMotion()) return;
  const fx = PET_SCREEN[el] || PET_SCREEN.neutro, now = performance.now();
  if (fx.shake) PET.shake = { amp: fx.shake[0] + (big ? 1 : 0), until: now + fx.shake[1] * (big ? 1.4 : 1) };
  if (fx.flash) PET.flash = { color: fx.flash[0], alpha: Math.min(.7, fx.flash[1] * (big ? 1.5 : 1)), ms: fx.flash[2], until: now + fx.flash[2] };
}
function petCharge(c, x, y, el, q, tk) {  // ele junta a força antes do poder: as faíscas do elemento chegam nele e o chão acende
  const k = PET_EL[el] || ['', '', '#fff6c0', '#ffffff'];
  for (let i = 0; i < 10; i++) { const a = i / 10 * 6.283 + tk * .2, r = (1 - q) * 20 + 3; petPx(c, i % 2 ? k[3] : k[2], x + Math.round(Math.cos(a) * r), y - 10 + Math.round(Math.sin(a) * r * .6)); }
  c.globalAlpha = .5 * q; petDisc(c, k[2], x, y, 9, 3); c.globalAlpha = 1;
}
const PET_SHOT_FX = {  // o golpe de todo dia, voando do bichinho até o monstrinho (k de 0 a 1); `crit`: o crítico, maior
  brasa(c, sx, sy, tx, ty, k, tk, crit) {
    const x = sx + (tx - sx) * k, y = sy + (ty - sy) * k, r = crit ? 3 : 2;
    for (let i = 1; i <= 3; i++) petPx(c, i % 2 ? '#ffd27a' : '#e0563a', x - (tx - sx) * .05 * i + ((tk + i) % 3) - 1, y - (ty - sy) * .05 * i - i % 2);
    petDisc(c, '#a8301e', x, y, r, r); petDisc(c, '#e0563a', x, y, r - 1 || 1, r - 1 || 1); petPx(c, '#ffd27a', x, y);
  },
  mare(c, sx, sy, tx, ty, k, tk, crit) {
    const x = sx + (tx - sx) * k, y = sy + (ty - sy) * k, r = crit ? 3 : 2;
    for (let i = 1; i <= 2; i++) petPx(c, '#bfe6ff', x - (tx - sx) * .06 * i, y - (ty - sy) * .06 * i + i);
    petDisc(c, '#2a5ea8', x, y, r, r); petDisc(c, '#4a8ee0', x, y, r - 1 || 1, r - 1 || 1); petPx(c, '#ffffff', x - 1, y - 1);
  },
  folha(c, sx, sy, tx, ty, k, tk, crit) {  // a folha girando
    const x = Math.round(sx + (tx - sx) * k), y = Math.round(sy + (ty - sy) * k - Math.sin(k * Math.PI) * 4), z = crit ? 2 : 1;
    if (tk % 2) { petPx(c, '#2e7a3a', x - 2 * z, y, 4 * z + 1, z); petPx(c, '#4ab05a', x - z, y - z, 2 * z + 1, z); petPx(c, '#a0e090', x, y - z); }
    else { petPx(c, '#2e7a3a', x, y - 2 * z, z, 4 * z + 1); petPx(c, '#4ab05a', x - z, y - z, z, 2 * z + 1); petPx(c, '#a0e090', x - z, y); }
  },
  raio(c, sx, sy, tx, ty, k, tk, crit) { if (k < .7) petBolt(c, sx, sy, tx, ty, tk, crit ? 1 : 0); },  // o raio não voa: acende de uma vez
  sombra(c, sx, sy, tx, ty, k, tk, crit) {
    const x = sx + (tx - sx) * k, y = sy + (ty - sy) * k + Math.sin(k * 9) * 1.5, r = crit ? 3 : 2;
    for (let i = 1; i <= 3; i++) petPx(c, i % 2 ? '#5a2e8a' : '#8a50c0', x - (tx - sx) * .05 * i, y - (ty - sy) * .05 * i + Math.sin(k * 9 + i) * 2);
    petDisc(c, '#1e0e30', x, y, r, r); petPx(c, '#d0a0ff', x, y);
  },
  rocha(c, sx, sy, tx, ty, k, tk, crit) {  // a pedra vai em arco
    const x = sx + (tx - sx) * k, y = sy + (ty - sy) * k - Math.sin(k * Math.PI) * 10, z = crit ? 4 : 3;
    petPx(c, '#1e2428', x - 1, y - 1, z + 1, z); petPx(c, '#8a98a4', x, y, z - 1, z - 1); petPx(c, '#d0dae2', x, y);
  },
  neutro(c, sx, sy, tx, ty, k, tk, crit) { const x = sx + (tx - sx) * k, y = sy + (ty - sy) * k; petGlyph(c, PET_GLYPHS.plus, x - 1, y - 1, crit ? '#ffffff' : '#fff6c0'); },
};
const PET_HIT_FX = {  // o acerto, no monstrinho (q de 0 a 1)
  brasa(c, x, y, q) { c.globalAlpha = 1 - q; petDisc(c, '#e0563a', x, y, 2 + Math.round(q * 3), 2 + Math.round(q * 2)); petDisc(c, '#ffd27a', x, y, 1 + Math.round(q * 2), 1); c.globalAlpha = 1; },
  mare(c, x, y, q) { for (let i = 0; i < 5; i++) { const a = -Math.PI * (i + .5) / 5; petPx(c, '#bfe6ff', x + Math.round(Math.cos(a) * (2 + q * 5)), y + Math.round(Math.sin(a) * (2 + q * 4)) + Math.round(q * q * 4)); } },
  folha(c, x, y, q) { for (let i = 0; i < 3; i++) petPx(c, i % 2 ? '#4ab05a' : '#a0e090', x - 3 + i * 3 + Math.round((i - 1) * q * 3), y - Math.round(q * 4) + i, 2, 1); },
  raio(c, x, y, q) { const r = q < .5 ? 2 : 1; petPx(c, '#fff8c0', x - r * 2, y, r * 4 + 1, 1); petPx(c, '#fff8c0', x, y - r * 2, 1, r * 4 + 1); petPx(c, '#ffffff', x, y); },
  sombra(c, x, y, q) { c.globalAlpha = 1 - q; petDisc(c, '#5a2e8a', x, y - Math.round(q * 3), 2 + Math.round(q * 3), 2); c.globalAlpha = 1; },
  rocha(c, x, y, q) { c.globalAlpha = 1 - q; petDisc(c, '#d8c8a8', x, y + 2, 3 + Math.round(q * 3), 1 + Math.round(q)); c.globalAlpha = 1; petPx(c, '#8a98a4', x - 3 - Math.round(q * 2), y - Math.round(q * 3)); petPx(c, '#8a98a4', x + 3 + Math.round(q * 2), y - Math.round(q * 2)); },
  neutro(c, x, y, q) { if (q < .6) petGlyph(c, PET_GLYPHS.plus, x - 1, y - 1, '#ffffff'); },
};
const petPowerFx = el => PET_POWER_FX[el] || PET_POWER_FX.neutro;
const PET_STATUS_FX = {  // o que fica no monstrinho enquanto dura: (x, y) é o pé dele; top, o alto
  burn(c, x, y, top, tk) { for (let i = 0; i < 3; i++) { const h = 1 + (tk + i * 2) % 3; petPx(c, i % 2 ? '#ffd27a' : '#e0563a', x - 4 + i * 4, top - h + 3, 1, h); } },
  slow(c, x, y, top, tk) { for (let i = 0; i < 2; i++) petPx(c, '#7fc4ff', x - 3 + i * 6, top + 4 + (tk + i * 3) % 8, 1, 2); },
  root(c, x, y, top, tk) { for (let i = -5; i <= 5; i += 2) petPx(c, i % 4 ? '#2e7a3a' : '#7cd67c', x + i, y - 2 - (Math.abs(i) % 3), 1, 2 + (Math.abs(i) % 2)); },
  stun(c, x, y, top, tk) { for (let i = 0; i < 3; i++) { const a = tk * .6 + i * 2.09; petPx(c, '#ffe066', x + Math.round(Math.cos(a) * 5), top - 2 + Math.round(Math.sin(a) * 1.5)); } },
  vuln(c, x, y, top, tk) { petPx(c, '#8a50c0', x - 1, top - 5, 3, 1); petPx(c, '#d0a0ff', x, top - 6 - ((tk >> 2) % 2)); petPx(c, '#5a2e8a', x - 1, top - 4); petPx(c, '#5a2e8a', x + 1, top - 4); },
  crack(c, x, y, top) { for (const [dx, dy] of [[-3, 6], [-2, 7], [-1, 6], [2, 9], [3, 8]]) petPx(c, '#f0f0f0', x + dx, top + dy); },
};
const PET_COMBO_ORDER = ['neutro', 'brasa', 'folha', 'rocha', 'raio', 'mare', 'sombra'];
function petComboKey(a, b) {  // o mesmo nome curto do servidor (`petpower.key`): "brasa+mare"
  const fix = e => PET_COMBO_ORDER.includes(e) ? e : 'neutro';
  return [fix(a), fix(b)].sort((x, y) => PET_COMBO_ORDER.indexOf(x) - PET_COMBO_ORDER.indexOf(y)).join('+');
}
const petComboLabel = (a, b) => S.pet?.powers?.combos?.[petComboKey(a, b)]?.label || 'Combo';
function petComboFx(c, x, y, p, tk, e1, e2, s = 1.4) {  // o combo: os dois poderes juntos e maiores, e o anel nas duas cores
  if (p < 0 || p > 1) return;
  const k1 = PET_EL[e1] || ['', '', '#fff6c0', '#ffffff'], k2 = PET_EL[e2] || k1, r = Math.round((4 + p * 12) * s);
  petPowerFx(e1)(c, x - 2, y, p, tk, s);
  if (e2 !== e1) petPowerFx(e2)(c, x + 2, y, Math.min(1, p * 1.1), tk + 3, s);
  c.globalAlpha = Math.max(0, 1 - p);
  for (let i = 0; i < 36; i++) { const a = i / 36 * 6.283; petPx(c, i % 2 ? k1[3] : k2[3], x + Math.round(Math.cos(a) * r), y - 5 + Math.round(Math.sin(a) * r * .45)); }
  c.globalAlpha = 1;
}
function petBanner(text) { PET.banner = { text, until: performance.now() + 1800 }; }  // o nome do combo, na linha de baixo da cena
const petBannerText = () => PET.banner && performance.now() < PET.banner.until ? PET.banner.text : null;

// -- o que cada cuidado faz na cena: a comida na boca, a bola quicando, a mão do cafuné, a nuvem do castigo. Cada efeito
//    desenha atrás (back) e na frente (front) do bichinho e pode mudar a pose e o lugar dele por uns quadros
const PET_FX_LEN = { comer: 30, brincar: 34, carinho: 28, bronca: 26, acordar: 14, treino: 26, visita: 20, vestir: 16, teima: 22, talento: 24 };
const petArc = (k, n, h) => -Math.round(Math.abs(Math.sin(k / n * Math.PI)) * h);  // o pulo: sobe e desce em n quadros
const PET_TOPS = new WeakMap();
function petTopRow(sprite) {  // a primeira linha desenhada: o alto da cabeça (o filhote é baixinho dentro do quadro)
  const f = sprite.frames.idle?.[0] || Object.values(sprite.frames)[0][0];
  if (!PET_TOPS.has(f)) PET_TOPS.set(f, Math.max(0, f.findIndex(row => /[^.]/.test(row))));
  return PET_TOPS.get(f);
}
const PET_FX = {  // cada um recebe o efeito, o quadro (k) e o bichinho; back/front/over desenham com (ctx, x, y, W, top)
  talento(fx, k) {  // aprendeu um talento: as estrelas sobem em volta dele, e ele pula
    return { pose: k < 18 ? 'happy' : 'idle', dy: petArc(k, 8, 3),
             front: (c, x, y, W, top) => { for (let i = 0; i < 6; i++) petGlyph(c, PET_GLYPHS.star, x - 2 + (i * 5) % 26, top + 16 - ((k * 2 + i * 7) % 26), i % 2 ? '#fff0b4' : '#f2b632'); } };
  },
  comer(fx, k, a) {
    const bites = Math.min(3, Math.floor(k / 7)), food = petFood(fx.arg), spec = PET_FOODS[fx.arg] || {}, crumb = spec.crumb || '#d9a05b';
    const sour = fx.taste === 'detesta' || fx.taste === 'torce o nariz' || fx.arg === 'remedio';
    const out = { pose: k < 22 ? 'eat' : sour ? 'sad' : 'happy' };
    out.front = (c, x, y, W, top) => {
      const fx0 = a.flip ? x - 8 : x + 20, my = Math.round(top + (y + 23 - top) * .45) - 6, cut = bites * 4;
      if (spec.sip) { if (k < 22) c.drawImage(food, fx0, my); }  // o guaraná e o açaí: ele toma inteiro
      else if (bites < 3) c.drawImage(food, a.flip ? cut : 0, 0, 12 - cut, 12, fx0 + (a.flip ? cut : 0), my, 12 - cut, 12);
      if (fx.energy && k > 8) for (let i = 0; i < 5; i++) {  // o pique: faíscas amarelas sobem em volta dele, piscando
        const sx = x + 1 + i * 5 + (i % 2) * 2, sy = y + 21 - (k * 2 + i * 7) % 20, col = i % 2 ? '#ffd23f' : '#fff3a0';
        if ((k + i) % 4 < 2) { petPx(c, col, sx - 1, sy, 3, 1); petPx(c, col, sx, sy - 1, 1, 3); petPx(c, '#ffffff', sx, sy); }
        else petPx(c, col, sx, sy, 1, 1);
      }
      else if (!spec.sip && k > 6 && k < 24 && k % 7 < 3) for (let i = 0; i < 3; i++) petPx(c, crumb, fx0 + 2 + i * 4, my + 12 + (k % 7) * 2 + (i % 2));
      if (fx.rare && k < 24) for (let i = 0; i < { rara: 4, epica: 7, lendaria: 10 }[fx.rare]; i++) { const g = (k + i * 4) % 10; petPx(c, i % 3 ? '#fff6b0' : '#ffffff', fx0 - 3 + (i * 5) % 18, my - g, 1, 1); }
    };
    out.over = (c, x, y, W, top) => k >= 20 && (fx.energy ? petBalloon(c, 'bolt', x + 12, top, W, '#e0a020')
      : petBalloon(c, { adora: 'heart', gosta: 'note', 'torce o nariz': 'sweat', detesta: 'vein' }[fx.taste] || (fx.arg === 'remedio' ? 'plus' : 'note'),
        x + 12, top, W, { adora: '#e0344d', gosta: '#2a7de1', 'torce o nariz': '#4aa3df', detesta: '#c0302a' }[fx.taste] || '#2e9b4f'));
    return out;
  },
  brincar(fx, k, a, W) {
    const fun = fx.liked >= 1 ? 'happy' : 'idle', dir = a.x > W / 2 ? -1 : 1;
    if (fx.arg === 'bola') {  // a bola vai e volta quicando, e ele corre atrás
      const go = k < 17 ? k / 17 : 1 - (k - 17) / 17, lag = Math.round(dir * Math.max(0, go * 46 - 14));
      return { pose: k < 32 ? 'walk' : fun, dx: lag, flip: (k < 17) === (dir < 0),
               front: (c, x, y) => { const cx = x - lag + 12 + Math.round(dir * go * 46), cy = y + 19 + petArc(k, 8.5, 12);
                 c.globalAlpha = .25; petDisc(c, '#000', cx, y + 23, 3, 1); c.globalAlpha = 1;
                 petBlob(c, cx, cy, 3, 3, ['#4a0f0b', '#a8221b', '#e23b2e', '#ff9b80']); petPx(c, '#fff', cx - 1, cy - 2); } };
    }
    if (fx.arg === 'cabo') {  // o cabo de guerra: ele olha para a corda e puxa para trás, e a corda treme
      const pull = [0, 1, 2, 1][k % 4] * -dir;
      return { pose: k < 28 ? 'attack' : fun, dx: pull, flip: dir < 0,
               back: (c, x, y) => { for (let i = 0; i < 30; i++) petPx(c, (i + k) % 3 ? '#c9a36b' : '#8f6a3a', dir > 0 ? x + 18 + i : x + 5 - i, y + 15 + ((i + k) % 5 === 0 ? 1 : 0)); },
               front: (c, x, y) => { if (k % 4 < 2) { petPx(c, '#e8dcc0', x + 10 - dir * 8, y + 23, 2, 1); petPx(c, '#e8dcc0', x + 12 - dir * 11, y + 22); } } };
    }
    if (fx.arg === 'esconde') {  // some atrás da moita e reaparece com um susto
      const s = PET_SCENES[S.pet?.pet?.scene.place] || PET_SCENES.rancho;
      return { pose: k >= 22 ? fun : 'idle', dy: k >= 22 && k < 28 ? petArc(k - 22, 6, 4) : 0, hide: k > 8 && k < 20,
               front: (c, x, y) => { if (k >= 3 && k < 24) { PET_PROPS.bush(c, x + 7, y + 24, s, .1); PET_PROPS.bush(c, x + 17, y + 24, s, .1); } },
               over: (c, x, y, W2, top) => { if (k > 9 && k < 21) petBalloon(c, 'q', x + 12, y + 12, W2); else if (k >= 22) petBalloon(c, 'bang', x + 12, top, W2, '#e0344d'); } };
    }
    if (fx.arg === 'enigma') {  // três potes: ele pensa, os potes trocam de lugar e ele acha o petisco
      const pos = [[-13, 0, 13], [0, -13, 13], [0, 13, -13], [13, 0, -13]][Math.min(3, Math.floor(k / 5))];
      return { pose: k < 20 ? 'watch' : fun,
               front: (c, x, y) => { for (let i = 0; i < 3; i++) { const cx = x + 12 + pos[i], lift = k >= 20 && i === 1 ? 5 : 0;
                 if (lift) c.drawImage(petFood('biscoito'), cx - 6, y + 14); petBlob(c, cx, y + 22 - lift, 3, 3, ['#2b2f3a', '#6b7f9e', '#9fb2cc', '#d4e0f0']); } },
               over: (c, x, y, W2, top) => petBalloon(c, k < 20 ? 'q' : 'bulb', x + 12, top, W2, k < 20 ? '#1d2027' : '#e8b020') };
    }
    if (fx.arg === 'danca') {  // ele pula de um lado para o outro, o chão acende e as notas sobem
      return { pose: 'happy', dy: petArc(k, 4, 3), flip: Math.floor(k / 4) % 2 === 0,
               back: (c, x, y) => { for (let i = 0; i < 4; i++) petPx(c, ['#f25f5c', '#f2c14e', '#6fb7e6', '#b08be8'][(i + (k >> 2)) % 4], x + 1 + i * 6, y + 23, 5, 2); },
               over: (c, x, y, W2, top) => { for (let i = 0; i < 3; i++) { const u = (k + i * 6) % 18; petGlyph(c, PET_GLYPHS.note, x - 4 + i * 12, top - u, ['#e0344d', '#2a7de1', '#e8b020'][i]); } } };
    }
    return {  // a guerra de almofadas: elas voam dos dois lados, ele se defende, e as penas caem
      pose: k < 26 ? (k % 6 < 3 ? 'guard' : 'hurt') : fun,
      front: (c, x, y, W2, top) => {
        if (k < 26) for (let i = 0; i < 2; i++) { const u = (k + i * 6) % 12, side = i ? 1 : -1, px = x + 12 + side * (24 - u * 2), py = top + 4 - Math.round(Math.sin(u / 12 * Math.PI) * 6);
          petPx(c, '#7a5a7a', px - 4, py - 2, 8, 5); petPx(c, '#f4e6f0', px - 3, py - 1, 6, 3); petPx(c, '#ffffff', px - 3, py - 1, 2, 1); }
        for (let i = 0; i < 4; i++) petPx(c, '#ffffff', x + 3 + i * 6 + ((k + i) % 3), top + ((k * 2 + i * 7) % 22));
      } };
  },
  carinho(fx, k, a) {
    const fun = fx.liked >= .6 ? 'happy' : 'idle';
    if (fx.arg === 'cafune') {  // a mão faz cafuné na cabeça
      return { pose: fun, dy: k % 8 < 4 ? 0 : 1,
               front: (c, x, y, W, top) => { if (k < 24) { const hx = x + 7, hy = top - 6 + (k % 8 < 4 ? 0 : 2);  // a palma e os quatro dedos
                 petPx(c, '#5a3a2a', hx - 1, hy - 1, 12, 5); petPx(c, '#f2c9a0', hx, hy, 10, 3); petPx(c, '#ffe2c4', hx, hy, 10, 1);
                 for (let i = 0; i < 4; i++) { petPx(c, '#5a3a2a', hx + i * 3 - 1, hy + 3, 3, 3); petPx(c, '#f2c9a0', hx + i * 3, hy + 3, 1, 2); petPx(c, '#e0ad86', hx + i * 3 + 1, hy + 3, 1, 1); } } },
               over: (c, x, y, W, top) => { if (k > 6) petGlyph(c, PET_GLYPHS.heart, x + 20, top - 2 - Math.floor(((k - 6) % 12) / 2), '#e0344d'); } };
    }
    if (fx.arg === 'elogio') {  // estrelas em volta, e ele dá um pulinho
      return { pose: 'happy', dy: k < 10 ? petArc(k, 10, 4) : 0,
               over: (c, x, y, W, top) => { if (k < 22) for (let i = 0; i < 6; i++) { const ang = i / 6 * Math.PI * 2, r = 6 + k * .9;
                 petGlyph(c, PET_GLYPHS.star, x + 10 + Math.cos(ang) * r, (top + y + 23) / 2 - 2 + Math.sin(ang) * r * .7, '#f2c14e'); } } };
    }
    if (fx.arg === 'cocegas') {  // a pena faz cócegas na barriga, e ele treme de rir
      return { pose: fx.liked >= .6 ? 'happy' : 'angry', dx: k < 24 ? (k % 2 ? 1 : -1) : 0,
               front: (c, x, y) => { if (k < 24) { const fx2 = x + (a.flip ? 2 : 20), fy = y + 18 + (k % 4 < 2 ? 0 : 2);
                 for (let i = 0; i < 7; i++) { petPx(c, i < 2 ? '#8a8a96' : '#ffffff', fx2 + i - 3, fy - i + 3); petPx(c, '#d8d8e4', fx2 + i - 2, fy - i + 3); } } },
               over: (c, x, y, W, top) => { if (k % 6 < 4 && k < 24) { petPx(c, '#1d2027', x - 2, top + 4 - (k % 6), 2, 1); petPx(c, '#1d2027', x + 24, top + 6 - (k % 6), 2, 1); } } };
    }
    return {  // o abraço: os braços fecham em volta, e um coração grande
      pose: 'happy', dy: k >= 8 && k < 20 ? 1 : 0,
      front: (c, x, y, W, top) => { const close = k < 8 ? 8 - k : k < 20 ? 0 : k - 20, mid = Math.round((top + y + 23) / 2);
        if (k < 26) for (const side of [-1, 1]) { const ax = x + 12 + side * (11 + close); petPx(c, '#5a3a2a', ax - 2, mid - 6, 4, 12); petPx(c, '#f2c9a0', ax - 1, mid - 5, 2, 10); } },
      over: (c, x, y, W, top) => { if (k >= 8 && k < 24) petBalloon(c, 'heart', x + 12, top, W, '#e0344d'); } };
  },
  bronca(fx, k, a) {
    if (fx.felt === 'fraca') return { pose: 'idle', over: (c, x, y, W, top) => petBalloon(c, 'q', x + 12, top, W) };  // nem ligou
    if (fx.arg === 'olhar') return { pose: 'sad', dy: 1, over: (c, x, y, W, top) => petBalloon(c, k % 12 < 8 ? 'eye' : 'dots', x + 12, top, W) };
    if (fx.arg === 'voz') return { pose: k < 8 ? 'hurt' : 'sad', dx: k < 8 && k % 2 ? 1 : 0,  // as ondas da voz chegam nele
      back: (c, x, y, W, top) => { const mid = Math.round((top + y + 23) / 2); for (let i = 0; i < 3; i++) { const r = ((k * 2 + i * 6) % 18) + 4, ax = a.flip ? x + 50 - r : x - 26 + r;
        for (let dy = -r; dy <= r; dy += 2) petPx(c, '#ffffff', ax + Math.round((r - Math.sqrt(r * r - dy * dy)) * .5) * (a.flip ? 1 : -1), mid + Math.round(dy * .6)); } },
      over: (c, x, y, W, top) => petBalloon(c, 'bang', x + 12, top, W, '#c0302a') };
    const rain = fx.felt === 'forte' ? 26 : 18;  // o castigo: a nuvem de chuva em cima dele, de costas
    return { pose: 'sad', flip: !a.flip,
      over: (c, x, y, W, top) => { const cy = top - 7; petBlob(c, x + 9, cy, 6, 3, ['#2a2e3a', '#4a5060', '#6a7080', '#8a90a0']); petBlob(c, x + 16, cy + 1, 5, 3, ['#2a2e3a', '#4a5060', '#6a7080', '#8a90a0']);
        for (let i = 0; i < 5; i++) petPx(c, '#6fb7e6', x + 6 + i * 3, cy + 4 + ((k * 2 + i * 5) % rain), 1, 2); } };
  },
  acordar(fx, k) { return { pose: 'happy', dy: k < 6 ? -1 : 0, over: (c, x, y, W, top) => petBalloon(c, 'bang', x + 12, top, W, '#e8b020') }; },
  treino(fx, k) {  // o treino completo solta confete; o que falhou, uma gota
    if (!fx.done) return { pose: 'sad', over: (c, x, y, W, top) => petBalloon(c, 'drop', x + 12, top, W, '#4aa3df') };
    return { pose: 'happy', dy: petArc(k, 8, 3), over: (c, x, y, W, top) => { for (let i = 0; i < 10; i++) petPx(c, ['#f25f5c', '#f2c14e', '#6fb7e6', '#7cc66e', '#b08be8'][i % 5], x - 6 + (i * 7) % 36, top - 8 + ((k * 2 + i * 9) % 34), 2, 1); } };
  },
  visita(fx, k) { return { pose: 'happy', over: (c, x, y, W, top) => petBalloon(c, 'heart', x + 12, top, W, '#e0344d') }; },
  teima(fx, k) { return { pose: 'angry', dx: k % 4 < 2 ? 1 : -1, over: (c, x, y, W, top) => petBalloon(c, 'vein', x + 12, top, W, '#c0302a') }; },  // empacou
  vestir(fx, k) {  // o item novo: um giro de faíscas em volta
    return { pose: 'happy', dy: petArc(k, 8, 2), over: (c, x, y, W, top) => { for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2 + k / 3, r = 9 + (k % 6);
      petPx(c, i % 2 ? '#fffbe0' : '#ffffff', x + 12 + Math.cos(a) * r, (top + y + 23) / 2 + Math.sin(a) * r * .8); } } };
  },
};
const PET_LIFE = {  // a vida do lugar: borboletas, folhas caindo, neve, brasas, brilhos, gaivotas, poeira
  butterfly(c, W, t, rnd) { for (let i = 0; i < 2; i++) { const x = (rnd() * W + t * .6 * (i ? -1 : 1) + W) % W, y = 40 + rnd() * 40 + Math.sin(t / 5 + i) * 4; petPx(c, i ? '#f2c14e' : '#f4f1e6', x, y, 1, 1); petPx(c, i ? '#f2c14e' : '#f4f1e6', x + 2, y, 1, 1); if (t % 4 < 2) { petPx(c, i ? '#f2c14e' : '#f4f1e6', x, y - 1); petPx(c, i ? '#f2c14e' : '#f4f1e6', x + 2, y - 1); } petPx(c, '#3a2a1e', x + 1, y); } },
  leaf(c, W, t, rnd) { for (let i = 0; i < 4; i++) { const x = (rnd() * W + Math.sin(t / 6 + i) * 6) % W, y = (rnd() * PET_H + t * .7) % PET_H; petPx(c, i % 2 ? '#7cc66e' : '#c9a33a', x, y, 2, 1); } },
  snow(c, W, t, rnd) { for (let i = 0; i < 18; i++) { const x = (rnd() * W + Math.sin(t / 8 + i) * 3) % W, y = (rnd() * PET_H + t * (.6 + (i % 3) * .3)) % PET_H; petPx(c, '#ffffff', x, y); } },
  ember(c, W, t, rnd) { for (let i = 0; i < 10; i++) { const x = (rnd() * W + Math.sin(t / 7 + i) * 4) % W, y = PET_H - (rnd() * PET_H + t * .8) % PET_H; petPx(c, i % 3 ? '#f08a2c' : '#ffd24a', x, y); } },
  glow(c, W, t, rnd) { for (let i = 0; i < 8; i++) { const x = rnd() * W, y = 34 + rnd() * 60; if ((t + i * 7) % 20 < 6) petPx(c, ['#8be8e0', '#c79bf2', '#7fb4ff'][i % 3], x, y); } },
  gull(c, W, t, rnd) { const x = (rnd() * W + t * .8) % (W + 20) - 10, y = 8 + rnd() * 10; petPx(c, '#f4f4f4', x, y, 2, 1); petPx(c, '#f4f4f4', x + 3, y, 2, 1); petPx(c, '#f4f4f4', x + 2, y + (t % 6 < 3 ? 1 : -1)); },
  dust(c, W, t, rnd) { for (let i = 0; i < 6; i++) { const x = (rnd() * W + t * .5) % W, y = 40 + rnd() * 60 + Math.sin(t / 4 + i) * 2; petPx(c, '#e8dcc0', x, y); } },
};
// -- a defesa dos lugares: o caminho, os monstrinhos e as torres (os bichinhos nos postos). O servidor simula a rodada
//    (petdefense.py) e manda o caminho de cada monstrinho e cada golpe; a página só reprisa, no tempo certo
const PET_ROAD = [[-.05, .66], [.22, .66], [.22, .48], [.52, .48], [.52, .8], [.8, .8], [.8, .6], [1.05, .6]];  // em frações da cena
const PET_ROADS = { praca: ['#b8aa88', '#dccfae', '#eadfc4'], vulcao: ['#241818', '#3a2a2a', '#4e3a38'], praia: ['#b49a62', '#d2b97e', '#e6d29c'],
  bosque: ['#5a4228', '#7e6040', '#9a7a52'], pico: ['#9aa6b2', '#dfe6ec', '#f6f9fb'], gruta: ['#1c1830', '#2e2848', '#40385e'],
  pedreira: ['#7e6a48', '#a08a64', '#bcaa84'] };
function petRoad(W) {  // o caminho em pixels, com o comprimento acumulado (u de 0 a 100 vira um ponto)
  if (PET.road?.W === W) return PET.road;
  const pts = PET_ROAD.map(([x, y]) => [Math.round(x * W), Math.round(y * PET_H)]), acc = [0];
  for (let i = 1; i < pts.length; i++) acc.push(acc[i - 1] + Math.abs(pts[i][0] - pts[i - 1][0]) + Math.abs(pts[i][1] - pts[i - 1][1]));
  PET.road = { W, pts, acc, len: acc.at(-1) };
  return PET.road;
}
function petAlong(road, u) {  // o ponto do caminho em u (0 a 100)
  const d = Math.max(0, Math.min(1, u / 100)) * road.len;
  let i = 1;
  while (i < road.acc.length - 1 && road.acc[i] < d) i++;
  const [x0, y0] = road.pts[i - 1], [x1, y1] = road.pts[i], k = (d - road.acc[i - 1]) / Math.max(1, road.acc[i] - road.acc[i - 1]);
  return [x0 + (x1 - x0) * k, y0 + (y1 - y0) * k, Math.sign(x1 - x0)];
}
function petRoadPaint(c, key, W, rnd) {  // o caminho no chão: a borda escura, a terra e as pedrinhas
  const [edge, dirt, light] = PET_ROADS[key] || PET_ROADS.praca, { pts } = petRoad(W);
  for (let i = 1; i < pts.length; i++) {
    const [x0, y0] = pts[i - 1], [x1, y1] = pts[i], x = Math.min(x0, x1), y = Math.min(y0, y1), w = Math.abs(x1 - x0), h = Math.abs(y1 - y0);
    petPx(c, edge, x - 6, y - 6, w + 12, h + 12);
  }
  for (let i = 1; i < pts.length; i++) {
    const [x0, y0] = pts[i - 1], [x1, y1] = pts[i], x = Math.min(x0, x1), y = Math.min(y0, y1), w = Math.abs(x1 - x0), h = Math.abs(y1 - y0);
    petPx(c, dirt, x - 5, y - 5, w + 10, h + 10);
    petPx(c, light, x - 5, y - 5, w + 10, 1);
  }
  for (let i = 0; i < W / 2; i++) {  // as pedrinhas
    const [x, y] = petAlong(PET.road, rnd() * 100);
    petPx(c, i % 3 ? edge : light, x - 4 + Math.floor(rnd() * 9), y - 4 + Math.floor(rnd() * 9));
  }
}
const petNearRoad = (W, x, y) => { const { pts } = petRoad(W); for (let i = 1; i < pts.length; i++) {
  const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
  if (x >= Math.min(x0, x1) - 12 && x <= Math.max(x0, x1) + 12 && y >= Math.min(y0, y1) - 4 && y <= Math.max(y0, y1) + 14) return true;
} return false; };
const PET_EL = {  // a rampa de cada elemento nos monstrinhos: o contorno, a sombra, a cor e o claro
  brasa: ['#3a0e08', '#a8301e', '#e0563a', '#ffa070'], mare: ['#0e2440', '#2a5ea8', '#4a8ee0', '#a0d0ff'], folha: ['#0e2e14', '#2e7a3a', '#4ab05a', '#a0e090'],
  raio: ['#3e2e00', '#c09000', '#f0c820', '#fff090'], sombra: ['#1e0e30', '#5a2e8a', '#8a50c0', '#d0a0ff'], rocha: ['#1e2428', '#5a6670', '#8a98a4', '#d0dae2'],
};
function petMonEyes(c, cx, y, gap, angry = false) {
  petPx(c, '#fff', cx - gap - 1, y, 2, 2); petPx(c, '#fff', cx + gap - 1, y, 2, 2);
  petPx(c, angry ? '#c0101a' : '#111', cx - gap, y + 1); petPx(c, angry ? '#c0101a' : '#111', cx + gap - 1, y + 1);
  if (angry) { petPx(c, '#111', cx - gap - 1, y - 1, 2, 1); petPx(c, '#111', cx + gap - 1, y - 1, 2, 1); }
}
const PET_MON = {  // cada monstrinho numa tela de 28×28, com o pé em (14, 26); `f` é o quadro (0 ou 1), `b` o tamanho (1 ou 1,3)
  gosma(c, k, f, b, mad) { const h = Math.round((f ? 5 : 6) * b), w = Math.round((f ? 7 : 6) * b); petBlob(c, 14, 26 - h, w, h, k); petPx(c, k[3], 14 - w + 2, 26 - 2 * h + 2, 2, 1); petMonEyes(c, 14, 26 - h - 1, 2, mad); },
  morcego(c, k, f, b, mad) {
    for (const s of [-1, 1]) for (let i = 0; i < 6; i++) { const y = 14 + (f ? i >> 1 : -(i >> 1)); petPx(c, k[0], 14 + s * (3 + i) - (s < 0 ? 1 : 0), y - 1, 1, 3 + (i < 3)); petPx(c, k[1], 14 + s * (3 + i) - (s < 0 ? 1 : 0), y, 1, 1 + (i < 3)); }
    petBlob(c, 14, 15, Math.round(3 * b), Math.round(3 * b), k); petPx(c, k[0], 12, 10, 1, 2); petPx(c, k[0], 15, 10, 1, 2); petMonEyes(c, 14, 14, 1, true);
  },
  besouro(c, k, f, b, mad) {
    for (let i = 0; i < 3; i++) { petPx(c, '#111', 7 + i * 2 + (f ? 1 : 0), 24, 1, 2); petPx(c, '#111', 20 - i * 2 - (f ? 1 : 0), 24, 1, 2); }
    petBlob(c, 14, 19, Math.round(7 * b), Math.round(5 * b), k); petPx(c, k[0], 14, 14, 1, 10); petBlob(c, 14, 12, 3, 2, ['#111', '#2a2a2a', '#3a3a3a', '#5a5a5a']); petMonEyes(c, 14, 11, 1, mad);
  },
  fantasma(c, k, f, b, mad) {
    const w = Math.round(6 * b); petBlob(c, 14, 16, w, 7, k);
    for (let x = 14 - w; x < 14 + w; x++) if ((x + f) % 3 === 0) petPx(c, k[1], x, 23, 1, 2);
    petMonEyes(c, 14, 14, 2, mad); petPx(c, '#111', 13, 18, 2, 2);
  },
  cogumelo(c, k, f, b, mad) {
    petPx(c, '#3a2a20', 11, 19, 6, 6); petPx(c, '#efe6d5', 12, 19, 4, 6); petPx(c, '#3a2a20', 10 + f, 25, 3, 1); petPx(c, '#3a2a20', 15 - f, 25, 3, 1);
    petBlob(c, 14, 15, Math.round(8 * b), Math.round(4 * b), k); for (const [x, y] of [[10, 13], [16, 12], [13, 16], [19, 15]]) petPx(c, '#fff', x, y, 2, 1);
    petMonEyes(c, 14, 20, 1, mad);
  },
  cogumelinho(c, k, f) { petPx(c, '#efe6d5', 13, 21, 3, 4); petBlob(c, 14, 19, 4, 2, k); petPx(c, '#fff', 12, 18); petMonEyes(c, 14, 22, 1); },
  lesma(c, k, f, b, mad) {
    petBlob(c, 13 + f, 22, Math.round(9 * b), 3, ['#1a2a24', '#4a8a6a', '#6ab08a', '#a0e0c0']);
    petBlob(c, 15, 16, Math.round(5 * b), Math.round(5 * b), k); petPx(c, '#fff', 13, 13, 2, 1); petPx(c, k[0], 15, 15, 1, 3);
    petPx(c, '#1a2a24', 5, 15, 1, 5); petPx(c, '#1a2a24', 8, 16, 1, 4); petPx(c, '#fff', 5, 15); petPx(c, '#fff', 8, 16);
  },
  chefe(c, k, f, b, mad) {
    petBlob(c, 14, 17 - f, 10, 8, k); for (const s of [-1, 1]) { petPx(c, '#2a1a10', 14 + s * 7 - (s < 0 ? 2 : 0), 6 - f, 3, 4); petPx(c, '#f6e9d8', 14 + s * 7 - (s < 0 ? 1 : 0), 4 - f, 1, 3); }
    petPx(c, '#3a2a00', 9, 7 - f, 11, 3); petPx(c, '#f2c14e', 10, 7 - f, 9, 2); for (const x of [10, 14, 18]) petPx(c, '#f2c14e', x, 5 - f, 1, 2);
    petMonEyes(c, 14, 15 - f, 3, true); petPx(c, '#111', 11, 20 - f, 7, 2); petPx(c, '#fff', 12, 20 - f, 1, 1); petPx(c, '#fff', 16, 20 - f, 1, 1);
  },
};
const petMonCv = new Map();
function petMonster(kind, element, mod, f) {  // o monstrinho pintado uma vez por tipo, elemento, jeito e quadro
  const key = `${kind}:${element}:${mod || ''}:${f}`;
  if (!petMonCv.has(key)) {
    const cv = document.createElement('canvas'), c = cv.getContext('2d'), k = PET_EL[element] || PET_EL.rocha;
    cv.width = cv.height = 28;
    (PET_MON[kind] || PET_MON.gosma)(c, k, f, mod === 'gigante' ? 1.3 : 1, mod === 'furioso');
    if (mod === 'blindado') { petPx(c, '#2a2e36', 9, 9, 10, 2); petPx(c, '#9aa4b2', 10, 9, 8, 1); }
    if (mod === 'furioso') for (const x of [10, 14, 18]) { petPx(c, '#f08a2c', x, 4 + (f ? 1 : 0), 1, 2); petPx(c, '#ffd24a', x, 3 + (f ? 1 : 0)); }
    petMonCv.set(key, cv);
  }
  return petMonCv.get(key);
}
const PET_MON_LABEL = { gosma: 'Gosma', morcego: 'Morcego', besouro: 'Besouro', fantasma: 'Assombração', cogumelo: 'Cogumelo', cogumelinho: 'Cogumelinho', lesma: 'Lesma de cristal', chefe: 'Chefão' };
function petTrack(m, t) {  // onde o monstrinho está no tempo t: entre os pontos guardados, em linha reta
  const k = m.keys;
  if (t <= k[0][0]) return k[0][1];
  for (let i = 1; i < k.length; i++) if (t <= k[i][0]) return k[i - 1][1] + (k[i][1] - k[i - 1][1]) * (t - k[i - 1][0]) / Math.max(.1, k[i][0] - k[i - 1][0]);
  return k.at(-1)[1];
}
function petDefTime() {  // o segundo da rodada que está passando agora
  const D = PET.def;
  return D ? D.offset + (performance.now() - D.base) / 1000 : 0;
}
async function loadDefense() {  // a rodada de agora (e o que rendeu); a página busca de novo quando ela acaba
  if (PET.defBusy || !S.pet?.mine || !S.pet.pet || S.pet.pet.scene.place === 'rancho' || Date.now() - (PET.defAt || 0) < 4000) return;
  PET.defBusy = true;
  PET.defAt = Date.now();
  try {
    const r = await api('/api/pet/defense'), prev = PET.def?.data;
    S.def = r;
    const d = r.defense;
    if (prev && d && (prev.best !== d.best || prev.level !== d.level)) loadPet(true);  // passou de nível: as moedas e a comida mudaram
    PET.def = d ? { data: d, base: performance.now(), offset: d.now - d.since, hp: new Map(), shot: 0, place: d.place } : null;
    if (d?.away) { PET.away = d.away; Object.assign(PET, { say: petAwayText(d.away), sayAt: Date.now() }); renderPet(); }
  } catch (e) { S.def = { error: e.message }; PET.def = null; }
  PET.defBusy = false;
  if (petTab === 'lugares') renderPet();
}
function petDefenseDraw(c, W, t, things) {  // a rodada na cena: a entrada, a casa, os monstrinhos, os golpes e as vidas
  const D = PET.def, d = D.data, rp = d.replay, road = petRoad(W), time = petDefTime(), tick = PET.tick;
  if (time >= d.round) { if (!PET.defBusy) loadDefense(); }
  const [ex, ey] = road.pts[1], [hx, hy] = road.pts.at(-2);
  things.push({ y: ey - 4, draw: () => { petBlob(c, 4, ey - 4, 7, 8, ['#0a0a10', '#1a1a24', '#24242e', '#30303c']); petPx(c, '#000', 0, ey - 8, 6, 12); } });  // a toca de onde eles saem
  // a vida de cada um: os golpes até agora (andando para a frente; voltando, recomeça)
  if (time < D.last) { D.hp = new Map(); D.shot = 0; }
  D.last = time;
  while (D.shot < rp.shots.length && rp.shots[D.shot][0] <= time) { const [, , id, dmg] = rp.shots[D.shot++]; D.hp.set(id, (D.hp.get(id) || 0) + dmg); }
  let lives = rp.lives_max;
  for (const m of rp.tracks) {
    if (m.fate === 'casa' && m.end <= time) lives -= m.kind === 'chefe' ? 5 : 1;
    if (time < m.keys[0][0] || time > m.end + (m.fate === 'caiu' ? .5 : 0)) continue;
    const u = Math.min(petTrack(m, time), 100), [x, y, dir] = petAlong(road, u), dead = time > m.end;
    things.push({ y: Math.round(y) + 2, draw: () => {
      if (dead) { const k = (time - m.end) / .5; c.globalAlpha = 1 - k; petDisc(c, '#ffffff', x, y - 6, 2 + Math.round(k * 4), 1 + Math.round(k * 3)); c.globalAlpha = 1; return; }
      if (m.mod === 'esquivo' && tick % 4 < 2) c.globalAlpha = .6;
      const cv = petMonster(m.kind, m.element, m.mod, (tick >> 1) % 2);
      c.save(); c.translate(Math.round(x), 0); if (dir < 0) c.scale(-1, 1); c.drawImage(cv, -14, Math.round(y) - 25); c.restore();
      c.globalAlpha = 1;
      if (m.mod === 'veloz') { petPx(c, '#ffffff', x - 12 * (dir || 1), y - 8, 4, 1); petPx(c, '#ffffff', x - 14 * (dir || 1), y - 5, 3, 1); }
      const left = Math.max(0, 1 - (D.hp.get(m.id) || 0) / m.hp), bw = m.kind === 'chefe' ? 16 : 10;
      if (left < 1) {  // a vida que falta: uma barrinha fina em cima dele
        const by = Math.round(y) - (m.kind === 'chefe' ? 27 : 19), bx = Math.round(x - bw / 2);
        c.globalAlpha = .55; petPx(c, '#000000', bx, by, bw, 2); c.globalAlpha = 1;
        petPx(c, left > .5 ? '#6ad06a' : left > .25 ? '#f2c14e' : '#e04a3a', bx, by, Math.max(1, Math.round(bw * left)), 2);
      }
      const mtop = Math.round(y) - (m.kind === 'chefe' ? 24 : 17);  // o que o poder deixou nele: o fogo, a água, o cipó, as estrelas, a marca, a rachadura
      for (const [a0, a1, kind] of m.fx || []) if (time >= a0 && time < a1) PET_STATUS_FX[kind]?.(c, Math.round(x), Math.round(y), mtop, tick);
    } });
  }
  // os golpes de todo dia: o do elemento voa do posto até o monstrinho em 0,25 s e acerta em 0,15 s (o fogo, a gota, a
  //    folha girando, o raio, a bola de sombra, a pedra em arco); o erro é um sopro. O poder e o combo têm o desenho grande
  const byId = new Map(rp.tracks.map(m => [m.id, m]));
  for (let i = D.shot - 1; i >= 0 && rp.shots[i][0] > time - .4; i--) {
    const [st, slot, id, , flag] = rp.shots[i], m = byId.get(id), f = d.team[slot];
    if (!m || !f || flag === 2 || flag === 4 || flag === 5) continue;
    const a = PET.actors.get(f.mine ? 'me' : f.pet), fly = (time - st) / .25, el = PET_SHOT_FX[f.element] ? f.element : 'neutro';
    if (!a) continue;
    const [mx, my] = petAlong(road, Math.min(petTrack(m, Math.min(time, st + .25)), 100)), sx = a.x + 12 + (a.flip ? -5 : 5), sy = a.y + 11;
    things.push({ y: 998, draw: () => {
      if (flag === 3) { if (fly < 1) petPx(c, '#ffffff', mx + 4, my - 14 - Math.round(fly * 4), 3, 1); return; }
      if (flag === 6) { if (fly < 1) petBolt(c, mx - 6, my - 10, mx, my - 8, tick, 0); return; }  // a faísca que pulou para o vizinho
      if (fly < 1) PET_SHOT_FX[el](c, sx, sy, mx, my - 8, fly, tick, flag === 1);
      else PET_HIT_FX[el](c, mx, my - 8, Math.min(1, (time - st - .25) / .15), tick, flag === 1);
    } });
  }
  // os poderes: o desenho do elemento no ponto onde ele saiu (a Corrente sai do bichinho e salta de um em um)
  const spot = (id, at) => { const m = byId.get(id); return m ? petAlong(road, Math.min(petTrack(m, at), 100)) : null; };
  const actorOf = slot => { const f = d.team[slot]; return f && PET.actors.get(f.mine ? 'me' : f.pet); };
  D.shook = D.shook || new Set();
  for (const [pt, slot, px, el, hops] of rp.powers_log || []) {
    const a = actorOf(slot);
    if (a && time >= pt - .35 && time < pt) {  // o bichinho junta a força antes de soltar
      things.push({ y: Math.round(a.y) + PET_S + 1, draw: () => petCharge(c, Math.round(a.x) + 12, Math.round(a.y) + PET_S - 1, el, (time - pt + .35) / .35, tick) });
      continue;
    }
    if (time < pt || time >= pt + 1.3) continue;
    const [gx, gy] = petAlong(road, Math.min(px, 100)), pp = (time - pt) / 1.3;
    if (!D.shook.has(`${pt}:${slot}`) && pp < .15) { D.shook.add(`${pt}:${slot}`); petScreen(el); }
    const chain = (hops || []).slice(1).map(id => spot(id, pt)).filter(Boolean);
    things.push({ y: Math.round(gy) + 3, draw: () => petPowerFx(el)(c, Math.round(gx), Math.round(gy), pp, tick, 1, el === 'raio' ? null : a ? [Math.round(a.x) + 12, Math.round(a.y) + 8] : null, chain) });
  }
  // os combos: os feixes de quem soltou junto até o meio, o estouro nas duas cores e o nome embaixo da cena
  for (const [ct, group, cx, key, hops, tie, boom] of rp.combos_log || []) {
    if (time < ct || time >= ct + 1.6) continue;
    const [e1, e2] = key.split('+');
    if (D.banner !== ct) {  // o nome do combo embaixo da cena; o dos parceiros leva o nome dos dois
      const label = S.pet?.powers?.combos?.[key]?.label || 'combo', who = group.map(g => d.team[g]?.name).filter(Boolean).slice(0, 2);
      D.banner = ct; petBanner(`Combo: ${label}${tie >= 2 && who.length === 2 ? ` de ${who[0]} e ${who[1]}` : ''}!`); petScreen(e2 === 'neutro' ? e1 : e2, true);
    }
    const [gx, gy] = petAlong(road, Math.min(cx, 100)), pp = (time - ct) / 1.6;
    const chain = (hops || []).slice(1).map(id => spot(id, ct)).filter(Boolean);
    things.push({ y: 997, draw: () => {
      if (pp < .35) for (const slot of group) {
        const a = actorOf(slot), col = (PET_EL[d.team[slot]?.element] || ['', '', '#fff6c0', '#ffffff'])[3];
        if (a) petRay(c, Math.round(a.x) + 12, Math.round(a.y) + 10, Math.round(gx), Math.round(gy) - 6, col);
      }
      petComboFx(c, Math.round(gx), Math.round(gy), pp, tick, e1, e2, 1.3);
      const boss = S.pet?.pet?.scene?.boss;
      if (boss && !boss.down && pp < .6) {  // o combo acerta o chefão de evento: o raio até ele e o dano
        const tx = Math.round(W / 2), ty = 44;
        for (const d2 of [-1, 0, 1]) petRay(c, Math.round(gx) + d2, Math.round(gy) - 6, tx + d2, ty, d2 ? (PET_EL[e1] || ['', '', '#fff6c0'])[2] : '#ffffff');
        c.globalAlpha = 1 - pp; petDisc(c, '#ffffff', tx, ty, 6, 4); c.globalAlpha = 1;
        if (boom) petText(c, `-${nint(boom).replace(/\D/g, '')}`, tx, ty - 22 - Math.round(pp * 10), '#ff8a8a');
      }
      if (chain.length) petPowerFx('raio')(c, Math.round(gx), Math.round(gy), pp, tick, 1, [Math.round(gx), Math.round(gy) - 30], chain);
    } });
  }
  things.push({ y: hy, draw: () => {  // a casa que eles defendem: o cristal do lugar, que pisca quando um monstrinho chega
    const hit = rp.tracks.some(m => m.fate === 'casa' && time >= m.end && time < m.end + .4), k = PET_EL[petPlaceEl(d.place)] || ['#1d1f27', '#5a6670', '#8a98a4', '#e0e8f0'];
    petBlob(c, hx + 8, hy - 2, 7, 3, ['#1d1f27', '#4a4e5a', '#6a6e7a', '#8a8e9a']);
    petPx(c, '#1d1f27', hx + 5, hy - 17, 7, 14); petPx(c, hit ? '#ff6a5a' : k[2], hx + 6, hy - 16, 5, 12); petPx(c, hit ? '#ffd0c8' : k[3], hx + 6, hy - 16, 2, 11); petPx(c, '#ffffff', hx + 7, hy - 15);
    for (let i = 0; i < rp.lives_max; i++) petPx(c, i < lives ? '#e0344d' : '#3a3e48', hx + 8 - Math.min(rp.lives_max, 10) + (i % 10) * 2, hy - 21 - 3 * Math.floor(i / 10), 1, 2);
  } });
  D.lives = Math.max(0, lives);
  // a linha de baixo da cena: o nível e as vidas; no fim da rodada, se passou
  const over = time >= rp.time, text = petBannerText() || (over ? (rp.passed ? `Passou do nível ${nint(d.level)}!` : `Não segurou o nível ${nint(d.level)}`)
    : `${d.boss ? 'Chefão · ' : ''}Nível ${nint(d.level)} · ${plural(D.lives, 'vida', 'vidas')}`);
  const chip = $('#pet-hud2');
  if (chip && chip.textContent !== text) chip.textContent = text;
}
const petPlaceEl = key => ({ vulcao: 'brasa', praia: 'mare', bosque: 'folha', pico: 'raio', gruta: 'sombra', pedreira: 'rocha' })[key];
const petMonUrls = new Map();
function petMonImg(kind, element) {  // o monstrinho parado, para a lista do que vem
  const key = `${kind}:${element}`;
  if (!petMonUrls.has(key)) {
    const cv = document.createElement('canvas');
    cv.width = cv.height = 24;
    cv.getContext('2d').drawImage(petMonster(kind, element, null, 0), -2, -3);
    petMonUrls.set(key, cv.toDataURL());
  }
  return `<img class="petmini" src="${petMonUrls.get(key)}" alt="" width="48" height="48">`;
}

const PET_WEATHER_FX = {  // o tempo do lugar, por cima da cena (igual para todo mundo; muda a cada três horas)
  chuva(c, W, t, H) { c.globalAlpha = .55; for (let i = 0; i < 46; i++) petPx(c, '#9fc8f0', (i * 37 + t * 3) % (W + 20) - 10, (i * 53 + t * 7) % (H + 10) - 5, 1, 3); c.globalAlpha = 1; },
  tempestade(c, W, t, H) {
    c.globalAlpha = .16; petPx(c, '#101030', 0, 0, W, H);
    c.globalAlpha = .6; for (let i = 0; i < 80; i++) petPx(c, '#9fc8f0', (i * 37 + t * 4) % (W + 20) - 10, (i * 41 + t * 9) % (H + 10) - 5, 1, 4);
    c.globalAlpha = 1;
    if (t % 70 < 2) { c.globalAlpha = .3; petPx(c, '#ffffff', 0, 0, W, H); c.globalAlpha = 1; petBolt(c, (t * 13) % W, 0, (t * 13) % W + 6, 44, t, 0); }
  },
  neve(c, W, t, H) { for (let i = 0; i < 34; i++) { const z = i % 3 ? 1 : 2; petPx(c, '#ffffff', (i * 41 + Math.round(Math.sin((t + i * 7) / 9) * 3) + W) % W, (i * 29 + t) % H, z, z); } },
  nevoa(c, W, t, H) { c.globalAlpha = .16; for (let i = 0; i < 4; i++) petPx(c, '#eef2f6', ((t >> 1) + i * W / 3) % (W + 90) - 90, 18 + i * 22, 90, 7); c.globalAlpha = 1; },
  calor(c, W, t, H) {
    c.globalAlpha = .06; petPx(c, '#ff8a3a', 0, 0, W, H); c.globalAlpha = .25;
    for (let i = 0; i < 8; i++) for (let x = 0; x < W; x += 7) petPx(c, '#ffd8a0', x + Math.round(Math.sin((x + t * 2 + i * 9) / 6) * 1.5), 34 + i * 9, 3, 1);
    c.globalAlpha = 1;
  },
  vento(c, W, t, H) { c.globalAlpha = .5; for (let i = 0; i < 9; i++) petPx(c, '#ffffff', (i * 67 + t * 9) % (W + 30) - 30, (i * 23 + 7) % H, 7, 1); c.globalAlpha = 1; },
  nublado(c, W, t, H) { c.globalAlpha = .07; petPx(c, '#30364a', 0, 0, W, H); for (let i = 0; i < 3; i++) petDisc(c, '#20263a', ((t >> 1) + i * W / 2.5) % (W + 60) - 30, 30 + i * 25, 26, 7); c.globalAlpha = 1; },
  sol(c, W, t, H) { c.globalAlpha = .1; for (let i = 0; i < 5; i++) petRay(c, W - 6, -4, W - 70 - i * 18, 50 + i * 6, '#fff6c0'); c.globalAlpha = 1; },
};
function petDraw() {  // um quadro da cena: o chão, as coisas e os bichinhos, do fundo para a frente
  const cv = $('#pet-scene'), d = S.pet;
  if (!cv || !d || d.error) return;
  const { W } = petFit(cv), c = cv.getContext('2d'), t = PET.tick, p = d.pet;
  const key = p ? p.scene.place : 'rancho', s = PET_SCENES[key] || PET_SCENES.rancho, grave = !p && !!d.hall[0]?.dead;
  cv.parentElement.style.background = s.ground[0];
  const shake = PET.shake && performance.now() < PET.shake.until && !calmMotion() ? PET.shake.amp : 0;  // o tremor do poder
  if (shake) { c.fillStyle = s.ground[0]; c.fillRect(0, 0, W, PET_H); c.save(); c.translate(Math.round((Math.random() * 2 - 1) * shake), Math.round((Math.random() * 2 - 1) * shake)); }
  if (PET.layout?.key !== key || PET.layout.W !== W || PET.layout.grave !== grave) PET.layout = { key, W, grave, props: petLayout(key, W, grave) };
  c.drawImage(petGround(key, W), 0, 0);
  if (s.water) for (let x = (t >> 2) % 8; x < W; x += 8) { petPx(c, '#eaf7fd', x, s.water - 2 - (x % 16 ? 0 : 1), 4, 1); petPx(c, '#9fd3f2', x + 3, s.water - 5, 3, 1); }  // a espuma anda
  const things = PET.layout.props.map(o => ({ y: o.y, draw: PET_LIVE.has(o.kind) ? () => PET_PROPS[o.kind](c, o.x, o.y, s, o.r, t) : () => c.drawImage(petPropCanvas(o.kind, key, s, o.r), o.x - 32, o.y - 60) }));
  const clock = $('#pet-clock'), now = new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  if (clock && clock.textContent !== now) clock.textContent = now;
  if (!p) {  // o ovo, balançando no rancho
    const egg = petEgg(d), x = Math.round(W / 2) - 12;
    things.push({ y: 74, draw: () => { c.globalAlpha = .22; petDisc(c, '#000', x + 12, 74, 7, 1); c.globalAlpha = 1; petBlit(c, egg.frames[(t >> 2) % egg.frames.length], egg.palette, x, 52); } });
  } else {
    if (PET.stale || (!PET.actors.has('me') && !p.trip)) { petCast(d, W); PET.stale = false; }
    const pose = PET.pose && Date.now() < PET.until ? PET.pose : p.mood.pose;
    const fx = PET.fx && PET.tick - PET.fx.t0 < (PET_FX_LEN[PET.fx.kind] || 0) && PET_FX[PET.fx.kind] ? PET.fx : null;
    const D = PET.def && PET.def.place === key ? PET.def : null, road = D ? petRoad(W) : null, posts = new Map();
    const duty = D && petDefTime() < D.data.replay.time + .5;  // com monstrinhos no caminho, cada um no seu posto; depois, à toa
    if (duty) for (const f of D.data.team) {  // os postos ao lado do caminho: quem defende fica lá, de frente para quem vem
      const [px, py, dir] = petAlong(road, f.at);
      posts.set(f.mine ? 'me' : f.pet, dir ? [px - 12, py - 30] : [px + 7, py - 18]);
    }
    const boss = p.scene.boss && !p.scene.boss.down ? p.scene.boss : null;
    if (boss) things.push({ y: 6, draw: () => {  // o chefão de evento, grande, no fundo do lugar, com a vida dele em cima
      const cv2 = petMonster('chefe', boss.element || 'rocha', null, (t >> 2) % 2), bx = Math.round(W / 2) - 28, by = 20 + Math.round(Math.sin(t / 6) * 2);
      c.imageSmoothingEnabled = false; c.globalAlpha = .92; c.drawImage(cv2, bx, by, 56, 56); c.globalAlpha = 1;
      const k = Math.max(0, Math.min(1, boss.hp / boss.hp_max));
      petPx(c, '#1d1f27', bx + 8, by + 4, 40, 4); petPx(c, k > .5 ? '#6ad06a' : k > .25 ? '#f2c14e' : '#e04a3a', bx + 9, by + 5, Math.max(1, Math.round(38 * k)), 2);
    } });
    if (D) petDefenseDraw(c, W, t, things);
    else { const chip = $('#pet-hud2'), text = petBannerText() || ''; if (chip && chip.textContent !== text) chip.textContent = text; }  // no rancho, só o nome do combo (sem a linha da defesa)
    for (const a of PET.actors.values()) {
      const post = posts.get(a.id);
      a.post = !!post;
      let atPost = false;
      if (post) {  // a rodada começou: larga o que estava fazendo e corre para o posto
        if (a.plan) petStep(a, W, false);
        a.moving = false;
        atPost = petMove(a, post[0], post[1], 3);
        if (atPost) a.flip = true;
      }
      const roam = !post && (a.me ? !fx && ['idle', 'walk', 'happy'].includes(pose) : !a.asleep);
      const life = post ? null : petStep(a, W, roam);  // o que ele faz à toa
      const mod = (a.me && fx ? PET_FX[fx.kind](fx, PET.tick - fx.t0, a, W) : life) || {};
      const now = D ? petDefTime() : 0, firing = atPost && D.data.replay.shots.some(sh => sh[0] <= now && sh[0] > now - .3 && D.data.team[sh[1]] && (D.data.team[sh[1]].mine ? 'me' : D.data.team[sh[1]].pet) === a.id);
      const rh = a.habits?.rhythm || {}, ph = t + (a.me ? 0 : a.id * 7), blink = ph % (rh.blink || 28) === 0;  // o ritmo dele
      const f = a.sprite.frames, name = mod.pose || (firing ? 'attack' : a.moving ? 'walk' : a.me ? (roam ? (blink ? 'blink' : 'idle') : pose) : a.asleep ? 'sleep' : blink ? 'blink' : 'idle');
      const hop = a.moving && rh.hop && !mod.dy ? -((t >> 1) % 2) * rh.hop : 0;
      const wl = a.habits?.weather || 0, wk = p.scene.weather?.key, wt = t + (a.me ? 0 : a.id * 5);
      const shiver = wl < 0 && ['chuva', 'tempestade', 'neve'].includes(wk) && !a.moving && !mod.pose && !calmMotion() && wt % 40 < 6 ? t % 2 : 0;
      const frames = f[name] || f.idle, x = Math.round(a.x) + (mod.dx || 0) + shiver, y = Math.round(a.y) + (mod.dy || 0) + hop, flip = mod.flip ?? a.flip, top = y + petTopRow(a.sprite);
      const still = !(a.moving || name === 'walk'), beat = still ? Math.floor(ph / (rh.breathe || 4)) : t >> 1;
      things.push({ y: Math.round(a.y) + PET_S, draw: () => {
        c.globalAlpha = .22; petDisc(c, '#000', Math.round(a.x) + 12, Math.round(a.y) + PET_S - 1, 7, 1); c.globalAlpha = 1;
        mod.back?.(c, x, y, W, top);
        if (mod.alpha) c.globalAlpha = mod.alpha;
        if (!mod.hide) petBlit(c, frames[Math.min(frames.length - 1, mod.frame ?? beat % frames.length)], petGlowPal(a.sprite, ph),
                               x + (name === 'attack' && !fx && !life && (t >> 1) % 2 ? 2 : 0), y, flip, mod.clip || 0);
        c.globalAlpha = 1;
        mod.front?.(c, x, y, W, top);
        if (a.sprite.shiny && (t + (a.me ? 0 : a.id * 7)) % 40 < 6) petShine(c, x, y, (t + (a.me ? 0 : a.id * 7)) % 40);
        if (a.sprite.aura && !calmMotion()) petAura(c, x, top, a.sprite.aura, t + (a.me ? 0 : a.id * 13));
        if (!calmMotion() && !mod.hide) PET_RARITY_FX[a.sprite.rarity]?.(c, x, y, top, ph);
        if (a.sprite.trail && !mod.hide) petTrail(c, a, x, y, t);
        if (wl && !mod.over && !calmMotion() && wt % 90 < 8) petGlyph(c, PET_GLYPHS[wl > 0 ? 'note' : 'sweat'], x + 20, top - 4, wl > 0 ? '#2a7de1' : '#4aa3df');  // o que ele acha do tempo
        const me = !a.me && (a.card?.bond >= 2 || a.card?.rival) && PET.actors.get('me');
        if (me && !life?.over && Math.hypot(me.x - a.x, me.y - a.y) < 64) {  // o parceiro e o rival, perto do seu
          if (a.card.rival && (t + a.id) % 60 < 8) petGlyph(c, PET_GLYPHS.vein, x + 20, top - 4, '#c0302a');
          else if (!a.card.rival && (t + a.id) % 80 < 10) petGlyph(c, PET_GLYPHS.heart, Math.round((x + me.x) / 2) + 10, Math.min(top, me.y + petTopRow(me.sprite)) - 8, '#e0344d');
        }
        if (a.me && PET.xpPop && t - PET.xpPop.t0 < 18) {  // a experiência que ele acabou de ganhar
          const k = t - PET.xpPop.t0;
          petText(c, `+${PET.xpPop.n}XP`, x + 12, top - 8 - Math.min(10, k), k < 14 ? '#ffe066' : '#bfae5a');
        }
        if (a.me && PET.levelUp && t - PET.levelUp.t0 < 28 && !calmMotion()) {  // o nível novo: estrelas subindo em volta
          const k = t - PET.levelUp.t0;
          for (let i = 0; i < 5; i++) petGlyph(c, PET_GLYPHS.star, x + [0, 18, 4, 14, 9][i], top + 14 - ((k * 2 + i * 6) % 26), i % 2 ? '#fff4c4' : '#f2b632');
        }
        if (a.id === PET.pick) { petPx(c, '#fff', x + 9, top - 6, 7, 1); petPx(c, '#fff', x + 10, top - 5, 5, 1); petPx(c, '#fff', x + 11, top - 4, 3, 1); petPx(c, '#fff', x + 12, top - 3); }
      } });
      if (mod.over) things.push({ y: 999, draw: () => mod.over(c, x, y, W, top) });
      if (!a.me) { if (a.asleep && !mod.over) things.push({ y: 999, draw: () => petGlyph(c, PET_GLYPHS.zs, x + 20, top - 3 - (t >> 2) % 2, '#fff') }); continue; }
      if (mod.over || life) continue;  // fazendo alguma coisa, o balão é o da atividade
      // o balão do seu: o que ele está fazendo ou pedindo
      const glyph = name === 'sleep' ? 'z' : name === 'happy' ? 'heart' : name === 'eat' ? 'bowl' : name === 'angry' ? 'cross' : name === 'sad' ? 'drop' : name === 'watch' ? 'screen'
        : p.needs.health < 50 ? 'plus' : p.mood.express === 'pede' ? 'bowl' : p.mood.express === 'murcha' ? 'drop' : null;
      if (glyph) things.push({ y: 999, draw: () => petBalloon(c, glyph, x + 12, top - (t >> 2) % 2, W, glyph === 'heart' ? '#e0344d' : glyph === 'plus' ? '#2e9b4f' : '#1d2027') });
    }
  }
  things.sort((a, b) => a.y - b.y).forEach(o => o.draw());
  if (s.life && !calmMotion()) PET_LIFE[s.life](c, W, t, petRng(petHash(key)));
  const wk = p?.scene?.weather?.key;
  if (wk && PET_WEATHER_FX[wk] && (!calmMotion() || ['nublado', 'calor', 'tempestade'].includes(wk))) PET_WEATHER_FX[wk](c, W, calmMotion() ? 0 : t, PET_H);
  const dark = (petNight() ? .34 : 0) + (s.dark || 0);
  if (dark) { c.globalAlpha = dark; petPx(c, '#10143a', 0, 0, W, PET_H); c.globalAlpha = 1; }
  if (s.storm && !wk && !calmMotion() && t % 90 === 3) { c.globalAlpha = .5; petPx(c, '#fff', 0, 0, W, PET_H); c.globalAlpha = 1; }  // um raio, de vez em quando
  if (shake) c.restore();
  const fl = PET.flash, left = fl ? fl.until - performance.now() : 0;  // o clarão do poder
  if (left > 0 && !calmMotion()) { c.globalAlpha = fl.alpha * left / fl.ms; petPx(c, fl.color, 0, 0, W, PET_H); c.globalAlpha = 1; }
}
function petAura(c, x, top, color, t) {  // o item épico ou lendário: pontinhos na cor da pedra subindo em volta dele
  for (let i = 0; i < 4; i++) {
    const k = (t + i * 9) % 36, px = x + [2, 21, 6, 17][i] + Math.round(Math.sin((t + i * 5) / 4)), py = top + 20 - k * .7;
    if (k < 30) { c.globalAlpha = k < 24 ? 1 : (30 - k) / 6; petPx(c, color, px, py); c.globalAlpha = 1; }
  }
}
const PET_RARITY_FX = {  // a raridade em volta dele (o corpo já mostra as marcas): só desenho, com o movimento ligado
  raro(c, x, y, top, k) {  // de vez em quando, uma faísca azul
    const n = k % 72, at = [[4, 8], [19, 12], [7, 18]][Math.floor(k / 72) % 3];
    if (n > 4) return;
    const r = n < 3 ? n : 4 - n;
    petPx(c, '#c4e0ff', x + at[0] - r, top + at[1], 2 * r + 1, 1); petPx(c, '#c4e0ff', x + at[0], top + at[1] - r, 1, 2 * r + 1); petPx(c, '#ffffff', x + at[0], top + at[1]);
  },
  epico(c, x, y, top, k) { petAura(c, x, top, '#c88cf5', k); },
  lendario(c, x, y, top, k) {  // a auréola dourada, boiando em cima da cabeça, e os pontinhos de ouro
    const hy = top - 5 + ((k >> 3) % 2);
    petPx(c, '#7a4e00', x + 8, hy + 2, 8, 1); petPx(c, '#f2b632', x + 7, hy + 1, 1, 1); petPx(c, '#f2b632', x + 16, hy + 1, 1, 1);
    petPx(c, '#fff4c4', x + 8, hy, 8, 1); petPx(c, '#ffffff', x + 9 + (k >> 2) % 6, hy, 1, 1);
    petAura(c, x, top, '#f6c64a', k + 7);
  },
};
const PET_GLOW_PALS = new WeakMap();
function petGlowPal(sprite, k) {  // os olhos acesos do épico e do lendário piscam mais forte de tempos em tempos
  if (!['epico', 'lendario'].includes(sprite.rarity) || k % 28 > 3 || calmMotion()) return sprite.palette;
  if (!PET_GLOW_PALS.has(sprite.palette)) { const p = sprite.palette.slice(); p[20] = p[21]; p[21] = '#ffffff'; PET_GLOW_PALS.set(sprite.palette, p); }
  return PET_GLOW_PALS.get(sprite.palette);
}
function petShine(c, x, y, k) {  // as faíscas do brilhante: uma cruzinha que acende e apaga em volta dele
  for (const [dx, dy, d] of [[2, 3, 0], [20, 6, 2], [6, 18, 4]]) {
    const on = k - d;
    if (on < 0 || on > 3) continue;
    const r = on < 2 ? on + 1 : 4 - on;
    petPx(c, '#fffbe0', x + dx - r, y + dy, 2 * r + 1, 1); petPx(c, '#fffbe0', x + dx, y + dy - r, 1, 2 * r + 1); petPx(c, '#ffffff', x + dx, y + dy);
  }
}
function petAnimate() {  // oito quadros por segundo, só com a cena à vista; com "reduzir movimento", um quadro parado
  petDraw();
  if (PET.timer || calmMotion()) return;
  PET.timer = setInterval(() => {
    if (document.hidden) return;
    if (currentView() !== 'resumo' || homeTab !== 'bichinho' || !$('#pet-scene')) { clearInterval(PET.timer); PET.timer = null; return; }
    PET.tick++;
    petDraw();
  }, 125);
}
const petPlaceUrls = new Map();
function petPlaceImg(key) {  // um pedaço do lugar como imagem, para a lista de lugares
  if (!petPlaceUrls.has(key)) {
    const s = PET_SCENES[key] || PET_SCENES.rancho, cv = document.createElement('canvas'), rnd = petRng(petHash(key));
    cv.width = cv.height = 24;
    const c = cv.getContext('2d');
    petPx(c, s.ground[0], 0, 0, 24, 24);
    for (let i = 0; i < 30; i++) petPx(c, s.ground[i % 2 ? 1 : 2], Math.floor(rnd() * 24), Math.floor(rnd() * 24));
    if (s.water) { petPx(c, '#4aa3df', 0, 0, 24, 7); petPx(c, '#f6ecc8', 0, 7, 24, 1); }
    const main = (s.features || [])[0]?.[0] || s.back[0];
    c.drawImage(petPropCanvas(main, key, s, .1), 12 - 32, 23 - 60);
    c.drawImage(petPropCanvas(s.decor[0], key, s, .6), 4 - 32, 24 - 60);
    petPlaceUrls.set(key, cv.toDataURL());
  }
  return `<img class="petmini petplaceimg" src="${petPlaceUrls.get(key)}" alt="" width="48" height="48">`;
}

async function loadPet(quiet = false) {  // `quiet`: a releitura de fundo, que não apaga o que o último cuidado respondeu há pouco
  PET.at = Date.now();
  try { S.pet = await api('/api/pet'); } catch (e) { if (!quiet || !S.pet) S.pet = { error: e.message }; }
  if (Date.now() - PET.sayAt > 20e3) PET.say = null;
  if (Date.now() - PET.sayAt > 90e3) PET.brain = PET.did = null;
  renderPet();
  if (S.pet.pet && S.pet.mine && petTab === 'lugares' && !quiet) loadRanch();
  if (S.pet.pet && S.pet.mine && S.pet.pet.scene.place !== 'rancho' && (!PET.def || PET.def.place !== S.pet.pet.scene.place)) loadDefense();
  if (PET.wantFight) { const id = PET.wantFight; PET.wantFight = null; openFight(id); }
}
async function loadRanch() {
  try { S.ranch = await api('/api/pet/ranch'); } catch (e) { S.ranch = { error: e.message }; }
  renderPet();
}

// uma barra em gomos, como a do visor de um bichinho virtual: `warn` pinta de vermelho quando está no fim
const petMeter = (label, v, n = 10, warn = true) => `<div class="petmeter${warn && v < 25 ? ' low' : ''}" role="meter" aria-label="${esc(label)}"
  aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(v)}"><small>${esc(label)}</small><span class="petsegs">${
  Array.from({ length: n }, (_, i) => `<i${i < Math.ceil(v / (100 / n)) ? ' class="on"' : ''}></i>`).join('')}</span></div>`;
const petOwner = o => o.handle ? `@${o.handle}` : o.name;
const petElement = x => x.element2_label ? `${x.element_label} e ${x.element2_label}` : x.element_label;
const petLine = x => [x.kind || x.stage_label, petElement(x), ...(x.stars > 1 ? [`${x.rarity_label} ${'★'.repeat(x.stars)}`] : []), ...(x.shiny ? ['Brilhante'] : []), ...(x.trophies ? [plural(x.trophies, 'troféu', 'troféus')] : [])];
const petSpans = list => list.map(s => `<span>${esc(s)}</span>`).join(' · ');
const petAnd = list => list.length > 1 ? `${list.slice(0, -1).join(', ')} e ${list.at(-1)}` : list[0] || '';
const petHour = iso => new Date(iso).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });

function petHeadHtml(d) {
  const p = d.pet;
  return `<div class="pethead"><div class="petname"><b>${esc(p.name)}</b>
    <small>${petSpans([p.stage_label, ...(p.kind ? [p.kind] : []), petElement(p), `${p.rarity_label} ${PET_STARS(p.stars)}`, ...(p.shiny ? ['Brilhante'] : []), ...(d.mine ? [] : [`de ${petOwner(p.owner)}`])])}</small></div>
    ${p.trophies ? `<span class="kindchip">${plural(p.trophies, 'troféu', 'troféus')}</span>` : ''}</div>`;
}
function petHudHtml(d) {  // por cima da cena: o lugar, a hora e as moedas (que abrem a loja)
  const p = d.pet;
  return `<span class="pethudchip">${esc(p ? `${p.scene.label}${p.scene.weather ? ` · ${p.scene.weather.label}` : ''}` : 'Rancho')}</span><span class="pethudchip num" id="pet-clock"></span>
    ${p && d.mine ? `<button type="button" class="pethudchip petcoins num" data-pet-shop aria-label="Loja: você tem ${plural(p.coins, 'moeda', 'moedas')}">${petIcon('moeda')}${nint(p.coins)}</button>` : '<span></span>'}`;
}
function petMenuHtml(p) {  // os tipos do cuidado escolhido: cada comida, carinho, bronca e brincadeira mexe nele de um jeito
  const kind = PET.menu, row = (act, key, label, text, side = '', off = false, icon = '') => `<button type="button" class="petopt" data-pet-act="${act}" data-arg="${key}"${off ? ' disabled' : ''}>
    ${icon}<span class="petoptname"><b>${esc(label)}</b><small>${esc(text)}</small></span>${side ? `<span class="petoptside">${side}</span>` : ''}</button>`;
  if (kind === 'comer') return `<div class="petmenu" role="group" aria-label="O que dar de comer">${p.items.filter(x => x.free || x.n).map(x =>
      row('comer', x.key, x.label, x.text, `${x.rarity_label ? `<span>${esc(x.rarity_label)}</span>` : ''}${x.taste ? `<span>${esc(x.taste)}</span>` : ''}<span class="num">${x.free ? 'sempre tem' : `tem ${nint(x.n)}`}</span>`, false, petFoodImg(x.key))).join('')}
    <p class="petmenufoot">As outras comidas vêm das pipelines, dos lugares e da <button type="button" class="linkbtn" data-pet-shop>loja</button>. As raras não se vendem: vêm da sorte.</p></div>`;
  const list = p.cares[kind] || [], label = { carinho: 'Que carinho fazer', bronca: 'Que bronca dar', brincar: 'Do que brincar' }[kind];
  return `<div class="petmenu" role="group" aria-label="${label}">${list.map(x => row(kind, x.key, x.label, x.text, x.stat ? `<span>${esc(x.stat)}</span>` : '')).join('')}</div>`;
}
function petUnderHtml(d) {  // embaixo da cena: a frase, as barras e os cuidados
  const p = d.pet, pick = p.scene.others.find(o => o.id === PET.pick);
  const picked = pick ? `<div class="petpick"><span class="petpickname"><b>${esc(pick.name)}</b><small>${petSpans([`de ${petOwner(pick.owner)}`, ...petLine(pick)])}</small></span>
    <span class="rowacts">${d.mine ? `<button type="button" class="btn ghost small" data-pet-cheer="${pick.id}"${pick.can_cheer ? '' : ' disabled'}>${pick.can_cheer ? 'Carinho' : 'Carinho feito'}</button>
      <button type="button" class="btn ghost small" data-pet-fight="${pick.id}"${pick.can_fight ? '' : ' disabled'}>Desafiar</button>` : ''}
      <a class="btn ghost small" href="${esc(userHref(pick.owner, '#/inicio/bichinho'))}">Ver</a></span></div>` : '';
  const visit = !d.mine && 'can_cheer' in p ? `<div class="petacts">
      <button type="button" class="btn" data-pet-cheer="${p.id}"${p.can_cheer ? '' : ' disabled'}>${p.can_cheer ? 'Fazer carinho' : 'Carinho feito hoje'}</button>
      <button type="button" class="btn ghost" data-pet-fight="${p.id}"${p.can_fight ? '' : ' disabled'}>Desafiar</button></div>
    ${p.fight_block ? `<p class="kvnote">${esc(p.fight_block)}</p>` : ''}` : '';
  const round = (attr, icon, label, off = false) => `<button type="button" class="petround" ${attr}${off ? ' disabled' : ''}>
    <span class="petroundico">${petIcon(icon)}</span><small>${label}</small></button>`;
  const menu = (k, label) => round(`data-pet-menu="${k}" aria-expanded="${PET.menu === k}"`, k, label, p.asleep || !!p.trip);
  const dock = d.mine ? `<div class="petdock" role="group" aria-label="Cuidar de ${esc(p.name)}">${menu('comer', 'Comer')}${menu('carinho', 'Carinho')}${menu('brincar', 'Brincar')}${menu('bronca', 'Bronca')}${
      p.asleep ? round('data-pet-act="acordar"', 'acordar', 'Acordar') : round('data-pet-act="descansar"', 'dormir', 'Dormir', !!p.trip)}</div>
    ${PET.menu && !p.asleep ? petMenuHtml(p) : ''}` : '';
  return `<p class="petsay" role="status">${esc(PET.say || p.mood.text)}</p>${picked}
    <div class="petneeds">${petMeter('Comida', p.needs.food)}${petMeter('Alegria', p.needs.joy)}${petMeter('Energia', p.needs.energy)}${petMeter('Saúde', p.needs.health)}</div>
    ${petXpHtml(p, d.mine)}
    ${visit}${dock}`;
}
function petXpHtml(p, mine = false) {  // a experiência: o nível, o quanto falta para o próximo e a próxima fase
  const L = p.level;
  if (!L) return '';
  const e = mine && p.event && !p.event.down && p.event.place !== p.scene.place ? p.event : null;
  const learn = (mine && p.talents?.offer ? `<button type="button" class="linkbtn pettalentnew" data-pettab="ficha">Talento novo para ensinar</button>` : '')
    + (e ? `<button type="button" class="linkbtn pettalentnew" data-pettab="lugares">Evento: ${esc(e.label)} ${esc(e.where)} (${Math.round(e.hp / e.hp_max * 100)}%)</button>` : '');
  const span = Math.max(1, L.to - L.from), done = Math.max(0, Math.min(span, p.xp - L.from));
  return `<div class="petxp" role="meter" aria-label="Experiência: nível ${L.n}" aria-valuemin="0" aria-valuemax="${span}" aria-valuenow="${done}">
    <span class="petxphead"><b>Nível ${nint(L.n)}</b><small class="num">${nint(done)} de ${nint(span)} XP${p.next ? ` · ${esc(p.next.label)} no nível ${nint(p.next.level)}` : ''}</small></span>
    <span class="petstatbar"><i style="width:${(done / span * 100).toFixed(1)}%"></i></span>${learn}</div>`;
}
function petStatsHtml(p, mine) {  // as seis forças: o talento nasce com ele, e o elemento puxa uma e segura outra
  const top = Math.max(60, ...p.stats.map(s => s.value)) * 1.1;
  const sub = s => [...(mine ? [s.game] : []), `talento ${s.talent}`, ...(s.pull ? ['o elemento puxa'] : s.damp ? ['o elemento segura'] : []),
    ...(mine && s.skill ? [`prática ${Math.round(s.skill * 100)}%`] : [])];
  return `<ul class="petstats${mine ? '' : ' ro'}">${p.stats.map(s => `<li><span class="petstatname"><span>${esc(s.label)}</span>
    <span class="petstatbar"><i style="width:${(s.value / top * 100).toFixed(1)}%"></i></span><small>${petSpans(sub(s))}</small></span><b class="num">${nint(s.value)}${s.bonus ? `<small class="petbonus">+${nint(s.bonus)}</small>` : ''}</b>
    ${mine ? `<button type="button" class="btn ghost small" data-pet-train="${s.key}"${p.asleep ? ' disabled' : ''}>Treinar</button>` : ''}</li>`).join('')}</ul>`;
}
function petGearHtml(p) {  // o item que ele usa e o baú da conta
  const g = p.gear;
  const body = g ? `<div class="petgearrow">${petGearImg(g)}<span class="petoptname"><b>${esc(g.name)}</b>
      <small>${petSpans([g.rarity_label, `nível ${nint(g.level)}`, ...g.bonus.map(b => `+${nint(b.value)} de ${b.label}`)])}</small>
      <small>${petSpans([`poder ×${petPow(g.power)} na defesa`, ...(g.match ? ['a pedra combina com o elemento'] : [])])}</small></span></div>`
    : `<p class="kvnote petcommon">${esc(p.name)} não está usando nada.</p>`;
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Equipamento</h3><span class="kindchip">${plural(p.chest, 'item no baú', 'itens no baú')}</span></div>
    ${body}<div class="petacts petgearacts"><button type="button" class="btn ghost" data-pet-chest>Abrir o baú</button>${g ? '<button type="button" class="btn ghost" data-pet-act="tirar">Tirar</button>' : ''}</div>
    <p class="kvnote">Um item por vez. Ele soma nas forças e multiplica o golpe na defesa dos lugares. Vem das pipelines e da defesa, e a forja sobe o nível com moedas. O baú fica quando o bichinho se vai.</p></section>`;
}
async function petChest() {  // o baú: usar, forjar e desmontar; o item aberto mostra a forja e o desmonte
  let data = null, open = null, error = '';
  const draw = () => {
    const items = data?.items || [];
    $('#dlgbody').innerHTML = `<div class="editcard petchest">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Baú</h2>
      <p class="kvnote">${data ? `${plural(items.length, 'item', 'itens')} de ${data.cap}. Você tem <b class="num">${plural(data.coins, 'moeda', 'moedas')}</b>.` : 'Carregando…'}
        Toque num item para forjar ou desmontar.</p>
      <ul class="petshoplist petchestlist">${items.map(i => `<li>
        <button type="button" class="petchestitem" data-gear-open="${i.id}" aria-expanded="${open === i.id}">${petGearImg(i)}
          <span class="petoptname"><b>${esc(i.name)}</b><small>${petSpans([i.rarity_label, `nível ${nint(i.level)}`, `poder ×${petPow(i.power)}`])}</small>
          <small>${petSpans(i.bonus.map(b => `+${nint(b.value)} de ${b.label}`))}</small></span></button>
        ${i.id === data.worn ? '<span class="kindchip">em uso</span>' : `<button type="button" class="btn ghost small" data-gear="vestir" data-id="${i.id}"${data.pet ? '' : ' disabled'}>Usar</button>`}
        ${open === i.id ? `<div class="petchestmore"><button type="button" class="btn ghost small" data-gear="forjar" data-id="${i.id}"${data.coins < i.forge || !data.pet ? ' disabled' : ''}>Forjar · ${plural(i.forge, 'moeda', 'moedas')}</button>
          <button type="button" class="btn ghost small" data-gear="desmontar" data-id="${i.id}"${data.pet ? '' : ' disabled'}>Desmontar · +${nint(i.scrap)}</button></div>` : ''}</li>`).join('')}</ul>
      <p class="error" role="alert"${error ? '' : ' hidden'}>${esc(error)}</p></div>`;
  };
  draw();
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  try { data = await api('/api/pet/gear'); } catch (e) { error = e.message; }
  draw();
  $('#dlgbody').onclick = async ev => {
    const toggle = ev.target.closest('[data-gear-open]'), act = ev.target.closest('[data-gear]');
    if (toggle) { open = open === +toggle.dataset.gearOpen ? null : +toggle.dataset.gearOpen; draw(); return; }
    if (!act || act.disabled) return;
    const item = data.items.find(i => i.id === +act.dataset.id);
    if (act.dataset.gear === 'desmontar' && !await ask(`Desmontar ${item.name}?`, { text: `Ele vira ${plural(item.scrap, 'moeda', 'moedas')} e some do baú.`, ok: 'Desmontar', danger: true })) return;
    act.disabled = true;
    const keep = $('#dlg').scrollTop;
    try { S.pet = await api('/api/pet/act', json({ action: act.dataset.gear, arg: act.dataset.id })); petSay(S.pet.result); data = await api('/api/pet/gear'); error = ''; }
    catch (e) { error = e.message; }
    if (act.dataset.gear === 'desmontar') open = null;
    draw();
    $('#dlg').scrollTop = keep;
    renderPet();
  };
}
function petPersonaHtml(p) {  // a personalidade: os traços fortes, o que cada um faz sozinho e o quanto a idade já deixa agir
  const age = p.will === 0 ? 'Ainda é filhote: a personalidade começa a agir sozinha quando ele virar jovem.'
    : p.will < 1 ? 'Jovem: de vez em quando a personalidade já age sozinha; crescido, age de verdade.'
    : 'Crescido: a personalidade age sozinha, e o diário conta o que ele fez por conta própria.';
  const rows = p.persona.map(t => `<li><span class="petoptname"><b>${esc(t.label)}</b><small>${esc(t.text)}</small></span>
    <span class="kindchip">${t.level >= .7 ? 'forte' : 'médio'}</span></li>`).join('');
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Personalidade</h3></div>
    ${rows ? `<ul class="petshoplist petpersona">${rows}</ul>` : '<p class="kvnote">Nenhum traço forte: ele é tranquilo e faz o que você pede.</p>'}
    <p class="kvnote">${age}</p></section>`;
}
function petPowerHtml(p) {  // o poder dele e com quem ele combina (os combos que já fez, com a conta)
  const w = p.power;
  if (!w) return '';
  const done = w.done || {};
  const rows = w.partners.map(x => `<li><span class="petoptname"><b>${esc(x.label)}</b><small>Com ${esc(x.element_label)}. ${esc(x.text)}</small></span>
    ${done[x.key] ? `<span class="kindchip num">${plural(done[x.key], 'vez', 'vezes')}</span>` : ''}</li>`).join('');
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Poder: ${esc(w.label)}</h3></div>
    <p class="kvnote">${esc(w.text)} Na defesa, sai de tantos em tantos golpes (a inteligência encurta a espera); à toa, ele treina.</p>
    ${kvHead('Combos')}<ul class="petshoplist petpersona">${rows}</ul>
    <p class="kvnote">Quando ele solta o poder perto de um amigo do time que já está com o poder pela metade, os dois soltam juntos: o combo soma a força dos dois e tem o efeito do par.</p></section>`;
}
function petTalentsHtml(p, mine) {  // os talentos: os aprendidos, a escolha da vez (o dono ensina; o teimoso escolhe sozinho) e quando vem o próximo
  const T = p.talents;
  if (!T) return '';
  const row = (t, act) => `<li><span class="petoptname"><b>${esc(t.label)}</b><small>${esc(t.text)}</small></span>${act || ''}</li>`;
  const offer = mine && T.offer ? `${kvHead(`Nível ${nint(T.offer.level)}: escolha o que ensinar`)}
    <ul class="petshoplist petpersona">${T.offer.options.map(o => row(o, `<button type="button" class="btn ghost small" data-pet-act="talento" data-arg="${o.key}">Ensinar</button>`)).join('')}</ul>
    ${T.offer.more ? `<p class="kvnote">Depois deste, ${T.offer.more === 1 ? 'mais um espera' : `mais ${nint(T.offer.more)} esperam`}.</p>` : ''}` : '';
  const learned = T.learned.map(t => row(t)).join('');
  const who = T.chooser === 'ele' ? 'Ele é teimoso: escolhe sozinho, pelo gosto dele, e o diário conta.' : 'Você escolhe entre três; cada um deixa uma marca no corpo.';
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Talentos</h3>${T.learned.length ? `<span class="kindchip">${plural(T.learned.length, 'talento', 'talentos')}</span>` : ''}</div>
    ${offer}${learned ? `${offer ? kvHead('Aprendidos') : ''}<ul class="petshoplist petpersona">${learned}</ul>` : ''}
    <p class="kvnote">A cada ${nint(T.every)} níveis ele aprende um talento, que muda o golpe e o poder dele. ${who} O próximo vem no nível ${nint(T.next)}.</p></section>`;
}
function petBondsHtml(p) {  // os laços: os parceiros (pelos combos juntos) e os rivais (quem venceu ele numa luta)
  const B = p.bonds;
  if (!B) return '';
  const partners = B.partners.map(x => `<li><span class="petoptname"><b>${esc(x.name)}</b><small>${plural(x.combos, 'combo junto', 'combos juntos')}</small></span>
    ${x.label ? `<span class="kindchip">${esc(x.label)}</span>` : ''}</li>`).join('');
  const rivals = B.rivals.map(x => `<li><span class="petoptname"><b>${esc(x.name)}</b>
    <small>perdeu ${plural(x.lost, 'vez', 'vezes')} para ele${x.won ? `; se vingou ${plural(x.won, 'vez', 'vezes')}` : ''}</small></span></li>`).join('');
  const steps = B.levels.map(l => `${l.label.toLowerCase()} com ${l.combos}`).join(', ');
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Laços</h3></div>
    ${partners ? `${kvHead('Parceiros')}<ul class="petshoplist petpersona">${partners}</ul>` : ''}
    ${rivals ? `${kvHead('Rivais')}<ul class="petshoplist petpersona">${rivals}</ul>` : ''}
    ${partners || rivals ? '' : '<p class="kvnote">Ainda nenhum laço.</p>'}
    <p class="kvnote">Quem faz combo junto na defesa cria laço (${esc(steps)} combos), e o combo dos dois sai mais forte e com o nome deles.
      Quem vence o seu numa luta vira rival: eles se provocam quando se encontram, e vencer o rival é a revanche.</p></section>`;
}
function petSheetHtml(d) {  // a ficha: quem ele é agora (a fase, a forma, o elemento) e o jeito com que nasceu
  const p = d.pet, e = p.element_info, later = '<span class="muted">vem com o crescimento</span>';
  const rows = [
    ['Fase', `${esc(p.stage_label)} · nível ${nint(p.level?.n || 1)} · ${nint(p.xp)} XP${p.next ? ` <small>vira ${esc(p.next.label)} no nível ${nint(p.next.level)}</small>` : ''}${p.level ? `
      <small>A experiência sobe com o treino (+${p.level.xp.treino} completo, +${p.level.xp.treino_meio} sem completar), as brincadeiras (+${p.level.xp.brincar}), as pipelines (+${p.level.xp.pipeline}),
        as lutas (+${p.level.xp.luta}, +${p.level.xp.luta_perdida} perdendo) e cada nível novo da defesa (+${p.level.xp.defesa}). Cada nível dá +${p.level.gain} em todas as forças.</small>` : ''}`],
    ['Forma', p.form_label ? `${esc(p.form_label)}${p.form2_label ? ` <small>com traços de ${esc(p.form2_label)}</small>` : ''} <small>pelo que mais treinou</small>` : later],
    ['Criação', p.style_label ? `${esc(p.style_label)} <small>pelo jeito como foi cuidado</small>` : later],
    ...(p.rare_form ? [['Forma rara', `${esc(p.rare_form.label)} <small>${esc(p.rare_form.text)}</small>`]] : []),
    ['Idade', `${plural(p.days, 'dia', 'dias')}${p.old ? ' <small>já está velhinho</small>' : ''}`],
    ...(!d.mine && p.gear ? [['Usa', esc(p.gear)]] : []),
    ['Elemento', `${esc(petElement(p))} <small>${esc(e.text)}</small>${e.strong.length ? ` <small>Forte contra ${esc(petAnd(e.strong))}; fraco contra ${esc(petAnd(e.weak))}.</small>` : ''}`],
    ...(p.affinity.length ? [['Afinidade', p.affinity.map(a => `${esc(a.label)} <span class="num">${nint(a.value)}</span>`).join(' · ')]] : []),
    ...(p.wins + p.losses ? [['Lutas', `${plural(p.wins, 'vitória', 'vitórias')} e ${plural(p.losses, 'derrota', 'derrotas')}`]] : []),
  ];
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Ficha</h3></div>
      <dl class="petsheet">${rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>
      <p class="kvnote">O elemento muda com o que ele come, com os lugares onde fica e com as cartas das pipelines. A forma muda a cada fase.</p></section>
    ${petPersonaHtml(p)}
    ${petTalentsHtml(p, d.mine)}
    ${petPowerHtml(p)}
    ${petBondsHtml(p)}
    ${d.mine ? petGearHtml(p) : `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Forças</h3></div>${petStatsHtml(p, false)}</section>`}
    <section class="panel tradegroup petpane"><div class="blockhead"><h3>Jeito</h3></div>
      <div class="pettemper">${p.temper.map(x => petMeter(x.label, (x.value - .6) / .9 * 100, 5, false)).join('')}</div>
      <p class="kvnote">O jeito nasce com ele e não muda: o guloso sente mais a fome, o sensível sente mais a bronca. Dois ovos quase nunca saem iguais.</p></section>`;
}
function petTrainHtml(p) {
  const judge = p.last ? `<div class="petjudge"><span>${esc(p.name)} ${p.last.did === 'obedece' ? 'obedeceu' : 'teimou'} no treino de ${esc(p.last.label.toLowerCase())}. O que você diz?</span>
    <span class="petjudgeacts"><button type="button" class="btn ghost small" data-pet-act="carinho" data-arg="elogio">Elogiar</button><button type="button" class="btn ghost small" data-pet-act="bronca" data-arg="voz">Bronca</button></span></div>` : '';
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Treino</h3><span class="kindchip">${esc(p.stage_label)} · ${nint(p.xp)} XP</span></div>
    <div class="seg pettrainmode" role="group" aria-label="Como treinar"><button type="button" data-pet-solo="0" aria-pressed="false">Mini jogo</button><button type="button" data-pet-solo="1" aria-pressed="false">Sozinho</button></div>
    ${judge}${petStatsHtml(p, true)}
    <p class="kvnote">${PET.solo ? 'Sozinho ele treina sem você jogar, e rende menos.' : 'Cada força tem o mini jogo dela. A nota decide o quanto a força sobe, e completar deixa o próximo mais fácil.'}
      Ele pode teimar: o elogio depois de obedecer e a bronca depois de teimar ensinam.</p></section>${petBrainHtml(p)}`;
}
function petBrainHtml(p) {  // o monitor da rede: a taxa e os disparos de cada grupo de neurônios
  const fresh = PET.brain, brain = fresh || p.brain;
  if (!brain) return '';
  const top = Math.max(1, ...brain.groups.flatMap(g => g.pops.flatMap(x => x.raster))), win = fresh ? PET.did : p.mood.express;
  const raster = x => x.raster.map((n, i) => `color-mix(in srgb, var(--text) ${Math.round(n / top * 85)}%, transparent) ${(i * 100 / brain.bins).toFixed(2)}% ${((i + 1) * 100 / brain.bins).toFixed(2)}%`).join(', ');
  const groups = brain.groups.map(g => {
    const pops = PET.all ? g.pops : g.pops.filter(x => x.rate >= 1);
    return `<div class="petgroup"><small>${esc(g.label)}</small>${pops.map(x => `<div class="petpop${x.key === win ? ' win' : ''}"><span>${esc(x.label)}</span>
      <i class="petraster" style="background-image: linear-gradient(90deg, ${raster(x)})"></i><b class="num">${Math.round(x.rate)} Hz</b></div>`).join('')
      || '<span class="muted petquiet">em silêncio</span>'}</div>`;
  }).join('');
  const learned = p.learned.length ? `${kvHead('O que aprendeu')}<ul class="petlearned">${p.learned.map(l => `<li><span>${esc(l.from)} → ${esc(l.to)}</span>
    <b class="${l.delta > 0 ? 'up' : 'down'}">${l.delta > 0 ? 'mais forte' : 'mais fraco'}</b></li>`).join('')}</ul>` : '';
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Cabeça</h3><span class="kindchip">${fresh ? 'no último treino' : 'agora'}</span>
      <button type="button" class="linkbtn petall" data-pet-all>${PET.all ? 'Só o que está ativo' : 'Ver a rede inteira'}</button></div>
    <div class="petgroups">${groups}</div>${learned}
    <p class="kvnote">Uma rede de ${nint(brain.neurons)} neurônios decide o que ele faz. Cada linha é um grupo deles: quanto mais escuro o traço, mais
      dispararam naquele instante. Cada tipo de comida, carinho, bronca e brincadeira molda a rede de um jeito, conforme o jeito e o elemento dele.</p></section>`;
}
const PET_OF = { praca: 'da Praça', vulcao: 'do Vulcão', praia: 'da Praia', bosque: 'do Bosque', pico: 'do Pico', gruta: 'da Gruta', pedreira: 'da Pedreira' };
function petAwayText(a) {  // o que a defesa rendeu enquanto a pessoa estava fora, numa frase
  const parts = [...(a.levels ? [plural(a.levels, 'nível novo', 'níveis novos')] : []), ...(a.coins ? [plural(a.coins, 'moeda', 'moedas')] : []),
    ...a.items.map(i => `${nint(i.n)} ${i.label.toLowerCase()}`), ...a.gear.map(g => `${g.name} (${g.rarity_label.toLowerCase()})`)];
  return parts.length ? `Enquanto você estava fora, a defesa rendeu ${petAnd(parts)}.` : '';
}
function petDefenseHtml(p) {  // a defesa do lugar onde ele está: o nível, o recorde, o time, as últimas rodadas e o que vem
  if (p.scene.place === 'rancho') return '';
  const r = S.def, d = r?.defense, of = PET_OF[p.scene.place] || '';
  const head = `<div class="blockhead"><h3>Defesa ${esc(of)}</h3>${d ? `<span class="kindchip">nível ${nint(d.level)}</span>` : ''}</div>`;
  if (!d) return `<section class="panel tradegroup petpane">${head}<p class="kvnote">${r?.error ? esc(r.error) : 'Carregando…'}</p></section>`;
  const away = PET.away ? petAwayText(PET.away) : '';
  const team = d.team.map(f => `<li>${esc(f.name)} <small>${esc([f.power_label, ...(f.mine ? [] : [`de ${petOwner(f.owner)}`]), ...(f.awake ? [] : ['dormindo'])].filter(Boolean).join(' · '))}</small></li>`).join('');
  const log = d.log.slice(0, 10).map(l => `<span class="petlog${l.passed ? '' : ' no'}" title="${l.passed ? 'passou' : 'não passou'}${l.combos ? `, ${plural(l.combos, 'combo', 'combos')}` : ''}">${nint(l.level)}${l.combos ? '<i class="petlogcombo"></i>' : ''}</span>`).join('');
  const el = petPlaceEl(p.scene.place) || 'rocha';
  const beasts = d.bestiary.filter(b => !b.mod).map(b => `<li class="${b.seen ? '' : 'later'}">${petMonImg(b.key, el)}<span class="petoptname"><b>${esc(b.label)}</b>
    <small>${esc(b.seen ? b.text : `Aparece no nível ${b.from}.`)}</small></span></li>`).join('');
  const mods = d.bestiary.filter(b => b.mod).map(b => `${esc(b.label.replace('Leva ', ''))} (${b.seen ? esc(b.text.toLowerCase().replace(/\.$/, '')) : `nível ${nint(b.from)}`})`);
  return `<section class="panel tradegroup petpane">${head}
    ${away ? `<p class="petaway">${esc(away)}</p>` : ''}
    <dl class="petsheet">
      <div><dt>Recorde</dt><dd>${d.best ? `nível ${nint(d.best)}` : 'nenhum nível ainda'}<small>${d.holding ? `O time de agora não passa do ${nint(d.level)}: ele segura o ${nint(d.best)}, e a cada dez rodadas rende um pouco. Treino, equipamento ou um amigo aqui empurram o muro.` : 'Cada rodada que passa abre o próximo nível.'}</small></dd></div>
      <div><dt>Time</dt><dd><ul class="petteam">${team}</ul><small>Os bichinhos acordados de quem você pode ver que estão aqui ajudam, até três. Quem ajuda ganha uma moeda por nível. Juntos, eles fazem combos com os poderes.</small></dd></div>
      ${log ? `<div><dt>Rodadas</dt><dd><span class="petlogs">${log}</span><small>As últimas, da mais nova para a mais velha; em vermelho, as que não passaram; o ponto marca as que tiveram combo.</small></dd></div>` : ''}
    </dl>
    ${kvHead('Os monstrinhos')}<ul class="petshoplist petbeasts">${beasts}</ul>
    <p class="kvnote">A cada dez níveis vem um chefão. Do nível 50 em diante as levas ganham jeitos: ${esc(petAnd(mods))}.</p>
    <p class="kvnote">A rodada leva ${nint(d.round)} segundos e anda sozinha enquanto ele está aqui (até doze horas sem você olhar). A força dá o golpe, a velocidade o ritmo,
      a destreza o alcance, a inteligência o poder do elemento (que acerta todos em volta, com o efeito dele), a defesa a lentidão em volta dele e a vida, as vidas da casa. O elemento pesa como na luta, e o equipamento multiplica.</p></section>`;
}
function petEventHtml(p) {  // o chefão de evento: onde está, até quando, a vida, quem mais bateu e como ajudar
  const e = p.event;
  if (!e) return '';
  const pct = Math.round(e.hp / e.hp_max * 100), end = new Date(e.ends_at).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  const here = p.scene.place === e.place;
  const top = e.top.map(x => `<li><span class="petoptname"><b>${esc(x.name)}</b><small>${plural(x.combos, 'combo', 'combos')}</small></span><span class="num">${nint(x.dmg)}</span></li>`).join('');
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Evento: ${esc(e.label)}</h3><span class="kindchip">${e.down ? 'caiu' : `${pct}%`}</span></div>
    <p class="kvnote petcommon">${e.down ? `O ${esc(e.label)} caiu ${esc(e.where)}! O prêmio chega para quem bateu.`
      : `Está ${esc(e.where)} até ${end}, com ${pct}% da vida, para todo mundo. Só os combos machucam: sozinho não dá, leve amigos para lá.`}${e.mine ? ` Você bateu ${nint(e.mine.dmg)} com ${plural(e.mine.combos, 'combo', 'combos')}.` : ''}</p>
    <span class="petstatbar" role="meter" aria-label="A vida do chefão" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${pct}"><i style="width:${pct}%"></i></span>
    ${top ? `${kvHead('Quem mais bateu')}<ul class="petshoplist petpersona">${top}</ul>` : ''}
    ${!here && !e.down ? `<div class="actions"><button type="button" class="btn ghost small" data-pet-act="ir" data-arg="${e.place}"${p.asleep || p.trip ? ' disabled' : ''}>Ir até lá</button></div>` : ''}
    <p class="kvnote">Um chefão aparece a cada seis horas, num lugar, por três horas. Quem bateu ganha moedas pela parte do dano, experiência, um bolo, às vezes o néctar, e o visual do chefão, que não se vende.</p></section>`;
}
function petTripsHtml(p) {  // as expedições: mandar ou, longe, quando ele volta
  if (!p.trips) return '';
  const head = '<div class="blockhead"><h3>Expedições</h3></div>';
  if (p.trip) {
    const a = new Date(p.trip.start).getTime(), b = new Date(p.trip.end).getTime(), k = Math.max(0, Math.min(1, (Date.now() - a) / (b - a)));
    const back = new Date(b).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
    return `<section class="panel tradegroup petpane">${head}<p class="kvnote petcommon">${esc(p.name)} está em ${esc(p.trip.label.toLowerCase())} e volta às ${back}.
      Enquanto isso, ele não come, não treina e não defende; quando voltar, o diário conta o que ele achou.</p>
      <span class="petstatbar" role="meter" aria-label="Expedição" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(k * 100)}"><i style="width:${(k * 100).toFixed(1)}%"></i></span></section>`;
  }
  const young = p.stage === 'filhote';
  const rows = p.trips.map(t => `<li><span class="petoptname"><b>${esc(t.label)}</b><small>${esc(t.text)}</small>
      <small>${petSpans([`${String(t.hours).replace('.', ',')} h para ele`, `${nint(t.energy)} de energia`])}</small></span>
    <button type="button" class="btn ghost small" data-pet-act="expedicao" data-arg="${t.key}"${young || p.asleep || p.needs.energy < t.energy ? ' disabled' : ''}>Mandar</button></li>`).join('');
  return `<section class="panel tradegroup petpane">${head}<ul class="petshoplist petpersona">${rows}</ul>
    <p class="kvnote">${young ? 'As expedições são do jovem em diante. ' : ''}O que ele acha depende do jeito dele: o curioso acha mais coisa rara, o guloso come metade no caminho,
      o valente enfrenta monstrinhos, o sensível volta mais cedo. As de longe podem trazer o visual que não se vende.</p></section>`;
}
function petPlacesHtml(p) {  // os lugares: onde ele está, o que cada um dá e quem está por lá
  const here = p.places.find(x => x.here), stay = p.stay;
  const staying = stay ? `Aqui ele ganha afinidade com ${esc(stay.element)} (${nint(stay.aff)} até agora) e acha ${esc(stay.item.toLowerCase())} (${nint(stay.finds)} de ${nint(stay.max)}).`
    : here?.key === 'rancho' ? 'No rancho ele descansa e sara mais rápido.' : 'Aqui a alegria cai mais devagar.';
  const rows = p.places.map(x => `<li><span class="runrow petrow still">${petPlaceImg(x.key)}<span class="rinfo">
      <span class="rtitle"><b>${esc(x.label)}</b>${x.here ? '<span class="kindchip">ele está aqui</span>' : ''}</span>
      <small class="petblock">${esc(x.text)}</small>${x.pets ? `<small>${plural(x.pets, 'bichinho de outra conta', 'bichinhos de outras contas')}</small>` : ''}
      ${x.key !== 'rancho' ? `<small>${x.best ? `Defesa: recorde no nível ${nint(x.best)}` : 'Defesa: nenhum nível ainda'}</small>` : ''}</span></span>
    <span class="rowacts">${x.here ? '' : `<button type="button" class="btn ghost small" data-pet-act="ir" data-arg="${x.key}"${p.asleep ? ' disabled' : ''}>Ir</button>`}</span></li>`).join('');
  return `${petEventHtml(p)}${petDefenseHtml(p)}${petTripsHtml(p)}<section class="panel tradegroup petpane"><div class="blockhead"><h3>Lugares</h3></div>
    <p class="kvnote petcommon">${staying} Fora do rancho, ele defende o lugar dos monstrinhos. Ir de um lugar para outro não gasta energia.</p>
    <ul class="slist listrows petplaces">${rows}</ul></section>${petRanchHtml(p)}`;
}
function petRanchHtml(p) {  // os bichinhos das contas que você pode ver, em qualquer lugar
  const r = S.ranch, left = p.battles_left;
  const head = `<div class="blockhead"><h3>Outros bichinhos</h3><span class="kindchip">${left === 1 ? 'resta 1 desafio hoje' : `restam ${left} desafios hoje`}</span></div>`;
  if (!r || r.error) return `<section class="panel tradegroup petpane">${head}<p class="kvnote">${r?.error ? esc(r.error) : 'Carregando…'}</p></section>`;
  if (!r.pets.length) return `<section class="panel tradegroup petpane">${head}<p class="kvnote">Ninguém por aqui ainda. Aparecem os bichinhos de quem você
    segue e dos perfis abertos. <button type="button" class="linkbtn" data-people-find>Encontrar pessoas</button></p></section>`;
  const common = r.pets.every(x => x.fight_block && x.fight_block === r.pets[0].fight_block) ? r.pets[0].fight_block : null;  // o motivo é seu (sem energia, o limite do dia): diz uma vez
  const rows = r.pets.map(x => `<li><a class="runrow petrow" href="${esc(userHref(x.owner, '#/inicio/bichinho'))}">${petImg(x.sprite)}<span class="rinfo">
      <span class="rtitle"><b>${esc(x.name)}</b><span class="kindchip">${esc(x.place_label)}</span></span>
      <small>${petSpans([`de ${petOwner(x.owner)}`, ...petLine(x)])}</small>${!common && x.fight_block ? `<small class="petblock">${esc(x.fight_block)}</small>` : ''}</span></a>
    <span class="rowacts"><button type="button" class="btn ghost small" data-pet-cheer="${x.id}"${x.can_cheer ? '' : ' disabled'}>${x.can_cheer ? 'Carinho' : 'Carinho feito'}</button>
      <button type="button" class="btn ghost small" data-pet-fight="${x.id}"${x.can_fight ? '' : ' disabled'}>Desafiar</button></span></li>`).join('');
  return `<section class="panel tradegroup petpane">${head}${common ? `<p class="kvnote petcommon">${esc(common)}</p>` : ''}
    <ul class="slist listrows petranch">${rows}</ul></section>
    <p class="kvnote petafter">Quem está no mesmo lugar que o seu aparece na cena. O carinho alegra os dois e rende uma moeda, uma vez por dia em cada um. A luta
      acontece onde o desafiado está, e o elemento de cada um pesa: quem desafia e perde sai machucado.</p>`;
}
const petFate = h => h.dead ? `morreu ${h.dead.label}${h.days != null ? `, com ${plural(h.days, 'dia', 'dias')}` : ''}` : `aposentado em ${dayShort(h.retired_at.slice(0, 10))}`;
function petAlbumHtml(d) {  // o álbum das formas raras: as que um bichinho seu já despertou (com quem) e as que faltam, só com o elemento
  const a = d.album;
  if (!a) return '';
  const found = a.filter(x => x.found).length;
  const rows = a.map(x => `<li class="${x.found ? '' : 'later'}"><span class="petoptname"><b>${esc(x.label)}</b>
    <small>${esc(x.found ? `${x.hint}. ${x.text} Despertou com ${x.by}.` : x.hint)}</small></span></li>`).join('');
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Formas raras</h3><span class="kindchip">${nint(found)} de ${nint(a.length)}</span></div>
    <ul class="petshoplist petalbum">${rows}</ul>
    <p class="kvnote">Cada forma rara desperta num adulto com o elemento, a forma do treino e o jeito da criação certos, e dá +10 em todas as forças.
      Ninguém conta a combinação: ela aparece aqui quando um bichinho seu desperta.</p></section>`;
}
function petHallHtml(d) {  // o salão: os que morreram e os que se aposentaram
  if (!d.hall.length) return '';
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Salão</h3><span class="kindchip">${d.hall.length}</span></div>
    <ul class="slist listrows">${d.hall.map(h => `<li><span class="runrow petrow still">${petImg(h.sprite)}<span class="rinfo"><span class="rtitle"><b>${esc(h.name)}</b></span>
      <small>${petSpans([...petLine(h), petFate(h)])}</small></span></span></li>`).join('')}</ul></section>`;
}
function petDiaryHtml(d) {
  const rows = (d.diary || []).map(e => {
    const fight = (e.link || '').match(/luta=(\d+)/), run = /^#\/pipelines\/\d+$/.test(e.link || '');
    const more = fight ? ` <button type="button" class="linkbtn" data-pet-luta="${fight[1]}">Ver a luta</button>` : run ? ` <a class="linkbtn" href="${esc(e.link)}">Ver a pipeline</a>` : '';
    return `<li><span>${esc(e.text)}${more}</span><small title="${esc(dt(e.at))}">${ago(e.at)}</small></li>`;
  }).join('');
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Diário</h3></div>
    ${rows ? `<ul class="petdiary">${rows}</ul>` : '<p class="kvnote">Nada ainda. Aqui ficam as pipelines que ele acompanhou, as viagens, as visitas e as lutas.</p>'}</section>
    ${petHallHtml(d)}
    <p class="petfoot"><button type="button" class="linkbtn" data-pet-rename>Mudar o nome</button><button type="button" class="linkbtn danger" data-pet-retire>Aposentar</button></p>`;
}
// -- o gacha: uma pipeline de abertura ou de cadastro vira um monstrinho. Escolhem-se de 1 a 3 cartas dela: elas decidem
//    qual monstrinho sai (as mesmas cartas dão o mesmo em qualquer conta); as que ficam de fora puxam a raridade e o
//    brilho. A revelação é o ovo balançando, rachando e o clarão na cor da raridade (o canvas é mídia, como a cena)
const PET_STARS = n => '★'.repeat(n);
const PET_RARITY_GLOW = { comum: '#f4f4f4', incomum: '#7cd67c', raro: '#6aaaf0', epico: '#c07af0', lendario: '#f6c64a' };
const petPct = v => v >= .1 ? `${Math.round(v * 100)}%` : v >= .001 ? `${(v * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%` : v > 0 ? 'menos de 0,1%' : '0%';
function petReserveRows(d, own = true) {  // os monstrinhos da reserva: trazer para o rancho ou soltar
  return (d.reserve || []).map(r => `<li><span class="runrow petrow still">${petImg(r.sprite)}<span class="rinfo">
      <span class="rtitle"><b>${esc(r.name)}</b><span class="kindchip">${PET_STARS(r.stars)}</span></span>
      <small>${petSpans([r.rarity_label, r.kind || r.stage_label, petElement(r), ...(r.shiny ? ['Brilhante'] : [])])}</small>
      ${r.cards?.length ? `<small class="petblock">de ${esc(petAnd(r.cards))}</small>` : ''}</span></span>
    <span class="rowacts">${own ? `<button type="button" class="btn ghost small" data-pet-swap="${r.id}">Trazer</button>
      <button type="button" class="linkbtn danger" data-pet-release="${r.id}" data-name="${esc(r.name)}" data-stars="${r.stars}">Soltar</button>` : ''}</span></li>`).join('');
}
function petGachaHtml(d) {  // a aba Reserva: derivar um monstrinho e os que estão guardados
  const pulls = d.pulls || [], reserve = d.reserve || [], full = d.pet && reserve.length >= d.reserve_max;
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Novo monstrinho</h3><span class="kindchip">${plural(pulls.length, 'pipeline', 'pipelines')}</span></div>
      <p class="kvnote petcommon">Cada pipeline de abertura ou de cadastro vira um monstrinho uma vez. O cardline escolhe as cartas mais marcantes dela (de uma a três, conforme o tamanho), e elas decidem o monstrinho: as mesmas cartas dão sempre o mesmo, em qualquer conta.
        As que ficam de fora puxam a raridade: uma carta escaneada sozinha sai comum. A carta que virou monstrinho não volta a ser escolhida.</p>
      <div class="petacts"><button type="button" class="btn" data-pet-derive${pulls.length && !full ? '' : ' disabled'}>Derivar um monstrinho</button></div>
      ${full ? `<p class="kvnote">A reserva está cheia: solte um para derivar outro.</p>` : !pulls.length ? '<p class="kvnote">Nenhuma pipeline para usar agora: faça uma abertura ou um cadastro.</p>' : ''}</section>
    <section class="panel tradegroup petpane"><div class="blockhead"><h3>Reserva</h3><span class="kindchip">${nint(reserve.length)} de ${nint(d.reserve_max)}</span></div>
      ${reserve.length ? `<ul class="slist listrows petreserve">${petReserveRows(d)}</ul>` : '<p class="kvnote">Ninguém na reserva.</p>'}
      <p class="kvnote">Na reserva o tempo não passa: ele não come, não cresce e não envelhece. Só o do rancho vive, defende e treina; trazer um da reserva guarda o atual no lugar dele.</p></section>`;
}
async function petDerive() {  // o diálogo do gacha: a pipeline (o cardline escolhe as cartas dela), o nome e a revelação
  const d = S.pet, G = { run: null, error: '', busy: false, name: '' };
  const chances = r => `${r.odds.filter(o => o.chance > 0).map(o => `${o.label} ${petPct(o.chance)}`).join(' · ')} · Brilhante ${petPct(r.shiny)}`;
  const draw = () => {
    const r = d.pulls.find(x => x.run_id === G.run);
    const body = !r ? `<p class="kvnote">De que pipeline? O cardline escolhe as cartas mais marcantes dela (as que ainda não viraram monstrinho), e as que ficam de fora puxam a raridade.</p>
        <ul class="slist listrows petpulls">${d.pulls.map(x => `<li><button type="button" class="runrow petrow" data-pull="${x.run_id}"><span class="petpullico" aria-hidden="true">#</span>
          <span class="rinfo"><span class="rtitle"><b>Pipeline #${x.run_id}</b></span><small>${petSpans([x.game, x.kind === 'cadastro' ? 'cadastro' : 'abertura', plural(x.cards, 'carta', 'cartas')])}</small>
          <small>${petSpans([`o cardline escolhe ${x.chosen}`, plural(x.pool, 'de fora', 'de fora')])}</small></span></button></li>`).join('')}</ul>`
      : `<p class="kvnote">Pipeline #${r.run_id}: o cardline escolhe ${plural(r.chosen, 'carta', 'cartas')} e ${plural(r.pool, 'fica de fora', 'ficam de fora')}.</p>
        <p class="petodds" role="status">${chances(r)}</p>
        <div class="pethatchrow"><input id="pet-dname" maxlength="${d.name_max}" required autocomplete="off" aria-label="Nome" placeholder="Nome" value="${esc(G.name)}">
          <button type="button" class="btn" data-go${G.busy ? ' disabled' : ''}>Derivar</button></div>
        <p><button type="button" class="linkbtn" data-back>Outra pipeline</button></p>`;
    $('#dlgbody').innerHTML = `<div class="editcard petgacha"><button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Novo monstrinho</h2>${body}<p class="error" role="alert"${G.error ? '' : ' hidden'}>${esc(G.error)}</p></div>`;
  };
  draw();
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  $('#dlgbody').oninput = ev => { if (ev.target.id === 'pet-dname') G.name = ev.target.value; };
  $('#dlgbody').onclick = async ev => {
    const pull = ev.target.closest('[data-pull]');
    if (pull) { G.run = +pull.dataset.pull; G.error = ''; draw(); $('#pet-dname')?.focus(); return; }
    if (ev.target.closest('[data-back]')) { G.run = null; G.error = ''; draw(); return; }
    if (ev.target.closest('[data-go]') && !G.busy) {
      G.name = $('#pet-dname').value; G.busy = true; G.error = ''; draw();
      try { const r = await api('/api/pet', json({ run_id: G.run, name: G.name })); S.pet = r; petReveal(r.result); renderPet(); }
      catch (e) { G.error = e.message; G.busy = false; draw(); }
    }
  };
}
function petReveal(res) {  // a revelação: o ovo balança três vezes, racha e o clarão mostra a raridade; depois, ele
  const glow = PET_RARITY_GLOW[res.rarity] || '#fff';
  $('#dlgbody').innerHTML = `<div class="editcard petgacha petreveal"><button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <h2 id="pet-revtitle">Chocando…</h2>
    <div class="petlcd"><canvas id="pet-reveal" class="petrevealcv" width="64" height="48" role="img" aria-label="O ovo chocando"></canvas></div>
    <p class="petsay" id="pet-revline" role="status"></p>
    <div class="actions" id="pet-revacts"></div></div>`;
  const cv = $('#pet-reveal'), c = cv.getContext('2d'), calm = calmMotion();
  let k = calm ? 60 : 0, timer = null;
  const frame = () => {
    c.clearRect(0, 0, 64, 48);
    if (k < 36) {  // o ovo balança (cada vez mais) e racha
      const shake = k % 12 < 6 ? Math.round(Math.sin(k / 1.5) * (1 + Math.floor(k / 12))) : 0;
      petBlit(c, res.egg.frames[0], res.egg.palette, 20 + shake, 16);
      if (k > 24) for (let i = 0; i < 3; i++) petPx(c, '#1d1f27', 30 + i * 2 - (i % 2), 24 + i * 3, 1, 2);
    } else if (k < 42) {  // o clarão
      c.globalAlpha = 1 - (k - 36) / 6; petPx(c, glow, 0, 0, 64, 48); c.globalAlpha = 1;
    } else {  // ele, com as faíscas da raridade
      const f = res.sprite.frames[k % 16 < 8 ? 'idle' : 'happy'] || res.sprite.frames.idle;
      c.globalAlpha = .35; petDisc(c, glow, 32, 40, 14, 3); c.globalAlpha = 1;
      petBlit(c, f[(k >> 2) % f.length], res.sprite.palette, 20, 14);
      for (let i = 0; i < res.stars + (res.shiny ? 3 : 0); i++) { const a = i / (res.stars + 3) * Math.PI * 2 + k / 8; petPx(c, i < res.stars ? glow : '#ffffff', 32 + Math.cos(a) * 20, 26 + Math.sin(a) * 14); }
    }
    if (k === 42 || (calm && k === 60)) {
      $('#pet-revtitle').textContent = `${res.name}: ${res.rarity_label} ${PET_STARS(res.stars)}`;
      $('#pet-revline').textContent = `${res.shiny ? 'Brilhante! ' : ''}Nasceu de ${petAnd(res.cards)}. Elemento ${res.element_label}. ${res.reserve ? 'Foi para a reserva.' : 'Já está no rancho.'}`;
      $('#pet-revacts').innerHTML = res.reserve ? `<button type="button" class="btn" data-pet-swap="${res.pet}">Trazer para o rancho</button><button type="button" class="btn ghost" data-close>Deixar na reserva</button>`
        : '<button type="button" class="btn" data-close>Ver</button>';
    }
    k++;
  };
  frame();
  if (!calm) timer = setInterval(() => { if (!cv.isConnected || !$('#dlg').open) { clearInterval(timer); return; } frame(); }, 125);
  $('#dlgbody').onclick = async ev => {
    const swap = ev.target.closest('[data-pet-swap]');
    if (!swap) return;
    try { S.pet = await api('/api/pet/swap', json({ pet_id: +swap.dataset.petSwap })); PET.actors = new Map(); PET.def = S.def = null; } catch (e) { notice(e.message); }
    $('#dlg').close(); renderPet();
  };
}
async function petSwap(id) {
  try { S.pet = await api('/api/pet/swap', json({ pet_id: id })); PET.actors = new Map(); PET.def = S.def = null; petTab = 'ficha'; store.set('pettab', petTab); }
  catch (e) { notice(e.message); }
  renderPet();
}
async function petRelease(btn) {
  const name = btn.dataset.name, coins = 5 * +btn.dataset.stars;
  if (!await ask(`Soltar ${name}?`, { text: `${name} vai para o salão e não volta. O bichinho do rancho ganha ${plural(coins, 'moeda', 'moedas')}.`, ok: 'Soltar', danger: true })) return;
  try { S.pet = await api('/api/pet/release', json({ pet_id: +btn.dataset.petRelease })); } catch (e) { notice(e.message); }
  renderPet();
}

function petHatchHtml(d) {  // sem bichinho no rancho: derivar de uma pipeline, trazer da reserva ou, sem nada, o ovo do rancho
  if ((d.pulls || []).length || (d.reserve || []).length) return petGachaHtml(d) + petHallHtml(d);
  PET.disc = null;
  return `<section class="panel tradegroup petpane"><div class="blockhead"><h3>Ovo do rancho</h3></div>
      <p class="kvnote petcommon">Sem pipeline ainda: o ovo do rancho dá um monstrinho comum, sem elemento. Com uma abertura ou um cadastro, você escolhe as cartas e a raridade pode subir.</p></section>
    <form class="panel tradegroup petpane" id="pet-hatch"><div class="blockhead"><h3><label for="pet-name">Nome</label></h3></div>
      <div class="pethatchrow"><input id="pet-name" maxlength="${d.name_max}" required autocomplete="off" value="${esc(d.egg.suggest || '')}">
        <button class="btn">Chocar o ovo</button></div>
      <p class="error" id="pet-error" role="alert" hidden></p></form>
    ${petHallHtml(d)}`;
}
const PET_CARD = `<section class="panel petcard"><div id="pet-head"></div>
  <div class="petscene"><canvas id="pet-scene" width="96" height="${PET_H}" role="img"></canvas><div class="pethud" id="pet-hud"></div>
    <div class="pethud pethudlow"><span class="pethudchip num" id="pet-hud2" role="status"></span></div></div>
  <div id="pet-under"></div></section>`;
function petXpWatch(d) {  // compara a experiência com a última vista: o "+N XP" na cena e o "Nível N!" quando sobe
  const p = d?.mine && d.pet;
  if (!p?.level) return;
  if (PET.xpFor === p.id && p.xp > PET.xpSeen) {
    PET.xpPop = { n: p.xp - PET.xpSeen, t0: PET.tick };
    if (p.level.n > PET.levelSeen) { PET.levelUp = { n: p.level.n, t0: PET.tick }; petBanner(`Nível ${p.level.n}!`); }
  }
  Object.assign(PET, { xpFor: p.id, xpSeen: p.xp, levelSeen: p.level.n });
}
function renderPet() {
  const box = $('#home-bichinho'), d = S.pet;
  petXpWatch(d);
  if (currentView() !== 'resumo' || homeTab !== 'bichinho') return;
  if (!$('#pet-top')) box.innerHTML = '<div id="pet-tip"></div><div id="pet-top"></div><div id="pet-bar"></div><div id="pet-pane"></div>';
  const top = $('#pet-top'), bar = $('#pet-bar'), pane = $('#pet-pane');
  if (!d || d.error) { patch(top, `<p class="empty">${d?.error ? esc(d.error) : 'Carregando…'}</p>`); patch(bar, ''); patch(pane, ''); return; }
  patch($('#pet-tip'), d.mine ? tipGroup(tipCard('inicio-bichinho', 'Bichinho', 'Ele nasce de uma pipeline sua, come, brinca, treina em mini jogos, viaja e encontra os bichinhos dos outros.',
    'Uma rede pequena de neurônios decide o que ele faz, e cada cuidado a molda. Sem comida e sem carinho ele adoece e morre.')) : '');
  PET.stale = true;
  if (!d.pet) {
    PET.actors = new Map(); PET.menu = PET.pick = null;
    patch(bar, '');
    if (!d.mine && !d.hall.length) { patch(top, `<p class="empty">@${esc(S.viewAs?.handle)} ainda não tem um bichinho.</p>`); patch(pane, ''); return; }
    const gone = d.hall[0]?.dead ? d.hall[0] : null;
    patch(top, PET_CARD);
    patch($('#pet-head'), `<div class="pethead"><div class="petname"><b>${d.mine ? 'Choque um ovo' : 'Sem bichinho agora'}</b>
      <small>${d.mine ? 'O bichinho nasce de uma pipeline sua.' : `@${esc(S.viewAs?.handle)} ainda não chocou o próximo ovo.`}</small></div></div>`);
    patch($('#pet-hud'), petHudHtml(d));
    patch($('#pet-under'), `<p class="petsay">${gone ? `${esc(gone.name)} ${petFate(gone)}. ${d.mine ? 'O próximo ovo herda um décimo das forças dele.' : ''}`
      : 'As cores das cartas dão o primeiro elemento dele, e o booster inteiro, as forças do começo.'}</p>`);
    $('#pet-scene').setAttribute('aria-label', gone ? `O rancho, com a lembrança de ${gone.name}` : 'O ovo escolhido, no rancho');
    if (d.mine) { if (patch(pane, petHatchHtml(d)) && PET.name != null) $('#pet-name').value = PET.name; }  // o nome que a pessoa já digitou fica
    else patch(pane, petHallHtml(d));
    petAnimate();
    return;
  }
  const p = d.pet;
  if (PET.pick && !p.scene.others.some(o => o.id === PET.pick)) PET.pick = null;
  patch(top, PET_CARD);
  patch($('#pet-head'), petHeadHtml(d));
  patch($('#pet-hud'), petHudHtml(d));
  patch($('#pet-under'), petUnderHtml(d));
  $('#pet-scene').setAttribute('aria-label', `${p.scene.label}: ${p.mood.text}${p.scene.others.length ? ` Com ${petAnd(p.scene.others.map(o => o.name))}.` : ''}`);
  patch(bar, d.mine ? `<div class="toolbar feedbar"><div class="seg" role="group" aria-label="O que ver do bichinho">${
    Object.entries(PET_TABS).map(([k, t]) => `<button type="button" data-pettab="${k}" aria-pressed="false">${t}</button>`).join('')}</div></div>` : '');
  bar.querySelectorAll('[data-pettab]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.pettab === petTab)));  // fora do patch, para a lente deslizar
  patch(pane, !d.mine ? petSheetHtml(d) + petHallHtml(d)
    : petTab === 'treino' ? petTrainHtml(p) : petTab === 'lugares' ? petPlacesHtml(p) : petTab === 'reserva' ? petGachaHtml(d) + petAlbumHtml(d) + petHallHtml(d)
    : petTab === 'diario' ? petDiaryHtml(d) : petSheetHtml(d));
  pane.querySelectorAll('[data-pet-solo]').forEach(b => b.setAttribute('aria-pressed', String(!!+b.dataset.petSolo === PET.solo)));
  petAnimate();
}

function petSay(r) {  // a resposta dele vira a frase, a pose e o efeito da cena por uns segundos
  Object.assign(PET, { at: Date.now(), say: r.text, sayAt: Date.now(), pose: r.pose, until: Date.now() + 3200, fx: r.fx ? { ...r.fx, t0: PET.tick } : null });
  if (r.brain) Object.assign(PET, { brain: r.brain, did: r.did });
}
async function petAct(action, arg, btn) {  // um cuidado: comer, carinho, bronca, brincar, dormir, acordar, viajar
  if (PET.busy) return;
  PET.busy = true;
  if (btn) btn.disabled = true;
  try {
    const d = await api('/api/pet/act', json({ action, arg: arg || null }));
    S.pet = d;
    petSay(d.result);
    PET.menu = null;
    if (action === 'ir') { PET.actors = new Map(); PET.pick = null; PET.enter = -1; PET.def = S.def = null; PET.defAt = 0; if (petTab === 'lugares') loadRanch(); loadDefense(); }
  } catch (e) { Object.assign(PET, { say: e.message, sayAt: Date.now() }); }  // "está de barriga cheia": é ele respondendo
  PET.busy = false;
  if (btn?.isConnected) btn.disabled = false;
  renderPet();
  if (action === 'ir') $('#pet-top').scrollIntoView({ block: 'nearest', behavior: calmMotion() ? 'auto' : 'smooth' });  // a cena do lugar novo fica à vista
}
async function petTrain(stat, btn) {  // ele decide se obedece; obedecendo, abre o mini jogo dessa força (ou treina sozinho)
  if (PET.busy) return;
  PET.busy = true;
  btn.disabled = true;
  let game = null;
  try {
    const d = await api('/api/pet/train', json({ stat, solo: PET.solo }));
    S.pet = d;
    petSay(d.result);
    game = d.result.game;
  } catch (e) { Object.assign(PET, { say: e.message, sayAt: Date.now() }); }
  PET.busy = false;
  if (btn.isConnected) btn.disabled = false;
  renderPet();
  if (game) petGame(game); else $('#pet-top').scrollIntoView({ block: 'nearest', behavior: calmMotion() ? 'auto' : 'smooth' });
}
async function petCheer(id, btn) {
  btn.disabled = true;
  try { await api(`/api/pet/${id}/cheer`, { method: 'POST' }); btn.textContent = 'Carinho feito'; }
  catch (e) { notice(e.message); }
  if (S.pet?.mine) { loadPet(true); loadRanch(); } else loadPet();
}
async function petFight(id, btn) {
  btn.disabled = true;
  let fight;
  try { fight = await api(`/api/pet/${id}/battle`, { method: 'POST' }); }
  catch (e) { notice(e.message); btn.disabled = false; return; }
  openFight(fight.id, fight);
  if (S.pet?.mine) { loadPet(true); loadRanch(); } else loadPet();
}
async function petHatch() {
  const err = $('#pet-error'), btn = $('#pet-hatch .btn');
  btn.disabled = true;
  try {
    S.pet = await api('/api/pet', json({ name: $('#pet-name').value, run_id: null }));
    Object.assign(PET, { name: null, disc: undefined, say: `${S.pet.pet.name} saiu do ovo!`, sayAt: Date.now(), pose: 'happy', until: Date.now() + 4000 });
    petTab = 'ficha';
  } catch (e) { err.textContent = e.message; err.hidden = false; btn.disabled = false; return; }
  renderPet();
}
const PET_TRAIL_FX = {  // o rastro comprado: um desenho que fica para trás e some (n é a idade, de 0 a 14)
  estrelas(c, x, y, n) { petGlyph(c, PET_GLYPHS.plus, x - 1, y - 1 - (n >> 2), n < 8 ? '#fff6c0' : '#d8c070'); },
  coracoes(c, x, y, n) { const k = n < 9 ? '#ff6f91' : '#c04060'; petPx(c, k, x - 1, y - 1 - (n >> 2)); petPx(c, k, x + 1, y - 1 - (n >> 2)); petPx(c, k, x - 1, y - (n >> 2), 3, 1); petPx(c, k, x, y + 1 - (n >> 2)); },
  bolhas(c, x, y, n) { const yy = y - (n >> 1), k = '#bfe6ff'; petPx(c, k, x, yy - 1); petPx(c, k, x - 1, yy); petPx(c, k, x + 1, yy); petPx(c, k, x, yy + 1); petPx(c, '#ffffff', x - 1, yy - 1); },
  folhas(c, x, y, n) { petPx(c, n % 4 < 2 ? '#4ab05a' : '#a0e090', x + ((n >> 2) % 2), y + (n >> 2), 2, 1); },
  fagulhas(c, x, y, n) { if ((n + x) % 3) petPx(c, n < 7 ? '#ffd27a' : '#e0563a', x, y - (n >> 1)); },
  notas(c, x, y, n) { petGlyph(c, PET_GLYPHS.note, x - 2, y - 4 - (n >> 2), n < 9 ? '#8a7af0' : '#5a4ab0'); },
  arco_iris(c, x, y, n) { ['#e0344d', '#f08a2c', '#f2c14e', '#4ab05a', '#3a8ee6', '#8a50c0'].forEach((k, i) => petPx(c, k, x, y - 5 + i)); },
  pegadas(c, x, y, n) { if (n < 12) { petPx(c, '#3a2e24', x - 2, y + 2 - (n % 2), 2, 1); petPx(c, '#3a2e24', x + 1, y + 1 + (n % 2), 2, 1); } },
};
function petTrail(c, a, x, y, t) {  // o rastro: um ponto a cada dois quadros andando (um de vez em quando parado), por catorze quadros
  const fx = PET_TRAIL_FX[a.sprite.trail];
  if (!fx || calmMotion()) return;
  a.trailPts = (a.trailPts || []).filter(q => t - q.t0 < 14);
  if (a.moving ? t % 2 === 0 : t % 24 === 0) a.trailPts.push({ x: x + 12 + (a.flip ? 7 : -7), y: y + 20, t0: t });
  for (const q of a.trailPts) { c.globalAlpha = Math.max(.25, 1 - (t - q.t0) / 14); fx(c, q.x, q.y, t - q.t0); }
  c.globalAlpha = 1;
}
const PET_TRAIL_ICON = { estrelas: ['plus', '#d8b830'], coracoes: ['heart', '#e0344d'], bolhas: ['drop', '#3a8ee6'], folhas: ['note', '#2e7a3a'],
  fagulhas: ['star', '#e0563a'], notas: ['note', '#5a4ab0'], arco_iris: ['star', '#8a50c0'], pegadas: ['dots', '#5a4220'] };
function petShop() {  // a loja: as moedas (das pipelines, dos treinos, das lutas e das visitas) viram comida, remédio e o visual
  let looks = null, error = '';
  const lookRow = x => {
    const ico = PET_TRAIL_ICON[x.key] || ['star', 'currentColor'];
    const pic = x.kind === 'rastro' ? `<span class="petlookico" style="color:${ico[1]}">${petIcon(null, PET_GLYPHS[ico[0]])}</span>` : petImg(x.sprite);
    const act = x.worn ? `<button type="button" class="btn ghost small" data-look="tirar:${x.kind}">Tirar</button>`
      : x.owned ? `<button type="button" class="btn ghost small" data-look="usar:${x.key}">Usar</button>`
      : x.price ? `<button type="button" class="btn ghost small" data-look="comprar:${x.key}"${looks.coins < x.price ? ' disabled' : ''}>${plural(x.price, 'moeda', 'moedas')}</button>`
      : '<small class="muted">não se vende</small>';
    return `<li>${pic}<span class="petoptname"><b>${esc(x.label)}</b><small>${x.worn ? 'em uso' : x.owned ? 'é seu' : x.price ? x.kind_label : 'vem das expedições e dos chefões'}</small></span>${act}</li>`;
  };
  const draw = () => {
    const p = S.pet.pet, groups = looks ? ['tinta', 'chapeu', 'rastro'].map(k => [k, looks.looks.filter(x => x.kind === k)]) : [];
    $('#dlgbody').innerHTML = `<div class="editcard petshop">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Loja</h2>
      <p class="kvnote">Você tem <b class="num">${plural(p.coins, 'moeda', 'moedas')}</b>. Elas vêm das pipelines, dos treinos completos, das lutas e do carinho nos bichinhos dos outros. Não valem dinheiro.</p>
      <ul class="petshoplist">${p.items.filter(x => x.price > 0).map(x => `<li>${petFoodImg(x.key)}<span class="petoptname"><b>${esc(x.label)}</b><small>${esc(x.text)}</small>
        <small>${petSpans([`tem ${nint(x.n)}`, ...(x.taste ? [`ele ${x.taste}`] : [])])}</small></span>
        <button type="button" class="btn ghost small" data-buy="${x.key}"${p.coins < x.price ? ' disabled' : ''}>${plural(x.price, 'moeda', 'moedas')}</button></li>`).join('')}</ul>
      <h3 class="petshophead">Estilo</h3>
      <p class="kvnote">A tinta muda a cor do corpo, o chapéu fica na cabeça (o elmo, quando ele usa, fica no lugar) e o rastro aparece quando ele anda. O que você compra fica na conta, para os próximos também. Não muda as forças.</p>
      ${looks ? groups.map(([k, list]) => `${kvHead({ tinta: 'Tintas', chapeu: 'Chapéus', rastro: 'Rastros' }[k])}<ul class="petshoplist petlooks">${list.map(lookRow).join('')}</ul>`).join('')
        : '<p class="kvnote">Carregando…</p>'}
      <p class="error" role="alert"${error ? '' : ' hidden'}>${esc(error)}</p></div>`;
  };
  const load = async () => { try { looks = await api('/api/pet/looks'); } catch (e) { error = e.message; } draw(); };
  draw();
  load();
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  $('#dlgbody').onclick = async ev => {
    const buy = ev.target.closest('[data-buy]'), look = ev.target.closest('[data-look]'), btn = buy || look;
    if (!btn || btn.disabled) return;
    btn.disabled = true;
    const keep = $('#dlg').scrollTop;
    try {
      S.pet = await api('/api/pet/act', json(buy ? { action: 'comprar', arg: buy.dataset.buy } : { action: 'estilo', arg: look.dataset.look }));
      petSay(S.pet.result); error = '';
      if (look) looks = await api('/api/pet/looks');
    } catch (e) { error = e.message; }
    draw();
    $('#dlg').scrollTop = keep;
    renderPet();
  };
}
function petRename() {
  $('#dlgbody').innerHTML = `<form class="editcard" id="pet-form">
    <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <h2>Mudar o nome</h2>
    <div class="kv formrows">${setRow('<label for="pet-newname">Nome</label>', `<input id="pet-newname" class="grow" maxlength="${S.pet.name_max}" required autocomplete="off" value="${esc(S.pet.pet.name)}">`)}</div>
    <div class="actions"><button class="btn">Salvar</button></div>
    <p class="error" id="pet-form-error" role="alert" hidden></p></form>`;
  $('#dlg').className = 'dlg narrow';
  $('#dlgbody').onclick = null;
  if (!$('#dlg').open) $('#dlg').showModal();
  $('#pet-form').onsubmit = async ev => {
    ev.preventDefault();
    try { S.pet = await api('/api/pet', json({ name: $('#pet-newname').value }, 'PATCH')); PET.say = null; $('#dlg').close(); renderPet(); }
    catch (e) { const el = $('#pet-form-error'); el.textContent = e.message; el.hidden = false; }
  };
}
async function petRetire() {
  const name = S.pet.pet.name;
  if (!await ask(`Aposentar ${name}?`, { text: `${name} vai para o salão e não volta. O próximo bichinho herda um décimo das forças dele.`, ok: 'Aposentar', danger: true })) return;
  try { S.pet = await api('/api/pet/retire', { method: 'POST' }); Object.assign(PET, { say: null, brain: null, did: null, disc: undefined, name: null }); renderPet(); }
  catch (e) { notice(e.message); }
}

// ---- os mini jogos do treino: um por força. `ease` (0 a 1) cresce com o que ele já treinou e afrouxa o jogo ----
// Cada jogo devolve tap/key (um toque), step (o tempo andando), draw, done e score (0 a 1). Quem não pode jogar treina
// no modo "sozinho", que não abre jogo nenhum.
const PET_GW = 88, PET_GH = 60;
const petPips = (c, ink, n, state, x = 2, y = 55) => {  // as tentativas: cheia (deu certo), miolo vazio (errou) ou apagada (falta)
  for (let i = 0; i < n; i++) {
    const s = state(i);
    c.globalAlpha = s == null ? .3 : 1; petPx(c, ink, x + i * 5, y, 4, 4); c.globalAlpha = 1;
    if (s === false) petPx(c, petLcd(), x + i * 5 + 1, y + 1, 2, 2);
  }
};
const PET_GAMES = {
  quebra(g) {  // força: três golpes, cada um com a marca dentro da faixa clara
    const speed = 62 - 26 * g.ease, zw = 10 + 14 * g.ease, zone = () => zw / 2 + g.rnd() * (68 - zw), hits = [];
    let m = 0, dir = 1, zc = zone(), idle = 0, flash = 0;
    return {
      tap() { if (hits.length >= 3) return; hits.push(Math.abs(m - zc) <= zw / 2); idle = 0; flash = .3; zc = zone(); },
      step(dt) {
        m += dir * speed * dt; idle += dt; flash = Math.max(0, flash - dt);
        if (m > 68) { m = 68; dir = -1; } else if (m < 0) { m = 0; dir = 1; }
      },
      done: () => (hits.length >= 3 && !flash) || idle > 7,
      score: () => hits.filter(Boolean).length / 3,
      draw(c, ink) {
        g.pet(c, flash ? 'attack' : 'idle', 12 + (flash ? 5 : 0), 19);
        petDisc(c, ink, 56, 27, 10, 8);  // a pedra, que racha a cada golpe certo
        hits.filter(Boolean).forEach((_, i) => { petPx(c, g.lcd, 51 + i * 5, 20 + i, 1, 6); petPx(c, g.lcd, 52 + i * 5, 25 + i, 1, 6); });
        c.globalAlpha = .4; petPx(c, ink, 10, 44, 68, 7); c.globalAlpha = 1;
        if (hits.length < 3) { petPx(c, g.lcd, 10 + zc - zw / 2, 44, Math.round(zw), 7); petPx(c, ink, 9 + m, 42, 2, 11); }
        petPips(c, ink, 3, i => hits[i], 37);
      },
    };
  },
  corrida(g) {  // velocidade: cada toque é um passo, e o relógio corre
    const stride = (2.2 + 1.6 * g.ease) * 58 / 64, T = 6, D = 58;  // D: até a bandeira (o bichinho tem 24 pixels)
    let x = 0, left = T, taps = 0;
    return {
      tap() { if (x < D && left > 0) { x = Math.min(D, x + stride); taps++; } },
      step(dt) { left -= dt; },
      done: () => x >= D || left <= 0,
      score: () => x >= D ? 1 : x / D * .9,
      draw(c, ink) {
        g.clock(c, ink, left / T);
        petPx(c, ink, 2, 47, 84, 1);
        for (let i = 0; i < 80; i += 8) petPx(c, ink, 4 + i, 50, 3, 1);
        petPx(c, ink, 84, 22, 1, 25); petPx(c, ink, 76, 22, 8, 6);  // a bandeira da chegada
        petPx(c, g.lcd, 78, 22, 2, 2); petPx(c, g.lcd, 82, 22, 2, 2); petPx(c, g.lcd, 76, 24, 2, 2); petPx(c, g.lcd, 80, 24, 2, 2); petPx(c, g.lcd, 78, 26, 2, 2); petPx(c, g.lcd, 82, 26, 2, 2);
        const f = g.sprite.frames[x >= D ? 'happy' : 'walk'] || g.sprite.frames.idle;
        petBlit(c, f[taps % f.length], g.sprite.palette, 2 + Math.round(x), 24);
      },
    };
  },
  pega(g) {  // destreza: ele anda para o lado que você segura; a fruta precisa cair em cima dele
    const fall = 34 - 12 * g.ease, reach = 7 + 3 * g.ease, N = 8, fruits = [];
    let px = 36, next = .5, lastX = 44;
    return {
      step(dt) {
        px = Math.min(64, Math.max(0, px + g.side * 52 * dt));
        next -= dt;
        if (fruits.length < N && next <= 0) { lastX = Math.min(80, Math.max(8, lastX + (g.rnd() * 2 - 1) * 44)); fruits.push({ x: Math.round(lastX), y: 0 }); next = 1.05; }
        for (const f of fruits) {
          if (f.hit != null) continue;
          f.y += fall * dt;
          if (f.y >= 33) f.hit = Math.abs(f.x - (px + 12)) <= reach;
        }
      },
      done: () => fruits.length >= N && fruits.every(f => f.hit != null),
      score: () => fruits.filter(f => f.hit).length / N,
      draw(c, ink) {
        petPx(c, ink, 0, 53, 88, 1);
        for (const f of fruits) if (f.hit == null) { petDisc(c, ink, f.x, f.y + 4, 2); petPx(c, ink, f.x, f.y, 1, 2); petPx(c, g.lcd, f.x - 1, f.y + 3); }
        g.pet(c, g.side ? 'walk' : 'idle', Math.round(px), 30, g.side < 0);
        petPips(c, ink, N, i => fruits[i]?.hit, 24);
      },
    };
  },
  memoria(g) {  // inteligência: a sequência acende e você repete (toque no quadro, ou as teclas 1 a 4)
    const len = g.ease < 1 / 3 ? 5 : g.ease < 2 / 3 ? 4 : 3, show = .55 + .25 * g.ease, beat = show + .2;
    const seq = Array.from({ length: len }, () => Math.floor(g.rnd() * 4)), pad = i => [35 + (i % 2) * 26, 3 + (i >> 1) * 25];
    let t = -.5, at = 0, wrong = false, lit = -1, glow = 0, end = 0;
    const press = i => {
      if (t < len * beat || wrong || at >= len) return;  // enquanto a sequência acende, o toque não conta
      lit = i; glow = .25;
      if (seq[at] === i) at++; else wrong = true;
    };
    return {
      tap(x, y) { for (let i = 0; i < 4; i++) { const [px, py] = pad(i); if (x >= px && x < px + 24 && y >= py && y < py + 23) press(i); } },
      key: n => press(n - 1),
      step(dt) { t += dt; glow = Math.max(0, glow - dt); if (wrong || at >= len) end += dt; },
      done: () => end > .6,
      score: () => at / len,
      draw(c, ink) {
        const showing = t >= 0 && t < len * beat, k = Math.floor(t / beat), on = showing ? (t - k * beat < show ? seq[k] : -1) : glow ? lit : -1;
        for (let i = 0; i < 4; i++) {
          const [px, py] = pad(i);
          petPx(c, ink, px, py, 24, 23);
          if (i !== on) petPx(c, g.lcd, px + 1, py + 1, 22, 21);
          for (let d = 0; d <= i; d++) petPx(c, i === on ? g.lcd : ink, px + 3 + d * 4, py + 18, 2, 2);  // de um a quatro pontos: a tecla de cada quadro
        }
        g.pet(c, wrong ? 'sad' : at >= len ? 'happy' : showing || t < 0 ? 'watch' : 'idle', 8, 10);
        petPips(c, ink, len, i => i < at ? true : wrong && i === at ? false : null, 17 - len * 2.5, 40);
      },
    };
  },
  escudo(g) {  // defesa: a pedra vem de um lado, e o escudo precisa estar lá quando ela chega
    const fly = .7 + .55 * g.ease, N = 6, got = [];
    let t = -.6, from = g.rnd() < .5 ? -1 : 1, shield = 0, hurt = 0;
    return {
      tap() { if (g.side && got.length < N) shield = g.side; },
      step(dt) {
        hurt = Math.max(0, hurt - dt);
        if (got.length >= N) return;
        t += dt;
        if (t < fly) return;
        got.push(shield === from);
        if (shield !== from) hurt = .35;
        t = -.45; shield = 0; from = g.rnd() < .5 ? -1 : 1;
      },
      done: () => got.length >= N && !hurt,
      score: () => got.filter(Boolean).length / N,
      draw(c, ink) {
        petPx(c, ink, 0, 47, 88, 1);
        g.pet(c, hurt ? 'hurt' : shield ? 'guard' : 'idle', 32, 24, shield < 0);
        if (shield) { petPx(c, ink, shield < 0 ? 28 : 58, 25, 2, 21); petPx(c, ink, shield < 0 ? 27 : 60, 29, 1, 13); }
        if (got.length < N && t >= 0) { const k = t / fly; petDisc(c, ink, from < 0 ? 3 + k * 22 : 85 - k * 22, 36 - Math.sin(k * Math.PI) * 7, 3); }
        petPips(c, ink, N, i => got[i], 29);
      },
    };
  },
  folego(g) {  // vida: segurar faz a bolha subir, soltar faz descer; conta o tempo dentro da faixa clara
    const band = 14 + 12 * g.ease, phase = g.rnd() * 6.28, T = 8, mid = t => 31 + 14 * Math.sin(t * (1.3 - .5 * g.ease) + phase);
    let y = mid(0), vy = 0, t = 0, inside = 0;
    return {
      step(dt) {
        t += dt;
        vy = Math.max(-42, Math.min(42, vy + (g.hold ? -110 : 80) * dt));
        y += vy * dt;
        if (y < 9) { y = 9; vy = 0; } else if (y > 54) { y = 54; vy = 0; }
        if (Math.abs(y - mid(t)) <= band / 2) inside += dt;
      },
      done: () => t >= T,
      score: () => Math.min(1, inside / T),
      draw(c, ink) {
        g.clock(c, ink, 1 - t / T);
        petPx(c, ink, 49, 5, 20, 53); petPx(c, g.lcd, 50, 6, 18, 51);
        c.globalAlpha = .4; petPx(c, ink, 50, 6, 18, 51); c.globalAlpha = 1;
        const top = Math.max(6, Math.round(mid(t) - band / 2)), bottom = Math.min(57, Math.round(mid(t) + band / 2));
        petPx(c, g.lcd, 50, top, 18, bottom - top);
        petDisc(c, ink, 59, y, 3); petPx(c, g.lcd, 58, y - 1);
        g.pet(c, g.hold ? 'attack' : 'idle', 16, 26);
      },
    };
  },
};
function petGame(game) {  // o diálogo do mini jogo: começa no botão, e o resultado vai para o servidor uma vez só
  const p = S.pet.pet;
  $('#dlgbody').innerHTML = `<div class="editcard petgame">
    <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <h2>${esc(game.label)}</h2>
    <p class="kvnote">${esc(game.how)}</p>
    <div class="petlcd"><canvas id="pet-game" class="petgamecv" width="${PET_GW}" height="${PET_GH}" tabindex="0" role="img" aria-label="O mini jogo ${esc(game.label)}, o treino de ${esc(game.stat_label.toLowerCase())} de ${esc(p.name)}"></canvas></div>
    <p class="petsay" id="pet-gameline" role="status">Treino de ${esc(game.stat_label.toLowerCase())}. ${game.ease >= .5 ? 'Ele já treinou bastante: está mais fácil.' : 'Quanto mais ele treina, mais fácil fica.'}</p>
    <div class="actions" id="pet-gameacts"><button type="button" class="btn" id="pet-gamego">Começar</button></div></div>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  const cv = $('#pet-game'), c = cv.getContext('2d'), line = $('#pet-gameline'), acts = $('#pet-gameacts');
  const box = cv.parentElement.clientWidth - 16, zoom = Math.max(2, Math.min(4, Math.floor(box / PET_GW)));  // um número inteiro de vezes, como a cena
  cv.style.width = `${PET_GW * zoom}px`; cv.style.height = `${PET_GH * zoom}px`;
  const g = { ease: game.ease, rnd: petRng(game.seed), hold: false, side: 0, sprite: p.sprite, lcd: petLcd(), t: 0, pose: null };
  g.pet = (ctx, pose, x, y, flip = false) => { const f = g.sprite.frames[g.pose || pose] || g.sprite.frames.idle; petBlit(ctx, f[Math.floor(g.t * 4) % f.length], g.sprite.palette, x, y, flip); };
  g.clock = (ctx, ink, frac) => petPx(ctx, ink, 2, 1, Math.round(84 * Math.max(0, Math.min(1, frac))), 2);
  const G = PET_GAMES[game.key](g);
  const paint = () => { c.clearRect(0, 0, PET_GW, PET_GH); G.draw(c, petInk()); };
  let state = 'ready', last = 0, raf = 0;
  const finish = async () => {
    if (state === 'sent') return;
    state = 'sent';
    cancelAnimationFrame(raf);
    acts.innerHTML = '';
    let r;
    try { S.pet = await api('/api/pet/train/finish', json({ token: game.token, score: Math.round(G.score() * 100) / 100 })); r = S.pet.result; petSay(r); }
    catch (e) { r = { text: e.message }; }
    renderPet();
    if (!cv.isConnected || !$('#dlg').open) return;  // fechou no meio: o que ele fez até ali já foi
    line.textContent = r.text;
    g.pose = r.pose === 'happy' || r.pose === 'sad' ? r.pose : null;
    paint();
    acts.innerHTML = `${r.gain && !S.pet.pet.asleep ? '<button type="button" class="btn" data-praise>Elogiar</button>' : ''}<button type="button" class="btn ghost" data-close>Fechar</button>`;
  };
  const frame = ts => {
    if (state !== 'play' || !cv.isConnected) return;
    const dt = Math.min(.05, last ? (ts - last) / 1000 : 0);
    last = ts; g.t += dt;
    G.step(dt);
    paint();
    if (G.done()) finish(); else raf = requestAnimationFrame(frame);
  };
  const tap = (x, y) => { if (state === 'play') G.tap?.(x, y); };
  const release = () => { g.hold = false; g.side = 0; };
  cv.onpointerdown = ev => {
    ev.preventDefault();
    if (state !== 'play') return;
    const r = cv.getBoundingClientRect(), x = (ev.clientX - r.left) / r.width * PET_GW, y = (ev.clientY - r.top) / r.height * PET_GH;
    g.hold = true; g.side = x < PET_GW / 2 ? -1 : 1;
    try { cv.setPointerCapture(ev.pointerId); } catch {}  // o dedo que escorrega para fora continua valendo
    tap(x, y);
  };
  cv.onpointerup = cv.onpointercancel = release;
  cv.oncontextmenu = ev => ev.preventDefault();  // segurar o dedo não abre o menu
  cv.onkeydown = ev => {  // o teclado: espaço é o toque (e o segurar), as setas são os lados, 1 a 4 são os quadros da memória
    const side = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
    if (state !== 'play' || !(side || [' ', 'Enter', '1', '2', '3', '4'].includes(ev.key))) return;
    ev.preventDefault();
    if (ev.repeat) return;
    if (side) { g.side = side; tap(side < 0 ? 22 : 66, 30); }
    else if (ev.key >= '1' && ev.key <= '4') { if (state === 'play') G.key?.(+ev.key); }
    else { g.hold = true; tap(44, 30); }
  };
  cv.onkeyup = ev => { if (ev.key === ' ' || ev.key === 'Enter') g.hold = false; else if (ev.key.startsWith('Arrow')) g.side = 0; };
  $('#dlgbody').onclick = async ev => {
    if (ev.target.closest('#pet-gamego')) {
      state = 'play'; acts.innerHTML = ''; line.textContent = 'Valendo!';
      cv.focus({ preventScroll: true });
      raf = requestAnimationFrame(frame);
    } else if (ev.target.closest('[data-praise]')) {
      $('#dlg').close();
      petAct('carinho', 'elogio');
    }
  };
  $('#dlg').addEventListener('close', () => { if (state !== 'sent') finish(); }, { once: true });  // desistir conta o que ele fez até ali
  paint();
}

// ---- a luta: a reprise, jogada a jogada, no chão do lugar onde ela aconteceu ----
const PET_MOVES = { ataca: 'atacou', especial: 'soltou o golpe especial', defende: 'se defendeu', hesita: 'hesitou' };
async function openFight(id, data = null) {
  let f = data;
  try { f = f || await api(`/api/pet/battles/${id}`); } catch (e) { notice(e.message); return; }
  const AW = 72, AH = 32, sides = ['a', 'b'], scene = PET_SCENES[f.place];
  const edge = f.a.power && f.b.power && Math.abs(f.a.power - f.b.power) > .01 ? (f.a.power > f.b.power ? 'a' : 'b') : null;  // quem o elemento e o lugar ajudam (as lutas antigas não guardam)
  const where = [f.place_label ? `Em ${f.place_label}.` : '', edge ? `O elemento favorece ${f[edge].name}.` : f.place_label ? 'Nenhum elemento leva vantagem.' : ''].filter(Boolean).join(' ');
  $('#dlgbody').innerHTML = `<div class="editcard petfight">
    <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <h2>${esc(f.a.name)} × ${esc(f.b.name)}</h2>
    <div class="pethps">${sides.map(k => `<div class="pethp" data-side="${k}"><span><b>${esc(f[k].name)}</b><small class="num"></small></span>
      <span class="petstatbar"><i></i></span><small class="muted">${esc([petElement(f[k]), ...(f[k].owner ? [`de ${petOwner(f[k].owner)}`] : [])].join(' · '))}</small></div>`).join('')}</div>
    <div class="petlcd"${scene ? ` style="background:${scene.ground[0]}"` : ''}><canvas id="pet-arena" class="petarena" width="${AW}" height="${AH}" role="img" aria-label="A luta entre ${esc(f.a.name)} e ${esc(f.b.name)}"></canvas></div>
    <p class="petsay" id="pet-fightline" role="status"></p>
    ${where ? `<p class="kvnote petwhere">${esc(where)}</p>` : ''}
    <div class="actions"><button type="button" class="btn ghost" id="pet-fightskip">Pular</button></div></div>`;
  $('#dlg').className = 'dlg narrow';
  $('#dlgbody').onclick = null;
  if (!$('#dlg').open) $('#dlg').showModal();
  const cv = $('#pet-arena'), ctx = cv.getContext('2d'), n = f.turns.length;
  let step = -1, timer = null, t0 = 0, raf = 0;
  const draw = (prog = 1) => {  // `step`: -1 antes da primeira jogada, n depois da última; `prog`, o andamento da jogada (o poder anima)
    const turn = f.turns[Math.min(step, n - 1)], over = step >= n, rnd = petRng(f.id || 1);
    const hp = step < 0 ? [f.a.hp, f.b.hp] : turn.hp, guard = { a: false, b: false };
    for (const t of f.turns.slice(0, Math.max(0, Math.min(step, n - 1) + 1))) guard[t.who] = t.move === 'defende';  // a guarda vale até a próxima vez dele
    let power = null;
    ctx.clearRect(0, 0, AW, AH);
    if (scene) for (let i = 0; i < 80; i++) petPx(ctx, scene.ground[1 + i % 2], Math.floor(rnd() * AW), Math.floor(rnd() * AH), i % 5 ? 1 : 2, 1);
    else for (let x = 2; x < AW - 1; x += 2) petPx(ctx, petInk(), x, 30);
    sides.forEach((k, i) => {
      const me = f[k], foe = k === 'a' ? 'b' : 'a', acting = !over && turn?.who === k, hit = !over && turn?.who === foe && turn.hit;
      const pose = over ? (f.winner === k ? 'happy' : 'sad') : acting ? (turn.move === 'defende' ? 'guard' : turn.move === 'hesita' ? 'idle' : 'attack') : hit ? 'hurt' : guard[k] ? 'guard' : 'idle';
      const frames = me.sprite.frames[pose] || me.sprite.frames.idle, lunge = acting && pose === 'attack' ? 5 : 0, x = i ? 42 - lunge : 6 + lunge;
      if (scene) { ctx.globalAlpha = .22; petDisc(ctx, '#000', x + 12, 29, 7, 1); ctx.globalAlpha = 1; }
      petBlit(ctx, frames[0], me.sprite.palette, x, 7, i === 1);
      if (acting && turn.move === 'especial' && prog < 1 && !calmMotion()) power = [me.element, i ? 18 : 54, i ? 54 : 18];  // cai em cima do outro
      const el = document.querySelector(`.pethp[data-side="${k}"]`);
      el.querySelector('small').textContent = `${hp[i]}/${me.hp}`;
      el.querySelector('i').style.width = `${hp[i] / me.hp * 100}%`;
    });
    if (power) petPowerFx(power[0])(ctx, power[1], 29, prog, Math.floor(prog * 10), .6, [power[2], 12], []);  // o poder, por cima dos dois
    const who = turn && f[turn.who].name, blow = turn && ['ataca', 'especial'].includes(turn.move);
    const helped = blow && turn.hit ? (turn.edge > 0 ? ' O elemento ajudou.' : turn.edge < 0 ? ' O elemento atrapalhou.' : '') : '';
    const did = turn?.move === 'especial' && f[turn.who].power_label ? `soltou o poder ${f[turn.who].power_label}` : turn && PET_MOVES[turn.move];
    $('#pet-fightline').textContent = over ? `${f[f.winner].name} venceu${f.winner === f.mine ? '!' : '.'}` : step < 0 ? 'Começou!'
      : `${who} ${did}${blow ? (turn.hit ? `: −${turn.dmg}.` : ' e errou.') : '.'}${helped}`;
    $('#pet-fightskip').textContent = over ? 'Ver de novo' : 'Pular';
  };
  const stop = () => { clearInterval(timer); timer = null; cancelAnimationFrame(raf); };
  const animate = () => {  // a jogada de agora, quadro a quadro, até o fim dela
    const prog = Math.min(1, (performance.now() - t0) / 600);
    draw(prog);
    if (prog < 1 && cv.isConnected) raf = requestAnimationFrame(animate);
  };
  const play = () => {
    stop();
    step = calmMotion() ? n : -1;
    draw();
    if (step >= n) return;
    timer = setInterval(() => {
      if (!cv.isConnected || !$('#dlg').open) { stop(); return; }
      step++;
      t0 = performance.now();
      cancelAnimationFrame(raf);
      animate();
      if (step >= n) { clearInterval(timer); timer = null; }
    }, 700);
  };
  $('#pet-fightskip').onclick = () => { if (step >= n) play(); else { stop(); step = n; draw(); } };
  play();
}
$('#home-bichinho').addEventListener('click', ev => {
  const hit = sel => ev.target.closest(sel);
  const tab = hit('[data-pettab]'), menu = hit('[data-pet-menu]'), act = hit('[data-pet-act]'), train = hit('[data-pet-train]'), solo = hit('[data-pet-solo]'),
    disc = hit('[data-pet-disc]'), cheer = hit('[data-pet-cheer]'), fight = hit('[data-pet-fight]'), luta = hit('[data-pet-luta]');
  if (tab) { petTab = tab.dataset.pettab; store.set('pettab', petTab); renderPet(); if (petTab === 'lugares') loadRanch(); return; }
  if (menu) { PET.menu = PET.menu === menu.dataset.petMenu ? null : menu.dataset.petMenu; renderPet(); return; }
  if (act) { petAct(act.dataset.petAct, act.dataset.arg, act); return; }
  if (train) { petTrain(train.dataset.petTrain, train); return; }
  if (solo) { PET.solo = solo.dataset.petSolo === '1'; store.set('petsolo', PET.solo); renderPet(); return; }
  if (hit('[data-pet-shop]')) { petShop(); return; }
  if (hit('[data-pet-chest]')) { petChest(); return; }
  if (hit('[data-pet-derive]')) { petDerive(); return; }
  const swap = hit('[data-pet-swap]'), free = hit('[data-pet-release]');
  if (swap) { petSwap(+swap.dataset.petSwap); return; }
  if (free) { petRelease(free); return; }
  if (disc) { PET.disc = disc.dataset.petDisc ? +disc.dataset.petDisc : null; PET.name = null; renderPet(); return; }  // outro ovo, outro nome sugerido
  if (cheer) { petCheer(+cheer.dataset.petCheer, cheer); return; }
  if (fight) { petFight(+fight.dataset.petFight, fight); return; }
  if (luta) { openFight(+luta.dataset.petLuta); return; }
  if (hit('[data-pet-all]')) { PET.all = !PET.all; renderPet(); return; }
  if (hit('[data-pet-rename]')) { petRename(); return; }
  if (hit('[data-pet-retire]')) { petRetire(); return; }
  if (ev.target.id === 'pet-scene' && S.pet?.pet) {  // o toque num bichinho da cena mostra de quem ele é (e o carinho, o desafio)
    const r = ev.target.getBoundingClientRect(), x = (ev.clientX - r.left) / r.width * ev.target.width, y = (ev.clientY - r.top) / r.height * ev.target.height;
    let best = null, near = 18;
    for (const a of PET.actors.values()) {
      const dist = Math.hypot(a.x + 12 - x, a.y + 14 - y);
      if (!a.me && dist < near) { best = a.id; near = dist; }
    }
    if (best !== PET.pick) { PET.pick = best; renderPet(); petDraw(); }
  }
});
$('#home-bichinho').addEventListener('input', ev => { if (ev.target.id === 'pet-name') PET.name = ev.target.value; });
$('#home-bichinho').addEventListener('submit', ev => { ev.preventDefault(); if (ev.target.id === 'pet-hatch') petHatch(); });
// ---- seguir: o botão do perfil, os pedidos, o diálogo de seguidores e a busca de pessoas ----
async function followAct(handle, on) {
  return api(`/api/follow/${encodeURIComponent(handle)}`, { method: on ? 'POST' : 'DELETE' });
}
function openFollows(tab = 'followers') {  // quem segue você e quem você segue, com a busca pelo @ para achar mais gente
  const f = S.follows || { followers: [], following: [], requests: [], asked: [] };
  const rows = tab === 'followers'
    ? f.followers.map(p => `<li>${personRow(p, `desde ${dayShort(p.since.slice(0, 10))}`)}<span class="rowacts"><button type="button" class="linkbtn" data-unfollower="${p.id}" data-handle="${esc(p.handle)}">Remover</button></span></li>`)
    : [...f.asked.map(p => `<li>${personRow(p, 'pedido enviado')}<span class="rowacts"><button type="button" class="linkbtn" data-unfollow="${esc(p.handle)}">Cancelar</button></span></li>`),
      ...f.following.map(p => `<li>${personRow(p, `desde ${dayShort(p.since.slice(0, 10))}`)}<span class="rowacts"><button type="button" class="linkbtn" data-unfollow="${esc(p.handle)}">Deixar de seguir</button></span></li>`)];
  $('#dlgbody').innerHTML = `<div class="editcard follows">
    <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <h2>Seguir</h2>
    <div class="seg" role="group" aria-label="Seguidores ou seguindo"><button data-ftab="followers" aria-pressed="${tab === 'followers'}">Seguidores (${f.followers.length})</button><button data-ftab="following" aria-pressed="${tab === 'following'}">Seguindo (${f.following.length})</button></div>
    ${rows.length ? `<ul class="slist listrows followlist">${rows.join('')}</ul>` : `<p class="kvnote">${tab === 'followers' ? 'Ninguém segue você ainda.' : 'Você ainda não segue ninguém.'}</p>`}
    ${kvHead('Encontrar pessoas')}<div id="follow-search"></div><div id="follow-recent"></div>
    <p class="error" id="follow-error" hidden></p></div>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  personSearch($('#follow-search'), p => { location.href = `/@${encodeURIComponent(p.handle)}`; });
  recentPeople($('#follow-recent'));
  const fail = msg => { $('#follow-error').textContent = msg; $('#follow-error').hidden = !msg; };
  $('#dlgbody').querySelector('.follows').onclick = async ev => {
    const t = ev.target.closest('[data-ftab]'), un = ev.target.closest('[data-unfollow]'), rm = ev.target.closest('[data-unfollower]');
    if (t) openFollows(t.dataset.ftab);
    try {
      if (un) { await followAct(un.dataset.unfollow, false); S.follows = await api('/api/follows'); openFollows('following'); refreshFeedSoon(); }
      if (rm && await ask(`Remover @${rm.dataset.handle} dos seguidores?`, { ok: 'Remover', text: S.me.user.public ? '' : 'O perfil é privado: a pessoa deixa de ver a sua coleção.' })) {
        S.follows = await api(`/api/followers/${rm.dataset.unfollower}`, { method: 'DELETE' }); openFollows('followers');
      }
    } catch (e) { fail(e.message); }
  };
}
function findPeople() {  // "Encontrar pessoas": a busca pelo @ (a da nova negociação, que abre o perfil) e quem acessou há pouco
  $('#dlgbody').innerHTML = `<div class="editcard findpeople"><button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <h2>Encontrar pessoas</h2><div id="find-search"></div>
    <p class="muted small">Digite o @ da pessoa. Só aparecem perfis abertos ou compartilhados com você; o perfil privado se segue pelo link dele.</p>
    <div id="find-recent"></div></div>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  personSearch($('#find-search'), p => { location.href = `/@${encodeURIComponent(p.handle)}`; });
  recentPeople($('#find-recent'));
}
// quem acessou nos últimos 30 dias, do mais recente (sem a hora do acesso), com o Seguir em cada linha
async function recentPeople(box) {
  let list;
  try { list = await api('/api/people/recent'); } catch (e) { box.innerHTML = `<p class="error">${esc(e.message)}</p>`; return; }
  if (!list.length) return;
  const act = p => p.follow === 'ok' ? '<span class="muted small">Seguindo</span>' : p.follow === 'pending' ? '<span class="muted small">Pedido enviado</span>'
    : `<button type="button" class="btn ghost small" data-recent-follow="${esc(p.handle)}">Seguir</button>`;
  const draw = () => {
    box.innerHTML = `${kvHead('Acessaram recentemente')}<ul class="slist listrows followlist">${list.map(p =>
      `<li>${personRow(p, plural(p.cards, 'carta', 'cartas'))}<span class="rowacts">${act(p)}</span></li>`).join('')}</ul>`;
  };
  draw();
  box.onclick = async ev => {
    const b = ev.target.closest('[data-recent-follow]');
    if (!b) return;
    b.disabled = true;
    try { list.find(p => p.handle === b.dataset.recentFollow).follow = (await followAct(b.dataset.recentFollow, true)).follow; refreshFeedSoon(); }
    catch (e) { notice(e.message); }
    draw();
  };
}
// o detalhe da carta do carrossel, ali mesmo no Início: o MESMO detalhe da coleção (o leque com os exemplares da pessoa
// daquela carta), já no exemplar daquela pipeline. Enquanto ele está aberto, a página olha a coleção de quem publicou (só
// ver, como no perfil dela) e o jogo da carta; ao fechar, tudo volta ao que era (`foreignCard`)
let foreignCard = null;
async function openOwnerCard(x, sl) {
  const other = x.user.id !== pageOwner();
  foreignCard = { col: S.col, viewAs: S.viewAs, game: S.game, runsAll: S.runsAll, runs: S.runs, lists: S.lists, entries, other };
  try {
    if (other) S.viewAs = { id: x.user.id, name: x.user.name, picture: x.user.picture, handle: x.user.handle };
    S.game = GAMES[x.game] ? x.game : S.game;
    if (other) {  // a coleção, as pipelines (de onde veio cada exemplar) e as listas dela (a reserva)
      [S.col, S.runsAll, S.lists] = await Promise.all([api('/api/collection'), api('/api/runs'), api(`/api/lists?game=${S.game}`)]);
    }
    S.runs = S.runsAll.filter(ofGame);
    buildEntries();
  } catch (e) { restoreOwnerCard(); notice(e.message); return; }
  const e = entries.find(o => o.card === sl.card && o.foil === sl.foil && (o.lang || null) === (sl.lang || null)) || entries.find(o => o.card === sl.card);
  if (!e) { restoreOwnerCard(); notice(`Esta carta não está mais na coleção${other ? ` de @${x.user.handle}` : ''}.`); return; }
  chartPrices.clear();
  openCard(e, sl.copy && sl.state !== 'gone' ? sl.copy : null);
}
function restoreOwnerCard() {
  if (!foreignCard) return;
  const f = foreignCard;
  foreignCard = null;
  Object.assign(S, { col: f.col, viewAs: f.viewAs, game: f.game, runsAll: f.runsAll, runs: f.runs, lists: f.lists });
  entries = f.entries;
  syncUrl();
  refresh(true);  // o que mudou no detalhe (uma carta pedida, um exemplar seu editado) aparece no feed
}
$('#dlg').addEventListener('close', restoreOwnerCard);
// os links do detalhe que levam a uma pipeline: com a coleção de outra pessoa aberta no Início, vão para o endereço dela
const ownerLink = hash => foreignCard?.other ? `/@${encodeURIComponent(S.viewAs.handle)}${hash}` : hash;
document.addEventListener('click', ev => {  // a bolinha (tocar abre os comentários) e a carta do carrossel (o detalhe)
  // a bolinha inteira (a foto e a fala): com o ponteiro capturado no arraste, o clique chega na moldura, não no botão
  const face = ev.target.closest('.chathead'), card = ev.target.closest('[data-feed-card]');

  if (face) {
    if (face._dragged) return;
    openComments(+face.dataset.ev);
  }
  if (card) {
    const [id, i] = card.dataset.feedCard.split(':'), x = S.feed?.items.find(it => it.id === +id);
    const sl = i.startsWith('b') ? x?.binder?.items[+i.slice(1)] : x?.slides?.[+i];  // "b3": o bolso do fichário
    if (sl) openOwnerCard(x, sl);
  }
});
// os comentários de um card: a lista (quem escreveu, o dono do card e o administrador apagam) e o campo para escrever
async function openComments(id) {
  const x = S.feed?.items.find(i => i.id === id);
  let list;
  try { list = await api(`/api/events/${id}/comments`); } catch (e) { notice(e.message); return; }
  const sync = () => {  // o card no feed acompanha: a contagem e os balões
    if (!x) return;
    Object.assign(x, { comments: list.length, recent: list.slice(-5) });
    renderFeed();
  };
  const draw = (keep = '') => {
    $('#dlgbody').innerHTML = `<form class="editcard comments" id="comment-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Comentários</h2>
      ${list.length ? `<ul class="commentlist">${list.map(c => `<li>${avatar(c.user, 'small')}<div><b>${esc(c.user.name || '@' + c.user.handle)}</b>
        <small class="muted">@${esc(c.user.handle)} · ${ago(c.at)}</small><p>${esc(c.text)}</p></div>
        ${c.can_delete ? `<button type="button" class="linkbtn danger" data-comment-del="${c.id}">Apagar</button>` : ''}</li>`).join('')}</ul>`
        : '<p class="kvnote">Nenhum comentário ainda. Seja o primeiro.</p>'}
      ${S.me?.user ? `<div class="kvform commentrow"><input id="comment-text" maxlength="280" autocomplete="off" placeholder="Escreva um comentário" aria-label="Comentário" value="${esc(keep)}">
        <button class="btn" id="comment-send">Enviar</button></div><p class="error" id="comment-error" hidden></p>` : ''}</form>`;
    $('#dlg').className = 'dlg narrow';
    if (!$('#dlg').open) $('#dlg').showModal();
    $('#dlgbody .commentlist')?.lastElementChild?.scrollIntoView({ block: 'nearest' });
    const fail = msg => { $('#comment-error').textContent = msg; $('#comment-error').hidden = !msg; };
    if ($('#comment-form') && S.me?.user) $('#comment-form').onsubmit = async ev => {
      ev.preventDefault();
      const text = $('#comment-text').value;
      $('#comment-send').disabled = true;
      try { list = await api(`/api/events/${id}/comments`, json({ text })); draw(); sync(); $('#comment-text')?.focus(); }
      catch (e) { $('#comment-send').disabled = false; fail(e.message); }
    };
    $('#dlgbody').querySelectorAll('[data-comment-del]').forEach(b => b.onclick = async () => {
      if (!await ask('Apagar o comentário?', { ok: 'Apagar', danger: true })) return;
      try { list = await api(`/api/comments/${b.dataset.commentDel}`, { method: 'DELETE' }); draw($('#comment-text')?.value || ''); sync(); }
      catch (e) { notice(e.message); }
    });
  };
  draw();
  $('#comment-text')?.focus();
}
const refreshFeedSoon = () => { S.feedAt = 0; if (currentView() === 'resumo') loadHome(); };
$('#view-resumo').addEventListener('click', async ev => {
  const tab = ev.target.closest('[data-hometab]'), scope = ev.target.closest('[data-feedscope]'), rscope = ev.target.closest('[data-rankscope]');
  if (tab) { setHomeTab(tab.dataset.hometab); return; }
  if (scope && scope.dataset.feedscope !== feedScope) { feedScope = scope.dataset.feedscope; store.set('feedscope', feedScope); renderFeed(); loadFeed(); return; }
  if (rscope && rscope.dataset.rankscope !== rankScope) { rankScope = rscope.dataset.rankscope; store.set('rankscope', rankScope); renderRankings(); loadRankings(); return; }
  if (ev.target.closest('[data-feed-more]')) { ev.target.closest('[data-feed-more]').disabled = true; loadFeed(true); return; }
  if (ev.target.closest('[data-follows-open]')) { openFollows(); return; }
  if (ev.target.closest('[data-people-find]')) { findPeople(); return; }
  const talk = ev.target.closest('[data-comments]');
  if (talk) { openComments(+talk.dataset.comments); return; }
  if (ev.target.closest('[data-account-open]')) { openAccount(); return; }
  const back = ev.target.closest('[data-return]');
  if (back) { store.set('return', back.dataset.return); return; }
  const nav = ev.target.closest('[data-slnav]'), jump = ev.target.closest('[data-story-video]'), want = ev.target.closest('[data-feed-interest]');
  if (nav || jump) {  // as setas (computador) e o "▶" da coluna, que leva ao vídeo no fim do carrossel
    const slides = (nav || jump).closest('.story').querySelector('.slides');
    slides.scrollTo({ left: jump ? slides.scrollWidth : slides.scrollLeft + +nav.dataset.slnav * slides.clientWidth, behavior: 'smooth' });
    return;
  }
  if (want) {  // "Tenho interesse" na carta do carrossel: entra na negociação com o dono (a página pede para compartilhar, se for o caso)
    const [id, i] = want.dataset.feedInterest.split(':').map(Number), x = S.feed?.items.find(it => it.id === id), sl = x?.slides[i];
    if (!sl) return;
    if (!S.me?.user) { store.set('return', `/@${PROFILE}${location.hash}`); location.href = '/'; return; }
    want.disabled = true;
    try {
      if (await tradeAdd({ owner: x.user.id, card: sl.card, foil: sl.foil, lang: sl.lang, ...(sl.copy ? { copy_id: sl.copy } : {}) }, x.user.handle)) {
        sl.state = 'trade';
        S.trades = await api('/api/trades');
      }
    } catch (e) { notice(e.message); }
    renderFeed();
    return;
  }
  const react = ev.target.closest('[data-react]');
  if (react) {  // na hora, sem esperar o servidor; volta se der erro
    const x = S.feed?.items.find(i => i.id === +react.dataset.react);
    if (!x) return;
    const on = !x.reacted;
    Object.assign(x, { reacted: on, reactions: x.reactions + (on ? 1 : -1), ignite: on });  // acender: a animação toca uma vez
    renderFeed();
    setTimeout(() => { x.ignite = false; }, 900);
    try { Object.assign(x, await api(`/api/events/${x.id}/reaction`, json({ on }))); }
    catch (e) { Object.assign(x, { reacted: !on, reactions: x.reactions + (on ? -1 : 1) }); notice(e.message); }
    renderFeed();
    return;
  }
  const fol = ev.target.closest('[data-follow]'), sug = ev.target.closest('[data-follow-id]');
  const acc = ev.target.closest('[data-accept]'), ref = ev.target.closest('[data-refuse]');
  try {
    if (fol) {
      const p = S.prof, on = fol.dataset.follow === 'on';
      if (!on && !(await ask(p.follow === 'pending' ? `Cancelar o pedido para seguir @${p.handle}?` : `Deixar de seguir @${p.handle}?`,
        { ok: p.follow === 'pending' ? 'Cancelar o pedido' : 'Deixar de seguir', cancel: 'Voltar' }))) return;
      fol.disabled = true;
      const r = await followAct(p.handle, on);
      p.follow = r.follow;
      if (on && r.follow === 'ok') p.followers = (p.followers || 0) + 1;
      if (!on && !r.follow) p.followers = Math.max(0, (p.followers || 0) - 1);
      renderFeed();
    }
    if (sug) { sug.disabled = true; await followAct(sug.dataset.followId, true); refreshFeedSoon(); }
    if (acc) { acc.disabled = true; S.follows = await api(`/api/followers/${acc.dataset.accept}/accept`, { method: 'POST' }); renderHome(); }
    if (ref) { S.follows = await api(`/api/followers/${ref.dataset.refuse}`, { method: 'DELETE' }); renderHome(); }
  } catch (e) { notice(e.message); renderHome(); }
});

// ---- as abas de Seus números (as Estatísticas de antes): Coleção, Selados, Aberturas e Redes, como os tipos em Pipelines ----
let statTab = store.get('stattab', 'colecao');
const STAT_TABS = ['colecao', 'selados', 'aberturas', 'redes'];
function statTip() {  // o card de explicação de cada tipo (docs/design.md, "Card de explicação")
  const g = esc(G().short);
  return tipGroup({
    colecao: () => tipCard('estat-colecao', 'Coleção', `Aqui ficam os números da coleção de ${g}: quanto ela vale hoje e como esse valor mudou.`,
      'O valor soma o preço de mercado de cada carta, com os foils.'),
    selados: () => tipCard('estat-selados', 'Selados', `Aqui ficam os números dos seus selados de ${g}: quantos são e quanto valem hoje.`,
      'O resultado compara o valor de hoje com o que você pagou, só nos selados com valor pago.'),
    aberturas: () => tipCard('estat-aberturas', 'Aberturas', `Aqui ficam os números das aberturas de booster de ${g}: quanto você investiu e quanto as cartas valem hoje.`,
      'Só entram as aberturas com valor pago: os cadastros de coleção não têm custo e ficam de fora.'),
    redes: () => tipCard('estat-redes', 'Redes', 'Aqui ficam as visualizações e reações dos vídeos que você publicou ou vinculou, por rede.',
      'Os números do TikTok são informados à mão, em cada pipeline.'),
  }[statTab]());
}
function renderStatTabs() {
  document.querySelectorAll('[data-stattab]').forEach(b => b.setAttribute('aria-pressed', b.dataset.stattab === statTab));
  document.querySelectorAll('#view-resumo [data-stat]').forEach(el => { el.hidden = el.dataset.stat !== statTab; });
  patch($('#stats-tip'), statTip());
  // a barra de atualizar é a mesma em todas as abas: o botão e a hora da última atualização do que a aba mostra
  const social = statTab === 'redes';
  document.querySelectorAll('#updatebar [data-upd]').forEach(el => { el.hidden = (el.dataset.upd === 'redes') !== social; });
  $('#yt-refresh').hidden = !social || !S.ytReadable || RO();
  $('#yt-read-when').hidden = !social || !S.ytReadable;
  $('#updatebar').hidden = social && !S.ytReadable;
}
document.querySelectorAll('[data-stattab]').forEach(b => b.onclick = () => {
  statTab = b.dataset.stattab;
  store.set('stattab', statTab);
  renderStatTabs();
  syncUrl();
});

// ---- coleção ----
const defaults = { q: '', set: '', rarity: '', foil: 'all', lang: '', min: '', sort: 'value', view: 'grid', inks: [], lists: [] };
let F = { ...defaults, ...store.get('filters', {}) };
if (F.list) F.lists = [+F.list];  // o filtro guardado de antes tinha uma lista só
delete F.list;
const sorters = {
  'value': (a, b) => (b.price ?? -1) - (a.price ?? -1),
  'value-asc': (a, b) => (a.price ?? 1e9) - (b.price ?? 1e9),
  'name': (a, b) => a.c.name.localeCompare(b.c.name) || (a.c.version || '').localeCompare(b.c.version || ''),
  'number': (a, b) => ((+a.c.set || 999) - (+b.c.set || 999)) || ((a.c.sort ?? 0) - (b.c.sort ?? 0)) || (a.foil - b.foil),
  'recent': (a, b) => b.last.localeCompare(a.last),
  'qty': (a, b) => b.qty - a.qty,
};
if (!sorters[F.sort]) F.sort = defaults.sort;  // uma ordem que saiu da lista (o "valor total") volta para a padrão
// ícones das tintas: desenhos próprios a partir dos símbolos oficiais (escudo, vórtice, onda, fogo, olho, fortaleza)
const SPIRAL = Array.from({ length: 64 }, (_, i) => { const t = i / 63 * 4 * Math.PI, r = 0.44 * t; return `${(12 + r * Math.cos(t)).toFixed(2)},${(12 + r * Math.sin(t)).toFixed(2)}`; }).join(' ');
const INK_GLYPH = {
  Amber: '<path d="M12 6.2 17 8v3.6c0 3-2.1 5.1-5 6.2-2.9-1.1-5-3.2-5-6.2V8z"/><circle cx="12" cy="11.9" r="1.7"/>',
  Amethyst: `<polyline points="${SPIRAL}"/>`,
  Emerald: '<path d="M5.6 10.2c1.6-1.7 3.1-1.7 4.6 0s3.1 1.7 4.6 0 2.9-1.4 3.6-.5"/><path d="M5.6 14.3c1.6-1.7 3.1-1.7 4.6 0s3.1 1.7 4.6 0 2.9-1.4 3.6-.5"/>',
  Ruby: '<path d="M12.3 5.6c.5 2.6 4.3 4.3 4.3 8.1a4.6 4.6 0 0 1-9.2 0c0-2 1-3.2 2.1-4.1.2 1.5.9 2.4 1.9 2.7-.6-2.4-.2-4.6.9-6.7z"/>',
  Sapphire: '<path d="M4.8 12c2-3.4 4.4-5 7.2-5s5.2 1.6 7.2 5c-2 3.4-4.4 5-7.2 5s-5.2-1.6-7.2-5z"/><path d="M12 9.6l2.4 2.4-2.4 2.4-2.4-2.4z"/>',
  Steel: '<path d="M7 17.6V9.4h1.9V11h1.6V9.4h3V11h1.6V9.4H17v8.2z"/><path d="M11 17.6v-2.5a1 1 0 0 1 2 0v2.5"/>',
};
function inkIcon(k, color, label = k) {
  if (!INK_GLYPH[k]) {  // Magic (W U B R G C) e Pokémon (tipos): um círculo com a inicial
    const dark = ['W', 'C', 'Lightning', 'Colorless', 'Metal'].includes(k);
    return `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10.6" fill="${color}"/>
      <text x="12" y="16.2" text-anchor="middle" font-size="11.5" font-weight="800" font-family="system-ui,sans-serif"
        fill="${dark ? '#1d1a14' : '#fff'}">${esc((k.length === 1 ? k : label).slice(0, 1).toUpperCase())}</text></svg>`;
  }
  const ink = k === 'Amber' || k === 'Steel' ? '#1d1a14' : '#fff';  // desenho com contraste sobre a cor da tinta
  return `<svg viewBox="0 0 24 24" aria-hidden="true"><polygon points="12,1.4 21.7,7 21.7,17 12,22.6 2.3,17 2.3,7" fill="${color}"/>
    <g fill="none" stroke="${ink}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">${INK_GLYPH[k] || ''}</g></svg>`;
}
let filtersOpen = store.get('filtersOpen', false);
function setupFilters() {
  const order = Object.fromEntries(S.meta.sets.map((s, i) => [s.code, i]));  // ordem de lançamento
  const sets = [...new Set(entries.map(e => e.c.set))].sort((a, b) => (order[a] ?? 999) - (order[b] ?? 999) || a.localeCompare(b));
  $('#set').innerHTML = '<option value="">Todos os sets</option>' + sets.map(s => `<option value="${esc(s)}">${esc(shortCode(s))} · ${esc(setTitle(s))}</option>`).join('');
  const rars = G().rarities.map(r => r[0]).filter(r => entries.some(e => e.c.rarity === r));
  $('#rarity').innerHTML = '<option value="">Todas as raridades</option>' + rars.map(r => `<option value="${esc(r)}">${esc(rar(r).label)}</option>`).join('');
  const fl = G().foil_label.toLowerCase();
  $('#q').placeholder = `Buscar nome${S.game === 'lorcana' ? ', subtítulo' : ''} ou número (ex.: ${{ lorcana: '1/169', magic: 'FRA/12', pokemon: 'sv01/25' }[S.game]})`;
  $('#foil').innerHTML = `<option value="all">Normal e ${fl}</option><option value="foil">Só ${fl}</option><option value="normal">Só normal</option>`;
  const hasPt = G().langs.includes('pt');  // sem português no jogo, não há o que filtrar
  $('#lang').hidden = !hasPt;
  $('#lang').innerHTML = `<option value="">Todos os idiomas</option><option value="en">${langLabel('en')}</option><option value="pt">${langLabel('pt')}</option>`;
  $('#inks').setAttribute('aria-label', G().color_label);
  $('#inks').innerHTML = G().colors.map(([k, label, color]) => `<button class="inkchip" data-ink="${esc(k)}" aria-pressed="false" aria-label="${esc(label)}" title="${esc(label)}">${inkIcon(k, color, label)}</button>`).join('');
  document.querySelectorAll('[data-ink]').forEach(b => b.onclick = () => {
    const k = b.dataset.ink; F.inks = F.inks.includes(k) ? F.inks.filter(x => x !== k) : [...F.inks, k]; renderCollection();
  });
}
for (const k of ['q', 'set', 'rarity', 'foil', 'lang', 'min', 'sort']) $('#' + k).addEventListener('input', e => { F[k] = e.target.value; renderCollection(); });
// o filtro "Lista": as cartas que estão em alguma das SUAS listas, também na coleção de outra pessoa (o que ela tem para você).
// O botão abre o diálogo de escolher listas (o componente do detalhe da carta, só com as chaves) e dá para marcar mais de uma
const myList = id => S.myLists?.lists.find(l => l.id === id);
function renderListFilter() {
  const ls = S.myLists?.lists || [], f = listsField(F.lists, ls, null, 'Todas as listas');
  $('#listf').hidden = !ls.length;
  patch($('#listf'), f.html);
  $('#listf').setAttribute('aria-label', f.names.length ? `Listas: ${f.names.join(', ')}` : 'Filtrar pelas listas');
}
$('#listf').onclick = async () => {
  const done = await chooseLists({ title: RO() ? 'Nas suas listas' : 'Filtrar pelas listas', ok: 'Filtrar', lists: S.myLists?.lists || [], keys: F.lists, clear: true,
    note: 'Mostra as cartas que estão em alguma das listas marcadas.', label: l => `Mostrar as cartas de ${l.name}` });
  if (done) { F.lists = done.keys; renderCollection(); }
};
document.querySelectorAll('[data-view]').forEach(b => b.onclick = () => { F.view = b.dataset.view; renderCollection(); });
$('#clear').onclick = () => { F = { ...defaults, view: F.view, sort: F.sort }; renderCollection(); };  // a lista também sai  // a ordem não é filtro: fica
$('#filter-toggle').onclick = () => { filtersOpen = !filtersOpen; store.set('filtersOpen', filtersOpen); renderCollection(); };

// os cards de explicação da aba Cartas: o que ela guarda e como as cartas chegam (docs/design.md, "Card de explicação")
function renderCardsTip() {
  const g = esc(G().short), nova = `#/nova?jogo=${S.game}`;
  patch($('#cards-tip'), RO()
    ? tipGroup(tipCard('cartas', 'Cartas', `As cartas de ${g} de @${esc(S.viewAs.handle)}.`))
    : tipGroup(
      tipCard('cartas', 'Cartas', `Aqui ficam todas as suas cartas de ${g}.`,
        'Elas chegam pelas aberturas de booster, pelo cadastro de coleção ou à mão.'),
      tipCard('cartas-cadastro', 'Como cadastrar',
        'Use <a href="#" data-card-add>Adicionar&nbsp;único</a>, no botão logo abaixo, para adicionar uma carta à mão.',
        `Use a <a href="${nova}&tipo=cadastro">pipeline de cadastro de coleção</a> (vídeo ou foto) para cadastrar várias de uma vez.`,
        `Use a <a href="${nova}">pipeline de abertura</a> para registrar as cartas de um booster aberto, com o vídeo dos preços.`)));
}
function renderCollection() {
  store.set('filters', F);
  renderCardsTip();
  syncUrl();
  for (const k of ['q', 'set', 'rarity', 'foil', 'lang', 'min', 'sort']) if ($('#' + k).value !== F[k]) $('#' + k).value = F[k];
  document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', b.dataset.view === F.view));
  document.querySelectorAll('[data-ink]').forEach(b => b.setAttribute('aria-pressed', F.inks.includes(b.dataset.ink)));
  // os filtros escondidos que estão valendo aparecem no funil, para não sumirem cartas sem explicação
  if (S.myLists) F.lists = F.lists.filter(myList);  // a lista saiu (ou é de outro jogo)
  const lfs = F.lists.map(myList).filter(Boolean);
  renderListFilter();
  const hidden = [F.set, F.rarity, F.foil !== 'all', F.lang, F.min !== '', F.inks.length, F.lists.length].filter(Boolean).length;
  $('#morefilters').hidden = !filtersOpen;
  $('#filter-toggle').setAttribute('aria-expanded', filtersOpen);
  $('#filter-toggle').title = `${filtersOpen ? 'Esconder' : 'Mostrar'} os filtros${hidden ? ` (${hidden} valendo)` : ''}`;
  $('#filter-count').hidden = !hidden;
  $('#filter-count').textContent = hidden;
  $('#clear').hidden = !hidden && !F.q;  // só aparece com algo para limpar
  const q = norm(F.q.trim()), min = parseFloat(F.min), rate = S.meta.rates[S.cur] ?? 1;
  const list = entries.filter(e =>
    (!q || e.text.includes(q)) && (!F.set || e.c.set === F.set) && (!F.rarity || e.c.rarity === F.rarity) &&
    (F.foil === 'all' || (F.foil === 'foil') === e.foil) && (!F.lang || (e.lang || 'en') === F.lang) &&
    (!F.inks.length || (e.c.ink || '').split('/').some(i => F.inks.includes(i))) &&
    (isNaN(min) || (e.price ?? 0) * rate >= min) && (!lfs.length || lfs.some(l => listMember(l, e.card, e.c, S.myLists.cards))));
  list.sort((a, b) => sorters[F.sort](a, b) || a.c.name.localeCompare(b.c.name));
  const qty = list.reduce((s, e) => s + e.qty, 0), val = list.reduce((s, e) => s + e.value, 0);
  // a listagem é um bloco com cabeçalho, como os selados e os grupos da negociação: a quantidade, as únicas e o total
  const block = body => `<section class="panel cardsblock"><div class="blockhead"><h3>Cartas</h3><span class="kindchip">${qty}</span>
    <span class="muted small">${new Set(list.map(e => e.card)).size} ${new Set(list.map(e => e.card)).size === 1 ? 'única' : 'únicas'}</span><span class="sum num">${money(val)}</span></div>${body}</section>`;
  const out = $('#results');
  if (!entries.length) { patch(out, `<p class="empty">Nenhuma carta ainda.${RO() ? '' : ' Use “+ Adicionar”.'}</p>`); return; }
  if (!list.length) { patch(out, block('<p class="empty">Nenhuma carta com esses filtros.</p>')); return; }
  if (F.view === 'grid') {
    patch(out, block('<div class="grid">' + list.map(e => `${RO() ? '<div class="tilecell">' : ''}
      <button class="tile${e.foil ? ' foil' : ''}" data-entry="${entries.indexOf(e)}">
        <div class="art">${img(e.c, false, e.lang)}</div>
        ${tileBadge(e)}${finishTag(e)}
        <div class="meta">
          <div class="name">${esc(cardName(e.c, e.lang))}${e.lang === 'pt' ? ` ${LANG_PT}` : ''}</div>${e.c.version ? `<div class="ver">${esc(e.c.version)}</div>` : ''}
          <div class="row"><span class="rar" style="--c:${rar(e.c.rarity).color}"><i></i>${esc(rar(e.c.rarity).label)}</span>
          <span class="price num">${money(e.price)}</span></div>
        </div>
      </button>${RO() ? `${tileInterest(e)}</div>` : ''}`).join('') + '</div>'));
  } else {
    // no computador, uma tabela; no celular, o CSS a vira em linhas de lista (imagem, nome com os detalhes embaixo e o
    // preço à direita), sem o cabeçalho: por isso o .csub repete set, raridade e cor, e só aparece lá
    patch(out, block(`<div class="tablewrap"><table class="list cardlist"><thead><tr><th colspan="2">Carta</th><th>Set/Nº</th><th>Raridade</th><th>${esc(G().color_label)}</th>
      <th class="r">Qtd</th><th class="r">Preço</th><th class="r">Total</th></tr></thead><tbody>` + list.map(e => {
      const r = rar(e.c.rarity), code = `${esc(shortCode(e.c.set))}/${esc(e.c.number)}`;
      return `
      <tr data-entry="${entries.indexOf(e)}"><td class="cthumb">${img(e.c, false, e.lang)}</td>
      <td class="cmain"><b>${esc(cardName(e.c, e.lang))}</b>${e.lang === 'pt' ? ` ${LANG_PT}` : ''}${finishTag(e) ? ` ${finishTag(e, 'foilpill')}` : ''}
        ${e.c.version ? `<span class="cver">${esc(e.c.version)}</span>` : ''}
        <span class="csub"><span class="num">${code}</span> · <span class="rar" style="--c:${r.color}"><i></i>${esc(r.label)}</span>${e.c.ink ? ` · ${esc(inkLabel(e.c.ink))}` : ''}</span>
        ${RO() ? `<div class="rowint">${tileInterest(e, 'small')}</div>` : ''}</td>
      <td class="num cset">${code}</td>
      <td class="crar"><span class="rar" style="--c:${r.color}"><i></i>${esc(r.label)}</span></td>
      <td class="cink">${esc(inkLabel(e.c.ink))}</td><td class="r num cqty${e.qty > 1 ? '' : ' one'}"><span class="x">×</span>${e.qty}</td>
      <td class="r price cprice">${money(e.price)}</td><td class="r num ctotal">${money(e.value)}</td></tr>`; }).join('') +
      '</tbody></table></div>'));
  }
}
function tileBadge(e) {  // a quantidade e o cadeado das cópias reservadas por uma lista (as suas) ou pelo dono (as de outra pessoa)
  const locked = e.copies.filter(x => x.lists?.length || x.locked).length;
  return e.qty > 1 || locked ? `<span class="qty"${locked ? ` title="${locked === e.qty ? (e.qty === 1 ? 'Reservada' : 'Todas reservadas') : `${locked} de ${e.qty} reservadas`} numa lista"` : ''}>${e.qty > 1 ? `×${e.qty}` : ''}${locked ? LOCK : ''}</span>` : '';
}
// ---- o detalhe de uma carta da negociação: o mesmo da coleção (o leque, a referência e o exemplar), só com o exemplar que
// está nela (a referência sempre aparece). Só para ver: editar, as fotos e as listas ficam na coleção do dono ----
function tradeCopy(t, i) {  // o item como um exemplar da coleção, com a origem que a negociação manda
  const c = t.card_info[i.card], o = i.origin || {};
  const e = { card: i.card, foil: i.foil, lang: i.lang, c, qty: 1, price: i.foil ? c.usd_foil : c.usd };
  const x = { id: i.copy, crop: i.crop, media: i.media || [], condition: i.condition, e,
    run: o.run || null, pack: o.pack, slot: o.slot, t: o.t ?? null, uid: o.uid, paid: o.paid ?? null, added: o.at,
    received: o.kind ? null : o.received || null, runInfo: o.kind ? { kind: o.kind, recorded_at: o.at, photo: o.photo } : null };
  e.copies = [x];
  return { e, x };
}
function tradeSide(t, i) {  // "Na negociação": de que lado o exemplar está e quem o pôs
  const mine = i.owner !== t.other.id, who = `@${esc(t.other.handle)}`;
  const origin = i.added_by === i.owner ? (mine ? 'oferta sua' : `oferta de ${who}`) : (mine ? `interesse de ${who}` : 'interesse seu');
  return kv(mine ? 'Você entrega' : 'Você recebe', origin)
    + (i.refused ? kv('Situação', `<span class="warn">${mine ? 'Você não negocia esta' : `${who} não negocia esta`}</span>`) : '')
    + (!i.available && t.status === 'open' ? kv('Situação', `<span class="warn">${mine ? 'Saiu da sua coleção' : `Saiu da coleção de ${who}`}</span>`) : '');
}
function openTradeCard(t, i, front = 1) {
  const c = t.card_info[i.card];
  if (!c) return;
  tradeView = { t, i, game: c.game || gameOf(i.card) };
  const { e, x } = tradeCopy(t, i), xs = [x];
  chartPrices.clear();
  $('#dlgbody').innerHTML = `
    <button class="iconbtn close" onclick="document.getElementById('dlg').close()" aria-label="Fechar">✕</button>
    <div class="body">${fanHtml(e, xs)}<div id="cardpane"></div></div>`;
  $('#dlg').className = 'dlg';
  if (!$('#dlg').open) $('#dlg').showModal();
  const show = k => {
    $('#cardpane').innerHTML = k ? copyPane(e, xs, 1) : refPane(e, xs);
    cardChart(e.card, e.foil, k ? xs : []);
  };
  const fanGo = wireFan($('#dlgbody .artfan'), xs, show, front);
  $('#dlgbody').onchange = null;
  $('#dlgbody').onclick = ev => {
    const pick = ev.target.closest('[data-copy-go]');
    if (pick) { fanGo(+pick.dataset.copyGo); $('#dlgbody .artfan').scrollIntoView({ behavior: calmMotion() ? 'auto' : 'smooth', block: 'nearest' }); return; }
    const shot = ev.target.closest('[data-media-open]');
    if (shot) openShot(e, x, +shot.dataset.mediaOpen);
  };
}
$('#dlg').addEventListener('close', () => { tradeView = null; });
$('#results').addEventListener('click', async ev => {
  const b = ev.target.closest('[data-interest-entry]');
  if (b) {  // o botão da listagem, com um exemplar livre: põe ele na negociação sem abrir o detalhe
    ev.stopPropagation();
    b.disabled = true;
    const e = entries[+b.dataset.interestEntry];
    try { await addInterest(e, freeOf(e)[0]?.id); } catch (err) { notice(err.message); b.disabled = false; }
    return;
  }
  const pick = ev.target.closest('[data-choose-entry]');
  if (pick) {  // com mais de um exemplar livre: o detalhe abre no primeiro, e a pessoa escolhe qual quer
    ev.stopPropagation();
    const e = entries[+pick.dataset.chooseEntry];
    openCard(e, freeOf(e)[0]?.id);
    return;
  }
  const el = ev.target.closest('[data-entry]');
  if (el) openCard(entries[+el.dataset.entry]);
});

// ---- detalhe da carta ----
// O detalhe é da impressão: o leque traz a imagem oficial na frente e, atrás, cada exemplar que você tem dela (de qualquer
// idioma ou acabamento), com a foto dele. O painel ao lado troca junto com a da frente: com a imagem oficial, a referência (o
// que é da carta, do catálogo); com um exemplar, o que é só daquela cópia (idioma, acabamento, de onde veio, o valor, as listas
// e a troca).
// o preço de mercado da carta num acabamento em cada coleta de preços, com o valor de cada exemplar quando você pegou (no dia
// da abertura, do cadastro, da troca ou de quando adicionou)
const chartPrices = new Map();  // os preços já buscados neste detalhe: trocar de exemplar não busca de novo
async function cardChart(card, foil, copies) {
  const wrap = $('#card-chart'), key = `${card}|${!!foil}`;
  let prices = chartPrices.get(key);
  if (!prices) {
    try { prices = await api(`/api/cards/${encodeURIComponent(card)}/prices?foil=${!!foil}`); }
    catch (err) { if (wrap.isConnected) patch(wrap, `<p class="muted chartempty">${esc(err.message)}</p>`); return; }
    chartPrices.set(key, prices);
  }
  if (!wrap.isConnected) return;  // o diálogo já mostra outro exemplar ou outra carta
  const days = new Map(prices.map(p => [p.day, { market: p.usd }]));
  for (const x of copies) {
    const run = x.run && S.runsAll.find(r => r.id === x.run);
    const when = (run ? run.recorded_at || run.created_at : x.added || '').slice(0, 10);
    if (!when || x.paid == null) continue;
    const v = days.get(when) || {};
    if (v.paid == null) v.paid = x.paid;
    days.set(when, v);
  }
  const rows = [...days].sort(([a], [b]) => a.localeCompare(b)).map(([day, v]) => ({ day, v }));
  const series = [{ key: 'market', label: 'Mercado', color: 'var(--s-now)' },
    ...(rows.some(r => r.v.paid != null) ? [{ key: 'paid', label: RO() ? `Quando @${S.viewAs.handle} pegou` : 'Quando você pegou', color: 'var(--s-open)', points: true }] : [])];
  patch($('#card-legend'), series.map(s => `<li><i style="--c:${s.color}"></i>${s.label}</li>`).join(''));
  if (!rows.length) { patch(wrap, '<p class="muted chartempty">Ainda não há preço desta carta.</p>'); return; }
  chartWidths.set(wrap, Math.round(wrap.getBoundingClientRect().width));
  const rate = () => S.meta.rates[S.cur] ?? 1;
  timeChart({ wrap, rows, series, display: v => v * rate(), fmt: v => money(v), axis: moneyAxis, what: 'Valor da carta' });
}
const chartSection = title => `<section class="cardchart"><div class="charthead"><b class="copieshead">${title}</b>
    <ul class="legend" id="card-legend"></ul></div>
    <div class="chartwrap" id="card-chart"><p class="muted chartempty">Carregando os preços…</p></div></section>`;
// a lista de chave e valor dos detalhes (como os ajustes do iOS): o rótulo à esquerda, o valor à direita; `strong`
// destaca a linha que vale para a cópia (o preço do acabamento dela)
const kv = (k, v, strong = false) => `<div${strong ? ' class="on"' : ''}><dt>${k}</dt><dd>${v}</dd></div>`;
const kvHead = (title, extra = '') => `<div class="kvhead"><b>${title}</b>${extra}</div>`;
// os exemplares da impressão: as cópias de todas as entradas da carta (cada entrada é um acabamento e um idioma), na ordem em
// que entraram; cada um leva a entrada dele em `e`
function printCopies(e) {
  const group = e.card ? entries.filter(o => o.card === e.card) : [];
  if (!group.some(o => o.foil === e.foil && o.lang === e.lang)) group.push(e);  // a carta de uma lista ou de uma pipeline, que não está na coleção
  return group.flatMap(o => o.copies.map(x => ({ ...x, e: o })))
    .sort((a, b) => (a.added || '').localeCompare(b.added || '') || a.id - b.id);
}
const copyTags = x => `${x.e.lang === 'pt' ? ' · PT' : ''}${x.e.foil ? ` · ${esc(G().foil_label)}` : ''}${x.condition ? ` · ${esc(x.condition)}` : ''}`;
const copyValue = x => x.e.price == null ? null : x.e.price * condFactor(x.condition);  // o exemplar no estado dele
const copyRun = x => x.runInfo || (x.run && S.runsAll.find(r => r.id === x.run));  // na negociação, a origem vem com o item
// ---- o leque: a imagem oficial na frente e os exemplares atrás; as setas, o teclado e o arrastar trazem o próximo para a
// frente, como um carrossel. Tocar no da frente o abre ampliado (HIG: páginas com o indicador de página, até ~10 pontos; mais
// que isso, o contador). O exemplar sem foto aparece com a imagem oficial do idioma dele ----
function fanCaption(xs, i) {
  if (!i) return 'Imagem oficial';
  const x = xs[i - 1];
  return `Exemplar ${i} de ${xs.length}${copyTags(x)}${copyCover(x) ? '' : ' · sem mídia'}`.replace(/&amp;/g, '&');
}
// o exemplar sem foto nem clipe: uma carta modelo, no tamanho da carta, que diz que falta a mídia. A imagem oficial ali
// passaria por foto do exemplar (o leque mostra as cópias de verdade); o dono já tem o atalho para adicionar
function noMediaCard(x, n) {
  return `<div class="nomediacard" role="img" aria-label="Exemplar ${n} sem foto nem clipe">
    <span class="nomediaicon" aria-hidden="true">${CAMERA}</span>
    <b>Sem foto deste exemplar</b>
    <span class="muted small">${esc(cardName(x.e.c, x.e.lang))}${copyTags(x)}</span>
    ${RO() || tradeView ? '' : '<button type="button" class="btn ghost small" data-media-add>+ Foto ou clipe</button>'}</div>`;
}
function fanHtml(e, xs) {
  const n = xs.length + 1, c = e.c;
  const dots = n <= 10 ? `<div class="fandots">${Array.from({ length: n }, (_, i) => `<button type="button" data-fan-go="${i}" aria-label="${i ? `Exemplar ${i}` : 'Imagem oficial'}"></button>`).join('')}</div>`
    : '<p class="fancount muted small"></p>';
  return `<div class="artfan" data-fan="0" data-fan-n="${n}">
    <div class="fanstage" tabindex="0" role="group" aria-roledescription="carrossel" aria-label="A imagem oficial e os seus exemplares: use as setas para trocar">
      <div class="art fancard${e.foil ? ' foil' : ''}" data-fan-i="0">${img(c, true, e.lang)}</div>
      ${xs.map((x, i) => { const cov = copyCover(x); return `<div class="art fancard${cov ? '' : ' nomedia'}" data-fan-i="${i + 1}">${!cov ? noMediaCard(x, i + 1)
        : cov.kind === 'clip' ? `<video src="${esc(cov.url)}" poster="${esc(cov.poster || '')}" muted loop playsinline preload="none" aria-label="Clipe do exemplar ${i + 1}"></video>
          <button type="button" class="fanplay" data-fan-play aria-label="Pausar o clipe">${PAUSE}</button>`
        : `<img src="${esc(cov.url)}" alt="Foto do exemplar ${i + 1}" loading="lazy" draggable="false">`}</div>`; }).join('')}
    </div>
    <button type="button" class="fanbtn prev" data-fan-step="-1" aria-label="Anterior">‹</button>
    <button type="button" class="fanbtn next" data-fan-step="1" aria-label="Próximo">›</button>
    <p class="fancap" aria-live="polite"></p>${dots}</div>`;
}
function fanShow(root, xs, i, onShow) {  // põe a foto `i` na frente; as outras vão para os lados, até duas de cada lado
  const n = +root.dataset.fanN;
  i = ((i % n) + n) % n;
  root.dataset.fan = i;
  root.querySelectorAll('.fancard').forEach(card => {
    let d = +card.dataset.fanI - i;
    if (d > n / 2) d -= n; else if (d < -n / 2) d += n;
    card.style.setProperty('--d', d);
    card.style.setProperty('--ad', Math.min(Math.abs(d), 3));
    card.classList.toggle('front', d === 0);
    card.toggleAttribute('inert', d !== 0);
    card.setAttribute('aria-hidden', d !== 0);
    const v = card.querySelector('video');  // o clipe toca só na frente, e não sozinho com o "reduzir movimento"
    if (v) { if (d === 0 && !calmMotion()) { v.preload = 'auto'; v.play().catch(() => {}); } else v.pause(); clipButton(card); }
  });
  root.querySelector('.fancap').textContent = root._caption ? root._caption(i) : fanCaption(xs, i);
  root.querySelectorAll('[data-fan-go]').forEach(b => b.setAttribute('aria-current', +b.dataset.fanGo === i));
  const count = root.querySelector('.fancount');
  if (count) count.textContent = `${i + 1} de ${n}`;
  onShow(i);
}
function wireFan(root, xs, onShow, start = 0) {
  const go = i => { if (i !== +root.dataset.fan || !root.dataset.shown) fanShow(root, xs, i, onShow); root.dataset.shown = '1'; };
  go(start);
  const stage = root.querySelector('.fanstage');
  const step = k => go((+root.dataset.fan + k + xs.length + 1) % (xs.length + 1));
  root.addEventListener('click', ev => {
    const b = ev.target.closest('[data-fan-step], [data-fan-go]');
    if (b) { b.dataset.fanStep ? step(+b.dataset.fanStep) : go(+b.dataset.fanGo); return; }
    const play = ev.target.closest('[data-fan-play]');  // o controle de parar e tocar o clipe (HIG: nada toca sem ele)
    if (play) { const v = play.parentElement.querySelector('video'); v.paused ? v.play().catch(() => {}) : v.pause(); clipButton(play.parentElement); return; }
    const front = ev.target.closest('.fancard.front:not(.nomedia)');  // a carta modelo não amplia: não há o que ver
    if (front && !stage.dataset.dragged) {
      const v = front.querySelector('video'), cap = root.querySelector('.fancap').textContent;
      if (v) { v.pause(); clipButton(front); mediaZoom({ kind: 'clip', url: v.getAttribute('src'), poster: v.getAttribute('poster') }, cap); }
      else photoZoom(front.querySelector('img').src, cap);
    }
    stage.dataset.dragged = '';
  });
  stage.addEventListener('keydown', ev => {
    if (ev.key === 'ArrowLeft') { ev.preventDefault(); step(-1); } else if (ev.key === 'ArrowRight') { ev.preventDefault(); step(1); }
    else if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); root.querySelector('.fancard.front')?.click(); }
  });
  let x0 = null;  // arrastar: só ao soltar (sem animar durante o arrasto)
  stage.addEventListener('pointerdown', ev => { x0 = ev.clientX; stage.dataset.dragged = ''; });
  stage.addEventListener('pointerup', ev => {
    if (x0 !== null && Math.abs(ev.clientX - x0) > 40) { stage.dataset.dragged = '1'; step(ev.clientX < x0 ? 1 : -1); }
    x0 = null;
  });
  return go;
}
// comparar ao identificar ou trocar uma carta: o mesmo leque, com duas cartas, a referência escolhida e o exemplar capturado (o
// recorte do vídeo ou da foto). As setas, o arrastar e os pontos trocam a da frente; tocar nela amplia. Sem carta escolhida, a
// referência é uma carta modelo que pede a escolha
function compareFanHtml(card, lang, crop, from) {
  const ref = card ? img(card, true, lang) : `<div class="nomediacard"><b>Escolha a carta</b><span class="muted small">numa sugestão ou pela busca</span></div>`;
  return `<div class="artfan comparefan" data-fan="0" data-fan-n="2">
    <div class="fanstage" tabindex="0" role="group" aria-roledescription="carrossel" aria-label="A referência e o exemplar capturado: use as setas para trocar">
      <div class="art fancard${card ? '' : ' nomedia'}" data-fan-i="0">${ref}</div>
      <div class="art fancard" data-fan-i="1"><img src="${esc(crop)}" alt="Recorte ${from}" draggable="false"></div>
    </div>
    <button type="button" class="fanbtn prev" data-fan-step="-1" aria-label="Anterior">‹</button>
    <button type="button" class="fanbtn next" data-fan-step="1" aria-label="Próximo">›</button>
    <p class="fancap" aria-live="polite"></p><div class="fandots"><button type="button" data-fan-go="0" aria-label="A referência"></button><button type="button" data-fan-go="1" aria-label="O exemplar capturado"></button></div></div>`;
}
function wireCompareFan(root, card, lang, from, start, onShow) {
  if (!root) return;
  root._caption = i => i ? `O exemplar capturado ${from}` : card ? 'A referência escolhida' : 'A referência';
  wireFan(root, [null], onShow, start);
}
// a foto ampliada (rola e dá para ampliar com o toque duplo, até o dobro: HIG, limites de ampliação) ou o clipe no player do
// navegador, com os controles (HIG, Playing video: o player do sistema, na proporção original). `acts` são as ações do dono
// embaixo (Usar como capa, Remover), cada uma `{ label, danger, run }`
function mediaZoom(m, caption, acts = []) {
  const z = document.createElement('dialog');
  z.className = 'dlg photozoom';
  const clip = m.kind === 'clip';
  z.innerHTML = `<button class="iconbtn close" type="button" aria-label="Fechar">✕</button>
    ${clip ? `<video class="zoomclip" src="${esc(m.url)}" poster="${esc(m.poster || '')}" controls muted loop playsinline${calmMotion() ? '' : ' autoplay'}></video>`
      : `<div class="zoomscroll"><img src="${esc(m.url)}" alt="${esc(caption)}" draggable="false"></div>`}
    <p class="muted small">${esc(caption)}${clip ? '' : ' · toque duas vezes para ampliar'}</p>
    ${acts.length ? `<div class="zoomacts">${acts.map((a, i) => `<button type="button" class="${a.danger ? 'linkbtn danger' : 'btn ghost small'}" data-act="${i}">${a.label}</button>`).join('')}</div>
      <p class="error" hidden></p>` : ''}`;
  document.body.appendChild(z);
  const img = z.querySelector('img');
  if (img) img.ondblclick = () => z.classList.toggle('zoomed');
  z.querySelector('.close').onclick = () => z.close();
  z.addEventListener('click', async ev => {
    if (ev.target === z) { z.close(); return; }
    const b = ev.target.closest('[data-act]');
    if (!b) return;
    b.disabled = true;
    try { await acts[+b.dataset.act].run(); z.close(); }
    catch (err) {  // sem mensagem: a pessoa desistiu na confirmação
      b.disabled = false;
      if (err.message) { const p = z.querySelector('.error'); p.textContent = err.message; p.hidden = false; }
    }
  });
  z.addEventListener('close', () => z.remove());
  z.showModal();
}
const photoZoom = (src, caption) => mediaZoom({ kind: 'photo', url: src }, caption);
// ---- a mídia do exemplar: o recorte do scan, as fotos e os clipes (media.py). O clipe é um MP4 mudo em loop ----
const ROLE_LABEL = { frente: 'Frente', verso: 'Verso', detalhe: 'Detalhe', reflexo: 'Reflexo' };
const calmMotion = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const PLAY = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z"/></svg>';
const PAUSE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/></svg>';
function clipButton(card) {  // o botão do clipe do leque diz o que ele faz agora: pausar ou tocar
  const v = card.querySelector('video'), b = card.querySelector('[data-fan-play]');
  if (!v || !b) return;
  const playing = !v.paused || (v.autoplay && v.readyState < 2 && card.classList.contains('front') && !calmMotion());
  b.innerHTML = playing ? PAUSE : PLAY;
  b.setAttribute('aria-label', playing ? 'Pausar o clipe' : 'Tocar o clipe');
  v.onplay = v.onpause = () => clipButton(card);
}
// tudo o que mostra o exemplar, na ordem: o recorte do scan (a primeira foto dele, que não sai), depois as fotos e os clipes
function copyShots(x) {
  const media = x.media || [];
  const scan = x.crop ? [{ id: null, kind: 'photo', url: x.crop, poster: x.crop, scan: true, cover: !media.some(m => m.cover) }] : [];
  return [...scan, ...media];
}
function copyCover(x) {  // a capa: a escolhida, o recorte do scan ou a primeira mídia
  const all = copyShots(x);
  return all.find(m => m.cover) || all[0] || null;
}
const clipTime = s => `0:${String(Math.max(1, Math.round(s || 0))).padStart(2, '0')}`;
const mediaLabel = m => `${m.kind === 'clip' ? 'Clipe' : 'Foto'}${m.scan ? ' do scan' : ''}${m.role ? ` · ${ROLE_LABEL[m.role] || m.role}` : ''}`;
function mediaSection(x, own) {  // "Fotos e clipes" no exemplar: a grade, como a do app Fotos, e o "+ Adicionar" do dono
  const all = copyShots(x), cov = copyCover(x);
  if (!all.length && !own) return '';
  return kvHead('Fotos e clipes', own ? '<button class="btn ghost small" data-media-add>+ Adicionar</button>' : '')
    + (all.length ? `<ul class="mediagrid">${all.map((m, k) => `<li><button type="button" class="mediathumb" data-media-open="${k}" aria-label="${esc(mediaLabel(m))}${m === cov ? ', a capa' : ''}">
        <img src="${esc(m.poster || m.url)}" alt="" loading="lazy" draggable="false">
        ${m.kind === 'clip' ? `<span class="mediabadge">${PLAY}${clipTime(m.duration)}</span>` : ''}
        ${m === cov && all.length > 1 ? '<span class="mediacover">Capa</span>' : ''}</button></li>`).join('')}</ul>`
      : '<p class="kvnote">Ainda sem fotos deste exemplar. A frente, o verso e um clipe da carta inclinando mostram o estado: o brilho da foil e os riscos aparecem com a luz.</p>')
    + (own && x.clip_ok ? `<p class="kvnote">O vídeo da ${x.run ? `pipeline #${x.run}` : 'pipeline'} ainda está aqui: <button type="button" class="linkbtn" data-clip-make>Tirar o clipe da carta do vídeo</button>
        (só a carta, endireitada e sem som).</p>` : '');
}
function openShot(e, x, k) {  // a mídia ampliada; o dono escolhe a capa ou tira a mídia ali
  const all = copyShots(x), m = all[k], cov = copyCover(x), own = !RO() && !tradeView;
  const acts = !own ? [] : [
    ...(m === cov ? [] : [{ label: 'Usar como capa', run: async () => { await api(`/api/collection/${x.id}/cover`, json({ media: m.id }, 'PUT')); await reopenCard(e, x.id); } }]),
    ...(m.scan ? [] : [{ label: 'Remover', danger: true, run: async () => {
      if (!await ask(`Remover ${m.kind === 'clip' ? 'este clipe' : 'esta foto'} do exemplar?`, { ok: 'Remover', danger: true })) throw new Error('');
      await api(`/api/media/${m.id}`, { method: 'DELETE' }); await reopenCard(e, x.id); } }])];
  mediaZoom(m, `${mediaLabel(m)}${m === cov ? ' · capa' : ''}`, acts);
}
function mediaForm(e, x) {  // mandar uma foto ou um clipe do exemplar: o arquivo, o que ele mostra e o envio
  let file = null;
  $('#dlgbody').innerHTML = `<form class="editcard" id="media-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Foto ou clipe do exemplar</h2>
      ${copyPreview(e.c, e.lang, `<div class="muted">${esc(langLabel(e.lang))}${e.foil ? ` · ${esc(G().foil_label)}` : ''}${x.condition ? ` · ${esc(x.condition)}` : ''}</div>`)}
      <div class="mediapick" id="media-preview" hidden></div>
      <p class="mediachoose"><button type="button" class="btn ghost" id="media-choose">Escolher foto ou vídeo</button></p>
      <input type="file" id="media-file" accept="image/*,video/*" hidden>
      <div class="kv formrows">${setRow('<label for="media-role">Mostra</label>', `<select id="media-role"><option value="">Não dizer</option>
        ${Object.entries(ROLE_LABEL).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select>`)}</div>
      <p class="muted">Quem vê a sua coleção vê a mídia. A foto sai sem a localização e os dados da câmera, e o clipe sem som,
        com até 15 segundos. Para mostrar o estado, filme a carta inclinando devagar perto de uma luz.</p>
      <p class="muted small" id="media-progress" aria-live="polite" hidden></p>
      <div class="actions"><button class="btn ghost" type="button" id="media-back">Voltar</button>
        <button class="btn" id="media-save" disabled>Enviar</button></div>
      <p class="error" id="media-error" hidden></p>
    </form>`;
  $('#dlg').className = 'dlg narrow';
  $('#dlgbody').onclick = null;
  $('#media-back').onclick = () => openCard(e, x.id);
  $('#media-choose').onclick = () => $('#media-file').click();
  $('#media-file').onchange = () => {
    file = $('#media-file').files[0] || null;
    if (!file) return;
    const url = URL.createObjectURL(file), clip = file.type.startsWith('video/');
    $('#media-preview').innerHTML = clip ? `<video src="${url}" muted loop playsinline autoplay controls></video>` : `<img src="${url}" alt="A foto escolhida">`;
    $('#media-preview').hidden = false;
    $('#media-choose').textContent = 'Escolher outro arquivo';
    if (!$('#media-role').value) $('#media-role').value = clip ? 'reflexo' : '';
    $('#media-save').disabled = false;
  };
  $('#media-form').onsubmit = async ev => {
    ev.preventDefault();
    if (!file) return;
    $('#media-save').disabled = true;
    $('#media-error').hidden = true;
    const prog = $('#media-progress');
    prog.hidden = false;
    try {
      const id = await uploadVideo(file, n => { prog.textContent = `Enviando… ${Math.round(n / file.size * 100)}%`; });
      prog.textContent = file.type.startsWith('video/') ? 'Preparando o clipe…' : 'Preparando a foto…';
      await api(`/api/collection/${x.id}/media`, json({ upload: id, role: $('#media-role').value || null }));
      await reopenCard(e, x.id);
    } catch (err) { prog.hidden = true; $('#media-error').textContent = err.message; $('#media-error').hidden = false; $('#media-save').disabled = false; }
  };
}
// um exemplar na lista da referência: a foto, o idioma e o acabamento, de onde veio, se está reservado e o valor de hoje;
// tocar leva ao exemplar
function copyRow(x, n) {
  const run = copyRun(x);
  const from = x.run ? `${run?.kind === 'cadastro' ? 'Cadastro' : 'Abertura'} #${x.run}` : run ? (run.kind === 'cadastro' ? 'Cadastro' : 'Abertura')
    : x.received ? 'Recebido numa troca' : 'Posto à mão';
  const state = x.trade ? 'na negociação' : x.lists?.length || x.locked ? `${LOCK} reservado` : '';
  return `<li><button type="button" class="copypick" data-copy-go="${n}" aria-label="Ver o exemplar ${n}">
    <span class="copythumb${copyCover(x) ? '' : ' nomedia'}">${copyCover(x) ? `<img src="${esc(copyCover(x).poster || copyCover(x).url)}" alt="" loading="lazy" draggable="false">` : CAMERA}</span>
    <span class="copybody"><span><b>Exemplar ${n}</b>${copyTags(x)}</span>
      <span class="muted small">${from} · ${dt(run ? run.recorded_at || run.created_at : x.added).slice(0, 10)}${state ? ` · ${state}` : ''}</span></span>
    <span class="num copyval">${money(copyValue(x))}</span></button></li>`;
}
function refPane(e, xs) {  // a referência: o que é da carta (o catálogo), igual para todos os exemplares
  const c = e.c, r = rar(c.rarity), fl = G().foil_label, own = !RO() && !tradeView;
  // o deck conta pelo nome: as outras impressões da mesma carta aparecem aqui, com a quantidade de cada uma (na negociação,
  // não: o detalhe mostra só o exemplar que está nela)
  const same = o => o.c.name === c.name && (o.c.version || '') === (c.version || '');
  const others = tradeView ? [] : entries.filter(o => o.card !== e.card && same(o));
  const total = xs.reduce((s, x) => s + (copyValue(x) ?? 0), 0);
  return `<h2>${esc(cardName(c, e.lang))}${e.lang === 'pt' ? ` ${LANG_PT}` : ''}</h2>
    <p class="sub">${esc(c.version || (e.lang === 'pt' && c.name_pt && c.name_pt !== c.name ? `em inglês: ${c.name}` : ''))}</p>
    <dl class="kv">
      ${kv('Set', `<span class="setref">${setIcon(c.set, 'seticon small')}${esc(setTitle(c.set))}</span>`)}
      ${kv('Número', `<span class="num">${esc(c.number)}</span>`)}
      ${yearOf(c.set) ? kv('Ano', yearOf(c.set)) : ''}
      ${kv('Raridade', `<span class="rar" style="--c:${r.color};font-size:14px;color:var(--text)"><i></i>${esc(r.label)}</span>`)}
      ${kv(esc(G().color_label), esc(inkLabel(c.ink)))}
      ${kv(curGame() === 'pokemon' ? 'Categoria' : 'Tipo', `${esc(typeLabel(c.type))}${c.cost != null ? ` · custo ${c.cost}` : ''}`)}
    </dl>
    ${kvHead('Preço de hoje', c.tcg ? `<a class="linkbtn" href="${esc(c.tcg)}" target="_blank" rel="noopener">TCGplayer ↗</a>` : '')}
    <dl class="kv">
      ${kv('Normal', money(c.usd), !xs.length && !e.foil)}
      ${kv(esc(fl), money(c.usd_foil), !xs.length && e.foil)}
      ${xs.length && !tradeView ? kv('Na coleção', `${xs.length} × · ${money(total)}`) : ''}
      ${others.length ? kv('Outras impressões', others.map(o => `<button type="button" class="linkbtn" data-other-entry="${entries.indexOf(o)}">${esc(shortCode(o.c.set))} ${esc(o.c.number)}${o.lang === 'pt' ? ' · PT' : ''}${o.foil ? ` · ${esc(fl)}` : ''} · ${o.qty} ×</button>`).join('<br>')) : ''}
      ${others.length ? kv('Ao todo, pelo nome', `${xs.length + others.reduce((n, o) => n + o.qty, 0)} ×`) : ''}
    </dl>
    ${own || tradeView ? '' : refInterest(xs)}
    ${openFrom && !tradeView ? listHere(e) : ''}
    <p class="error" id="copy-error" hidden></p>
    ${chartSection(`Valor da carta${e.foil ? ` (${esc(fl.toLowerCase())})` : ''}`)}
    ${xs.length || own ? kvHead(tradeView ? 'Na negociação' : 'Exemplares', own ? '<button class="btn ghost small" data-copy-more>+ Mais um</button>' : '') : ''}
    ${xs.length ? `<ul class="copies">${xs.map((x, i) => copyRow(x, i + 1)).join('')}</ul>` : ''}`;
}
function copyPane(e, xs, i) {  // o exemplar: o que é só desta cópia
  const x = xs[i - 1], o = x.e, c = o.c, own = !RO() && !tradeView, fl = G().foil_label, run = copyRun(x), cadastro = run?.kind === 'cadastro';
  const inVideo = x.t != null && !run?.photo;
  // na negociação, o exemplar da outra pessoa diz de onde veio, sem a pipeline dela (o link seria para uma das suas)
  // o vídeo abre parado na carta: no instante em que ela aparece inteira (pela carta do scan) ou, sem ela, no começo da carta
  const toRun = label => `<a href="${ownerLink(`#/pipelines/${x.run}${inVideo ? `?t=${x.t}${x.uid ? `&carta=${encodeURIComponent(x.uid)}` : ''}` : ''}`)}"
    onclick="document.getElementById('dlg').close()" title="${inVideo ? 'Ver a carta no vídeo original' : 'Ver a pipeline'}">${label}</a>`;
  const where = x.run ? `${toRun(`${cadastro ? 'Cadastro' : 'Abertura'} #${x.run}`)} · ${dt(run?.recorded_at || run?.created_at)}`
    : run ? `${run.kind === 'cadastro' ? 'Cadastro' : run.kind === 'lacrados' ? 'Selados' : 'Abertura'} · ${dt(run.recorded_at)}`
    : x.received ? `Recebido ${x.received === true ? 'numa troca' : `na ${tradeLink(x.received)}`} em ${dt(x.added)}` : `Posto à mão em ${dt(x.added)}`;
  // o trecho em que a carta aparece no vídeo: do primeiro ao último quadro em que foi vista
  const sec = v => v.toLocaleString('pt-BR', { maximumFractionDigits: 1 });
  const span = x.t_end != null && x.t_end - x.t >= 0.05 ? `${sec(x.t)}–${sec(x.t_end)}` : nf.format(x.t);
  const place = x.run ? `${x.pack ? `booster ${x.pack}, ` : ''}carta ${x.slot}${inVideo ? ` · ${toRun(`▶ ${span} s`)}` : ''}` : '';
  const d = x.paid != null && o.price != null ? o.price - x.paid : 0;
  const trade = tradeView ? tradeSide(tradeView.t, tradeView.i)
    : own
    ? x.lists?.length ? kv('Troca', `<span class="nowrap">${LOCK} Reservado</span> <button class="linkbtn" data-copy-free="${x.id}">Liberar</button>`)
      : x.freed ? kv('Troca', `Liberado, mesmo numa lista <button class="linkbtn" data-copy-lock="${x.id}">Reservar</button>`)
      : kv('Troca', 'Livre')
    : kv('Situação', x.locked ? `${LOCK} Reservado numa lista` : 'Livre');
  return `<h2>${esc(cardName(c, o.lang))}${o.lang === 'pt' ? ` ${LANG_PT}` : ''}</h2>
    <p class="sub">${c.version ? `${esc(c.version)} · ` : ''}${tradeView ? (tradeView.i.owner === tradeView.t.other.id ? `Exemplar de @${esc(tradeView.t.other.handle)}` : 'O seu exemplar')
      : `Exemplar ${i} de ${xs.length}${own ? '' : ` · de @${esc(S.viewAs.handle)}`}`}</p>
    ${mediaSection(x, own)}
    ${kvHead('Este exemplar', own ? `<span class="copyactions"><button class="linkbtn" data-copy-edit="${x.id}">Editar</button>
      <button class="linkbtn danger" data-copy-del="${x.id}">Remover</button></span>` : '')}
    <dl class="kv">
      ${G().langs.includes('pt') ? kv('Idioma', langLabel(o.lang)) : ''}
      ${kv('Acabamento', o.foil ? `<span class="foilpill">${foilTag()}</span> ${esc(fl)}` : c.finish === 'holo' ? '<span class="foilpill holo">HOLO</span> Holo' : 'Normal')}
      ${kv('Estado', x.condition ? `${condPill(x.condition)} ${esc(condOf(x.condition)?.label || '')}${x.condition_by === 'ia' ? ' <span class="muted">· sugerido pela IA</span>' : ''}`
        : '<span class="muted">Não informado</span>')}
      ${kv('Origem', where)}
      ${place ? kv(run?.photo ? 'Na foto' : 'No vídeo', place) : ''}
      ${x.edited ? kv('Corrigido', `na coleção em ${dt(x.edited)}`) : ''}
    </dl>
    ${own ? copyLists(x) : ''}
    ${own ? copyStorage(x) : x.storage && !tradeView ? kvHead('Guardado') + `<dl class="kv">${kv('Em', esc(x.storage.name))}</dl>` : ''}
    ${kvHead(tradeView ? 'Na negociação' : 'Troca')}
    <dl class="kv">${trade}${x.trade && !tradeView ? kv('Negociação', tradeLink(x.trade)) : ''}</dl>
    ${own || tradeView ? '' : copyInterest(x)}
    ${tradeView && tradeView.i.owner !== tradeView.t.other.id && x.id ? `<p class="kvnote"><a href="#/colecao?jogo=${esc(curGame())}&carta=${encodeURIComponent(o.card)}${o.foil ? '&foil=1' : ''}${o.lang ? `&idioma=${esc(o.lang)}` : ''}&exemplar=${x.id}"
      onclick="document.getElementById('dlg').close()">Abrir na sua coleção</a> para editar o exemplar, as fotos e as listas.</p>` : ''}
    <p class="error" id="copy-error" hidden></p>
    ${kvHead('Valor')}
    <dl class="kv">
      ${x.condition && x.condition !== 'NM' ? kv(`Hoje, ${esc(x.condition)}`, `<span class="muted small">estimado</span> ${money(copyValue(x))}`, true) + kv('Mercado (NM)', money(o.price))
        : kv('Hoje', money(o.price), true)}
      ${tradeView && x.paid == null ? '' : kv(cadastro ? 'No cadastro' : x.run ? 'Na abertura' : x.received ? 'Quando recebido' : 'Quando posto', `${money(x.paid)}${x.paid ? ` <span class="${cls(d)}">${pctTxt(o.price, x.paid)}</span>` : ''}`)}
    </dl>
    ${chartSection(`Valor da carta${o.foil ? ` (${esc(fl.toLowerCase())})` : ''}`)}`;
}
// no perfil de outra pessoa: o interesse vai para este exemplar (o estado e as fotos dele), não para qualquer cópia
function copyInterest(x) {
  const t = S.viewAs && openTradeWith(S.viewAs.id), who = esc(S.viewAs.handle);
  if (!S.me?.user) return '<div class="cardactions"><button class="btn" data-interest>Entrar para negociar</button></div>';
  if (x.trade && t) return `<div class="cardactions"><a class="btn ghost tileint on" href="${tradeHref(t.id)}">✓ Na negociação</a></div>`;
  if (x.locked) return `<p class="muted small tradehint">@${who} guarda este exemplar numa lista: ele não entra em negociação.</p>`;
  return `<div class="cardactions"><button class="btn" data-interest>Tenho interesse neste</button></div>
    <p class="muted small tradehint">Põe este exemplar na sua negociação com @${who}, com o estado e as fotos dele.</p>`;
}
// o detalhe aberto pela página de uma lista: a quantidade desta carta nela (o − e o + do deck; na coleção, pôr ou tirar).
// É o controle da lista de onde a pessoa veio; em qual lista cada exemplar fica é no exemplar
function listHere(e) {
  const l = S.lists?.lists.find(x => x.id === openFrom.list);
  if (!l) return '';
  const side = openFrom.side, m = listMember(l, e.card, e.c, S.lists.cards, side), card = esc(m ? m.card : e.card);
  const btn = (n, label, text) => `<button type="button" class="iconbtn small" data-here-qty="${n}" data-card="${card}" aria-label="${label}">${text}</button>`;
  const value = l.kind === 'deck'
    ? `<span class="stepper">${m ? btn(m.qty - 1, 'Uma cópia a menos', '−') : ''}<span class="num">${m ? `${m.have} de ${m.qty}` : 'fora'}</span>${btn((m?.qty || 0) + 1, 'Uma cópia a mais', '+')}</span>`
    : m ? `<span class="muted">${m.have ? 'tem' : 'falta'}</span> <button type="button" class="linkbtn danger" data-here-qty="0" data-card="${card}">Tirar</button>`
      : `<button type="button" class="linkbtn" data-here-qty="1" data-card="${card}">Pôr na lista</button>`;
  return kvHead(`Na lista “${esc(l.name)}”${side ? ' · side' : ''}`) + `<dl class="kv">${kv(l.kind === 'deck' ? 'Cópias no deck' : 'Na coleção', value)}</dl>`;
}
// as suas listas, no exemplar: a chave diz se ESTE exemplar fica na lista. Ligar põe a carta na lista, se faltar (no deck
// cheio, mais uma cópia), e a lista pega este antes dos outros; desligar tira só este: a lista continua pedindo a carta
// e fica com outro exemplar, se houver
function copyLists(x) {
  const ls = S.lists?.lists || [];
  const info = infoBtn('Ligada, a lista fica com este exemplar (a carta entra nela, se faltar). Desligada, a lista não usa este exemplar: continua pedindo a carta e pega outro, se você tiver. Numa lista exclusiva (a chave roxa) o exemplar fica só nela, então ligar uma desliga as outras. A quantidade de cada carta muda na página da lista.');
  if (!ls.length) return kvHead('Listas') + '<p class="kvnote">Crie uma lista (uma coleção para completar ou um deck) para pôr este exemplar nela. <a class="linkbtn" href="#/colecao/listas?jogo=' + S.game + '" data-close>+ Nova lista</a></p>';
  return kvHead(`Listas${info}`, '<span class="muted small" id="lists-state" aria-live="polite"></span>') + cardListsDl(ls.map(l => {
    const on = (x.placed || []).includes(l.id), side = (x.side || []).includes(l.id);
    return kv(`<a href="#/colecao/listas/${l.id}?jogo=${S.game}" data-close>${esc(l.name)}</a>${side ? ' <span class="muted">· side</span>' : ''}`,
      `${l.exclusive ? '<span class="excltag">exclusiva</span>' : ''}<input type="checkbox" role="switch" class="switch${l.exclusive ? ' excl' : ''}" data-copy-list="${l.id}" data-excl="${l.exclusive ? 1 : 0}" ${on ? 'checked' : ''} aria-label="Este exemplar fica em ${esc(l.name)}${l.exclusive ? ' (exclusiva: sai das outras)' : ''}">`);
  }));
}
// onde o exemplar está guardado (um lugar só): o menu com os seus lugares do jogo, e a página e o bolso no fichário
function copyStorage(x) {
  const ss = S.storages || [], at = x.storage;
  const slot = at?.page ? ` <span class="muted small">· página ${at.page}${at.slot ? `, bolso ${at.slot}` : ''}</span>` : '';
  if (!ss.length && !at) return kvHead('Guardado') + `<p class="kvnote">Diga onde as cartas ficam (o fichário preto, a caixa azul) em <a class="linkbtn" href="#/colecao/listas?jogo=${S.game}" data-close>Listas › Armazenamento</a>.</p>`;
  return kvHead('Guardado') + `<dl class="kv">${kv('<label for="copy-storage">Em</label>', `<select id="copy-storage" data-copy-storage="${x.id}">
    <option value="">Em nenhum lugar</option>${ss.map(st => `<option value="${st.id}" ${at?.id === st.id ? 'selected' : ''}>${esc(st.name)}</option>`).join('')}</select>${slot}`)}</dl>`;
}
document.addEventListener('change', async ev => {
  const sel = ev.target.closest('[data-copy-storage]');
  if (!sel) return;
  try {
    await api(`/api/collection/${sel.dataset.copyStorage}/storage`, json({ storage: sel.value ? +sel.value : null }, 'PUT'));
    loadStorages();
    refresh();
  } catch (e) { notice(e.message); }
});
function openCard(e, copyId = null) {
  // a entrada de agora: a atualização da coleção refaz as entradas, e a que veio pode ser a de antes
  e = entries.find(o => o.card === e.card && o.foil === e.foil && o.lang === e.lang) || e;
  if (openEntry?.card !== e.card) chartPrices.clear();
  openEntry = e;
  const c = e.c;
  const xs = printCopies(e);
  $('#dlgbody').innerHTML = `
    <button class="iconbtn close" onclick="document.getElementById('dlg').close()" aria-label="Fechar">✕</button>
    <div class="body">
      ${xs.length ? fanHtml(e, xs) : `<div class="art${e.foil ? ' foil' : ''}">${img(c, true, e.lang)}</div>`}
      <div id="cardpane"></div>
    </div>`;
  $('#dlg').className = 'dlg';
  if (!$('#dlg').open) $('#dlg').showModal();
  const show = i => {  // o painel da frente do leque: a referência (0) ou o exemplar i
    if (listsWait.changes.size) flushListsNow?.();  // trocar de exemplar manda já o que estava esperando
    openCopy = i ? xs[i - 1] : null;
    $('#cardpane').innerHTML = i ? copyPane(e, xs, i) : refPane(e, xs);
    syncUrl();
    if (openCopy) cardChart(e.card, openCopy.e.foil, [openCopy]);
    else cardChart(e.card || c.id, e.foil, xs.filter(y => y.e.foil === e.foil));
  };
  const start = xs.findIndex(x => x.id === copyId) + 1;
  const fanGo = xs.length ? wireFan($('#dlgbody .artfan'), xs, show, start) : (show(0), null);
  redrawPane = () => show(openCopy ? xs.indexOf(openCopy) + 1 : 0);  // as listas chegaram depois (o detalhe aberto pelo endereço)
  const toFan = () => $('#dlgbody .artfan').scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'nearest' });
  const reopen = () => reopenCard(e, openCopy?.id);
  // as chaves das listas no exemplar: a chave muda na hora, e as trocas se juntam num envio só, um pouco depois do último
  // toque (quem liga e desliga rápido mandava um pedido por toque, e o detalhe redesenhado no meio voltava as chaves).
  // Um envio por vez; o que mudar enquanto ele vai segue no próximo, e o detalhe só se redesenha quando nada falta enviar
  const listState = text => { const el = $('#lists-state'); if (el) el.textContent = text; };
  const flushLists = async () => {
    clearTimeout(listsWait.timer);
    if (listsWait.busy || !listsWait.changes.size) return;
    const copyId = listsWait.copy, changes = [...listsWait.changes].map(([list, inside]) => ({ list, inside }));
    listsWait.changes.clear();
    listsWait.busy = true;
    listState('Salvando…');
    let failed = null;
    try { await api(`/api/collection/${copyId}/lists`, json({ changes }, 'PUT')); S.offers = null; }
    catch (err) { failed = err; }
    listsWait.busy = false;
    if (listsWait.changes.size) { flushLists(); return; }  // mudou mais enquanto salvava: manda antes de redesenhar
    redrawPane = null;  // o loadLists redesenharia o painel com os exemplares de antes
    await loadLists();
    if ($('#dlg').open && openEntry) await reopenCard(openEntry, openCopy?.id);
    else await refresh(true);
    listState(failed ? '' : 'Salvo');
    if (failed) { $('#copy-error').textContent = failed.message; $('#copy-error').hidden = false; }
  };
  flushListsNow = flushLists;
  $('#dlgbody').onchange = ev => {
    const sw = ev.target.closest('[data-copy-list]');
    if (!sw || !openCopy) return;
    if (listsWait.changes.size && listsWait.copy !== openCopy.id) flushLists();  // a troca de outro exemplar vai antes
    listsWait.copy = openCopy.id;
    listsWait.changes.delete(+sw.dataset.copyList);  // a ordem é a do último toque (a exclusiva tira das outras)
    listsWait.changes.set(+sw.dataset.copyList, sw.checked);
    if (sw.checked) {  // a tela já mostra a regra da exclusiva: ligar uma exclusiva desliga as outras; ligar outra desliga a exclusiva
      const excl = sw.dataset.excl === '1';
      $('#dlgbody').querySelectorAll('[data-copy-list]').forEach(o => {
        if (o !== sw && o.checked && (excl || o.dataset.excl === '1')) o.checked = false;  // o servidor faz o mesmo ao salvar
      });
    }
    listState('…');
    clearTimeout(listsWait.timer);
    listsWait.timer = setTimeout(flushLists, 700);
  };
  $('#dlgbody').onclick = async ev => {
    const pick = ev.target.closest('[data-copy-go]');  // o exemplar da lista vem para a frente do leque, com os dados dele
    if (pick && fanGo) { fanGo(+pick.dataset.copyGo); toFan(); return; }
    const shot = ev.target.closest('[data-media-open]');
    if (shot && openCopy) { openShot(e, openCopy, +shot.dataset.mediaOpen); return; }
    if (ev.target.closest('[data-media-add]') && openCopy) { mediaForm(openCopy.e, openCopy); return; }
    const mk = ev.target.closest('[data-clip-make]');
    if (mk && openCopy) {  // o clipe do vídeo da pipeline, sob demanda (o cadastro e as aberturas de antes do passo clips)
      const x = openCopy;
      mk.disabled = true;
      mk.textContent = 'Recortando o clipe…';
      try { await api(`/api/collection/${x.id}/clip`, { method: 'POST' }); await reopenCard(x.e, x.id); }
      catch (err) { mk.disabled = false; mk.textContent = 'Tirar o clipe da carta do vídeo'; $('#copy-error').textContent = err.message; $('#copy-error').hidden = false; }
      return;
    }
    const here = ev.target.closest('[data-here-qty]');
    if (here && openFrom) {  // a quantidade da carta na lista de onde o detalhe veio
      here.disabled = true;
      try { await api(`/api/lists/${openFrom.list}/cards/${encodeURIComponent(here.dataset.card)}`, json({ qty: Math.max(0, +here.dataset.hereQty), side: openFrom.side }, 'PUT')); S.offers = null; await loadLists(); if (LV) loadBrowse(); await reopen(); }
      catch (err) { here.disabled = false; $('#copy-error').textContent = err.message; $('#copy-error').hidden = false; }
      return;
    }
    const b = ev.target.closest('[data-copy-edit], [data-copy-del], [data-copy-more], [data-interest], [data-copy-free], [data-copy-lock], [data-other-entry]');
    if (!b) return;
    if (b.dataset.otherEntry) { openCard(entries[+b.dataset.otherEntry]); return; }
    const fail = err => { $('#copy-error').textContent = err.message; $('#copy-error').hidden = false; };
    const copy = id => xs.find(x => String(x.id) === id);
    if (b.dataset.copyFree || b.dataset.copyLock) {  // liberar para troca o exemplar que completa uma lista, ou reservar de novo
      try { await api(`/api/collection/${b.dataset.copyFree || b.dataset.copyLock}/tradable`, json({ tradable: !!b.dataset.copyFree }, 'PUT')); await reopen(); }
      catch (err) { fail(err); }
      return;
    }
    if (b.dataset.interest !== undefined) {  // no exemplar, o interesse vai para o acabamento e o idioma dele
      b.disabled = true;
      try {
        if (await addInterest(openCopy?.e || e, openCopy?.id)) await reopen();
      } catch (err) { fail(err); b.disabled = false; }
      return;
    }
    if (b.dataset.copyEdit) { const x = copy(b.dataset.copyEdit); editCopy(x.e, x); return; }
    try {
      if (b.dataset.copyDel) {
        const x = copy(b.dataset.copyDel);
        if (!await ask(`Remover este exemplar de “${cardName(c, x.e.lang)}” da coleção?`, { ok: 'Remover', danger: true,
          text: x.run ? 'A pipeline e o vídeo continuam com ele; reprocessar não traz a carta de volta.' : '' })) return;
        await api(`/api/collection/${x.id}`, { method: 'DELETE' });
        await reopenCard(e);
      } else {  // mais um exemplar, no acabamento e no idioma da carta aberta: abre nele, para corrigir o que for preciso
        const { ids } = await api('/api/collection', json({ card: e.card, foil: e.foil, lang: e.lang }));
        await reopenCard(e, ids?.[0]);
      }
    } catch (err) { fail(err); }
  };
}
// depois de mudar a coleção: o detalhe mostra a carta como ficou, no mesmo exemplar (ou fecha, se a carta saiu)
async function reopenCard(e, copyId = null) {
  await refresh(true);
  const now = entries.find(x => x.card === e.card && x.foil === e.foil && x.lang === e.lang) || entries.find(x => x.card === e.card);
  if (now) openCard(now, copyId);
  else if (e.c && !e.qty) openCard(e);  // a carta de uma lista, que você ainda não tem
  else $('#dlg').close();
}

// ---- a coleção editada à mão: buscar no catálogo, adicionar, corrigir uma cópia ----
function cardSearch(box, game, onPick, focus = true) {  // a busca no catálogo do jogo; cada resultado chama onPick(carta)
  box.innerHTML = `<input type="search" class="cardq" placeholder="Nome ou número (ex.: ${{ lorcana: '1/169', magic: 'FRA/12', pokemon: 'sv01/25' }[game]})" aria-label="Buscar no catálogo">
    <ul class="pickcards" aria-live="polite"></ul>`;
  const input = box.querySelector('input'), list = box.querySelector('ul');
  let found = [], seq = 0, wait = null;
  const search = async () => {
    const q = input.value.trim(), mine = ++seq;
    if (q.length < 2) { found = []; list.innerHTML = ''; return; }
    try { found = await api(`/api/cards?game=${game}&q=${encodeURIComponent(q)}`); } catch (e) { list.innerHTML = `<li class="muted">${esc(e.message)}</li>`; return; }
    if (mine !== seq) return;  // chegou a resposta de uma busca mais antiga
    list.innerHTML = found.length ? found.map((c, i) => `<li><button type="button" data-pick="${i}">${img(c)}
      <span class="pickinfo"><b>${esc(c.name)}</b>${c.version ? ` <span class="muted">${esc(c.version)}</span>` : ''}
        <span class="muted small">${esc(shortCode(c.set))}/${esc(c.number)} · ${esc(rar(c.rarity, game).label)} · ${money(c.usd)}${c.usd_foil != null ? ` · ${esc(G(game).foil_label.toLowerCase())} ${money(c.usd_foil)}` : ''}</span></span></button></li>`).join('')
      : '<li class="muted">Nenhuma carta encontrada. Os sets de Magic e Pokémon aparecem depois de baixados (aba Sets).</li>';
  };
  input.oninput = () => { clearTimeout(wait); wait = setTimeout(search, 250); };
  list.onclick = ev => { const b = ev.target.closest('[data-pick]'); if (b) onPick(found[+b.dataset.pick]); };
  if (focus) input.focus();
}
// o formulário como os do iPhone: um grupo de linhas, o rótulo à esquerda e o controle à direita (a chave só aqui)
const formSwitch = (id, label, on, disabled = false, info = '') => setRow(`<label for="${id}">${label}</label>${info ? infoBtn(info) : ''}`,
  `<input type="checkbox" role="switch" class="switch" id="${id}" ${on ? 'checked' : ''} ${disabled ? 'disabled' : ''}>`);
const qtyStepper = (id, v = 1) => `<span class="stepper qtystep"><button type="button" class="iconbtn small" data-step="-1" aria-label="Uma a menos">−</button>
  <input type="number" id="${id}" min="1" max="99" value="${v}" inputmode="numeric" aria-label="Quantidade"><button type="button" class="iconbtn small" data-step="1" aria-label="Uma a mais">+</button></span>`;
document.addEventListener('click', ev => {  // o − e o + da quantidade
  const b = ev.target.closest('.qtystep [data-step]');
  if (!b) return;
  const input = b.parentElement.querySelector('input');
  input.value = Math.min(+input.max || 99, Math.max(+input.min || 1, (parseInt(input.value, 10) || 1) + +b.dataset.step));
});
// acabamento, idioma, estado de conservação (e a quantidade, ao adicionar) de um exemplar
function finishFields(game, c, foil, lang, qty, cond = '') {
  const g = G(game), rule = finishRule(c, game);
  return `<div class="kv formrows">${finishSwitch('copy-foil', c, game, foil)}
    ${g.langs.includes('pt') ? setRow('<label for="copy-lang">Idioma</label>', `<select id="copy-lang"><option value="en">Inglês</option>
      <option value="pt" ${lang === 'pt' ? 'selected' : ''}>Português</option></select>`) : ''}
    ${setRow(`<label for="copy-cond">Estado</label>${infoBtn(condInfo())}`, `<select id="copy-cond"><option value="">Não informado</option>
      ${S.meta.conditions.map(k => `<option value="${k.code}" ${cond === k.code ? 'selected' : ''}>${k.code} · ${esc(k.label)}</option>`).join('')}</select>`)}
    ${qty ? setRow('<label for="add-qty">Quantidade</label>', qtyStepper('add-qty')) : ''}</div>
    ${rule.note ? `<p class="muted">${esc(rule.note)}</p>` : ''}`;
}
const condInfo = () => `O preço do TCGplayer é o de uma carta quase nova (NM). Nos outros estados, o valor estimado do exemplar é uma parte dele:
  ${S.meta.conditions.filter(k => k.factor < 1).map(k => `${k.code} ${Math.round(k.factor * 100)}%`).join(', ')}. Sem estado, o exemplar vale como NM.
  LP é o SP da LigaMagic.`;
const copyPreview = (c, lang, extra = '') => `<div class="editpreview pick">${img(c, false, lang)}<div><b>${esc(cardName(c, lang))}</b>${lang === 'pt' ? ` ${LANG_PT}` : ''}
  <div class="muted">${esc(c.version || '')}</div><div class="muted">${esc(rar(c.rarity, c.game).label)} · ${esc(shortCode(c.set))}/${esc(c.number)}</div>${extra}</div></div>`;
function addCards() {
  const game = S.game;
  $('#dlgbody').innerHTML = `<form class="editcard" id="add-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Adicionar carta</h2>
      <p class="addvideo" id="add-video">Quer usar um vídeo para adicionar várias de uma vez? <a href="#/nova?jogo=${game}&tipo=cadastro"
        data-close>Tente pela pipeline de cadastro</a>: filme as cartas, uma por vez ou as páginas de um fichário, e o
        cardline reconhece e registra todas.</p>
      <div id="add-search"></div>
      <div id="add-chosen" class="addchosen" hidden></div>
      <p class="error" id="add-error" hidden></p>
      <div class="actions"><button class="btn" id="add-save" disabled>Adicionar à coleção</button></div>
    </form>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  let chosen = null;
  const pick = c => {
    chosen = c;
    $('#add-search').hidden = $('#add-video').hidden = true;
    $('#add-chosen').hidden = false;
    $('#add-chosen').innerHTML = `${copyPreview(c, null, '<button class="linkbtn" type="button" id="add-other">Escolher outra</button>')}
      ${finishFields(game, c, false, null, true)}`;
    $('#add-save').disabled = false;
    $('#add-other').onclick = () => {
      chosen = null;
      $('#add-save').disabled = true;
      $('#add-search').hidden = $('#add-video').hidden = false; $('#add-chosen').hidden = true; $('#add-search input').focus();
    };
  };
  cardSearch($('#add-search'), game, pick);
  $('#add-form').onsubmit = async ev => {
    ev.preventDefault();
    if (!chosen) return;
    $('#add-save').disabled = true;
    try {
      const foil = $('#copy-foil').checked, lang = $('#copy-lang')?.value === 'pt' ? 'pt' : null;
      await api('/api/collection', json({ card: chosen.id, foil, lang, condition: $('#copy-cond').value || null, qty: Math.max(1, parseInt($('#add-qty').value, 10) || 1) }));
      $('#dlg').close();
      await refresh(true);
    } catch (e) { $('#add-error').textContent = e.message; $('#add-error').hidden = false; $('#add-save').disabled = false; }
  };
}
MENUS['card-add'] = () => [  // o "+ Adicionar" das cartas: uma à mão, ou várias pela pipeline de cadastro
  { title: 'Adicionar único', text: 'Manual: procure a carta no catálogo e informe o acabamento, o idioma e a quantidade.', run: addCards },
  { title: 'Adicionar múltiplos', text: 'Via pipeline: envie uma foto ou um vídeo das cartas e já registre todas na coleção.',
    href: `#/nova?jogo=${S.game}&tipo=cadastro` }];
$('#cards-tip').addEventListener('click', ev => {  // o link do card abre o mesmo diálogo do menu
  if (ev.target.closest('[data-card-add]')) { ev.preventDefault(); addCards(); }
});
function editCopy(e, x) {
  const game = e.c.game || 'lorcana';
  let card = { ...e.c, id: e.card }, cond = x.condition || '', fanAt = 0;
  // com foto do exemplar (o recorte do scan ou a capa), o leque de comparar da pipeline: a referência e o exemplar, para ver se é
  // outra carta (docs/design.md, "Comparar ao trocar a carta"). Sem foto, só a referência
  const cov = copyCover(x), shot = cov && (cov.poster || cov.url), from = cov?.scan ? 'pela pipeline' : 'na sua foto';
  const render = () => {
    if ($('#copy-cond')) cond = $('#copy-cond').value;  // trocar a carta redesenha o formulário: o estado escolhido fica
    $('#dlgbody').innerHTML = `<form class="editcard" id="copy-form">
        <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
        <h2>Editar exemplar</h2>
        ${shot ? `${compareFanHtml(card, e.lang, shot, from)}<div class="compareinfo"><div><b>${esc(cardName(card, e.lang))}</b>${e.lang === 'pt' ? ` ${LANG_PT}` : ''}
          <div class="muted">${esc(card.version || '')}</div><div class="muted small">${esc(rar(card.rarity, card.game).label)} · ${esc(shortCode(card.set))}/${esc(card.number)}</div></div></div>`
          : copyPreview(card, e.lang)}
        <details class="swapcard"${card.id !== e.card ? ' open' : ''}><summary>${card.id !== e.card ? 'Carta trocada' : 'É outra carta? Trocar'}</summary><div id="copy-search"></div></details>
        ${finishFields(game, card, e.foil, e.lang, false, cond)}
        <p class="muted">${x.run ? 'Muda só a coleção: a pipeline e o vídeo continuam como foram identificados (para corrigir o vídeo, edite a carta na pipeline). ' : ''}O preço de quando a cópia entrou passa a ser o da carta e do acabamento certos naquele dia.</p>
        <div class="actions"><button class="btn ghost" type="button" id="copy-back">Voltar</button>
          <button class="btn" id="copy-save">Salvar</button></div>
        <p class="error" id="copy-error" hidden></p>
      </form>`;
    $('#dlg').className = 'dlg narrow';
    wireCompareFan($('#copy-form .comparefan'), card, e.lang, from, fanAt, i => { fanAt = i; });
    $('#copy-back').onclick = () => openCard(e, x.id);
    $('#dlgbody').onclick = null;
    const swap = () => { if ($('.swapcard').open && !$('#copy-search').childElementCount) cardSearch($('#copy-search'), game, c => { card = c; fanAt = 0; render(); }); };  // a carta nova vem para a frente
    $('.swapcard').ontoggle = swap;
    swap();
    $('#copy-form').onsubmit = async ev => {
      ev.preventDefault();
      $('#copy-save').disabled = true;
      try {
        const body = { foil: $('#copy-foil').checked, condition: $('#copy-cond').value, ...($('#copy-lang') ? { lang: $('#copy-lang').value } : {}), ...(card.id !== e.card ? { card: card.id } : {}) };
        const done = await api(`/api/collection/${x.id}`, json(body, 'PATCH'));
        await reopenCard({ card: done.card, foil: done.foil, lang: done.lang }, x.id);
      } catch (err) { $('#copy-error').textContent = err.message; $('#copy-error').hidden = false; $('#copy-save').disabled = false; }
    };
  };
  render();
}
$('#dlg').addEventListener('click', ev => {
  if (ev.target.id === 'dlg' || ev.target.closest('[data-close]')) $('#dlg').close();
});

// ---- lista de pipelines ----
function statusChip(r) { return `<span class="status ${r.status}">${STATUS[r.status] || r.status}</span>`; }
// selo hexagonal de quem não tem ícone: o texto encolhe com o tamanho do código (P1, D23, Coconut...)
const shortCode = code => S.meta.sets.find(x => x.code === code)?.short  // set ainda não baixado: como o servidor escreve
  || (/^mtg-/.test(code) ? String(code).slice(4).toUpperCase() : String(code).replace(/^pkm-/, ''));
const setHex = (code, cls = '') => { const t = shortCode(code); return `<span class="sethex ${cls}" style="--n:${Math.max(2, t.length)}" aria-hidden="true">${esc(t)}</span>`; };
function setIcon(code, cls = 'seticon') {
  const set = S.meta.sets.find(x => x.code === code);
  return set?.icon ? `<img class="${cls}" src="${esc(set.icon)}" alt="" title="${esc(set.name)}" loading="lazy">` : setHex(code, cls);
}
const setTitle = code => S.meta.sets.find(x => x.code === code)?.name || `set ${shortCode(code)}`;
const gameSets = () => S.meta.sets.filter(x => x.game === S.game);  // de Magic e Pokémon, os já baixados
// a trilha do topo das páginas de dentro (docs/design.md, "A trilha do topo"): os links até aqui, cinza, e por último o título
// da página, que é o h2. Os rótulos são HTML: escape o que vem de fora
const crumbs = (links, title) => `<nav class="crumbs" aria-label="Caminho"><ol>${links.map(([href, label]) => `<li><a href="${href}">${label}</a></li>`).join('')}
  <li><h2 aria-current="page">${title}</h2></li></ol></nav>`;
const KIND_CRUMB = { abertura: 'Abertura', cadastro: 'Coleção', lacrados: 'Selados', deck: 'Exportações' };  // o tipo na trilha do topo da pipeline
const KIND_LABEL = { abertura: 'Abertura de booster', cadastro: 'Cadastro de coleção', lacrados: 'Registro de selados' };
const partnerChip = r => r.options?.partner_video  // o vídeo liberado por outra conta
  ? '<span class="kindchip partnervideo" title="Vídeo liberado por outra conta para os parceiros: as cartas não entram na sua coleção">Vídeo de parceiro</span>'
  : r.options?.collection === false  // o cadastro que não registra: o deck de outra pessoa, só na pipeline e nas listas
    ? '<span class="kindchip partnervideo" title="As cartas ficam só na pipeline e nas listas escolhidas: não entram na coleção">Fora da coleção</span>' : '';
function kindChip(r) { return `<span class="kindchip ${r.kind}">${KIND_LABEL[r.kind] || r.kind}</span>` + partnerChip(r); }
const unsureChip = r => r.unsure && r.status !== 'running' ? `<span class="dupchip" title="O reconhecimento viu ${r.unsure === 1 ? 'um item' : `${r.unsure} itens`} sem certeza: abra para dizer o que ${r.unsure === 1 ? 'é' : 'são'}">${r.unsure} para conferir</span>` : '';
function dupChip(r) {  // as mesmas cartas de outra pipeline (ordem, foil e repetidas não contam)
  return r.duplicates?.length ? `<span class="dupchip" title="Mesmas cartas da pipeline ${r.duplicates.map(i => `#${i}`).join(', ')}">⚠ Repetida</span>` : '';
}
let runKind = store.get('runkind', 'todas');
if (runKind === 'atualizacao') runKind = 'todas';  // as atualizações abrem pelo link, não ficam lembradas
function queueLabel(r) {  // o servidor roda uma pipeline por vez, de todas as contas, na ordem da fila (o administrador pode mudar)
  const ahead = r.queue_ahead ?? 0;
  return ahead ? `Na fila · ${ahead} na frente` : 'Na fila · começa em seguida';
}
// ícones das redes onde a pipeline já tem post vinculado
const NET_ICONS = {
  youtube: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="5" width="20" height="14" rx="4" fill="#FF0033"/><path d="M10 9l5.2 3-5.2 3z" fill="#fff"/></svg>',
  instagram: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5.5" fill="none" stroke="#E1306C" stroke-width="2"/><circle cx="12" cy="12" r="4.2" fill="none" stroke="#E1306C" stroke-width="2"/><circle cx="17.4" cy="6.6" r="1.2" fill="#E1306C"/></svg>',
  tiktok: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 3h3c.2 1.9 1.6 3.4 3.6 3.6v3a6.6 6.6 0 0 1-3.6-1.1v6.4a5.3 5.3 0 1 1-5.3-5.3l.8.1v3.1a2.3 2.3 0 1 0 1.5 2.1z" fill="currentColor"/></svg>',
};
const upcoming = at => at && new Date(at) > Date.now() ? at : null;
function netBadges(r, links = false) {  // postado; apagado = programado (ainda não saiu)
  return ['youtube', 'instagram', 'tiktok'].filter(n => r.posts?.[n] || r.scheduled?.[n]?.status === 'waiting').map(n => {
    const p = r.posts?.[n], label = NETS.find(x => x.key === n).label;
    const at = p ? upcoming(p.scheduled_at) : r.scheduled[n].publish_at;
    const title = at ? `Programado no ${label} para ${dt(at)}` : `Postado no ${label}${p.views != null ? ` · ${fmtInt(p.views)} visualizações` : ''}`;
    const cls = `netbadge${at ? ' pending' : ''}`;
    return links && p ? `<a class="${cls}" href="${esc(p.url)}" target="_blank" rel="noopener" title="${esc(title)}" aria-label="${esc(title)}">${NET_ICONS[n]}</a>`
      : `<span class="${cls}" title="${esc(title)}" role="img" aria-label="${esc(title)}">${NET_ICONS[n]}</span>`;
  }).join('');
}
function progressHtml(r) {
  if (!active(r)) return '';
  const label = r.status === 'queued' ? queueLabel(r) : `${S.meta.steps.find(s => s.name === r.step)?.label || ''} · ${r.message || ''}`;
  const p = r.status === 'queued' ? 0 : Math.round((r.progress ?? 0) * 100);
  return `<div class="bar"><i style="width:${p}%"></i></div><div class="muted" style="font-size:13px">${esc(label)}</div>`;
}
// ---- atualizações (preços, números das redes, sincronização): linhas na aba Pipelines ----
S.jobs = [];
const pctDelta = (a, b) => a ? ` (${b >= a ? '+' : '−'}${Math.abs((b - a) / a * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%)` : '';
function jobSummary(j) {  // o que a atualização mudou, numa linha
  const r = j.result;
  if (!r) return '';
  if (j.kind === 'precos') {
    const parts = [`Cartas ${money(r.cards_before)} → ${money(r.cards_after)}${pctDelta(r.cards_before, r.cards_after)}`];
    if (r.sealed) parts.push(`selados ${money(r.sealed_before)} → ${money(r.sealed_after)}`);
    parts.push(`${r.sets.length} ${r.sets.length === 1 ? 'set' : 'sets'}`);
    return parts.join(' · ');
  }
  if (j.kind === 'redes') return `Visualizações ${fmtInt(r.views_before)} → ${fmtInt(r.views_after)} (${r.views_after >= r.views_before ? '+' : '−'}${fmtInt(Math.abs(r.views_after - r.views_before))}) · ${r.videos} ${r.videos === 1 ? 'vídeo' : 'vídeos'}`;
  if (j.kind === 'sync' && r.sets) return `${r.sets} ${r.sets === 1 ? 'set' : 'sets'} no catálogo`;
  return '';
}
const JOB_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v4.5h-4.5"/></svg>';
function jobRow(j) {  // uma atualização na lista: o que rodou, quando, e o que mudou
  const running = j.status === 'running', p = Math.round((j.progress ?? 0) * 100);
  return `<li><a class="runrow" href="#/atualizacoes/${j.id}">
    <span class="runfan job">${JOB_ICON}</span>
    <span class="rinfo"><span class="rtitle"><b>${esc(j.label)}</b></span>
      <small><span>#${j.id}</span> · <span>${dtShort(j.started_at)}</span>${j.finished_at ? ` · <span>${dur(j.started_at, j.finished_at)}</span>` : ''}</small>
      ${j.status === 'done' ? '' : `<span class="rstate">${statusChip(j)}</span>`}
      ${running ? `<div class="bar"><i style="width:${j.kind === 'sync' ? 100 : p}%"${j.kind === 'sync' ? ' class="indeterminate"' : ''}></i></div>` : ''}
      ${j.status === 'failed' ? `<small class="error">${esc(j.message || '')}</small>` : jobSummary(j) ? `<small>${jobSummary(j)}</small>` : ''}
    </span></a></li>`;
}
const RUN_NAME = { abertura: 'Abertura', cadastro: 'Cadastro', lacrados: 'Selados', deck: 'Exportação' };  // o tipo interno dos selados é 'lacrados'
function runFan(r) {  // a capa da linha: as cartas que mais valem (ou os boosters), em leque
  const imgs = r.cover || [];
  return imgs.length ? `<span class="runfan n${imgs.length}">${imgs.map(t => `<img loading="lazy" src="${esc(t)}" alt="">`).reverse().join('')}</span>`
    : `<span class="runfan blank"></span>`;
}
function runRow(r) {
  // abertura: um booster tem sempre umas 12 cartas, então só conta os boosters quando são vários
  const boosters = r.kind === 'lacrados' ? r.packs : r.kind === 'abertura' ? r.packs : 0;
  const meta = [dtShort(r.recorded_at || r.created_at),
    r.kind === 'deck' ? esc(r.video_name || '') : '',
    r.kind === 'deck' && EXP_OUT[r.options?.output] ? EXP_OUT[r.options.output] : '',
    (r.kind === 'cadastro' || r.kind === 'deck') && r.n_cards ? `${r.n_cards} ${r.n_cards === 1 ? 'carta' : 'cartas'}` : '',
    boosters > (r.kind === 'abertura' ? 1 : 0) ? `${boosters} ${boosters === 1 ? 'booster' : 'boosters'}` : '',
    r.kind === 'cadastro' ? (r.value_open != null ? `no cadastro ${money(r.value_open)}` : '')
      : r.paid != null ? `pago ${sym(r.paid_currency)} ${nf.format(r.paid)}` : ''].filter(Boolean).map(x => `<span>${x}</span>`).join(' · ');
  const warn = !['done', 'queued', 'running'].includes(r.status);  // concluída não precisa de aviso; na fila e rodando já dizem embaixo
  const d = r.kind !== 'cadastro' && r.kind !== 'deck' && r.paid_usd != null && r.value_now != null ? r.value_now - r.paid_usd : null;
  return `<li><a class="runrow" href="#/pipelines/${r.id}">
    ${runFan(r)}
    <span class="rinfo">
      <span class="rtitle"><b>${RUN_NAME[r.kind] || r.kind} #${r.id}</b>${(r.kind === 'deck' ? [] : r.sets || []).slice(0, 3).map(c => setIcon(c, 'seticon small')).join('')}${r.sets?.length > 3
        && r.kind !== 'deck' ? `<small class="muted" title="${esc(r.sets.slice(3).map(setTitle).join(', '))}">+${r.sets.length - 3}</small>` : ''}${netBadges(r)}</span>
      <small>${meta}</small>
      ${warn || r.duplicates?.length || r.options?.partner_video || r.unsure
        ? `<span class="rstate">${warn ? statusChip(r) : ''}${unsureChip(r)}${dupChip(r)}${partnerChip(r)}</span>` : ''}
      ${r.status === 'queued' ? `<small>${esc(queueLabel(r))}</small>` : progressHtml(r)}
    </span>
    ${r.value_now != null ? `<span class="sval"><b class="num">${money(r.value_now)}</b>${d != null
      ? `<small class="${cls(d)}"><span class="rmoney">${money(d, true)} </span>${pctTxt(r.value_now, r.paid_usd)}</small>` : '<small>hoje</small>'}</span>` : ''}
  </a></li>`;
}
const monthOf = t => { const m = t.toLocaleString('pt-BR', { month: 'long', year: 'numeric' }); return m[0].toUpperCase() + m.slice(1); };
function renderJob() {
  const j = S.job;
  if (!j || j.id !== S.jobId) return;
  const r = j.result || {};
  const rows = j.status === 'queued' ? [['Na fila desde', dt(j.started_at)]]
    : [['Início', dt(j.started_at)], ['Fim', j.finished_at ? dt(j.finished_at) : '—'], ['Duração', j.started_at ? dur(j.started_at, j.finished_at) : '—']];
  if (j.kind === 'precos' && j.result) rows.push(['Sets', (r.sets || []).map(esc).join(', ') || '—'], ['Cartas', `${money(r.cards_before)} → ${money(r.cards_after)}${pctDelta(r.cards_before, r.cards_after)}`],
    ...(r.sealed ? [['Selados', `${money(r.sealed_before)} → ${money(r.sealed_after)} (${r.sealed} ${r.sealed === 1 ? 'item' : 'itens'})`]] : []));
  if (j.kind === 'redes' && j.result) rows.push(['Vídeos lidos', r.videos], ['Visualizações', `${fmtInt(r.views_before)} → ${fmtInt(r.views_after)}`]);
  patch($('#view-job'), `<div class="runtitle">${crumbs([['#/pipelines', 'Pipelines'], ['#/pipelines?tipo=atualizacao', 'Atualizações']], `#${j.id}`)}<span class="kindchip job">${esc(j.label)}</span>${statusChip(j)}</div>
    ${j.status === 'running' && j.kind !== 'sync' ? `<div class="bar"><i style="width:${Math.round((j.progress ?? 0) * 100)}%"></i></div>` : ''}
    <p class="${j.status === 'failed' ? 'error' : 'runsub'}">${esc(j.message || '')}</p>
    <div class="panel jobinfo"><dl>${rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl></div>
    ${j.log ? `<details class="log" open><summary>Log</summary><pre>${esc(j.log)}</pre></details>` : ''}`);
}
let runKindShown = null;  // o filtro que o seletor já mostrou: o marcado rola para a vista só quando muda (o polling não briga com o dedo)
function showRunKind() {
  if (runKindShown === runKind) return;
  runKindShown = runKind;
  const seg = $('#view-pipelines .toolbar .seg'), on = seg?.querySelector('[aria-pressed="true"]');
  if (seg && on) seg.scrollLeft = Math.max(0, on.offsetLeft + on.offsetWidth / 2 - seg.clientWidth / 2);
}
function renderRuns() {
  // "+ Nova pipeline" fica só no topo (computador) e no menu de baixo (celular): aqui seria a terceira vez.
  // As atualizações são do dono (quem visita não vê) e têm a lista delas, para não afogar as pipelines.
  const filters = [['todas', 'Todas'], ['abertura', 'Aberturas'], ['cadastro', 'Cadastros'], ['lacrados', 'Selados'],
    ...(S.runs.some(r => r.kind === 'deck') || runKind === 'deck' ? [['deck', 'Exportações']] : [])];  // o filtro das exportações só aparece quando há
  const upd = runKind === 'atualizacao', base = `#/pipelines?jogo=${S.game}`;
  const head = upd
    ? `<div class="runtitle">${crumbs([[base, 'Pipelines']], 'Atualizações')}</div>`
    : `<div class="toolbar"><h2>Pipelines</h2>
      <div class="seg" role="group" aria-label="Tipo de pipeline">${filters.map(([k, label]) =>
        `<button data-runkind="${k}" aria-pressed="${runKind === k}">${label}</button>`).join('')}</div>
      ${RO() ? '' : `<span class="spacer"></span><a class="linkbtn" href="${base}&tipo=atualizacao">Atualizações</a>`}</div>`;
  const runs = upd ? [] : S.runs.filter(r => runKind === 'todas' || r.kind === runKind);  // do jogo escolhido
  const jobs = upd ? S.jobs : runKind === 'todas' ? S.jobs.filter(j => active(j)) : [];  // em Todas, só a que está rodando
  const list = [...runs.map(r => ({ r, t: new Date(r.created_at) })), ...jobs.map(j => ({ j, t: new Date(j.started_at) }))]
    .sort((a, b) => b.t - a.t);  // da mais nova
  if (!list.length) {
    patch($('#view-pipelines'), head + `<p class="empty">${runKind === 'atualizacao' ? `Nenhuma atualização ainda: use ↻ Atualizar preços em Início → Seus números${S.me?.admin ? ' ou Sincronizar em Admin → Sets' : ''}.`
      : S.runs.length ? 'Nenhuma pipeline deste tipo.' : RO() ? `Nenhuma pipeline de ${esc(G().short)}.`
      : `Nenhuma pipeline de ${esc(G().short)} ainda. Envie um vídeo em <a href="#/nova">Nova pipeline</a>.`}</p>`);
    showRunKind();
    return;
  }
  const months = [];  // grupos por mês, como o histórico da Carteira do iPhone
  for (const x of list) {
    const m = monthOf(x.t);
    if (months.at(-1)?.m !== m) months.push({ m, xs: [] });
    months.at(-1).xs.push(x);
  }
  patch($('#view-pipelines'), head + '<div class="runs">' + months.map(({ m, xs }) =>
    `<section><h3 class="grouphead">${m}</h3><ul class="panel slist runlist">${xs.map(({ r, j }) => j ? jobRow(j) : runRow(r)).join('')}</ul></section>`).join('') + '</div>');
  showRunKind();
}
$('#view-pipelines').addEventListener('click', ev => {
  const b = ev.target.closest('[data-runkind]');
  if (!b) return;
  runKind = b.dataset.runkind;
  store.set('runkind', runKind);
  renderRuns();
  syncUrl();
});

// ---- detalhe da pipeline ----
function runSkeleton() {
  patch($('#view-run'), `
    <div id="r-title"></div><p class="runsub" id="r-sub"></p><p class="warnbox" id="r-held" hidden></p><p class="warnbox" id="r-dup" hidden></p>
    <div class="kpis"><div class="panel kpi" id="r-paid"></div><div id="r-kpis" style="display:contents"></div></div>
    <div class="panel runsteps"><div class="blockhead" id="r-stepshead"></div><ul class="steps" id="r-steps"></ul><p class="stepsoff" id="r-stepsoff" hidden></p><div class="stepsfoot" id="r-rerun" hidden></div></div>
    <p class="error" id="r-error"></p>
    <div class="cols">
      <div class="runmain"><section class="panel runopts" id="r-opts" aria-label="Como identificar as cartas"><div id="r-mode"></div><div id="r-sets"></div><div id="r-listpick"></div><div id="r-foil"></div></section>
        <div id="r-orig"></div><div id="r-unsure"></div><div id="r-binder"></div>
        <div id="r-cardstip"></div>
        <section class="panel listgroup runcards" id="r-cardsblock"><div class="blockhead" data-action="rgroup" data-group="cards" id="r-cards-head"></div><ul class="pulls" id="r-cards"></ul><div id="r-cardsfoot"></div></section>
        <div id="r-edits"></div><div id="r-dismissed"></div></div>
      <div class="side" id="r-side"><div id="r-video"></div><div id="r-yt"></div></div>
    </div>
    <details class="panel log" id="r-logbox" hidden><summary>Log da execução</summary><pre id="r-log"></pre></details>`);
}
let editingPaid = false;
// as etapas de dentro de um passo (o reconhecimento: os quadros, a pilha, o rodapé...), cada uma com a barra e o tempo dela; a
// barra do passo soma as etapas e não zera. Abertas enquanto o passo roda; o triângulo recolhe e expande (vale enquanto a página
// da pipeline está aberta). As etapas que não valeram para este vídeo (a pilha, num álbum) não aparecem
const partsOpen = new Map();
const capFirst = t => t ? t[0].toUpperCase() + t.slice(1) : t;
function partsHtml(r, s) {
  const shown = (s.parts || []).filter(x => x.status !== 'skipped');
  if (!shown.length) return '';
  const key = `${r.id}:${s.name}`, open = partsOpen.get(key) ?? s.status === 'running';
  const done = shown.filter(x => x.status === 'done').length, now = !open && shown.find(x => x.status === 'running');  // recolhida: a etapa de agora na linha
  const list = open ? `<ol class="parts">${shown.map(x => {
    const msg = x.status === 'running' ? x.message : x.status === 'done' && !x.started_at ? x.message : '';
    return `<li class="${x.status}"><span class="ico">${STEP_ICON[x.status] ?? ''}</span>
      <div><div class="label">${esc(capFirst(x.label))}</div>${msg ? `<div class="msg">${esc(msg)}</div>` : ''}
        ${x.status === 'running' ? `<div class="bar"><i style="width:${Math.round((x.progress ?? 0) * 100)}%"></i></div>` : ''}</div>
      <span class="dur">${x.started_at ? dur(x.started_at, x.finished_at) : ''}</span></li>`;
  }).join('')}</ol>` : '';
  return `<div class="partsline"><button type="button" class="disclose" data-action="parts" data-step="${esc(s.name)}" aria-expanded="${open}"
    aria-label="${open ? 'Recolher' : 'Expandir'} as etapas de ${esc(s.label)}">${CHEVRON}</button><span>${done} de ${shown.length} etapas${now ? ` · ${esc(capFirst(now.label))}` : ''}</span></div>${list}`;
}
// "Rodar de novo daqui": os passos e, embaixo da identificação, os pontos guardados dela (recomeça sem ler o vídeo de novo)
function fromOptions(r) {
  return r.steps.map(s => `<option value="${s.name}">${esc(s.label)}</option>` + (s.name === 'scan' ? (r.resume_points || []).map(p =>
    `<option value="${esc(p.value)}">↳ ${esc(capFirst(p.label))}, sem ler o vídeo</option>`).join('') : '')).join('');
}
function fromLabel(r, from) {  // "Identificar cartas" ou "Identificar cartas › As cópias pelo jeito de gravar"
  const [base] = (from || '').split(':'), step = r.steps.find(s => s.name === base);
  if (!step) return '';
  const part = from.includes(':') && ((r.resume_points || []).find(p => p.value === from)?.label
    || step.parts?.find(x => `${base}:${x.key}` === from)?.label);
  return part ? `${step.label} › ${capFirst(part)}` : step.label;
}
// os grupos da página da pipeline (Cartas, Para conferir, Removidas, Descartadas) são o bloco das listas (`.listgroup`, docs/design.md):
// o triângulo recolhe, o título, a contagem numa pílula e, à direita, o total e a ação. Recolhido vale enquanto a página está aberta
const runGroupsClosed = new Set();
const runGroupClosed = key => runGroupsClosed.has(`${S.runId}:${key}`);
function runGroupHead(key, title, n, side = '', info = '') {
  const closed = runGroupClosed(key);
  return `<button type="button" class="disclose" aria-expanded="${!closed}" aria-label="${closed ? 'Expandir' : 'Recolher'} ${esc(title)}">${CHEVRON}</button><h3>${title}${info ? infoBtn(info) : ''}</h3><span class="kindchip">${n}</span>${side}`;
}
function runGroup(key, title, n, side, body, info = '') {
  const closed = runGroupClosed(key);
  return `<section class="panel listgroup${closed ? ' closed' : ''}"><div class="blockhead" data-action="rgroup" data-group="${key}">${runGroupHead(key, title, n, side, info)}</div>${closed ? '' : body}</section>`;
}
function runCardsHead(title, n, side) {  // o bloco das cartas (ou dos boosters) já está no esqueleto: aqui só o cabeçalho e o recolher
  const closed = runGroupClosed('cards');
  $('#r-cardsblock').classList.toggle('closed', closed);
  $('#r-cards').hidden = closed;
  patch($('#r-cards-head'), runGroupHead('cards', title, n, side));
}
function renderRun() {
  const r = S.run;
  if (!r || r.id !== S.runId) return;
  const steps = r.steps;  // os passos deste tipo de pipeline
  const cadastro = r.kind === 'cadastro', deck = r.kind === 'deck';  // o deck: a imagem e o vídeo de um deck da aba Listas
  const held = r.status === 'held';  // passou do limite do dia (plano grátis): espera o "Rodar agora"
  const canRun = !active(r) && !RORUN() && !held;
  const resumeLabel = fromLabel(r, r.resume_from);
  // o topo é a trilha (docs/design.md, "A trilha do topo"): Pipelines › o tipo (a lista filtrada nele) › #id, que é o título.
  // O tipo está na trilha, então o chip do tipo sai do título (fica só o dos parceiros)
  const trail = crumbs([[`#/pipelines?jogo=${r.game}`, 'Pipelines'], [`#/pipelines?jogo=${r.game}&tipo=${r.kind}`, KIND_CRUMB[r.kind] || esc(r.kind)]], `#${r.id}`);
  patch($('#r-title'), `<div class="runtitle">${trail}${partnerChip(r)}${dupChip(r)}${statusChip(r)}${netBadges(r, true)}</div>`);
  const adm = r.options?.admin_reprocessed, admEdit = r.options?.admin_edited;
  // a data e as contagens saíram daqui: a data da execução fica no bloco dos passos, e as contagens nos números e nas listas
  const sub = [
    r.sets && r.kind === 'lacrados' ? r.sets.map(c => `<span class="setref">${setIcon(c, 'seticon small')}${esc(setTitle(c))}</span>`).join(', ') : '',
    r.options?.sealed ? `${r.options.sealed.qty > 1 ? `${r.options.sealed.qty} boosters` : 'Booster'} dos selados (${esc(setTitle(r.options.sealed.set))})` : '',
    r.options?.partners ? '<button type="button" class="linkbtn partnertag" data-terms title="Ler o termo de uso">vídeo liberado para os parceiros</button>' : '',
    adm ? `<span class="admnote" title="Um administrador rodou esta pipeline de novo">reprocessada por um administrador em ${dt(adm.at)}${adm.count > 1 ? ` (${adm.count} vezes)` : ''}</span>` : '',
    admEdit ? `<span class="admnote" title="Um administrador corrigiu a carta ou o acabamento a pedido">${admEdit.count === 1 ? 'uma carta corrigida' : `${admEdit.count} correções`} por um administrador em ${dt(admEdit.at)}</span>` : '',
  ].filter(Boolean).join(' · ');
  $('#r-sub').hidden = !sub;
  patch($('#r-sub'), sub);
  $('#r-held').hidden = !held;
  patch($('#r-held'), held ? `<b>Aguardando o limite do dia.</b> ${esc(quotaText(r.kind))}
    ${quotaLeft(r.kind) ? 'O limite de hoje já permite: clique em <b>Rodar agora</b>.' : `Libera ${S.quota?.resets_at ? `em ${dt(S.quota.resets_at)}` : 'amanhã'}: volte e clique em <b>Rodar agora</b>.`}` : '');

  const twins = (r.duplicates || []).map(id => S.runsAll.find(x => x.id === id) || { id });
  $('#r-dup').hidden = !twins.length;
  patch($('#r-dup'), twins.length ? `<b>Pipeline repetida:</b> as cartas identificadas são as mesmas da ${twins.map(o =>
    `<a href="#/pipelines/${o.id}">#${o.id}</a>${o.created_at ? ` (${dt(o.recorded_at || o.created_at)})` : ''}`).join(' e da ')}.
    Ordem, foil e cartas repetidas não contam. Se for o mesmo booster, exclua uma delas para a coleção não contar as cartas em dobro.` : '');
  $('#r-paid').hidden = cadastro || deck;
  if (!editingPaid && !cadastro && !deck) {
    const market = r.options?.paid_market, priced = r.steps.some(s => s.name === 'prices' && s.status === 'done');
    patch($('#r-paid'), `<small>Valor pago</small><b class="num">${r.paid != null ? `${sym(r.paid_currency)} ${nf.format(r.paid)}` : '—'}</b>
      ${r.paid != null && r.paid_currency !== S.cur ? `<div class="muted" style="font-size:13px">≈ ${money(r.paid_usd)}</div>` : ''}
      ${market ? `<div class="muted" style="font-size:13px">${r.paid != null ? 'Preço de mercado do booster'
        : priced ? 'Sem preço de mercado do booster deste set' : 'Vai o preço de mercado do booster, quando o set for identificado'}</div>` : ''}
      ${RORUN() ? '' : `<div><button class="linkbtn" data-action="edit-paid">${r.paid != null ? 'editar' : 'informar valor pago'}</button></div>`}`);
  }
  const d = r.paid_usd != null && r.value_now != null ? r.value_now - r.paid_usd : null;
  if (deck) patch($('#r-kpis'), `
    <div class="panel kpi"><small>Cartas</small><b class="num">${r.n_cards || '—'}</b></div>
    <div class="panel kpi"><small>Valor ${r.options?.list_kind === 'colecao' ? 'da coleção' : 'do deck'}</small><b class="num">${money(r.value_open)}</b>
      ${r.value_open ? '<div class="muted" style="font-size:13px">no dia da imagem</div>' : ''}</div>
    <div class="panel kpi"><small>Valor hoje</small><b class="num">${money(r.value_now)}</b>
      ${r.value_open ? `<div class="${cls(r.value_now - r.value_open)}" style="font-size:13px">${pctTxt(r.value_now, r.value_open)} desde a imagem</div>` : ''}</div>`);
  else if (cadastro) patch($('#r-kpis'), `
    <div class="panel kpi"><small>Cartas</small><b class="num">${r.n_cards || '—'}</b></div>
    <div class="panel kpi"><small>Valor no cadastro</small><b class="num">${money(r.value_open)}</b></div>`);
  else patch($('#r-kpis'), `
    <div class="panel kpi"><small>${r.kind === 'lacrados' ? (r.pack_items?.some(p => p.product) ? 'Selados no registro' : 'Boosters no registro') : 'Cartas na abertura'}</small><b class="num">${money(r.value_open)}</b></div>
    <div class="panel kpi"><small>Valor hoje</small><b class="num">${money(r.value_now)}</b>
      ${r.value_open ? `<div class="${cls(r.value_now - r.value_open)}" style="font-size:13px">${pctTxt(r.value_now, r.value_open)} desde ${r.kind === 'lacrados' ? 'o registro' : 'a abertura'}</div>` : ''}</div>
    <div class="panel kpi"><small>Resultado</small><b class="num ${d == null ? '' : cls(d)}">${d == null ? '—' : money(d, true)}</b>
      ${d != null ? `<div class="${cls(d)}" style="font-size:13px">${pctTxt(r.value_now, r.paid_usd)} sobre o valor pago</div>` : ''}</div>`);
  patch($('#r-error'), r.status === 'failed' || r.status === 'interrupted' ? esc(r.error?.[0] || 'A execução foi interrompida.') : '');

  // rodar de novo fica com os passos: o principal (continuar ou reprocessar) e "a partir de" um passo ou etapa guardada
  const resume = canRun && r.resume_from && r.status !== 'done'
    ? `<button class="btn" data-action="resume">${r.status === 'stale' ? 'Reprocessar com as edições' : `Continuar de “${esc(resumeLabel)}”`}</button>` : '';
  // as ações da execução ficam no rodapé dos passos: rodar (continuar, reprocessar, a partir de um passo, ou o "Rodar agora" de
  // quem passou do limite do dia) e o Excluir, junto do botão principal
  const del = '<button class="btn danger" data-action="delete">Excluir</button>';
  $('#r-rerun').hidden = !canRun && !(held && !RORUN());
  patch($('#r-rerun'), held && !RORUN() ? `<span class="stepsacts"><button class="btn" data-action="release" ${quotaLeft(r.kind) ? '' : 'disabled'}>Rodar agora</button>${del}</span>`
    : canRun ? `<div class="rerun"><label for="r-from">Rodar de novo a partir de</label>
    <span class="rerunpick"><select id="r-from">${fromOptions(r)}</select><button class="btn ghost" data-action="rerun">Rodar</button></span></div>
    <span class="stepsacts">${resume}${del}</span>` : '');
  // a data da última execução (a de quando foi gravado saiu do topo). Sem a duração: depois de um "rodar a partir de", ela é só do trecho
  patch($('#r-stepshead'), `<h3>Execução</h3>${r.started_at ? `<span class="muted runwhen">${active(r) ? 'desde ' : ''}<time datetime="${esc(r.started_at)}" title="${active(r) ? 'Começou' : 'Executada'} em ${dt(r.started_at)}">${dt(r.started_at)}</time></span>`
    : `<span class="muted runwhen">${r.status === 'queued' ? 'Na fila' : 'Ainda não rodou'}</span>`}`);
  // os passos que não rodaram (desligados, ou que não existiam quando a pipeline rodou) saem da lista e viram uma linha só,
  // para não parecerem os que ainda vão rodar
  const off = s => s.status === 'skipped' || (s.status === 'pending' && ['done', 'stale'].includes(r.status));
  const offs = r.steps.filter(off);
  $('#r-stepsoff').hidden = !offs.length;
  patch($('#r-stepsoff'), offs.length ? `Não rodaram: ${offs.map(s => esc(s.label) + (s.message && !/^desligad[oa]$/.test(s.message) ? ` (${esc(s.message)})` : '')).join(' · ')}.` : '');
  patch($('#r-steps'), r.steps.filter(s => !off(s)).map(s => {
    const running = s.status === 'running';
    const p = running ? Math.round((r.progress ?? 0) * 100) : 0;
    const msg = running ? (s.parts ? '' : r.message) : s.message;  // com etapas, a mensagem de agora fica na etapa
    return `<li class="${s.status}"><span class="ico">${STEP_ICON[s.status] ?? ''}</span>
      <div><div class="label">${esc(s.label)}</div>${msg ? `<div class="msg">${esc(msg)}</div>` : ''}
        ${s.status === 'stale' ? '<div class="msg">desatualizado: reprocesse para aplicar as edições</div>' : ''}
        ${running ? `<div class="bar"><i style="width:${p}%"></i></div>` : ''}${partsHtml(r, s)}</div>
      <span class="dur">${s.started_at && s.status !== 'skipped' ? dur(s.started_at, s.finished_at) : ''}</span></li>`;
  }).join(''));

  const overlayStep = r.steps.find(s => s.name === 'overlay');
  const deckOut = deck ? r.options?.output || 'both' : null;  // a exportação: a imagem, o vídeo ou (as de antes) os dois
  // a etapa de depois: o Estúdio (openStudio) mexe em tudo do vídeo em cima do quadro dele; aqui fica a entrada e o resumo
  const scanned = r.steps.some(s => s.name === 'scan' && ['done', 'stale'].includes(s.status));
  const optRows = cadastro || deck || r.options?.overlay === false || RORUN() ? ''
    : `<div class="videdit"><button type="button" class="btn" data-action="studio" ${active(r) || !scanned ? 'disabled' : ''}>Editar o vídeo</button>
      <p class="muted vidsum">${active(r) ? 'Dá para editar quando a pipeline terminar.' : !scanned ? 'Dá para editar depois que as cartas forem identificadas.'
        : `${videoSummary(runVideoOpts(r))}${scriptSummary(r)}`}</p></div>`;
  // mudou uma opção: o vídeo fica desatualizado, e o refazer fica aqui, junto das opções (o mesmo "resume" do rodapé dos passos)
  const videoOnly = ['overlay', 'narrate'].includes((r.resume_from || '').split(':')[0]);
  const pend = canRun && r.status === 'stale' && ['overlay', 'narrate'].some(n => r.steps.find(s => s.name === n)?.status === 'stale')
    ? deck ? `<div class="vidpend"><p><b>${({ video: 'Vídeo desatualizado.', carousel: 'Carrossel desatualizado.' })[deckOut] || 'Imagem desatualizada.'}</b> As mudanças entram quando ${deckOut === 'video' || deckOut === 'carousel' ? 'ele for gerado' : 'ela for gerada'} de novo.</p>
      <button class="btn ghost small" data-action="resume">${({ video: 'Gerar o vídeo', image: 'Gerar a imagem', carousel: 'Gerar o carrossel' })[deckOut] || 'Gerar de novo'}</button></div>`
    : `<div class="vidpend"><p><b>Vídeo desatualizado.</b> ${videoOnly ? 'As mudanças entram quando ele for gerado, sem identificar as cartas outra vez.'
      : 'As mudanças entram quando a pipeline for reprocessada, junto com as edições das cartas.'}</p>
      <button class="btn ghost small" data-action="resume">${videoOnly ? 'Gerar o vídeo' : 'Reprocessar'}</button></div>` : '';
  const narrStep = r.steps.find(s => s.name === 'narrate');
  const narrated = r.narrated && narrStep?.status !== 'running';
  const mode = narrated && videoMode === 'narrated' ? 'narrated' : 'plain';
  const [vsrc, vstep] = mode === 'narrated' ? [r.narrated, narrStep] : [r.overlay, overlayStep];
  const modeControl = narrated ? `<div class="vidbar"><span>${r.options?.narration ? 'Roteiro no vídeo' : 'Música no vídeo'}</span>
    <div class="seg" role="group" aria-label="Versão do vídeo">${[['narrated', 'Com'], ['plain', 'Sem']].map(([m, label]) =>
      `<button data-action="video-mode" data-mode="${m}" aria-pressed="${m === mode}">${label}</button>`).join('')}</div></div>` : '';
  // publicado nas redes: dá para assistir pelo player da rede (a visualização conta para o vídeo de lá). Quem visita o
  // perfil começa nele; o dono, no vídeo daqui (com as opções)
  const nets = ['abertura', 'cadastro', 'lacrados', 'deck'].includes(r.kind) ? embedsOf(r.posts) : [];
  const whereKey = `run${r.id}`, where = nets.find(e => e.net === (videoWhere.get(r.id) ?? (RORUN() ? nets[0]?.net : 'aqui')));
  if (where && !where.tall && r.poster && !S.playRatio.has(whereKey)) {  // a proporção da capa: o player do YouTube em pé ou deitado
    const probe = new Image();
    probe.onload = () => { S.playRatio.set(whereKey, probe.naturalWidth / probe.naturalHeight); renderRun(); };
    probe.src = r.poster;
  }
  const whereControl = nets.length ? `<div class="vidbar"><span>Onde assistir</span>
    <div class="seg" role="group" aria-label="Onde assistir">${[['aqui', 'Aqui'], ...nets.map(e => [e.net, e.label])].map(([k, label]) =>
      `<button data-action="video-where" data-where="${k}" aria-pressed="${(where?.net || 'aqui') === k}">${label}</button>`).join('')}</div></div>` : '';
  const videoBody = whereControl + (where ? netFrame(where, S.playRatio.get(whereKey)) : modeControl + (vsrc && overlayStep && overlayStep.status !== 'running'
    ? `<video class="player" controls preload="metadata" src="${esc(vsrc)}?v=${encodeURIComponent(vstep?.finished_at || '')}"
         ${r.poster ? `poster="${esc(r.poster)}?v=${encodeURIComponent(overlayStep.finished_at || '')}"` : ''}></video>
       <p class="muted" style="font-size:13px"><a href="${esc(vsrc)}" download="pipeline-${r.id}-${mode === 'narrated' ? 'editado' : 'overlay'}.mp4">Baixar ${mode === 'narrated' ? 'vídeo editado' : 'vídeo com overlay'}</a></p>` : '') + optRows + (deck ? '' : pend));
  // o deck tem também a imagem (a grade com o valor total), em cima do vídeo
  const v = `?v=${encodeURIComponent(overlayStep?.finished_at || '')}`;
  // o carrossel: as páginas lado a lado (rolam de lado, como no Instagram), uma a uma para baixar, e o ZIP com todas
  const deckPages = deck && deckOut === 'carousel' && r.carousel?.pages.length && overlayStep?.status !== 'running'
    ? `<ol class="carpages" aria-label="As páginas do carrossel">${r.carousel.pages.map((src, i) => `<li><a href="${esc(src)}${v}" target="_blank" rel="noopener">
        <img src="${esc(src)}${v}" alt="Página ${i + 1} de ${r.carousel.pages.length} do carrossel ${esc(r.video_name)}" loading="lazy"></a>
        <a class="muted carpage" href="${esc(src)}${v}" download="carrossel-${r.id}-${String(i + 1).padStart(2, '0')}.png">Baixar a ${i + 1}</a></li>`).join('')}</ol>
      <p class="carzip"><a class="btn ghost small" href="${esc(r.carousel.zip)}${v}" download="carrossel-${r.id}.zip">Baixar todas (ZIP)</a>
        <span class="muted">${plural(r.carousel.pages.length, 'página', 'páginas')}, na ordem de postar</span></p>` : '';
  const deckImage = deckPages || (deck && r.image && overlayStep?.status !== 'running' && deckOut !== 'carousel') ? deckPages || `<a class="deckimg" href="${esc(r.image)}?v=${encodeURIComponent(overlayStep?.finished_at || '')}" target="_blank" rel="noopener">
      <img src="${esc(r.image)}?v=${encodeURIComponent(overlayStep?.finished_at || '')}" alt="A imagem do deck ${esc(r.video_name)}, com o valor total" loading="lazy"></a>
    <p class="muted" style="font-size:13px"><a href="${esc(r.image)}" download="deck-${r.id}.jpg">Baixar a imagem</a></p>` : '';
  const deckWhat = { image: ['A imagem', 'A imagem aparece', 'Ainda sem a imagem.'], video: ['O vídeo', 'O vídeo aparece', 'Ainda sem o vídeo.'],
    carousel: ['O carrossel', 'O carrossel aparece', 'Ainda sem o carrossel.'],
    both: ['A imagem e o vídeo', 'A imagem e o vídeo aparecem', 'Ainda sem imagem e vídeo.'] }[deckOut] || [];
  const deckWait = deck && !deckImage && !(vsrc && overlayStep?.status !== 'running') ? `<p class="muted">${active(r) ? `${deckWhat[1]} aqui quando a pipeline terminar.` : deckWhat[2]}</p>` : '';
  // o formato e o fundo da exportação mudam depois: fica desatualizada, e o "Gerar de novo" aparece embaixo
  const bgName = (EXP_BG.find(b => b[0] === runBg(r)) || EXP_BG[0])[1];
  const deckOpts = deck && !RORUN() ? `<div class="vidbar"><span>Formato</span><div class="seg" role="group" aria-label="Formato">${Object.entries(EXP_OUT).map(([k, label]) =>
      `<button data-action="deck-out" data-out="${k}" aria-pressed="${deckOut === k}" ${active(r) ? 'disabled' : ''}>${label}</button>`).join('')}</div></div>
    ${deckOut === 'image' ? `<div class="vidbar"><span>Proporção</span><div class="seg" role="group" aria-label="Proporção da imagem">${Object.entries(EXP_FMT).map(([k, label]) =>
      `<button data-action="deck-format" data-format="${k}" aria-pressed="${(r.options?.format || 'feed') === k}" ${active(r) ? 'disabled' : ''}>${label}</button>`).join('')}</div></div>` : ''}
    ${deckOut === 'video' && (realOk() || r.options?.style === 'realista') ? `<div class="vidbar"><span>Estilo</span><div class="seg" role="group" aria-label="Estilo do vídeo">${[['desenho', 'Desenho'], ['realista', 'Realista']].map(([k, label]) =>
      `<button data-action="deck-style" data-style="${k}" aria-pressed="${(r.options?.style || 'desenho') === k}" ${active(r) ? 'disabled' : ''}>${label}</button>`).join('')}</div></div>` : ''}
    ${deckOut === 'video' && r.options?.style === 'realista' && (S.meta?.video_bases?.length || 0) > 1 ? `<div class="vidbar"><span>Modelo</span><button type="button" class="fieldbtn menusel deckbg" data-menu="deck-template" aria-haspopup="menu" aria-expanded="false" ${active(r) ? 'disabled' : ''}><span>${esc(runTemplateName(r))}</span>${MENU_CHEVRON}</button></div>` : ''}
    ${deckOut === 'video' && runChroma(r) ? `<div class="vidbar"><span>Sleeve</span><button type="button" class="fieldbtn menusel deckbg" data-menu="deck-sleeve" aria-haspopup="menu" aria-expanded="false" ${active(r) ? 'disabled' : ''}>${swatch(r.options?.sleeve)}<span>${esc(sleeveName(r.options?.sleeve))}</span>${MENU_CHEVRON}</button></div>` : ''}
    ${deckOut === 'carousel' ? carouselOpts(r) : ''}
    ${deckOut === 'carousel' || (deckOut === 'video' && r.options?.style === 'realista' && !runChroma(r)) ? '' : `<div class="vidbar"><span>Fundo</span><button type="button" class="fieldbtn menusel deckbg" data-menu="deck-bg" aria-haspopup="menu" aria-expanded="false" ${active(r) ? 'disabled' : ''}><span>${esc(bgName)}</span>${MENU_CHEVRON}</button></div>`}
    <input type="file" id="r-deckphoto" accept="image/jpeg,image/png,image/webp" hidden>` : '';
  patch($('#r-video'), videoBody || deckImage || deckWait || deckOpts ? `<section class="panel videobox" aria-labelledby="video-title"><div class="blockhead"><h3 id="video-title">${deck ? deckWhat[0] : 'O vídeo'}</h3></div>${deckImage}${deckWait}${videoBody}${deckOpts}${deck ? pend : ''}</section>` : '');
  renderOriginal(r);
  renderSocial(r);

  const cards = r.cards || [];
  const editable = !active(r) && !RORUN() && !deck;  // o administrador edita também a pipeline de outra conta; o deck se edita na lista
  renderUnsure(r, editable);
  renderBinder(r);
  renderRunMode(r, editable);
  renderRunSets(r, editable);
  renderRunLists(r, editable);
  renderRunFoil(r, editable);
  $('#r-opts').hidden = !['#r-mode', '#r-sets', '#r-listpick', '#r-foil'].some(id => $(id).innerHTML.trim());  // os ajustes são um card só
  $('#r-side').hidden = !['#r-video', '#r-yt'].some(id => $(id).innerHTML.trim());  // sem vídeo com overlay (cadastro), a coluna do lado some
  $('#view-run .cols').classList.toggle('single', $('#r-side').hidden);
  renderSwipeTip(r, editable);
  if (r.kind === 'lacrados') renderPacks(r, editable);
  else if (deck) renderDeckCards(r);
  else {
  patch($('#r-cardsfoot'), '');
  const best = cards.reduce((b, x) => (x.price_now ?? 0) > (b?.price_now ?? -1) ? x : b, null);
  const nrep = r.repeated || 0;
  runCardsHead('Cartas', cards.length, `<span class="sum num">${money(cards.reduce((s, x) => s + (x.price_now ?? x.price_open ?? 0), 0))}</span>${cards.length && !RORUN() ? `<span class="sanit"><button class="btn ghost small broom" data-action="sanitize" ${nrep && editable ? '' : 'disabled'}
    aria-label="Sanitizar: ${nrep ? `tirar ${nrep === 1 ? 'a carta repetida' : `as ${nrep} cartas repetidas`}` : 'nenhuma carta repetida'}"
    title="${nrep ? `Sanitizar: tira ${nrep === 1 ? 'a carta repetida' : `as ${nrep} cartas repetidas`}` : 'Sanitizar: nenhuma carta repetida'}">${BROOM}${nrep ? `<span class="num">${nrep}</span>` : ''}</button>${
    infoBtn('Sanitizar (a vassoura) tira as cartas repetidas: a mesma carta que apareceu mais de uma vez no vídeo fica só na primeira aparição. O número ao lado é quantas saem. Depois, reprocesse.', 'O que o Sanitizar faz')}</span>` : ''}`);
  // a carta que o reconhecimento viu sem firmar fica em Para conferir (`renderUnsure`), não na lista: aqui só as identificadas
  patch($('#r-cards'), cards.length ? cards.map(x => {
    const c = r.card_info[x.card], rr = rar(c.rarity, r.game);
    const check = x.check?.status === 'divergente'
      ? `<span class="warn" title="${esc(x.check.model)} leu: ${esc(x.check.name)} · ${esc(x.check.number)}">⚠ conferir</span>` : '';
    const name = `#${x.n}, ${esc(cardName(c, x.lang))}`;
    const marks = (x.lists || []).map(id => S.lists?.lists.find(l => l.id === id)).filter(Boolean);
    const listsBlock = marks.length ? cardListsDl(marks.map(l => cardListRow(l, listMember(l, x.card, c), false, { link: true }))) : '';
    const removedMark = x.lists_edited && !marks.length && (x.lists_auto || []).length;
    return `<li class="swipe${x === best ? ' best' : ''}" data-uid="${esc(x.uid)}"${editable ? '' : ' data-noremove'}>
      ${editable ? `<div class="swipe-act left"><button data-action="edit-card" data-uid="${esc(x.uid)}" aria-label="Editar a carta ${name}">${PENCIL}<span>Editar</span></button></div>` : ''}
      ${editable ? `<div class="swipe-act right"><button data-action="remove-card" data-uid="${esc(x.uid)}" aria-label="Remover a carta ${name}">${TRASH}<span>Remover</span></button></div>` : ''}
      <div class="pull${editable ? ' draggable' : ''}" data-card="${esc(x.card)}" data-foil="${x.foil}" title="${x === best ? 'Melhor carta' : ''}">
      <span class="n">#${x.n}</span>
      ${x.crop ? `<img loading="lazy" src="${esc(x.crop)}" alt="Recorte ${r.photo ? 'da foto' : 'do vídeo'}" draggable="false">` : '<span class="noimg">sem recorte</span>'}
      ${img(c, false, x.lang)}
      <div class="info"><div><b>${esc(cardName(c, x.lang))}</b>${x.lang === 'pt' ? ` ${LANG_PT}` : ''}</div><div class="ver">${esc(c.version || ' ')}</div>
        <div class="line"><span class="rar" style="--c:${rr.color}"><i></i>${esc(rr.label)}</span>${x.foil ? `<span class="foilpill">${foilTag(r.game)}</span>` : ''}
          <span class="price num" style="color:var(--text)">${money(x.price_now ?? x.price_open)}</span>${x.manual ? '<span>· corrigida</span>' : ''}${check}
          ${x.maybe_same ? `<span class="warn" title="Ela saiu de vista e voltou ao mesmo lugar logo depois de outra carta: pode ser a mesma da #${x.maybe_same}. Se for, remova esta.">↺ pode ser a #${x.maybe_same}</span>`
            : x.repeat_of ? `<span class="warn" title="A mesma carta já apareceu antes no vídeo; Sanitizar (a vassoura) tira esta e deixa a #${x.repeat_of}">↺ repete a #${x.repeat_of}</span>` : ''}
          ${x.out ? `<span title="A carta continua no vídeo, mas não está mais na coleção">· ${x.out === 'troca' ? 'trocada' : 'fora da coleção'}</span>` : ''}</div>
        ${removedMark ? '<div class="line"><span title="Você tirou a marcação de lista desta carta">· sem marca de lista</span></div>' : ''}
        <div class="line" title="${x.inliers ? `${x.inliers} pontos casados com a imagem oficial` : 'inserida manualmente'}">${esc(shortCode(c.set))}/${esc(c.number)}${r.photo ? '' : ` · ${x.t != null
          ? (r.original ? `<button type="button" class="linkbtn tseek" data-action="orig-seek" data-t="${x.t}" title="Ver a carta no vídeo original" aria-label="Ver a carta #${x.n} no vídeo, aos ${fmtT(x.t)} segundos">▶ ${x.t.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}s</button>`
            : x.t.toLocaleString('pt-BR', { maximumFractionDigits: 1 }) + 's') : '—'}`}</div>
      </div>${listsBlock ? `<div class="pulllists">${listsBlock}</div>` : ''}</div></li>`;
  }).join('') : `<p class="muted">${active(r) ? 'As cartas aparecem aqui quando a identificação terminar.' : 'Nenhuma carta identificada.'}</p>`);

  const removed = r.removed || [];
  const pending = r.status === 'stale';
  patch($('#r-edits'), (cards.length || removed.length) ? `
    ${removed.length ? runGroup('removed', 'Removidas', removed.length, '', `<ul class="pulls">${removed.map(x => {
      const c = r.card_info[x.card];
      return staticPull(r, { n: x.n ? `#${x.n}` : '', crop: x.crop, c, lang: x.lang, cls: 'out',
        title: `${esc(cardName(c, x.lang))}${x.foil ? ` <span class="foilpill">${foilTag(r.game)}</span>` : ''}`, sub: esc(c.version || `${shortCode(c.set)}/${c.number}`),
        acts: editable ? `<button class="btn ghost small" data-action="restore-card" data-uid="${esc(x.uid)}">Restaurar</button>` : '' });
    }).join('')}</ul>`) : ''}
    ${RORUN() ? '' : `<div class="reprocess${pending ? ' pending' : ''}">
      <p>${active(r) ? 'A pipeline está rodando; as cartas ficam editáveis quando ela terminar.'
        : pending ? `Edições pendentes: preços${cadastro ? ' e coleção' : ', coleção e vídeo'} só mudam depois de reprocessar.`
        : 'Deslize uma carta para a direita para editar (trocar por outra ou marcar o acabamento) ou para a esquerda para remover, depois reprocesse.'}</p>
      <button class="btn" data-action="resume" ${pending && editable ? '' : 'disabled'}>Reprocessar com as edições</button>
    </div>`}` : '');
  }

  $('#r-logbox').hidden = !S.me?.admin;  // o log é para quem cuida do servidor: só o administrador vê
  const log = $('#r-log');
  if (log.textContent !== (r.log || '')) {
    const atEnd = log.scrollTop + log.clientHeight >= log.scrollHeight - 8;
    log.textContent = r.log || '';
    if (atEnd) log.scrollTop = log.scrollHeight;
  }
}

// ---- deck: as cartas da lista uma vez cada, com quantas e o preço (a edição é na própria lista) ----
// as opções do carrossel na página da exportação: cada uma marca o carrossel como desatualizado (o "Gerar o carrossel")
function carouselOpts(r) {
  const o = carOpts(r), off = active(r) ? 'disabled' : '';
  const seg = (key, label, items) => `<div class="vidbar"><span>${label}</span><div class="seg" role="group" aria-label="${label}">${items.map(([k, t]) =>
    `<button data-action="deck-car" data-key="${key}" data-v="${esc(JSON.stringify(k))}" aria-pressed="${o[key] === k}" ${off}>${t}</button>`).join('')}</div></div>`;
  const sw = (key, label) => `<div class="vidbar"><span>${label}</span><input type="checkbox" role="switch" class="switch" data-car-switch="${key}" ${o[key] ? 'checked' : ''} ${off} aria-label="${label}"></div>`;
  const cover = r.card_info?.[o.cover];
  return seg('theme', 'Tema', [['dark', 'Escuro'], ['light', 'Claro']])
    + `<div class="vidbar"><span>Capa</span><button type="button" class="fieldbtn menusel deckbg" data-menu="deck-cover" aria-haspopup="menu" aria-expanded="false" ${off}><span>${esc(cover ? cardName(cover) : 'A carta de destaque')}</span>${MENU_CHEVRON}</button></div>`
    + sw('stats', 'Tipos e curva de custo')
    + seg('lang', 'Textos', [['pt', 'Português'], ['en', 'Inglês']])
    + sw('qr', 'QR code do deck no fim')
    + seg('scale', 'Tamanho', [[1, '1080 px'], [2, '2160 px']]);
}
async function setCarousel(r, key, value) {
  const now = { ...(r.options?.carousel || {}), [key]: value };
  await api(`/api/runs/${r.id}`, json({ carousel: now }, 'PATCH'));
  if (S.me?.prefs && key !== 'cover') { const { cover, ...keep } = now; S.me.prefs = { ...S.me.prefs, carousel: keep }; }  // a próxima começa assim
}
MENUS['deck-cover'] = () => {  // a carta da capa: a de destaque (a mais copiada, depois a de maior custo) ou uma do deck
  const r = S.run, now = carOpts(r).cover, ids = [...new Set((r.cards || []).map(x => x.card))];
  const pick = id => async () => { try { await setCarousel(r, 'cover', id); await refresh(); } catch (e) { notice(e.message); } };
  return [{ title: 'A carta de destaque', text: 'A mais copiada, depois a de maior custo', on: !now, run: pick(null) },
    ...ids.filter(id => r.card_info[id]).sort((a, b) => cardName(r.card_info[a]).localeCompare(cardName(r.card_info[b])))
      .map(id => ({ title: cardName(r.card_info[id]), text: r.card_info[id].version || '', on: now === id, run: pick(id) }))];
};
document.addEventListener('change', async ev => {  // as chaves do carrossel (tipos e curva, QR code)
  const key = ev.target.dataset?.carSwitch;
  if (!key || !S.run) return;
  ev.target.disabled = true;
  try { await setCarousel(S.run, key, ev.target.checked); await refresh(); } catch (e) { notice(e.message); ev.target.checked = !ev.target.checked; ev.target.disabled = false; }
});
function renderDeckCards(r) {
  const groups = new Map();
  for (const x of r.cards || []) {
    const g = groups.get(x.card) || { x, qty: 0 };
    g.qty += 1;
    groups.set(x.card, g);
  }
  const items = [...groups.values()];
  const unit = g => g.x.price_now ?? g.x.price_open;
  const total = items.reduce((s, g) => s + (unit(g) ?? 0) * g.qty, 0);
  runCardsHead('Cartas', (r.cards || []).length, `<span class="sum num">${money(total)}</span>`);
  patch($('#r-cardsfoot'), '');
  patch($('#r-cards'), items.length ? items.map(g => {
    const c = r.card_info[g.x.card], p = unit(g);
    return `<li class="deckcard"><span class="deckqty num" aria-label="${g.qty} ${g.qty === 1 ? 'cópia' : 'cópias'}">${g.qty}</span>${img(c, false)}
      <div class="info"><b>${esc(cardName(c))}</b><div class="ver">${esc(c.version || `${shortCode(c.set)}/${c.number}`)}</div>
        <div class="line"><span class="price num">${money(p)}</span>${g.qty > 1 && p != null ? `<span class="muted num">${g.qty}× = ${money(p * g.qty)}</span>` : ''}</div></div></li>`;
  }).join('') : `<p class="muted">${active(r) ? 'As cartas aparecem aqui quando o deck for lido.' : 'Nenhuma carta.'}</p>`);
  const list = S.lists?.lists.find(l => l.id === r.options?.list);
  patch($('#r-edits'), RORUN() ? '' : `<div class="reprocess"><p>As cartas são as da lista${list ? ` <a href="${listUrl(list)}">“${esc(list.name)}”</a>` : ''} quando a pipeline o leu. Mudou a lista? Rode de novo a partir de “Ler a lista”.</p></div>`);
}

// ---- registro de selados: os boosters da pilha, com correção de set, remoção e inclusão ----
const boosterSets = () => gameSets().filter(x => x.booster).slice().reverse();
// o card que ensina o gesto da lista: a carta de mentira desliza para um lado e para o outro, mostrando os dois botões
// (docs/design.md, "O card do deslizar"). Só com o que editar na lista; fechado pelo ✕, não volta
function renderSwipeTip(r, editable) {
  const packs = r.kind === 'lacrados', has = packs ? (r.pack_items || []).length : (r.cards || []).length;
  const what = packs ? 'o booster' : 'a carta';
  patch($('#r-cardstip'), editable && has ? tipCard('pipeline-deslizar', 'Deslize para editar',
    `<span class="swipedemo" aria-hidden="true"><span class="sd-act l">${PENCIL}Editar</span><span class="sd-act r">${TRASH}Remover</span>
      <span class="sd-row"><span class="sd-n"></span><span class="sd-img"></span><span class="sd-img"></span><span class="sd-lines"><i></i><i></i></span></span></span>`,
    `Arraste ${what} para a direita para editar, ou para a esquerda para remover.`) : '');
}
function renderPacks(r, editable) {
  const packs = r.pack_items || [], removed = r.removed || [], pending = r.status === 'stale';
  runCardsHead(packs.some(p => p.product) ? 'Selados' : 'Boosters', packs.length, `<span class="sum num">${money(packs.reduce((s, p) => s + (p.price_now ?? p.price_open ?? 0), 0))}</span>`);
  patch($('#r-cards'), packs.length ? packs.map(p => {
    const name = esc(p.product ? p.name : p.set_name || setTitle(p.set)), label = `#${p.n}, ${name}`;
    return `<li class="swipe" data-uid="${esc(p.uid)}">
      ${editable ? `<div class="swipe-act left"><button data-action="edit-pack" data-uid="${esc(p.uid)}" aria-label="Editar o booster ${label}">${PENCIL}<span>Editar</span></button></div>
      <div class="swipe-act right"><button data-action="remove-pack" data-uid="${esc(p.uid)}" aria-label="Remover o booster ${label}">${TRASH}<span>Remover</span></button></div>` : ''}
      <div class="pull packpull${editable ? ' draggable' : ''}" data-pack="${esc(p.uid)}">
        <span class="n">#${p.n}</span>
        ${p.crop ? `<img loading="lazy" src="${esc(p.crop)}" alt="Recorte ${r.photo ? 'da foto' : 'do vídeo'}" draggable="false">` : `<span class="packicon">${setIcon(p.set)}</span>`}
        <div class="info">
          <div class="pname">${setIcon(p.set, 'seticon small')}<b>${name}</b></div>
          ${p.product ? `<div class="line">${esc(p.set_name || setTitle(p.set))}</div>` : ''}
          <div class="line"><span class="price num" style="color:var(--text)">${money(p.price_now ?? p.price_open)}</span>
            ${p.value_usd != null ? '<span>· valor editado</span>' : ''}${p.manual ? `<span>· ${p.product ? 'escolhido por você' : 'set corrigido'}</span>` : ''}</div>
          ${r.photo ? '' : `<div class="line">${p.t.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}s</div>`}
        </div></div></li>`;
  }).join('') : `<p class="muted">${active(r) ? 'Os boosters aparecem aqui quando a identificação terminar.' : 'Nenhum booster identificado.'}</p>`);
  const options = sel => boosterSets().map(x => `<option value="${esc(x.code)}" ${x.code === sel ? 'selected' : ''}>${esc(x.name)}</option>`).join('');
  patch($('#r-cardsfoot'), editable && !runGroupClosed('cards') ? `<div class="packadd"><b>Faltou um booster?</b>
      <select id="pack-add-set" aria-label="Set do booster que faltou">${options(packs.at(-1)?.set)}</select>
      ${r.photo ? '' : '<input type="number" id="pack-add-t" min="0" step="0.1" placeholder="aos … s" aria-label="Instante do vídeo, em segundos">'}
      <button class="btn ghost small" data-action="add-pack">Incluir</button></div>` : '');
  patch($('#r-edits'), `
    ${removed.length ? runGroup('removed', 'Removidos', removed.length, '', `<ul class="pulls">${removed.map(p =>
      staticPull(r, { n: p.n ? `#${p.n}` : '', crop: p.crop, cls: 'out packpull', title: esc(p.set_name || setTitle(p.set)),
        acts: editable ? `<button class="btn ghost small" data-action="restore-pack" data-uid="${esc(p.uid)}">Restaurar</button>` : '' })).join('')}</ul>`) : ''}

    ${RORUN() ? '' : `<div class="reprocess${pending ? ' pending' : ''}">
      <p>${active(r) ? 'A pipeline está rodando; os boosters ficam editáveis quando ela terminar.'
        : pending ? 'Edições pendentes: preços, selados e vídeo só mudam depois de reprocessar.'
        : 'Deslize um booster para a direita para editar (set e valor) ou para a esquerda para remover, depois reprocesse.'}</p>
      <button class="btn" data-action="resume" ${pending && editable ? '' : 'disabled'}>Reprocessar com as edições</button>
    </div>`}`);
}
// ---- para conferir: o que o reconhecimento viu sem certeza fica fora até a pessoa dizer o que é (HIG Machine
// learning: com confiança baixa, peça para confirmar). Cada item mostra o recorte, o porquê e as sugestões ----
function unsureText(r, u) {
  if (u.reason === 'product') {
    const c = u.candidates[0];
    return { title: 'Selado que não é booster', text: c ? `Parece ${c.name}, de ${c.set_name}. As fotos oficiais desses produtos se parecem: confira qual é.` : 'Confira qual é.' };
  }
  if (u.reason === 'missing') return {
    title: u.rarity ? `Falta uma carta ${u.rarity}` : 'Falta uma carta',
    text: `Um booster tem ${u.pack_size} cartas e o vídeo mostrou ${u.shown}.${u.candidates.length ? '' : ' O reconhecimento não viu qual foi.'}` };
  const c = r.card_info[u.candidates[0]?.card_id];
  return { title: 'Carta não identificada', text: c ? `Pode ser ${cardName(c)}${c.version ? `, ${c.version}` : ''}: confirme ou escolha outra.`
    : 'O reconhecimento não firmou nenhuma carta aqui.' };
}
// ---- o editor de sets do cadastro, no padrão das listas (deck e coleção): a 1ª linha é o Automático e as outras são os sets, cada
// um com a sua chave. Os sets achados no vídeo entram ligados; um autocomplete acima da lista põe outro set, já ligado. Desligar
// um set achado o tira do scan; desligar um que você pôs o tira da lista. Os sets que apareceram de leve no vídeo ficam
// desligados, para ligar ----
const setRowHtml = (x, disabled) => kv(`<span class="setname">${setIcon(x.code, 'seticon small')} ${esc(setTitle(x.code))}</span><small>${esc(x.sub)}</small>`,
  `<input type="checkbox" role="switch" class="switch" data-set-toggle="${esc(x.code)}" ${x.on ? 'checked' : ''} ${disabled ? 'disabled' : ''}
    aria-label="Procurar cartas de ${esc(setTitle(x.code))}">`);
const setsAutoRow = (auto, disabled) => kv('<span class="setname">Automático</span><small>o scan acha os sets pelo vídeo</small>',
  `<input type="checkbox" role="switch" class="switch" data-sets-auto ${auto ? 'checked' : ''} ${disabled ? 'disabled' : ''} aria-label="Achar os sets automaticamente">`);
// quem edita vê o Automático e, embaixo, o campo dos sets (o mesmo do filtro de listas, `.fieldbtn`, que diz o que está ligado); a lista
// de sets e o autocomplete ficam no diálogo (`chooseSets`). Quem só vê, o Automático e os sets como linhas
function setsEditorHtml({ auto, rows, disabled }) {
  if (disabled) return `<div class="setsedit">${cardListsDl([setsAutoRow(auto, true), ...rows.map(x => setRowHtml(x, true))])}</div>`;
  const f = fieldInner(rows.filter(x => x.on).map(x => setTitle(x.code)), 'Nenhum set', 'sets');
  return `<div class="setsedit">${cardListsDl([setsAutoRow(auto, false)])}${listsFieldBtn('data-sets-open', f, 'Sets das cartas')}</div>`;
}
// o diálogo dos sets: o autocomplete no alto (o set escolhido entra já ligado) e a lista de sets, cada um com a chave. O ✕ cancela e o
// botão principal confirma; devolve os códigos ligados, ou null. `rows` são {code, on, sub}; `auto` diz se o Automático está ligado
// (desligado, o scan procura só nos sets ligados, então precisa de pelo menos um)
function chooseSets({ game, rows, auto, ok = 'Escolher' }) {
  return new Promise(resolve => {
    let list = rows.map(x => ({ ...x })), done = false;
    $('#dlgbody').innerHTML = `<form class="editcard" id="sets-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Sets das cartas</h2>
      <div class="setsedit"><div class="setadd" data-set-add></div><div id="sets-rows"></div></div>
      <p class="kvnote">${auto ? 'Os sets achados no vídeo aparecem ligados; desligue o que não é da coleção. Um set que você busca entra ligado.'
        : 'O scan procura só nos sets ligados. Um set que você busca entra ligado.'}</p>
      <p class="error" id="sets-error" hidden></p>
      <div class="actions"><button class="btn" type="submit">${esc(ok)}</button></div>
    </form>`;
    const form = $('#sets-form');
    const draw = () => patch($('#sets-rows'), list.length ? cardListsDl(list.map(x => setRowHtml(x, false))) : '<p class="kvnote">Nenhum set ainda: busque um acima.</p>');
    form.onchange = ev => {
      const t = ev.target.closest('[data-set-toggle]');
      if (t) { list.find(x => x.code === t.dataset.setToggle).on = t.checked; $('#sets-error').hidden = true; }
    };
    form.onsubmit = ev => {
      ev.preventDefault();
      if (!auto && !list.some(x => x.on)) { $('#sets-error').textContent = 'Ligue pelo menos um set, ou deixe o Automático ligado.'; $('#sets-error').hidden = false; return; }
      done = true;
      $('#dlg').close();
    };
    draw();
    setPicker(form.querySelector('[data-set-add]'), game, () => list.map(x => x.code), code => { list.unshift({ code, on: true, sub: 'incluído por você' }); draw(); });
    $('#dlg').className = 'dlg narrow';
    $('#dlg').addEventListener('close', () => resolve(done ? list.filter(x => x.on).map(x => x.code) : null), { once: true });
    if (!$('#dlg').open) $('#dlg').showModal();
  });
}
// o autocomplete de sets (como a busca de pessoas): digite o nome ou o código e escolha; `taken()` são os que já estão na lista
function setPicker(box, game, taken, onPick) {
  box.innerHTML = `<input type="search" class="personq" placeholder="Adicionar set (nome ou código)" aria-label="Adicionar um set" autocomplete="off" spellcheck="false">
    <ul class="pickcards picksets" aria-live="polite"></ul>`;
  const input = box.querySelector('input'), list = box.querySelector('ul');
  let found = [];
  const search = () => {
    const q = norm(input.value.trim());
    if (q.length < 2) { found = []; list.innerHTML = ''; return; }
    const have = new Set(taken());
    found = S.meta.sets.filter(x => x.game === game && x.indexed && !have.has(x.code) && norm(`${x.name} ${x.name_pt || ''} ${x.short} ${x.code}`).includes(q)).slice(0, 8);
    list.innerHTML = found.length ? found.map((x, i) => `<li><button type="button" data-pick="${i}">${setIcon(x.code, 'seticon small')}
      <span class="pickinfo"><b>${esc(x.name)}</b><span class="muted small">${esc(x.short)}${x.released_at ? ` · ${esc(String(x.released_at).slice(0, 4))}` : ''}</span></span></button></li>`).join('')
      : '<li class="muted">Nenhum set baixado com esse nome. Baixe o set em Admin → Sets.</li>';
  };
  const pick = x => { input.value = ''; found = []; list.innerHTML = ''; onPick(x.code); };
  input.oninput = search;
  input.onkeydown = ev => { if (ev.key === 'Enter') { ev.preventDefault(); if (found.length) pick(found[0]); } };
  list.onclick = ev => { const b = ev.target.closest('[data-pick]'); if (b) pick(found[+b.dataset.pick]); };
}
// ---- como o cadastro em vídeo foi gravado: cartinhas em carrossel. O scan tem um jeito de ler para cada modo; no Automático ele
// escolhe sozinho. Cada cartinha tem uma animação de como gravar (docs/design.md, "A animação de cada modo"): a carta é a do
// fundo do site (a moldura e o losango, nas cores do jogo, --g1 a --g4) e o visor da câmera são os quatro cantos. Só CSS ----
const MC = (cls = '') => `<i class="mc${cls ? ` ${cls}` : ''}"></i>`;
const MODE_ANIM = {
  // o visor parado, uma carta e a varredura do scan: o cardline olha e escolhe
  '': `<span class="vf"></span>${MC('c1')}<span class="scanbeam"></span><span class="spark">✦</span>`,
  // a câmera parada e as cartas trocando no mesmo lugar: a de cima sai e a próxima aparece
  pilha: `${MC('c1 p1')}${MC('c2 p2')}${MC('c4 p3')}<span class="vf"></span>`,
  // as cartas abertas na mesa e o visor passeando de uma em uma
  mesa: `${['c1', 'c2', 'c4', 'c3', 'c1', 'c2'].map((c, k) => MC(`${c} t${k}`)).join('')}<span class="vf"></span>`,
  // a página parada no visor e, de tempo em tempo, a folha virando para a próxima
  fichario: `<span class="page pa">${MC('c1').repeat(9)}</span><span class="page pb">${MC('c2').repeat(9)}</span>
    <span class="page leaf la">${MC('c1').repeat(9)}</span><span class="page leaf lb">${MC('c2').repeat(9)}</span><span class="vf"></span>`,
};
// o selo dos recursos em beta (docs/design.md, "Selo de beta")
const BETA = '<span class="betatag">Beta</span>';
const VIDEO_MODES = [
  { id: '', name: 'Automático', text: 'O cardline olha o vídeo e escolhe o jeito de ler.' },
  { id: 'pilha', name: 'Pilha', rec: true, text: 'Vire as cartas uma a uma no mesmo lugar, com a câmera parada.' },
  { id: 'mesa', name: 'Mesa', text: 'Cartas abertas na mesa e a câmera passeando por cima.' },
  { id: 'fichario', name: 'Fichário', text: 'Uma página por vez: pare uns segundos e vire a página.' },
];
const MODE_INFO = 'Como o vídeo foi gravado. Automático: o cardline escolhe pelo que vê (cartas sempre no mesmo lugar com a câmera parada é pilha). Se ele errar o jeito, escolha o seu. Mudar o modo identifica as cartas de novo quando você reprocessar.';
function modePickerHtml(value, disabled, name = 'video-mode') {
  // a Pilha é o jeito que o scan lê melhor: vem em destaque, com o selo "Recomendado"
  return `<div class="modes" role="radiogroup" aria-label="Como foi gravado">${VIDEO_MODES.map(m => `<label class="modecard${m.rec ? ' rec' : ''}">
    <input type="radio" name="${name}" value="${m.id}" ${m.id === (value || '') ? 'checked' : ''} ${disabled ? 'disabled' : ''}>
    <span class="modeanim m-${m.id || 'auto'}" aria-hidden="true">${MODE_ANIM[m.id]}</span>
    <b class="modename">${m.name}${m.rec ? '<span class="rectag">Recomendado</span>' : ''}</b><small>${esc(m.text)}</small></label>`).join('')}</div>`;
}
// a cartinha marcada vem para a vista (o carrossel rola); `onPick(valor)` recebe a escolha
function bindModePicker(box, onPick) {
  box.onchange = ev => {
    const t = ev.target;
    if (!t.matches('input[type=radio]')) return;
    t.closest('.modecard').scrollIntoView({ inline: 'nearest', block: 'nearest', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
    onPick(t.value);
  };
}
function patchModes(box, html) {  // redesenhar não pode levar o carrossel de volta ao começo
  const keep = box.querySelector('.modes')?.scrollLeft || 0;
  if (!patch(box, html)) return;
  const row = box.querySelector('.modes'), on = row?.querySelector('input:checked')?.closest('.modecard');
  if (keep) row.scrollLeft = keep;
  else if (on) {  // abriu agora: a marcada (a do fichário fica no fim) já vem à vista, sem mexer na rolagem da página
    const r = row.getBoundingClientRect(), c = on.getBoundingClientRect();
    if (c.right > r.right || c.left < r.left) row.scrollLeft += c.left - r.left;
  }
}
let newMode = '';
async function confirmRescan(r, change, ok) {  // mudar o scan descarta as correções feitas nas cartas: avisa uma vez por pipeline
  const fixes = (r.cards || []).filter(x => x.manual).length + (r.removed || []).length + (r.dismissed || []).length;
  if (!fixes || setsWarned.has(r.id)) return true;
  if (!await ask('Identificar as cartas de novo?', { ok,
    text: `${change}, o reprocessamento tira as cartas do vídeo de novo, e ${fixes === 1 ? 'a correção feita nas cartas se perde' : `as ${fixes} correções feitas nas cartas se perdem`}.` })) return false;
  setsWarned.add(r.id);
  return true;
}
// o fichário: as páginas que o vídeo mostrou, os bolsos de cada uma e os sem carta identificada (scan.json, `album`)
function albumLine(a) {
  if (!a) return '';
  const at = s => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  const short = a.short_pages || [];
  const where = short.length ? `, ${short.length === 1 ? 'na página de' : 'nas páginas de'} ${short.map(p => at(p.t)).join(', ')}` : '';
  const blank = a.blank ? ` · ${a.blank} ${a.blank === 1 ? 'bolso' : 'bolsos'} sem carta identificada (vazio, fora do quadro ou sem leitura)${where}`
    : ', todos com carta';
  return `<p class="muted small">${a.pages} ${a.pages === 1 ? 'página' : 'páginas'} de ${a.pockets} bolsos${blank}.</p>`;
}
// ---- o fichário folheado (docs/design.md, "O fichário folheado"): as páginas duas a duas, como o fichário aberto (o lado
// de cada página vem do vídeo, `album.sides`: virar a folha deixa a câmera do mesmo lado, passar para a página do lado
// muda), a folha que vira com o dedo ou com as setas, e o Exemplar | Referência (a foto do vídeo ou a imagem oficial). Um
// componente só para a pipeline, o lugar guardado e o card do feed: `bk` = { cols, rows, pages: [{ n, side, pockets: [índice
// em items | null] }], items: [{ img, crop, name, foil }], cover?: { name, color, photo } } ----
S.bookAt = new Map();  // o fichário → o par de páginas aberto
const bookFace = () => store.get('bookFace') === 'ref' ? 'ref' : 'copy';  // conveniência de quem olha: fica neste aparelho
const COVER = { cover: true };
function bookSpreads(bk) {
  // a página entra no par de cima se ele ainda não tem página daquele lado (as duas foram filmadas uma depois da outra, sem
  // virar a folha); senão abre outro par. Sem o lado, alterna a partir da direita (a primeira depois da capa)
  const out = bk.cover ? [{ R: COVER }] : [];
  let guess = 'R';
  for (const p of bk.pages) {
    const side = p.side || guess, last = out.at(-1);
    if (last && !last[side] && !(last.R === COVER)) last[side] = p; else out.push({ [side]: p });
    guess = side === 'L' ? 'R' : 'L';
  }
  return out;
}
function bookPocket(bk, i, act) {
  const it = i == null ? null : bk.items[i];
  if (!it) return '<li class="bpocket nocard"></li>';  // não "empty": a regra global .empty (o aviso de lista vazia) põe 60px de padding
  const src = bookFace() === 'ref' ? (it.img || it.crop) : (it.crop || it.media || it.img);
  return `<li class="bpocket${it.foil ? ' foil' : ''}"><button type="button" ${act(i)} aria-label="${esc(it.name)}">
    ${src ? `<img loading="lazy" src="${esc(src)}" alt="" draggable="false">` : `<span class="noimg">${esc(it.name)}</span>`}${it.ask ? '<span class="pn ask">?</span>' : ''}</button></li>`;
}
function bookPage(bk, page, side, act) {
  if (page === COVER) {
    const c = bk.cover || {};
    return `<div class="bpage cover ${side}" style="--c:${esc(c.color || '#1c1c1e')}${c.photo ? `;--ph:url('${esc(c.photo)}')` : ''}">
      ${c.photo ? '' : `<b>${esc(c.name || 'Fichário')}</b>`}</div>`;
  }
  if (!page) return `<div class="bpage blank ${side}"></div>`;
  return `<div class="bpage ${side}"><ol style="--cols:${bk.cols}">${page.pockets.map(i => bookPocket(bk, i, act)).join('')}</ol>
    <span class="bnum num">${page.n}</span></div>`;
}
function bookSpread(bk, sp, act) {
  return `<div class="bleft">${bookPage(bk, sp.L, 'l', act)}</div><div class="bright">${bookPage(bk, sp.R, 'r', act)}</div>`;
}
function bookLabel(sp) {
  if (sp.R === COVER) return 'Capa';
  const ns = [sp.L?.n, sp.R?.n].filter(Boolean).sort((a, b) => a - b);
  return ns.length === 2 ? `Páginas ${ns[0]} e ${ns[1]}` : `Página ${ns[0]}`;
}
// o fichário inteiro: a barra (Exemplar | Referência e as setas com as páginas abertas) e o par de páginas. `act(i)` dá os
// atributos do botão de cada bolso (o que o toque faz, em cada tela)
function bookHtml(bk, key, act, { bar = true, story = false } = {}) {
  const spreads = bookSpreads(bk), k = Math.min(S.bookAt.get(key) || 0, spreads.length - 1), sp = spreads[k];
  const face = bookFace();
  return `<div class="book" data-book="${esc(key)}" style="--rows:${bk.rows};--cols:${bk.cols}">
    ${bar ? `<div class="bookbar"><span class="seg small" role="group" aria-label="O que mostrar nos bolsos">
      <button type="button" data-book-face="copy" aria-pressed="${face === 'copy'}">Exemplar</button>
      <button type="button" data-book-face="ref" aria-pressed="${face === 'ref'}">Referência</button></span>
      <span class="booknav"><button type="button" class="btn ghost small" data-book-turn="-1" ${k ? '' : 'disabled'} aria-label="Virar para trás">‹</button>
      <span class="num" aria-live="polite">${bookLabel(sp)}</span>
      <button type="button" class="btn ghost small" data-book-turn="1" ${k < spreads.length - 1 ? '' : 'disabled'} aria-label="Virar para a frente">›</button></span></div>` : ''}
    <div class="spread${sp.R === COVER ? ' closed' : ''}">${bookSpread(bk, sp, act)}<i class="spine" aria-hidden="true"></i></div>
    ${story ? `<span class="booknav bookpill"><button type="button" data-book-turn="-1" ${k ? '' : 'disabled'} aria-label="Virar para trás">‹</button>
      <span class="num" aria-live="polite">${sp.R === COVER ? 'Abrir o fichário' : bookLabel(sp)}</span>
      <button type="button" data-book-turn="1" ${k < spreads.length - 1 ? '' : 'disabled'} aria-label="Virar para a frente">›</button></span>` : ''}</div>`;
}
// virar a folha: a folha (a página da direita, ou a da esquerda para trás) gira sobre a lombada, com a página seguinte no
// verso; no fim, a tela se redesenha no par novo. Com o "reduzir movimento", troca sem girar
const books = new Map();  // o fichário → { bk, act, redraw }
function bookTurn(el, step) {
  const key = el.dataset.book, b = books.get(key);
  if (!b || el._turning) return;
  const spreads = bookSpreads(b.bk), k = Math.min(S.bookAt.get(key) || 0, spreads.length - 1), to = k + step;
  if (to < 0 || to >= spreads.length) return;
  const done = () => { el._turning = false; S.bookAt.set(key, to); b.redraw(); };
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) { done(); return; }
  const cur = spreads[k], nxt = spreads[to], spread = el.querySelector('.spread');
  el._turning = true;
  const fwd = step > 0;
  spread.classList.toggle('closed', nxt.R === COVER);  // o fichário fechado fica no meio; ao abrir, desliza para o lado
  // embaixo, o que aparece quando a folha passa: para a frente, a esquerda de agora e a direita do par seguinte
  spread.querySelector(fwd ? '.bright' : '.bleft').innerHTML = bookPage(b.bk, fwd ? nxt.R : nxt.L, fwd ? 'r' : 'l', b.act);
  const sheet = document.createElement('div');
  sheet.className = `sheet ${fwd ? 'fwd' : 'back'}`;
  sheet.innerHTML = `<div class="face front">${bookPage(b.bk, fwd ? cur.R : cur.L, fwd ? 'r' : 'l', b.act)}</div>
    <div class="face backside">${bookPage(b.bk, fwd ? nxt.L : nxt.R, fwd ? 'l' : 'r', b.act)}</div>`;
  spread.appendChild(sheet);
  sheet.addEventListener('animationend', done, { once: true });
  setTimeout(() => { if (el._turning) done(); }, 1200);  // a aba no fundo não anima: o par troca do mesmo jeito
}
function bindBook(box, key, bk, act, redraw) { books.set(key, { bk, act, redraw }); }
document.addEventListener('click', ev => {
  const face = ev.target.closest('[data-book-face]'), turn = ev.target.closest('[data-book-turn]');
  if (face) {
    store.set('bookFace', face.dataset.bookFace);
    for (const [k, b] of books) if (document.querySelector(`[data-book="${CSS.escape(k)}"]`)) b.redraw();
  }
  if (turn) bookTurn(turn.closest('.book'), +turn.dataset.bookTurn);
});
// o dedo que arrasta de lado vira a folha (o toque curto continua abrindo a carta)
document.addEventListener('pointerdown', ev => {
  const spread = ev.target.closest('.book .spread');
  if (!spread || ev.button > 0) return;
  const x0 = ev.clientX, y0 = ev.clientY;
  const up = e => {
    removeEventListener('pointerup', up); removeEventListener('pointercancel', up);
    const dx = e.clientX - x0, dy = e.clientY - y0;
    if (Math.abs(dx) > 40 && Math.abs(dx) > 1.5 * Math.abs(dy)) {
      spread._swiped = true; setTimeout(() => { spread._swiped = false; }, 0);
      bookTurn(spread.closest('.book'), dx < 0 ? 1 : -1);
    }
  };
  addEventListener('pointerup', up); addEventListener('pointercancel', up);
});
document.addEventListener('click', ev => {  // o arraste que virou a folha não abre a carta embaixo do dedo
  if (ev.target.closest('.book .spread')?._swiped) { ev.stopPropagation(); ev.preventDefault(); }
}, true);

// o fichário virtual da pipeline: as páginas como o vídeo mostrou, cada exemplar no bolso dele (scan.json, `page` e `pocket`
// de cada carta e de cada item para conferir); o bolso leva à linha da carta na lista (o item, à imagem de perto)
function runBook(r) {
  const [cols, rows] = r.album.layout || [3, 3], sides = r.album.sides || [];
  const items = [], pages = new Map(), loose = [];
  const entries = [...(r.cards || []).filter(x => x.page).map(x => ({ x, card: true })), ...(r.unsure_items || []).filter(u => u.page).map(x => ({ x, card: false }))];
  for (const o of entries) {
    const [row, col] = o.x.pocket || [];
    if (!row || row > rows || col > cols) { loose.push(o); continue; }
    const here = pages.get(o.x.page) || Array(cols * rows).fill(null);
    pages.set(o.x.page, here);
    if (here[(row - 1) * cols + col - 1] != null) continue;  // dois no mesmo bolso: fica o primeiro (o outro segue na lista)
    const c = o.card ? r.card_info[o.x.card] : null;
    here[(row - 1) * cols + col - 1] = items.length;
    items.push({ uid: o.x.uid, card: o.card, crop: o.x.crop, img: c ? (c.img || c.local) : null, foil: o.card && o.x.foil, ask: !o.card,
                 name: o.card ? `#${o.x.n}, ${cardName(c, o.x.lang)}` : 'Para conferir' });
  }
  return { bk: { cols, rows, items, pages: [...pages].sort((a, b) => a[0] - b[0]).map(([n, pockets]) => ({ n, side: sides[n - 1] || null, pockets })) }, loose };
}
function renderBinder(r) {
  const box = $('#r-binder');
  if (!r.album || !(r.cards || []).some(x => x.page)) { patch(box, ''); return; }
  const { bk, loose } = runBook(r), key = `run${r.id}`;
  const act = i => `data-action="binder-go" data-uid="${esc(bk.items[i].uid)}" data-card="${bk.items[i].card}"`;
  bindBook(box, key, bk, act, () => { box._html = null; renderBinder(S.run); });
  const label = o => o.card ? `#${o.x.n}, ${cardName(r.card_info[o.x.card], o.x.lang)}` : 'Para conferir';
  // guardar o fichário: vira um lugar da aba Listas, com estas páginas (e as que o reprocessamento acertar)
  const keep = r.storage ? `<a class="linkbtn" href="#/colecao/listas/lugar/${r.storage.id}?jogo=${r.game || 'lorcana'}">Guardado em “${esc(r.storage.name)}”</a>`
    : !RO() && r.status === 'done' ? '<button type="button" class="btn ghost small" data-action="binder-keep">Guardar o fichário</button>' : '';
  patch(box, runGroup('binder', 'Fichário', bk.pages.length, keep ? `<span class="groupact">${keep}</span>` : '', bookHtml(bk, key, act)
    + (loose.length ? `<p class="muted small">Sem o bolso: ${loose.map(o => esc(label(o))).join(', ')}.</p>` : ''),
    'As páginas como o vídeo mostrou, duas a duas como no fichário aberto, cada exemplar no bolso em que estava. Arraste de lado ou use as setas para virar a folha. Exemplar mostra a foto do vídeo; Referência, a imagem oficial.'));
}
function renderRunMode(r, editable) {
  const box = $('#r-mode');
  if (r.kind !== 'cadastro' || r.photo) { patch(box, ''); return; }
  // no automático, a cartinha marcada é o jeito que o scan usou (guardado no scan.json), para quem edita ver o que ele decidiu
  const chosen = r.options?.video_mode || '', found = chosen ? '' : r.video_mode_scan || '';
  // quem administra marca o cadastro em pilha como a filmagem base do vídeo realista (a mão, a luz e o som dele)
  const pile = (chosen || found) === 'pilha', mine = !S.viewAs && S.me?.admin;
  const on = !!r.options?.base;
  const baseRow = pile && mine && r.status !== 'running' ? `<div class="switchrow baserow"><label for="run-base-${r.id}">Filmagem base do vídeo realista${infoBtn('Um modelo do vídeo realista da exportação de uma lista: a mão, o movimento, a luz e o som desta filmagem, com as cartas da lista no lugar das filmadas. Com mais de um modelo, quem exporta escolhe. Na primeira exportação com ele, o cardline prepara a base (uns 4 minutos).')}</label>
    <input type="checkbox" role="switch" class="switch" id="run-base-${r.id}" data-action="run-base" ${on ? 'checked' : ''}></div>
    ${on ? `<div class="baseopts"><input type="text" id="run-base-name-${r.id}" maxlength="40" placeholder="Nome do modelo (Filmagem #${r.id})" aria-label="Nome do modelo" value="${esc(r.options?.base_name || '')}">
      <div class="switchrow"><label for="run-base-private-${r.id}">Só para mim${infoBtn('Só a sua conta vê e usa este modelo. Use para testar uma filmagem que não é sua: as outras contas não podem publicar vídeos com a mão e o vídeo de outra pessoa.')}</label>
        <input type="checkbox" role="switch" class="switch" id="run-base-private-${r.id}" data-action="run-base-private" ${r.options?.base_private ? 'checked' : ''}></div></div>` : ''}` : '';
  patchModes(box, `<section class="runsets" aria-labelledby="runmode-title"><h4 id="runmode-title">Como foi gravado${infoBtn(MODE_INFO)}</h4>
    ${modePickerHtml(chosen || found, !editable, `run-mode-${r.id}`)}${albumLine(r.album)}${baseRow}</section>`);
  if (!editable) return;
  bindModePicker(box, async mode => {
    const undo = () => { box._html = null; renderRunMode(S.run, true); }  // a escolha não valeu: a cartinha volta para a de antes
    if (!await confirmRescan(S.run, 'Com outro modo de leitura', 'Mudar o modo')) { undo(); return; }
    try { await api(`/api/runs/${r.id}`, json({ video_mode: mode }, 'PATCH')); await refresh(); }
    catch (e) { notice(e.message); undo(); }
  });
}
// ---- os sets em que o scan procurou as cartas: dá para tirar, pôr outro e reprocessar (identifica de novo). Os sets
// que apareceram de leve e não firmaram ficam para conferir, com "Incluir" ----
// o estado do editor de sets de uma pipeline de cadastro: o automático, as linhas (cada uma com a chave) e o que fica nas opções
function runSetRows(r) {
  const hint = r.set_hint || [], auto = !hint.length, more = r.options?.more_sets || [], skip = r.options?.skip_sets || [];
  const found = r.sets || [], rows = [];
  const add = (code, on, sub) => { if (!rows.some(x => x.code === code)) rows.push({ code, on, sub }); };
  if (auto) {
    found.forEach(c => add(c, !skip.includes(c), more.includes(c) ? 'incluído por você' : 'achado no vídeo'));
    more.forEach(c => add(c, true, 'incluído por você'));
    skip.forEach(c => add(c, false, 'achado no vídeo, desligado'));
  } else hint.forEach(c => add(c, true, 'escolhido por você'));
  (r.weak_sets || []).forEach(w => add(w.code, false, 'apareceu de leve no vídeo'));
  return { auto, hint, more, skip, rows };
}
const setsWarned = new Set();  // as pipelines em que já avisei que mudar os sets descarta as correções
async function saveRunSets(r, auto, sets, more, skip) {
  if (!await confirmRescan(r, 'Com outros sets', 'Mudar os sets')) { renderRunSets(S.run, true); return; }
  try { await api(`/api/runs/${r.id}`, json({ scan_sets: { auto, sets, more, skip } }, 'PATCH')); await refresh(); }
  catch (e) { notice(e.message); renderRunSets(S.run, true); }
}
function saveRunSetsFrom(r, auto, codes) {  // os sets ligados viram a lista (sem o Automático) ou o que entra a mais e o que sai
  const found = r.sets || [];
  return auto ? saveRunSets(r, true, [], codes.filter(c => !found.includes(c)), found.filter(c => !codes.includes(c))) : saveRunSets(r, false, codes, [], []);
}
function toggleRunSetsAuto(r, on) {
  const m = runSetRows(r), onCodes = m.rows.filter(x => x.on).map(x => x.code);
  if (!on && !onCodes.length) { notice('Ligue pelo menos um set antes de desligar o Automático.'); renderRunSets(r, true); return; }  // desligar: a lista de agora vira a escolhida
  return saveRunSetsFrom(r, on, onCodes);
}
function renderRunSetsEditor(r, editable) {
  const box = $('#r-sets'), m = runSetRows(r);
  patch(box, `<section class="runsets" aria-labelledby="runsets-title"><h4 id="runsets-title">Sets das cartas${infoBtn('Automático: o cardline acha os sets pelo vídeo. O campo abre a lista: os sets achados aparecem ligados e dá para desligar, e a busca põe outro set, já ligado. Sem o Automático, o scan procura só nos sets ligados. Mudar os sets identifica as cartas de novo quando você reprocessar.')}</h4>
    ${setsEditorHtml({ auto: m.auto, rows: m.rows, disabled: !editable })}</section>`);
  if (!editable) return;
  box.onclick = async ev => {
    if (!ev.target.closest('[data-sets-open]')) return;
    const run = S.run, now = runSetRows(run);
    const codes = await chooseSets({ game: run.game, rows: now.rows, auto: now.auto, ok: 'Salvar' });
    const before = now.rows.filter(x => x.on).map(x => x.code);
    if (codes && [...codes].sort().join() !== [...before].sort().join()) saveRunSetsFrom(run, now.auto, codes);
  };
  box.onchange = ev => { if (ev.target.matches('[data-sets-auto]')) toggleRunSetsAuto(S.run, ev.target.checked); };
}
function renderRunSets(r, editable) {
  if (r.kind === 'cadastro') { renderRunSetsEditor(r, editable); return; }
  if (r.kind === 'lacrados' || r.kind === 'deck' || !r.sets) { patch($('#r-sets'), ''); return; }
  // sem lista escolhida, o scan acha os sets sozinho; o que a pessoa inclui entra a mais (`more_sets`), sem fixar a lista
  const auto = !r.set_hint.length, more = r.options?.more_sets || [], one = r.kind === 'abertura';
  const chosen = [...(r.set_hint.length ? r.set_hint : r.sets), ...more.filter(c => !(r.set_hint.length ? r.set_hint : r.sets).includes(c))];
  const free = S.meta.sets.filter(x => x.game === r.game && x.indexed && !chosen.includes(x.code)).reverse();
  const weak = (r.weak_sets || []).filter(w => !chosen.includes(w.code));
  patch($('#r-sets'), `<section class="runsets" aria-labelledby="runsets-title">
    <h4 id="runsets-title">${one ? 'Set das cartas' : 'Sets das cartas'}</h4>
    <div class="newsets">${chosen.map(c => `<span class="chip setchip">${setIcon(c, 'seticon small')}${esc(setTitle(c))}${editable && !one
      ? `<button type="button" class="linkbtn" data-action="set-remove" data-code="${esc(c)}" aria-label="Tirar ${esc(setTitle(c))}">✕</button>` : ''}</span>`).join('')}
      ${editable && free.length ? `<select id="run-set-add" data-ph aria-label="${one ? 'Trocar o set' : 'Adicionar um set'}"><option value="">${one ? 'Trocar o set' : '+ Adicionar set'}</option>
        ${free.map(x => `<option value="${esc(x.code)}">${esc(x.short)} · ${esc(x.name)}</option>`).join('')}</select>` : ''}</div>
    ${weak.length ? `<p class="muted small">Para conferir: ${weak.length === 1 ? 'este set apareceu' : 'estes sets apareceram'} de leve no vídeo, sem firmar uma carta.</p>
      <div class="newsets">${weak.map(w => `<span class="chip setchip">${setIcon(w.code, 'seticon small')}${esc(setTitle(w.code))}${editable
        ? `<button type="button" class="linkbtn" data-action="set-add" data-code="${esc(w.code)}">Incluir</button>` : ''}</span>`).join('')}</div>` : ''}
    ${editable ? `<p class="muted small">${!auto ? 'Escolhidos por você.' : more.length ? 'Achados pelo reconhecimento, mais os que você incluiu.' : 'Achados pelo reconhecimento.'} Mudar os sets identifica as
      cartas de novo quando você reprocessar.</p>` : ''}</section>`);
  const add = $('#run-set-add');
  if (add) add.onchange = () => { if (add.value) addRunSet(r, add.value); };
}
// incluir um set (da lista ou um que apareceu de leve): no cadastro sem lista escolhida, entra a mais, sem fixar a lista
function addRunSet(r, code) {
  const more = r.options?.more_sets || [];
  if (r.kind === 'cadastro' && !r.set_hint.length) return changeRunSets(r, null, [...more, code]);
  return changeRunSets(r, r.kind === 'abertura' ? [code] : [...(r.set_hint.length ? r.set_hint : r.sets), code]);
}
async function changeRunSets(r, codes, more) {
  const fixes = (r.cards || []).filter(x => x.manual).length + (r.removed || []).length + (r.dismissed || []).length;
  if (fixes && !await ask('Identificar as cartas de novo?', { ok: 'Mudar os sets',
    text: `Com outros sets, o reprocessamento tira as cartas do vídeo de novo, e ${fixes === 1 ? 'a correção feita nas cartas se perde' : `as ${fixes} correções feitas nas cartas se perdem`}.` })) {
    renderRunSets(S.run, true); return;
  }
  try { await api(`/api/runs/${r.id}`, json(more ? { more_sets: more } : { sets: codes }, 'PATCH')); await refresh(); } catch (e) { notice(e.message); }
}
// onde as cartas do cadastro entram: a coleção (a chave) e as listas, que dá para tirar e pôr outra. Mudar reprocessa o
// registro: as cartas saem das listas antigas e entram nas novas; desligada a coleção, saem dela e ficam na pipeline e nas listas
function renderRunLists(r, editable) {
  const box = $('#r-listpick');
  if (r.kind !== 'cadastro' || !S.lists) { patch(box, ''); return; }
  const all = S.lists.lists.filter(l => l.game === r.game), ids = r.options.lists || [], inside = r.options.collection !== false;
  const chosen = all.some(l => ids.includes(l.id));
  if (!editable && !chosen && inside) { patch(box, ''); return; }  // sem editar, só o que foi escolhido
  const where = inside ? 'As cartas estão na sua coleção.' : 'Fora da coleção: as cartas ficam só na pipeline e nas listas.';
  const sw = editable ? `<label class="switchrow"><span><b>Registrar na coleção</b><small>${where} Mudar pede reprocessar.</small></span>
      <input type="checkbox" role="switch" class="switch" id="run-collection" ${inside ? 'checked' : ''}></label>`
    : inside ? '' : `<p class="muted small">${where}</p>`;
  // quem edita vê o campo da escolha (o mesmo do filtro da coleção); quem só vê, as listas escolhidas como linhas, com o link e o progresso
  const field = !all.length ? '' : editable ? listsFieldBtn('data-runlists-open', listsField(ids, all, null, 'Nenhuma lista'), 'Listas das cartas')
    : chosenListsHtml(all, ids, null, true);
  patch(box, `<section class="runsets" aria-labelledby="runlists-title"><h4 id="runlists-title">Coleção e listas${infoBtn('As cartas entram na coleção e nas listas escolhidas. Desligada a coleção, ficam só na pipeline e nas listas: o deck do vídeo de outra pessoa vira a lista do que falta. Mudar reprocessa o registro: as cartas saem das listas antigas e entram nas novas. Excluir a pipeline devolve as listas como estavam. Uma lista exclusiva fica sozinha.')}</h4>
    ${sw}${field}</section>`);
  const toggle = $('#run-collection');
  if (toggle) toggle.onchange = async () => {
    try { await api(`/api/runs/${r.id}`, json({ collection: toggle.checked }, 'PATCH')); await refresh(); } catch (e) { toggle.checked = !toggle.checked; notice(e.message); }
  };
  box.onclick = async ev => {
    if (!ev.target.closest('[data-runlists-open]')) return;
    const run = S.run, now = run.options.lists || [];
    const done = await chooseLists({ title: 'Listas das cartas', ok: 'Salvar', note: 'Mudar reprocessa o registro: as cartas saem das listas antigas e entram nas novas. ' + NEW_LISTS_NOTE,
      exclusive: true, lists: all, keys: now });
    if (done && [...done.keys].sort().join() !== [...now].sort().join()) changeRunLists(run, done.keys);
  };
}
async function changeRunLists(r, ids) {
  try { await api(`/api/runs/${r.id}`, json({ lists: ids }, 'PATCH')); await refresh(); } catch (e) { notice(e.message); }
}
// as cartas vistas sem firmar (no vídeo ou na foto), na ordem do vídeo: ficam em Para conferir, como "Carta não identificada", com
// o palpite (pedido do dono, 23/10/2026; antes ficavam no meio da lista de cartas), antes do resto (a carta que falta num
// booster, o selado que não é booster, a sugestão de foil)
const unknownItems = r => r.kind === 'lacrados' ? [] : (r.unsure_items || []).filter(u => u.reason === 'weak' || u.reason === 'unknown')
  .sort((a, b) => (a.t ?? 0) - (b.t ?? 0));
// o instante da carta no vídeo: com o original à mão, leva até ele
const seekLine = (r, t) => r.photo || t == null ? '' : r.original
  ? `<button type="button" class="linkbtn tseek" data-action="orig-seek" data-t="${t}" title="Ver a carta no vídeo original" aria-label="Ver a carta no vídeo, aos ${fmtT(t)} segundos">▶ ${t.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}s</button>`
  : t.toLocaleString('pt-BR', { maximumFractionDigits: 1 }) + 's';
// uma linha fixa dos grupos (Para conferir, Removidas, Descartadas): o mesmo desenho da linha da carta, sem deslizar. O recorte
// e a imagem oficial abrem a comparação grande (`inspect`)
function staticPull(r, { n = '', crop, c, lang, title, sub = '', when = '', acts = '', cls = '', inspect = '' }) {
  const from = r.photo ? 'da foto' : 'do vídeo';
  const pics = `${crop ? `<img loading="lazy" src="${esc(crop)}" alt="Recorte ${from}">` : '<span class="noimg">sem recorte</span>'}${c ? img(c, false, lang) : ''}`;
  return `<li><div class="pull${c ? '' : ' unknown'}${cls ? ' ' + cls : ''}"><span class="n">${n}</span>
    ${inspect ? `<button type="button" class="pullpics" data-action="inspect" ${inspect} aria-label="Ver o recorte ${from}${c ? ' ao lado da carta' : ''} em tamanho grande">${pics}</button>` : `<span class="pullpics">${pics}</span>`}
    <div class="info"><div class="ptitle"><b>${title}</b></div>${sub ? `<div class="ver">${sub}</div>` : ''}${when ? `<div class="line">${when}</div>` : ''}${acts ? `<div class="line pullacts">${acts}</div>` : ''}</div></div></li>`;
}
function renderUnsure(r, editable) {
  const seen = unknownItems(r), listed = new Set(seen.map(u => u.uid));
  const items = [...seen, ...(r.unsure_items || []).filter(u => !listed.has(u.uid))], gone = r.dismissed || [], hints = r.foil_hints || [];
  const foilWord = esc(G(r.game).foil_label.toLowerCase());
  const unsureRows = items.map(u => { const t = unsureText(r, u), c = r.card_info?.[u.candidates[0]?.card_id];
    return staticPull(r, { n: '?', crop: u.crop, c, title: esc(t.title), sub: esc(t.text), inspect: `data-kind="unsure" data-uid="${esc(u.uid)}"`,
      when: listed.has(u.uid) ? seekLine(r, u.t) : '',
      acts: editable ? `<button class="btn ghost small" data-action="unsure-pick" data-uid="${esc(u.uid)}">Escolher</button>
        <button class="linkbtn" data-action="unsure-dismiss" data-uid="${esc(u.uid)}">Descartar</button>` : '' }); });
  // a detecção de foil só sugere: a carta já está na pipeline, e o acabamento muda quando a pessoa confirma
  const foilRows = hints.map(h => { const c = r.card_info[h.card], x = (r.cards || []).find(y => y.uid === h.uid);
    return staticPull(r, { n: x ? `#${x.n}` : '', crop: h.crop, c, title: `${esc(cardName(c))}`, sub: `Parece ${foilWord} pelo brilho ${r.photo ? 'na foto' : 'no vídeo'} · ${esc(shortCode(c.set))}/${esc(c.number)}`,
      inspect: `data-kind="foil" data-uid="${esc(h.uid)}"`,
      acts: editable ? `<button class="btn ghost small" data-action="foil-yes" data-uid="${esc(h.uid)}">Marcar como ${foilWord}</button>
        <button class="linkbtn" data-action="foil-no" data-uid="${esc(h.uid)}">Não é</button>` : '' }); });
  const where = r.kind === 'lacrados' ? 'dos selados' : r.options?.collection === false ? 'das listas' : 'da coleção';
  const note = [items.length ? `O que o reconhecimento viu sem certeza fica fora ${where} até você dizer o que é.` : '',
    hints.length ? `Confirme ${foilWord} para o preço e a coleção valerem como ${foilWord}.` : ''].filter(Boolean).join(' ');
  patch($('#r-unsure'), items.length || hints.length ? runGroup('unsure', 'Para conferir', items.length + hints.length, '',
    `<ul class="pulls">${unsureRows.join('')}${foilRows.join('')}</ul>`, `${note} Toque na imagem para ver de perto.`) : '');
  patch($('#r-dismissed'), gone.length ? runGroup('dismissed', 'Descartadas', gone.length, '', `<ul class="pulls">${gone.map(u =>
    staticPull(r, { n: '?', crop: u.crop, title: esc(unsureText(r, u).title), cls: 'out',
      acts: editable ? `<button class="btn ghost small" data-action="unsure-restore" data-uid="${esc(u.uid)}">Restaurar</button>` : '' })).join('')}</ul>`) : '');
}
// ver de perto um item de Para conferir: o recorte e a carta sugerida grandes, lado a lado, com as mesmas ações da linha
function inspectUnsure(kind, uid) {
  const r = S.run, editable = !active(r) && !RORUN(), from = r.photo ? 'da foto' : 'do vídeo';
  const foilWord = esc(G(r.game).foil_label.toLowerCase());
  let crop, c, title, text, acts;
  if (kind === 'foil') {
    const h = (r.foil_hints || []).find(x => x.uid === uid);
    if (!h) return;
    c = r.card_info[h.card]; crop = h.crop;
    title = `Parece ${foilWord}?`; text = `${cardName(c)}${c.version ? `, ${c.version}` : ''} · ${shortCode(c.set)}/${c.number}. Compare o brilho do recorte com a carta.`;
    acts = editable ? `<button class="btn ghost" type="button" data-close data-dlg-act="foil-no" data-uid="${esc(uid)}">Não é</button>
      <button class="btn" type="button" data-close data-dlg-act="foil-yes" data-uid="${esc(uid)}">Marcar como ${foilWord}</button>` : '';
  } else {
    const u = (r.unsure_items || []).find(x => x.uid === uid);
    if (!u) return;
    const t = unsureText(r, u);
    c = r.card_info?.[u.candidates[0]?.card_id]; crop = u.crop; title = t.title; text = t.text;
    acts = editable ? `<button class="btn ghost" type="button" data-close data-dlg-act="unsure-dismiss" data-uid="${esc(uid)}">Descartar</button>
      <button class="btn" type="button" data-dlg-act="unsure-pick" data-uid="${esc(uid)}">Escolher</button>` : '';
  }
  $('#dlgbody').innerHTML = `<div class="editcard inspect">
    <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <h2>${esc(title)}</h2>
    <div class="inspectpics">
      <figure>${crop ? `<img src="${esc(crop)}" alt="Recorte ${from}">` : '<span class="noimg">sem recorte</span>'}<figcaption>Recorte ${from}</figcaption></figure>
      ${c ? `<figure>${img(c, true)}<figcaption>${kind === 'foil' ? 'A carta' : 'A sugestão'}</figcaption></figure>` : ''}
    </div>
    <p class="muted">${esc(text)}</p>
    ${acts ? `<div class="actions">${acts}</div>` : ''}</div>`;
  $('#dlgbody').querySelector('.inspect').onclick = ev => {
    const b = ev.target.closest('[data-dlg-act]');
    if (!b) return;
    if (b.dataset.dlgAct === 'unsure-pick') { pickUnsure(b.dataset.uid); return; }  // a escolha abre no mesmo diálogo
    $(`#view-run [data-action="${b.dataset.dlgAct}"][data-uid="${CSS.escape(b.dataset.uid)}"]`)?.click();  // a mesma ação da linha
  };
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
}
// a detecção de foil de uma pipeline que já existe: ligar deixa o passo para reprocessar (o botão "Reprocessar" já aparece)
function renderRunFoil(r, editable) {
  const box = $('#r-foil'), step = r.steps.find(s => s.name === 'foil');
  if (!editable || r.kind === 'lacrados' || r.kind === 'deck' || (r.kind === 'abertura' && r.game === 'lorcana') || !step) { patch(box, ''); return; }
  const on = !!r.options?.detect_foil, why = S.meta.foil.unavailable;
  const note = on && step.status === 'skipped' && step.message ? step.message : on && step.status === 'done' ? step.message
    : why ? `Para isso, ${why}` : 'Sugere em Para conferir as cartas que parecem foil. Ligar pede reprocessar.';
  patch(box, `<section class="runsets" aria-labelledby="runfoil-title"><h4 id="runfoil-title">Foil${infoBtn('Olha o brilho de cada carta no vídeo e sugere as que parecem foil. Só sugere: o acabamento (e o preço) muda quando você confirma. Acerta 3 de cada 4 sugestões e acha só uma parte das foil.')}</h4>
    <label class="switchrow"><span><b>Sugerir quais cartas são foil ${BETA}</b><small>${esc(note)}</small></span>
      <input type="checkbox" role="switch" class="switch" id="run-foil" ${on ? 'checked' : ''} ${why && !on ? 'disabled' : ''}></label></section>`);
  const sw = $('#run-foil');
  if (sw) sw.onchange = async () => {
    try { await api(`/api/runs/${r.id}`, json({ detect_foil: sw.checked }, 'PATCH')); await refresh(); } catch (e) { sw.checked = !sw.checked; notice(e.message); }
  };
}
function pickUnsure(uid) {
  const r = S.run, u = (r.unsure_items || []).find(x => x.uid === uid);
  if (!u) return;
  if (u.reason === 'product') { pickProduct(r, u); return; }
  const g = G(r.game), t = unsureText(r, u), from = r.photo ? 'da foto' : 'do vídeo';
  const why = o => u.reason === 'missing' ? `Apareceu de leve ${from}` : o.by === 'título' ? `Pelo título lido ${from}` : `Parecida com o recorte ${from}`;
  const options = u.candidates.map(o => ({ ...r.card_info[o.card_id], id: o.card_id, why: why(o) }));
  let card = (u.reason === 'weak' || u.reason === 'unknown') && options.length === 1 ? options[0] : null, foil = false;  // a única sugestão já vem escolhida
  let fanAt = card ? 0 : 1;  // qual fica na frente do leque; sem carta escolhida, o exemplar
  const render = () => {
    $('#dlgbody').innerHTML = `
      <form class="editcard" id="unsure-form">
        <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
        <h2>${esc(t.title)}</h2>
        ${u.crop ? `${compareFanHtml(card, null, u.crop, from)}${card ? `<div class="compareinfo"><b>${esc(cardName(card))}</b>${card.version ? `<span class="muted">${esc(card.version)}</span>` : ''}
            <span class="muted small">${esc(rar(card.rarity, r.game).label)} · ${esc(shortCode(card.set))}/${esc(card.number)}</span></div>` : ''}`
          : card ? `<div class="editpreview pick">${img(card)}<div><b>${esc(cardName(card))}</b><div class="muted">${esc(card.version || '')}</div>
            <div class="muted">${esc(rar(card.rarity, r.game).label)} · ${esc(shortCode(card.set))}/${esc(card.number)}</div></div></div>`
          : `<p class="muted">${esc(t.text)} Escolha a carta${options.length ? ' numa sugestão ou' : ''} pela busca.</p>`}
        <ul class="pickcards" id="unsure-options">${options.length ? `<li class="pickhead">Sugestões</li>${options.map((c, i) => `<li><button type="button" data-opt="${i}" ${card?.id === c.id ? 'aria-pressed="true"' : ''}>${img(c)}
          <span class="pickinfo"><b>${esc(c.name)}</b>${c.version ? ` <span class="muted">${esc(c.version)}</span>` : ''}
            <span class="muted small">${esc(shortCode(c.set))}/${esc(c.number)} · ${esc(rar(c.rarity, r.game).label)} · ${money(c.usd)}</span>
            <span class="muted small">${esc(c.why)}</span></span></button></li>`).join('')}` : ''}</ul>
        <div id="unsure-search"></div>
        ${card ? `<div class="kv formrows">${finishSwitch('unsure-foil', card, r.game, foil)}</div>${finishRule(card, r.game).note ? `<p class="muted">${esc(finishRule(card, r.game).note)}</p>` : ''}` : ''}
        <p class="muted">A carta entra na pipeline ${u.reason === 'missing' ? 'no maior intervalo do vídeo sem carta' : 'no lugar em que apareceu'};
          o preço e ${r.kind === 'cadastro' ? 'a coleção' : 'a coleção e o vídeo'} mudam quando você reprocessar.</p>
        <div class="actions"><button class="btn" id="unsure-save" ${card ? '' : 'disabled'}>Incluir na pipeline</button></div>
        <p class="error" id="unsure-error" hidden></p>
      </form>`;
    wireCompareFan($('#unsure-form .comparefan'), card, null, from, fanAt, i => { fanAt = i; });
    if ($('#unsure-foil')) $('#unsure-foil').onchange = ev => { foil = ev.target.checked; };
    $('#unsure-options').onclick = ev => { const b = ev.target.closest('[data-opt]'); if (b) { card = options[+b.dataset.opt]; fanAt = 0; render(); } };
    cardSearch($('#unsure-search'), r.game, c => { card = c; fanAt = 0; render(); }, false);
    $('#unsure-form').onsubmit = async ev => {
      ev.preventDefault();
      $('#unsure-save').disabled = true;
      try {
        await api(`/api/runs/${r.id}/unsure/${encodeURIComponent(uid)}`, json({ card: card.id, foil: !!$('#unsure-foil')?.checked }));
        $('#dlg').close();
        await refresh();
      } catch (e) { $('#unsure-error').textContent = e.message; $('#unsure-error').hidden = false; $('#unsure-save').disabled = false; }
    };
  };
  render();
  $('#dlg').className = 'dlg narrow';
  $('#dlg').showModal();
}
// um selado da foto que não é booster: as sugestões (os produtos que casaram ali) e, embaixo, o set e o produto do
// "Adicionar selado". A mais parecida já vem escolhida, com o recorte ao lado da foto oficial para comparar
function pickProduct(r, u) {
  const sets = gameSets().reverse().sort((a, b) => (b.booster ? 1 : 0) - (a.booster ? 1 : 0));
  // o set de uma sugestão que a página ainda não conhecia (a aba abriu antes de o set entrar no catálogo) vem dela mesma
  for (const c of u.candidates) if (!sets.some(x => x.code === c.set)) sets.push({ code: c.set, name: c.set_name || c.set });
  $('#dlgbody').innerHTML = `<form class="editcard" id="sealed-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Qual é este selado?</h2>
      <div class="sealedpick">${u.crop ? `<img src="${esc(u.crop)}" alt="Recorte da foto">` : ''}<img id="sealed-preview" alt="Foto oficial" hidden>
        <span><b id="sealed-name"></b><small id="sealed-price"></small></span></div>
      ${u.candidates.length ? `<ul class="pickcards" id="product-options"><li class="pickhead">Sugestões</li>${u.candidates.map((c, i) => `<li><button type="button" data-opt="${i}">
        ${sealedImg(`https://tcgplayer-cdn.tcgplayer.com/product/${c.product_id}_200w.jpg`, false, 'sealedthumb')}
        <span class="pickinfo"><b>${esc(c.name)}</b><span class="muted small">${esc(c.set_name)}</span>
          <span class="muted small">${i ? 'Também casou com a foto' : 'O que mais casou com a foto'}</span></span></button></li>`).join('')}</ul>` : ''}
      <div><div class="kv formrows">
        ${setRow('<label for="sealed-set">Set</label>', `<select id="sealed-set" class="grow">${sets.map(x => `<option value="${esc(x.code)}">${esc(x.name)}</option>`).join('')}</select>`)}
        ${setRow(`<label for="sealed-product">Produto</label>${infoBtn('Entra nos selados com o preço de mercado de hoje quando você reprocessar.')}`, '<select id="sealed-product" class="grow" disabled></select>')}
      </div></div>
      <div class="actions"><button class="btn" id="sealed-save" disabled>Incluir nos selados</button></div>
      <p class="error" id="sealed-error" hidden></p>
    </form>`;
  $('#dlg').className = 'dlg narrow';
  $('#dlg').showModal();
  const choose = async c => {
    $('#sealed-set').value = c.set;
    await loadSealedProducts();
    if ($('#sealed-product').isConnected && sealedProducts.some(x => x.product_id === c.product_id)) $('#sealed-product').value = c.product_id;
    pickSealedProduct();
    document.querySelectorAll('#product-options [data-opt]').forEach(b => b.setAttribute('aria-pressed', String(u.candidates[+b.dataset.opt] === c)));
  };
  $('#sealed-set').onchange = () => { loadSealedProducts(); document.querySelectorAll('#product-options [aria-pressed]').forEach(b => b.removeAttribute('aria-pressed')); };
  $('#sealed-product').onchange = () => { pickSealedProduct(); document.querySelectorAll('#product-options [aria-pressed]').forEach(b => b.removeAttribute('aria-pressed')); };
  if ($('#product-options')) $('#product-options').onclick = ev => { const b = ev.target.closest('[data-opt]'); if (b) choose(u.candidates[+b.dataset.opt]); };
  if (u.candidates.length) choose(u.candidates[0]); else loadSealedProducts();
  $('#sealed-form').onsubmit = async ev => {
    ev.preventDefault();
    $('#sealed-save').disabled = true;
    try {
      await api(`/api/runs/${r.id}/unsure/${encodeURIComponent(u.uid)}`, json({ set: $('#sealed-set').value, product_id: +$('#sealed-product').value }));
      $('#dlg').close();
      await refresh();
    } catch (e) { $('#sealed-error').textContent = e.message; $('#sealed-error').hidden = false; $('#sealed-save').disabled = false; }
  };
}
// editar um booster: o set e o valor (vazio = o preço de mercado do TCGplayer; informado = fixo para ele)
function editPack(uid) {
  const r = S.run, p = (r.pack_items || []).find(x => x.uid === uid);
  if (!p) return;
  const rate = cur => S.meta.rates[cur] ?? 1;
  $('#dlgbody').innerHTML = `
    <form class="editcard" id="edit-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Editar ${p.product ? 'selado' : 'booster'} #${p.n}</h2>
      <div class="editpreview pack">
        ${p.crop ? `<img src="${esc(p.crop)}" alt="Recorte ${r.photo ? 'da foto' : 'do vídeo'}">` : `<span class="packicon">${setIcon(p.set)}</span>`}
        <div><b>${esc(p.product ? p.name : p.set_name || setTitle(p.set))}</b>${p.product ? `<div class="muted">${esc(p.set_name || setTitle(p.set))}</div>` : ''}${r.photo ? '' : `<div class="muted">aos ${p.t.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}s do vídeo</div>`}
          <div class="muted">Preço de mercado no registro: ${money(p.price_open)}</div></div>
      </div>
      <div class="fields">
        ${p.product ? '' : `<label>Set<select id="edit-pack-set">${boosterSets().map(x => `<option value="${esc(x.code)}" ${x.code === p.set ? 'selected' : ''}>${esc(x.name)}</option>`).join('')}</select></label>`}
        <label>Valor ${p.product ? 'do selado' : 'do booster'}
          <span class="inline"><select id="edit-pack-cur" aria-label="Moeda"><option value="BRL">R$</option><option value="USD">US$</option></select>
          <input type="text" id="edit-pack-value" inputmode="decimal" autocomplete="off"></span></label>
      </div>
      <p class="muted">Vazio usa o preço de mercado do TCGplayer. Um valor informado fica fixo para este ${p.product ? 'selado' : 'booster'}: vale
        ${r.photo ? '' : 'no vídeo, '}nos selados e no valor de hoje. As mudanças valem ao reprocessar.</p>
      <div class="actions"><button class="btn" id="edit-save">Salvar</button></div>
      <p class="error" id="edit-error" hidden></p>
    </form>`;
  const curSel = $('#edit-pack-cur'), input = $('#edit-pack-value');
  curSel.value = S.cur in S.meta.rates ? S.cur : 'USD';
  const fill = () => {  // o valor editado (ou o de mercado, como dica) na moeda escolhida
    input.placeholder = p.price_open != null ? `${nf.format(p.price_open * rate(curSel.value))} (mercado)` : 'preço de mercado';
    if (p.value_usd != null && !input.dataset.typed) input.value = nf.format(p.value_usd * rate(curSel.value));
  };
  fill();
  curSel.onchange = fill;
  input.oninput = () => { input.dataset.typed = '1'; };
  $('#dlg').className = 'dlg narrow';
  $('#dlg').showModal();
  $('#edit-form').onsubmit = async ev => {
    ev.preventDefault();
    const body = {}, raw = input.value.trim();
    if ($('#edit-pack-set') && $('#edit-pack-set').value !== p.set) body.set = $('#edit-pack-set').value;
    if (raw) {
      const v = parseMoney(raw);
      if (v == null || v < 0) { $('#edit-error').textContent = 'Valor inválido.'; $('#edit-error').hidden = false; return; }
      body.value = v; body.currency = curSel.value;
    } else if (p.value_usd != null) body.value = null;  // apagou: volta ao preço de mercado
    if (!Object.keys(body).length) { $('#dlg').close(); closeSwipe(); return; }
    $('#edit-save').disabled = true;
    try {
      await api(`/api/runs/${r.id}/packs/${encodeURIComponent(uid)}`, json(body, 'PATCH'));
      $('#dlg').close();
      closeSwipe();
      await refresh();
    } catch (e) {
      $('#edit-error').textContent = e.message;
      $('#edit-error').hidden = false;
      $('#edit-save').disabled = false;
    }
  };
}

// ---- roteiro do vídeo: liga/desliga e as falas editáveis. Cada fala é dita (voz), aparece escrita na tela (estilo, cor e
// posição) ou as duas coisas; o modo diz o que o roteiro automático escreve ----
let videoMode = 'narrated';  // quando as duas versões existem: com ou sem narração
const videoWhere = new Map();  // a pipeline → onde assistir (aqui ou uma rede), escolhido na página
let narr = { runId: null, base: '', draft: [], dirty: false, voice: null };
const draftLine = l => ({ t: l.t, texto: l.texto, voz: l.voz !== false, tela: l.tela ? { ...l.tela } : null, gravacao: l.gravacao || null });
function narrSync(r) {  // o rascunho acompanha o servidor enquanto não há edição por salvar
  const lines = r.narration?.lines || [];
  const base = JSON.stringify([r.narration?.voz, r.narration?.mode, r.narration?.intro, lines]);
  if (narr.runId === r.id && (narr.dirty || narr.base === base)) return false;
  narr = { runId: r.id, base, draft: lines.map(draftLine), dirty: false, voice: r.narration?.voz };
  return true;
}
// o roteiro como o servidor guarda (PUT /narration): as falas com texto ou gravação, e a voz
const scriptPayload = () => ({ lines: narr.draft.filter(l => (l.texto.trim() || l.gravacao) && (l.voz || l.tela))  // "Você" sem gravar ainda não sai
  .map(l => ({ t: l.t, texto: l.texto, voz: l.voz, ...(l.tela ? { tela: captionOf(l) } : {}), ...(l.gravacao ? { gravacao: l.gravacao } : {}) })),
  voz: narr.voice });
const captionOf = l => ({ estilo: l.tela?.estilo || 'destaque', cor: l.tela?.cor, pos: l.tela?.pos, tamanho: l.tela?.tamanho,
  giro: l.tela?.giro, x: l.tela?.x, y: l.tela?.y, dura: l.tela?.dura });
const pitchGroup = v => !v.f0 ? 'Outras vozes' : v.f0 < 140 ? 'Graves' : v.f0 < 190 ? 'Médias' : 'Agudas';
function voiceOptions(selected) {  // agrupadas pelo tom medido na amostra
  const groups = {};
  for (const v of S.meta.narration.voices || []) (groups[pitchGroup(v)] ||= []).push(v);
  return ['Graves', 'Médias', 'Agudas', 'Outras vozes'].filter(g => groups[g]).map(g => `<optgroup label="${g}">${groups[g]
    .sort((a, b) => (a.f0 || 0) - (b.f0 || 0)).map(v => `<option value="${esc(v.name)}" ${v.name === selected ? 'selected' : ''}>${esc(v.name)}</option>`).join('')}</optgroup>`).join('');
}
let voicePlayer = null;
function playVoice(name, btn) {  // ▶ toca a amostra da voz escolhida; tocar de novo para
  const v = (S.meta.narration.voices || []).find(x => x.name === name);
  if (voicePlayer) { voicePlayer.pause(); voicePlayer = null; btn.textContent = '▶'; return; }
  if (!v?.sample) { notice('Esta voz ainda não tem amostra', 'Rode cardline voz --amostras no servidor.'); return; }
  voicePlayer = new Audio(v.sample);
  btn.textContent = '■';
  voicePlayer.onended = () => { voicePlayer = null; btn.textContent = '▶'; };
  voicePlayer.play().catch(() => { voicePlayer = null; btn.textContent = '▶'; });
}
// ---- música de fundo: as faixas livres (CC0) que vêm com o cardline e as que a conta envia, no formulário e na página ----
function musicOptions(selected) {
  const m = S.meta.music || { library: [], mine: [] };
  const opt = x => `<option value="${esc(x.id)}" ${x.id === selected ? 'selected' : ''}>${esc(x.name)}</option>`;
  return `<option value="" ${selected ? '' : 'selected'}>Sem música</option>
    ${[...new Set(m.library.map(x => x.group || 'Livres para usar'))].map(g =>  // as livres, por clima
      `<optgroup label="${esc(g)}">${m.library.filter(x => (x.group || 'Livres para usar') === g).map(opt).join('')}</optgroup>`).join('')}
    ${m.mine.length ? `<optgroup label="Suas músicas">${m.mine.map(opt).join('')}</optgroup>` : ''}
    <option value="__upload">Enviar uma música…</option>`;
}
// o volume da música (5% a 100%; 50% é o padrão): o controle deslizante, o número e, na pipeline, o "Ouvir" com o vídeo
const volumeControl = (id, value, disabled, extra = '') => {
  const [lo, hi] = S.meta.music?.volumes || [5, 100], v = value || S.meta.music?.volume || 50;
  return `<span class="musicvol"><input type="range" id="${id}" min="${lo}" max="${hi}" step="5" value="${v}" aria-label="Volume da música"
    ${disabled ? 'disabled' : ''}><output for="${id}">${v}%</output>${extra}</span>`;
};
let soundPreview = null;
async function previewSound(btn, vol, at = null) {  // 10 s do vídeo, a partir do instante (ou de onde o player está), com a música no volume do controle
  if (soundPreview) { soundPreview.pause(); soundPreview = null; btn.textContent = 'Ouvir'; return; }
  const video = $('#view-run video'), t = at ?? (video && !video.ended ? video.currentTime : (S.run.narration?.intro || 0));
  btn.textContent = '…';
  btn.disabled = true;
  try {
    const res = await fetch(`/api/runs/${S.run.id}/music/preview?volume=${vol}&t=${t.toFixed(2)}`);
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || 'Não deu para gerar a prévia.');
    video?.pause();
    soundPreview = new Audio(URL.createObjectURL(await res.blob()));
    soundPreview.onended = () => { soundPreview = null; btn.textContent = 'Ouvir'; };
    await soundPreview.play();
    btn.textContent = '■';
  } catch (e) { soundPreview = null; btn.textContent = 'Ouvir'; notice('Não deu para ouvir', e.message); }
  finally { btn.disabled = false; }
}
const musicUrl = id => [...(S.meta.music?.library || []), ...(S.meta.music?.mine || [])].find(x => x.id === id)?.url;
let musicPlayer = null;
function playMusic(id, btn) {  // ▶ toca a faixa escolhida; tocar de novo para
  if (musicPlayer) { musicPlayer.pause(); musicPlayer = null; btn.textContent = '▶'; return; }
  const url = musicUrl(id);
  if (!url) { notice('Escolha uma música', 'O ▶ toca a música escolhida.'); return; }
  musicPlayer = new Audio(url);
  btn.textContent = '■';
  musicPlayer.onended = () => { musicPlayer = null; btn.textContent = '▶'; };
  musicPlayer.play().catch(() => { musicPlayer = null; btn.textContent = '▶'; });
}
function pickMusicFile() {  // escolhe e envia uma música; resolve com ela (ou null, se desistir ou der erro)
  return new Promise(resolve => {
    const input = Object.assign(document.createElement('input'), { type: 'file', accept: 'audio/*' });
    input.onchange = async () => {
      const f = input.files[0];
      if (!f) { resolve(null); return; }
      if (f.size > 30 * 1048576) { notice('Música grande demais', 'Envie um arquivo de até 30 MB.'); resolve(null); return; }
      try {
        const item = await api(`/api/music?filename=${encodeURIComponent(f.name)}`, { method: 'POST', body: f });
        S.meta.music.mine = [item, ...S.meta.music.mine.filter(x => x.id !== item.id)];
        resolve(item);
      } catch (e) { notice('Não deu para enviar a música', e.message); resolve(null); }
    };
    input.addEventListener('cancel', () => resolve(null));
    input.click();
  });
}
async function chooseMusic(sel) {  // "Enviar uma música…" no menu: envia e já escolhe; desistir volta à de antes
  if (sel.value !== '__upload') { sel.dataset.prev = sel.value; return sel.value; }
  const item = await pickMusicFile();
  const value = item ? item.id : sel.dataset.prev || '';
  sel.innerHTML = musicOptions(value);
  sel.value = value;
  sel.dataset.prev = value;
  return item ? value : null;
}
const fmtT = t => (Math.round(t * 100) / 100).toLocaleString('pt-BR', { maximumFractionDigits: 2 });
// cada fala responde duas perguntas, cada uma no seu controle: quem fala (o narrador, você com a sua gravação ou ninguém) e se
// o texto aparece na tela. "Você" sem gravação ainda não fala (`who` guarda a escolha até gravar). Embaixo, uma frase diz o que
// vai acontecer (docs/design.md, "Roteiro: quem fala e o que aparece")
const lineWho = l => l.gravacao || l.who === 'voce' ? 'voce' : l.voz ? 'narrador' : 'ninguem';
function lineSays(l) {  // [a frase, falta algo]
  const who = lineWho(l);
  if (who === 'voce' && !l.gravacao) return l.tela ? ['Grave a sua voz. Até gravar, a fala só aparece na tela.', false]
    : ['Grave a sua voz ou ligue “Na tela”: sem isso, a fala não sai no vídeo.', true];
  const voice = { narrador: 'O narrador fala', voce: 'Você fala, com a sua gravação', ninguem: '' }[who];
  if (!voice) return l.tela ? ['Ninguém fala: o texto só aparece na tela.', false]
    : ['Esta fala não se ouve nem aparece. Escolha quem fala, ligue “Na tela” ou apague a fala.', true];
  return [`${voice}${l.tela ? ', e o texto aparece na tela.' : '. Nada aparece na tela.'}`, false];
}
// o que foi enviado, para saber qual pipeline é qual (só o dono e o administrador abrem)
// o original num card só: o vídeo (com os contornos) e, ao lado (embaixo, no celular), a barra das cartas que o vídeo já mostrou e
// a carta do momento. O nome do arquivo não aparece: não diz nada a quem confere
function renderOriginal(r) {
  const box = $('#r-orig');
  if (!r.original) { patch(box, ''); return; }
  const what = r.photo ? 'a foto' : 'o vídeo';
  patch(box, `<section class="panel origbox${r.photo ? ' photo' : ''}" aria-labelledby="orig-title"><div class="blockhead"><h3 id="orig-title">${r.photo ? 'Foto enviada' : 'Vídeo enviado'}</h3>
      <span class="origlinks">${r.photo ? '' : '<button type="button" class="linkbtn" data-action="orig-big">Ampliar</button>'}
        <a class="linkbtn" href="${esc(r.original)}" download>Baixar ${what}</a></span></div>
    ${r.photo ? `<a href="${esc(r.original)}" target="_blank" rel="noopener"><img class="origphoto" src="${esc(r.original)}" alt="Foto enviada" loading="lazy"
        onerror="this.replaceWith(Object.assign(document.createElement('p'),{className:'muted small',textContent:'Este navegador não mostra este formato de foto: abra ou baixe o original.'}))"></a>`
      : `<div class="origbody"><div class="origstage"><video class="player origvideo" controls preload="metadata" playsinline src="${esc(r.original)}#t=0.1"></video>
          <svg class="origmarks" aria-hidden="true"></svg></div>
        <div class="orignow" id="orig-now" aria-live="polite"></div></div>`}</section>`);
  const video = box.querySelector('video');
  if (video && !video.dataset.wired) wireCheck(r, video, $('#orig-now'));
  if (runSeek && runSeek.run === r.id) seekOriginal(box, r);
}
// ---- a conferência no original: enquanto o vídeo toca, o contorno de cada carta que o scan viu naquele quadro aparece por
// cima dele, com o nome (a carta escolhida em destaque; as outras que ele viu, tracejadas), e "Neste momento" mostra a carta
// identificada ali, com o recorte. Tocar nela leva à linha da lista. O rastro (track.json) vem uma vez por pipeline ----
const checkTrack = new Map();  // pipeline → {frames, names} (ou null, sem rastro)
const trackLoads = new Map();  // pipeline → a busca do rastro
function trackOf(runId) {
  if (!trackLoads.has(runId)) {
    checkTrack.set(runId, null);
    trackLoads.set(runId, api(`/api/runs/${runId}/track`).then(d => { checkTrack.set(runId, d); return d; }, () => null));
  }
  return trackLoads.get(runId);
}
function wireCheck(r, video, nowBox) {
  video.dataset.wired = '1';
  const runId = r.id, svg = video.parentElement.querySelector('.origmarks');
  let raf = 0, lastKey = '';
  const load = () => { if (!trackLoads.has(runId)) trackOf(runId).then(() => draw(true)); };
  const draw = (force = false) => {
    if (!video.isConnected || S.run?.id !== runId) return;
    const t = video.currentTime, key = `${t.toFixed(2)}|${video.clientWidth}`;
    if (!force && key === lastKey) return;
    lastKey = key;
    const cards = (S.run.cards || []).filter(x => x.t != null && t >= x.t - 0.05 && t <= (x.t_end ?? x.t + 1.5) + 0.05);
    checkMarks(svg, video, checkTrack.get(runId), t, new Set(cards.map(x => x.card)));
    checkNow(cards, t, nowBox);
  };
  const loop = () => { draw(); raf = video.paused ? 0 : requestAnimationFrame(loop); };
  video.addEventListener('play', () => { load(); if (!raf) raf = requestAnimationFrame(loop); });
  for (const ev of ['seeked', 'loadedmetadata', 'pause', 'timeupdate']) video.addEventListener(ev, () => { load(); draw(); });
  new ResizeObserver(() => draw(true)).observe(video);
}
function checkMarks(svg, video, track, t, chosen) {  // os contornos do quadro mais perto do instante (até 0,15 s), em px do vídeo
  const w = video.clientWidth, h = video.clientHeight, vw = video.videoWidth, vh = video.videoHeight;
  if (!track || !vw || !w) { svg.innerHTML = ''; return; }
  let best = null, gap = 0.15;
  for (const f of track.frames) { const d = Math.abs(f[0] - t); if (d <= gap) { gap = d; best = f; } else if (f[0] > t + 0.15) break; }
  const k = Math.min(w / vw, h / vh), ox = (w - vw * k) / 2, oy = (h - vh * k) / 2;  // o vídeo dentro do player (as faixas pretas)
  const pt = (x, y) => [ox + x * vw * k, oy + y * vh * k];
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  const named = new Set();  // a mesma carta (ou outra impressão dela) vista duas vezes no quadro: o nome vai uma vez só, na de mais pontos
  const ms = best ? [...best[1]].sort((a, b) => (b[1] || 0) - (a[1] || 0)) : [];
  svg.innerHTML = ms.map(([card, pts, q]) => {
    const p = [0, 2, 4, 6].map(i => pt(q[i], q[i + 1])), on = chosen.has(card);
    const top = p.reduce((a, b) => (b[1] < a[1] ? b : a));
    const name = track.names[card] || 'Carta', label = named.has(name) ? '' : `${name}${pts ? ` · ${pts}` : ''}`;
    named.add(name);
    return `<g class="${on ? 'on' : 'other'}"><polygon points="${p.map(x => x.map(v => v.toFixed(1)).join(',')).join(' ')}"/>
      ${label ? `<text x="${Math.max(4, Math.min(w - 4, top[0])).toFixed(1)}" y="${Math.max(14, top[1] - 6).toFixed(1)}">${esc(label)}</text>` : ''}</g>`;
  }).join('');
}
// "Ampliar o vídeo": a conferência num diálogo grande (no computador, a coluna do lado é estreita), com o vídeo e os
// contornos à esquerda e "Neste momento" à direita (no celular, embaixo). Começa e termina no instante do player pequeno
function bigCheck(r) {
  const small = $('#r-orig video');
  if (!small || !r?.original) return;
  const at = small.currentTime || 0;
  small.pause();
  const z = document.createElement('dialog');
  z.className = 'dlg checkdlg';
  z.innerHTML = `<button class="iconbtn close" type="button" aria-label="Fechar">✕</button>
    <div class="checkbody"><div class="origstage"><video class="player checkvideo" controls playsinline preload="auto" src="${esc(r.original)}"></video>
      <svg class="origmarks" aria-hidden="true"></svg></div>
      <div><h3 class="checkhead">Neste momento</h3><div class="orignow" aria-live="polite"></div>
        <p class="muted small">O contorno amarelo é a carta que o cardline identificou ali; os tracejados, as outras que ele viu no quadro.
        Tocar na carta leva à linha dela na lista.</p></div></div>`;
  document.body.appendChild(z);
  const v = z.querySelector('video');
  v.addEventListener('loadedmetadata', () => { v.currentTime = at; }, { once: true });
  wireCheck(r, v, z.querySelector('.orignow'));
  z.addEventListener('click', ev => {
    if (ev.target === z || ev.target.closest('.close')) { z.close(); return; }
    const card = ev.target.closest('[data-action="orig-goto"]');
    if (card) { ev.stopPropagation(); z.close(); goRow(card.dataset.uid); }
  });
  z.addEventListener('close', () => { small.currentTime = v.currentTime; v.pause(); z.remove(); });
  z.showModal();
}
function goRow(uid) {  // a linha da carta na lista da pipeline, piscando
  const li = document.querySelector(`#r-cards li[data-uid="${CSS.escape(uid)}"]`);
  if (!li) return;
  li.scrollIntoView({ block: 'center', behavior: calmMotion() ? 'auto' : 'smooth' });
  li.classList.remove('flash'); void li.offsetWidth; li.classList.add('flash');
}
function checkNow(cards, t, box) {  // "Neste momento": a carta identificada no instante do vídeo
  if (!box?.isConnected) return;
  const r = S.run;
  document.querySelectorAll('#r-cards li.now').forEach(li => { if (!cards.some(x => x.uid === li.dataset.uid)) li.classList.remove('now'); });
  cards.forEach(x => document.querySelector(`#r-cards li[data-uid="${CSS.escape(x.uid)}"]`)?.classList.add('now'));
  // o contador: quantas cartas o vídeo já mostrou até este instante, de quantas a pipeline identificou
  const all = (r.cards || []).filter(x => x.t != null), seen = all.filter(x => x.t <= t + 0.05).length;
  const count = all.length ? `<p class="checkcount"><b class="num">${seen}</b> de ${all.length} ${all.length === 1 ? 'carta identificada' : 'cartas identificadas'} até aqui
    <span class="checkbar" aria-hidden="true"><i style="width:${(seen / all.length * 100).toFixed(1)}%"></i></span></p>` : '';
  patch(box, count + (cards.length ? cards.map(x => { const c = r.card_info[x.card];
    return `<button type="button" class="nowcard" data-action="orig-goto" data-uid="${esc(x.uid)}" aria-label="Ver a carta #${x.n} na lista">
      ${x.crop ? `<img src="${esc(x.crop)}" alt="" loading="lazy">` : ''}${c ? img(c, false, x.lang) : ''}
      <span class="nowinfo"><b>#${x.n} ${esc(c ? cardName(c, x.lang) : x.card)}</b>
        <span class="muted small">${c ? `${esc(c.version ? c.version + ' · ' : '')}${esc(shortCode(c.set))}/${esc(c.number)} · ` : ''}${fmtT(x.t)}–${fmtT(x.t_end ?? x.t)} s${x.foil ? ` · ${esc(G(r.game).foil_label)}` : ''}</span></span></button>`; }).join('')
    : `<p class="muted small">Neste momento (${fmtT(t)} s), nenhuma carta identificada.</p>`));
}
// o link de um exemplar (`#/pipelines/ID?t=SEGUNDOS&carta=UID`): o player do original abre parado na carta, com o contorno
// e "Neste momento" mostrando-a. Com a carta do scan, para no quadro em que ela aparece inteira e mais firme (o do recorte;
// o começo dela pode ser a carta entrando, cortada); sem ela, no instante do link
let runSeek = null;
function seekOriginal(box, r) {
  const video = box.querySelector('video'), { t, uid } = runSeek;
  runSeek = null;
  if (!video) return;
  box.scrollIntoView({ block: 'center', behavior: calmMotion() ? 'auto' : 'smooth' });
  const x = uid && (r.cards || []).find(c => c.uid === uid);
  const when = x ? trackOf(r.id).then(track => wholeMoment(track, x)) : Promise.resolve(t);
  const ready = new Promise(ok => { if (video.readyState >= 1) ok(); else video.addEventListener('loadedmetadata', ok, { once: true }); });
  Promise.all([when, ready]).then(([at]) => {
    if (video.isConnected && video.paused && !video.played.length) video.currentTime = Math.max(0, at);  // quem já deu play manda
  });
}
function wholeMoment(track, x) {  // o quadro da carta, na janela dela, com os quatro cantos à vista e mais pontos
  const t0 = x.t - 0.05, t1 = (x.t_end ?? x.t + 1.5) + 0.05, ok = v => v >= -0.01 && v <= 1.01;
  let best = x.t, score = -1;
  for (const [t, ms] of track?.frames || []) {
    if (t < t0) continue;
    if (t > t1) break;
    for (const [card, pts, q] of ms) {
      if (card !== x.card) continue;
      const inside = [0, 2, 4, 6].filter(i => ok(q[i]) && ok(q[i + 1])).length;
      const s = (pts || 1) * (inside / 4) ** 3;
      if (s > score) { score = s; best = t; }
    }
  }
  return best;
}
// "Todas as falas": aplica quem fala e o texto na tela a todas de uma vez, no rascunho (as gravações ficam onde há voz)
function applyAll(mode) {
  for (const l of narr.draft) {
    if (mode === 'texto') {
      if (l.gravacao) l.kept = l.gravacao;
      Object.assign(l, { gravacao: null, voz: false, who: 'ninguem' });
    } else if (!l.gravacao) Object.assign(l, { voz: true, who: 'narrador' });
    if (mode === 'voz') { if (l.tela) l.oldTela = l.tela; l.tela = null; }
    else l.tela ||= l.oldTela || { estilo: 'destaque' };
  }
}
$('#view-run').addEventListener('click', async ev => {
  const target = ev.target.closest('[data-action]');
  const action = target?.dataset.action;
  if (!action) {
    const pull = ev.target.closest('.pull');
    if (Date.now() - swipe.endedAt < 400) return;  // o clique que vem junto com o fim do arraste
    if (pull && swipe.open === pull.closest('.swipe')) { closeSwipe(); return; }
    closeSwipe();
    if (pull?.dataset.pack) { if (!active(S.run)) editPack(pull.dataset.pack); return; }  // booster: abre a edição
    if (pull) {
      const e = entries.find(x => x.card === pull.dataset.card && String(x.foil) === pull.dataset.foil);
      const c = S.run.card_info[pull.dataset.card];
      openCard(e || { card: pull.dataset.card, c, foil: pull.dataset.foil === 'true', qty: 0, copies: [], value: 0, price: null });
    }
    return;
  }
  const id = S.runId;
  if (action === 'rgroup') {  // recolher ou expandir um grupo (Cartas, Para conferir...)
    if (ev.target.closest('button:not(.disclose), a')) return;  // um botão (mesmo desabilitado, o Sanitizar) ou link no cabeçalho não recolhe
    const key = `${id}:${target.dataset.group}`;
    if (runGroupsClosed.has(key)) runGroupsClosed.delete(key); else runGroupsClosed.add(key);
    renderRun();
    return;
  }
  if (action === 'inspect') { inspectUnsure(target.dataset.kind, target.dataset.uid); return; }
  if (action === 'binder-keep') { storageForm(null, { run: id, name: 'Fichário' }); return; }
  if (action === 'binder-go') {  // o bolso: a carta na lista, ou o item para conferir de perto
    if (target.dataset.card === 'true') goRow(target.dataset.uid); else inspectUnsure('unsure', target.dataset.uid);
    return;
  }
  if (action === 'parts') {  // recolher ou expandir as etapas de um passo
    const key = `${id}:${target.dataset.step}`;
    partsOpen.set(key, target.getAttribute('aria-expanded') !== 'true');
    renderRun();
    if (!ev.detail) $(`#r-steps [data-action="parts"][data-step="${CSS.escape(target.dataset.step)}"]`)?.focus();  // pelo teclado, o foco fica no triângulo
    return;
  }
  try {
    if (action === 'remove-card' || action === 'restore-card') {
      target.disabled = true;
      const uid = encodeURIComponent(target.dataset.uid);
      await api(action === 'remove-card' ? `/api/runs/${id}/cards/${uid}` : `/api/runs/${id}/cards/${uid}/restore`,
                { method: action === 'remove-card' ? 'DELETE' : 'POST' });
    }
    if (action === 'remove-pack' || action === 'restore-pack') {
      target.disabled = true;
      const uid = encodeURIComponent(target.dataset.uid);
      await api(action === 'remove-pack' ? `/api/runs/${id}/packs/${uid}` : `/api/runs/${id}/packs/${uid}/restore`,
                { method: action === 'remove-pack' ? 'DELETE' : 'POST' });
    }
    if (action === 'add-pack') {
      const t = $('#pack-add-t') ? parseFloat(String($('#pack-add-t').value).replace(',', '.')) : 0;  // na foto não há instante
      if (isNaN(t)) { notice('Informe em que segundo do vídeo o booster aparece.'); return; }
      target.disabled = true;
      await api(`/api/runs/${id}/packs`, json({ set: $('#pack-add-set').value, t }));
    }
    if (action === 'sanitize') {
      const n = S.run?.repeated || 0;
      if (!await ask(`Tirar ${n === 1 ? 'a carta repetida' : `as ${n} cartas repetidas`}?`, { ok: 'Tirar',
        text: 'Fica a primeira aparição de cada carta. As tiradas vão para "Removidas", de onde dá para restaurar, e valem depois de reprocessar.' })) return;
      target.disabled = true;
      await api(`/api/runs/${id}/sanitize`, { method: 'POST' });
    }
    // o administrador reprocessando a pipeline de outra pessoa: ela recebe um aviso e a pipeline fica anotada
    const adminNote = RO() ? ' A pessoa recebe um aviso e a pipeline fica anotada como reprocessada por um administrador.' : '';
    if (action === 'resume') {
      if (RO() && !await ask(`Reprocessar a pipeline #${id} de @${S.viewAs.handle}?`, { ok: 'Reprocessar', text: `Aplica as correções.${adminNote}` })) return;
      await api(`/api/runs/${id}/rerun`, json({ from_step: null }));
    }
    if (action === 'release') { await api(`/api/runs/${id}/release`, { method: 'POST' }); await loadQuota(); }
    if (action === 'rerun') {
      const from = $('#r-from').value, lost = lostEdits(S.run, from);
      if ((lost || RO()) && !await ask(`Rodar a pipeline #${id} de novo?`, { ok: 'Rodar de novo', danger: !!lost,
        text: `Roda de novo a partir de “${fromLabel(S.run, from)}”.${adminNote}${lost ? lostText(lost) : ''}` })) return;
      await api(`/api/runs/${id}/rerun`, json({ from_step: from }));
    }
    if (action === 'delete') {
      if (!await ask(`Excluir a pipeline #${id}?`, { ok: 'Excluir', danger: true,
        text: 'As cartas que ela registrou saem da coleção, e a pasta dela é apagada.' })) return;
      await api(`/api/runs/${id}`, { method: 'DELETE' });
      location.hash = '#/pipelines';
      await refresh(true);
      return;
    }
    if (action === 'video-mode') { videoMode = target.dataset.mode; renderRun(); return; }
    if (action === 'run-base' || action === 'run-base-private') {  // a filmagem base do vídeo realista (um modelo)
      await api(`/api/runs/${id}`, json(action === 'run-base' ? { base: target.checked } : { base_private: target.checked }, 'PATCH'));
      S.meta = await api('/api/meta');
    }
    if (action === 'deck-style') {
      if (target.getAttribute('aria-pressed') === 'true') return;
      target.disabled = true;
      const real = target.dataset.style === 'realista';
      await api(`/api/runs/${id}`, json(real ? { style: 'realista' } : { style: 'desenho' }, 'PATCH'));
    }
    if (action === 'deck-format') {
      if (target.getAttribute('aria-pressed') === 'true') return;
      target.disabled = true;
      await api(`/api/runs/${id}`, json({ format: target.dataset.format }, 'PATCH'));
      if (S.me?.prefs) S.me.prefs = { ...S.me.prefs, deck_format: target.dataset.format };
    }
    if (action === 'deck-car') {
      if (target.getAttribute('aria-pressed') === 'true') return;
      target.disabled = true;
      await setCarousel(S.run, target.dataset.key, JSON.parse(target.dataset.v));
    }
    if (action === 'deck-out') {
      if (target.getAttribute('aria-pressed') === 'true') return;
      target.disabled = true;
      await api(`/api/runs/${id}`, json({ output: target.dataset.out }, 'PATCH'));
    }
    if (action === 'video-where') { videoWhere.set(S.run.id, target.dataset.where); renderRun(); return; }
    if (action === 'orig-big') { bigCheck(S.run); return; }  // a conferência num diálogo grande
    if (action === 'orig-goto') { goRow(target.dataset.uid); return; }  // a carta de "Neste momento" na lista (a linha pisca)
    if (action === 'orig-seek') {  // o instante da carta no original (meio segundo antes), tocando
      const video = $('#r-orig video');
      if (video) {
        video.currentTime = Math.max(0, +target.dataset.t - 0.3);
        video.closest('.origbox').scrollIntoView({ block: 'nearest', behavior: calmMotion() ? 'auto' : 'smooth' });
        video.play().catch(() => {});
      }
      return;
    }
    if (action === 'edit-paid') { editPaid(); return; }
    if (action === 'edit-card') { editCard(target.dataset.uid); return; }
    if (action === 'unsure-pick') { pickUnsure(target.dataset.uid); return; }
    if (action === 'foil-yes' || action === 'foil-no') {  // "Não é" também grava o acabamento (manual): a sugestão não volta
      target.disabled = true;
      await api(`/api/runs/${id}/cards/${encodeURIComponent(target.dataset.uid)}`, json({ foil: action === 'foil-yes' }, 'PATCH'));
    }
    if (action === 'set-remove' || action === 'set-add') {
      const r = S.run, chosen = r.set_hint.length ? r.set_hint : r.sets, more = r.options?.more_sets || [], code = target.dataset.code;
      if (action === 'set-add') addRunSet(r, code);
      else if (more.includes(code)) changeRunSets(r, null, more.filter(c => c !== code));  // um que a pessoa incluiu: só sai dela
      else changeRunSets(r, chosen.filter(c => c !== code));
      return;
    }
    if (action === 'unsure-dismiss' || action === 'unsure-restore') {
      target.disabled = true;
      const uid = encodeURIComponent(target.dataset.uid);
      await api(action === 'unsure-dismiss' ? `/api/runs/${id}/unsure/${uid}` : `/api/runs/${id}/unsure/${uid}/restore`,
                { method: action === 'unsure-dismiss' ? 'DELETE' : 'POST' });
    }
    if (action === 'edit-pack') { editPack(target.dataset.uid); return; }
    if (action === 'studio') { openStudio(S.run); return; }
    await refresh();
  } catch (e) { notice(e.message); }
});
// ---- deslizar a carta: direita revela Editar, esquerda revela Remover ----
const SWIPE_W = 96;
const swipe = { open: null, drag: null, endedAt: 0 };
function setSwipe(li, x, animate = true) {
  const pull = li.querySelector('.pull');
  pull.style.transition = animate ? '' : 'none';
  pull.style.transform = x ? `translateX(${x}px)` : '';
  li.dataset.open = x > 0 ? 'left' : x < 0 ? 'right' : '';
  // quanto cada botão já apareceu (0 a 1): ele surge junto com o arraste, sem cor nenhuma atrás da carta em repouso
  li.style.transition = animate ? '' : 'none';
  li.style.setProperty('--swl', Math.min(1, Math.max(0, x) / SWIPE_W).toFixed(3));
  li.style.setProperty('--swr', Math.min(1, Math.max(0, -x) / SWIPE_W).toFixed(3));
}
function closeSwipe() {
  if (swipe.open?.isConnected) setSwipe(swipe.open, 0);
  swipe.open = null;
}
const cardsEl = $('#view-run');
cardsEl.addEventListener('pointerdown', ev => {
  const pull = ev.target.closest('.pull.draggable');
  if (!pull || ev.button > 0) return;
  const li = pull.closest('.swipe');
  const base = li.dataset.open === 'left' ? SWIPE_W : li.dataset.open === 'right' ? -SWIPE_W : 0;
  swipe.drag = { li, pull, id: ev.pointerId, x0: ev.clientX, y0: ev.clientY, base, x: base, moving: false };
});
cardsEl.addEventListener('pointermove', ev => {
  const d = swipe.drag;
  if (!d || ev.pointerId !== d.id) return;
  const dx = ev.clientX - d.x0, dy = ev.clientY - d.y0;
  if (!d.moving) {
    if (Math.abs(dx) < 8 && Math.abs(dy) < 8) return;
    if (Math.abs(dy) > Math.abs(dx)) { swipe.drag = null; return; }  // é rolagem da página
    d.moving = true;
    d.pull.setPointerCapture(ev.pointerId);
    if (swipe.open && swipe.open !== d.li) closeSwipe();
  }
  const limit = SWIPE_W * 1.3;
  d.x = Math.max(d.li.hasAttribute('data-noremove') ? 0 : -limit, Math.min(limit, d.base + dx));
  setSwipe(d.li, d.x, false);
});
const endSwipe = ev => {
  const d = swipe.drag;
  if (!d || ev.pointerId !== d.id) return;
  swipe.drag = null;
  if (!d.moving) return;
  const to = d.x > SWIPE_W * 0.45 ? SWIPE_W : d.x < -SWIPE_W * 0.45 ? -SWIPE_W : 0;
  setSwipe(d.li, to);
  swipe.open = to ? d.li : null;
  swipe.endedAt = Date.now();
};
cardsEl.addEventListener('pointerup', endSwipe);
cardsEl.addEventListener('pointercancel', endSwipe);
// teclado: o botão de ação ganha foco pelo Tab e a carta desliza para mostrá-lo
cardsEl.addEventListener('focusin', ev => {
  const act = ev.target.closest('.swipe-act');
  if (!act) return;
  const li = act.closest('.swipe');
  if (swipe.open && swipe.open !== li) closeSwipe();
  setSwipe(li, act.classList.contains('left') ? SWIPE_W : -SWIPE_W);
  swipe.open = li;
});
document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && !$('#dlg').open) closeSwipe(); });
document.addEventListener('pointerdown', ev => { if (swipe.open && !swipe.open.contains(ev.target)) closeSwipe(); });

// ---- editar carta (por enquanto, só se é foil) ----

function editCard(uid) {
  const r = S.run, x = r.cards.find(card => card.uid === uid);
  if (!x) return;
  const g = G(r.game), fl = g.foil_label, from = r.photo ? 'da foto' : 'do vídeo';
  let card = { ...r.card_info[x.card], id: x.card }, options = null, foil = x.foil, fanAt = 0;
  let lists = [...(x.lists || [])];
  // as listas que a carta toca: as que a têm e as que a pessoa marcou
  const editRows = r.kind === 'abertura' && !RO() ? (S.lists?.lists || []).filter(l => l.game === r.game && (lists.includes(l.id) || listMember(l, x.card, r.card_info[x.card]))) : [];
  const optionItem = (c, i) => `<li><button type="button" data-opt="${i}">${img(c)}
    <span class="pickinfo"><b>${esc(c.name)}</b>${c.version ? ` <span class="muted">${esc(c.version)}</span>` : ''}
      <span class="muted small">${esc(shortCode(c.set))}/${esc(c.number)} · ${esc(rar(c.rarity, r.game).label)} · ${money(c.usd)}</span>
      <span class="muted small">${esc(c.why)}</span></span></button></li>`;
  const optionsHtml = () => options === null ? '<li class="muted">Buscando sugestões…</li>'
    : options.length ? `<li class="pickhead">Sugestões</li>${options.map(optionItem).join('')}` : '';
  const render = () => {
    const rule = finishRule(card, r.game), fixed = rule.fixed, swapped = card.id !== x.card;
    $('#dlgbody').innerHTML = `
      <form class="editcard" id="edit-form">
        <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
        <h2>Editar carta #${x.n}</h2>
        ${x.crop ? compareFanHtml(card, x.lang, x.crop, from) : ''}
        <div class="${x.crop ? 'compareinfo' : 'editpreview pick'}">${x.crop ? '' : img(card, false, x.lang)}
          <div><b>${esc(cardName(card, x.lang))}</b>${x.lang === 'pt' && card.img_pt ? ` ${LANG_PT}` : ''}<div class="muted">${esc(card.version || '')}</div>
            <div class="muted small">${esc(rar(card.rarity, r.game).label)} · ${esc(shortCode(card.set))}/${esc(card.number)}</div>
            ${swapped ? '<button type="button" class="linkbtn" id="edit-undo">Voltar à reconhecida</button>' : ''}</div>
        </div>
        <details class="swapcard"${!swapped && x.check?.status === 'divergente' ? ' open' : ''}><summary>${swapped ? 'Carta trocada' : 'É outra carta? Trocar'}</summary>
          <ul class="pickcards" id="edit-options">${optionsHtml()}</ul>
          <div id="edit-search"></div></details>
        <div class="kv formrows">${finishSwitch('edit-foil', card, r.game, foil)}</div>
        ${editRows.length && !swapped ? `<section><div class="kvhead"><b>Listas${infoBtn('As listas em que esta carta é nova para você. No vídeo, com a opção das listas ligada, a carta aparece com a evolução de cada lista marcada. Desligue para tirar a marca.')}</b>${x.lists_edited ? '<button type="button" class="linkbtn" id="edit-lists-auto">Voltar às automáticas</button>' : ''}</div>
          ${cardListsDl(editRows.map(l => cardListRow(l, listMember(l, x.card, r.card_info[x.card]), false, { link: false, switchAttrs: `id="edit-list-${l.id}"`, checked: lists.includes(l.id), switchLabel: `Marcar como nova em ${l.name}` })))}</section>` : ''}
        <p class="muted">${fixed ? esc(rule.note)
          : r.kind === 'cadastro' || r.game !== 'lorcana' ? `Marque se esta cópia é ${esc(fl.toLowerCase())}.`
          : `Um booster tem uma ${esc(fl.toLowerCase())}: marcar esta carta tira a marcação automática de outra do mesmo booster.`}
          O preço ${r.kind === 'cadastro' ? 'do cadastro' : 'da abertura'} é recalculado para a carta e o acabamento escolhidos quando ${RO() ? 'a pipeline for reprocessada' : 'você reprocessar'}.</p>
        <div class="actions"><button class="btn" id="edit-save">Salvar</button></div>
        <p class="error" id="edit-error" hidden></p>
      </form>`;
    wireCompareFan($('#edit-form .comparefan'), card, x.lang, from, fanAt, i => { fanAt = i; });
    $('#edit-foil').onchange = ev => { foil = ev.target.checked; };
    document.querySelectorAll('#edit-form [id^="edit-list-"]:not(#edit-lists-auto)').forEach(sw => {
      sw.onchange = () => { const id = +sw.id.slice(10); lists = sw.checked ? [...lists, id] : lists.filter(i => i !== id); };
    });
    if ($('#edit-lists-auto')) $('#edit-lists-auto').onclick = async () => {
      try { await api(`/api/runs/${r.id}/cards/${encodeURIComponent(uid)}`, json({ lists_auto: true }, 'PATCH')); $('#dlg').close(); closeSwipe(); await refresh(); }
      catch (e) { $('#edit-error').textContent = e.message; $('#edit-error').hidden = false; }
    };
    if ($('#edit-undo')) $('#edit-undo').onclick = () => { card = { ...r.card_info[x.card], id: x.card }; fanAt = 0; render(); };
    $('#edit-options').onclick = ev => {
      const b = ev.target.closest('[data-opt]');
      if (b) { card = options[+b.dataset.opt]; fanAt = 0; render(); }
    };
    // aberta pela pessoa, a busca já fica pronta para digitar; aberta sozinha (a IA discordou), sem abrir o teclado
    const search = focus => { if ($('.swapcard').open && !$('#edit-search').childElementCount) cardSearch($('#edit-search'), r.game, c => { card = c; fanAt = 0; render(); }, focus); };
    $('.swapcard').ontoggle = () => search(true);
    search(false);
    $('#edit-form').onsubmit = async ev => {
      ev.preventDefault();
      $('#edit-save').disabled = true;
      try {
        await api(`/api/runs/${r.id}/cards/${encodeURIComponent(uid)}`, json({ foil: $('#edit-foil').checked, ...(card.id !== x.card ? { card: card.id } : {}),
          ...(editRows.length && card.id === x.card && [...lists].sort().join() !== [...(x.lists || [])].sort().join() ? { lists } : {}) }, 'PATCH'));
        $('#dlg').close();
        closeSwipe();
        await refresh();
      } catch (e) {
        $('#edit-error').textContent = e.message;
        $('#edit-error').hidden = false;
        $('#edit-save').disabled = false;
      }
    };
  };
  render();
  $('#dlg').className = 'dlg narrow';
  $('#dlg').showModal();
  // as sugestões (escolha guiada) vêm antes da busca (livre), como pede a Apple para corrigir um reconhecimento
  api(`/api/runs/${r.id}/cards/${encodeURIComponent(uid)}/options`).then(found => { options = found; }, () => { options = []; })
    .then(() => { if ($('#edit-options')) $('#edit-options').innerHTML = optionsHtml(); });
}

// Reprocessar do passo "Identificar cartas" refaz o scan e descarta o que foi corrigido à mão (cartas trocadas, inseridas ou
// com dúvida resolvida, e as removidas); de um passo depois do scan, as correções ficam.
const lostEdits = (r, from) => {
  if (!from) return 0;  // continuar de onde as correções pedem: elas ficam
  if (r.steps.findIndex(x => x.name === from.split(':')[0]) > r.steps.findIndex(x => x.name === 'scan')) return 0;  // "scan:events" refaz as cartas
  return (r.cards || []).filter(c => c.manual).length + (r.removed || []).length;
};
const lostText = n => ` Atenção: isso descarta ${n} ${n === 1 ? 'correção' : 'correções'} já feita${n === 1 ? '' : 's'} nas cartas (trocadas, inseridas à mão, resolvidas ou removidas).`;
const json = (body, method = 'POST') => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
const parseMoney = s => { const v = parseFloat(String(s).trim().replace(/\./g, '').replace(',', '.')); return isNaN(v) ? null : v; };
function editPaid() {
  const r = S.run;
  editingPaid = true;
  const box = $('#r-paid');
  box._html = null;
  box.innerHTML = `<small>Valor pago</small><form><input type="text" inputmode="decimal" value="${r.paid != null ? nf.format(r.paid) : ''}" placeholder="34,90" aria-label="Valor pago">
    <select aria-label="Moeda"><option value="BRL">R$</option><option value="USD">US$</option></select>
    <button class="btn">Salvar</button></form>`;
  box.querySelector('select').value = r.paid_currency || 'BRL';
  box.querySelector('input').focus();
  box.querySelector('form').onsubmit = async ev => {
    ev.preventDefault();
    try {
      await api(`/api/runs/${r.id}`, json({ paid: parseMoney(box.querySelector('input').value), paid_currency: box.querySelector('select').value }, 'PATCH'));
    } catch (e) { notice(e.message); }
    editingPaid = false;
    await refresh(true);
  };
}

// ---- cores do overlay: fundo dos painéis, destaque e texto (as padrão são as do cardline) ----
const OV_DEFAULT = { panel: '#0C1126', accent: '#F2C14E', text: '#FFFFFF' };
const OV_LABELS = { panel: 'Fundo', accent: 'Destaque', text: 'Texto' };
const hexRgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const luminance = h => {
  const [r, g, b] = hexRgb(h).map(v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
const mixHex = (a, b, k) => '#' + hexRgb(a).map((v, i) => Math.round(v * (1 - k) + hexRgb(b)[i] * k).toString(16).padStart(2, '0')).join('');
const ovColors = colors => Object.fromEntries(Object.entries(OV_DEFAULT).map(([k, d]) => [k, (colors?.[k] || d).toUpperCase()]));
// o jeito do painel (com caixa, vidro líquido ou sem caixa, só os valores) e o fundo de cartas do site
const ovFlags = colors => ({ glass: !colors?.minimal && !!colors?.glass, minimal: !!colors?.minimal, backdrop: colors?.backdrop === 'site' });
const ovPanel = colors => { const f = ovFlags(colors); return f.minimal ? 'minimal' : f.glass ? 'glass' : 'solid'; };
const OV_PANELS = [['solid', 'Caixa'], ['glass', 'Vidro'], ['minimal', 'Sem caixa']];
const isDefaultColors = colors => { const c = ovColors(colors), f = ovFlags(colors); return Object.keys(OV_DEFAULT).every(k => c[k] === OV_DEFAULT[k]) && !f.glass && !f.minimal && !f.backdrop; };
function ovVars(colors) {  // as mesmas contas do overlay (Theme, em overlay.py), para a prévia bater com o vídeo
  const c = ovColors(colors), light = luminance(c.panel) > 0.4;
  const muted = isDefaultColors(c) ? '#B2BCD6' : mixHex(c.text, c.panel, 0.3);
  return `--ovp:${c.panel};--ova:${c.accent};--ovt:${c.text};--ovm:${muted};--ovy:${light ? mixHex('#F5C542', '#000000', 0.35) : '#F5C542'}`;
}
// o seletor: uma das três cores por vez, com o quadrado de saturação e brilho, a barra do matiz, o código, o conta-gotas
// (onde o navegador tem), sugestões, combinações prontas e o contraste com o fundo (para o texto do vídeo ser legível)
const OV_SWATCHES = {
  panel: ['#0C1126', '#111827', '#1E1B4B', '#0F2C6B', '#071E2E', '#0B241C', '#2A0A12', '#1A0F0A', '#F4F1EA', '#FFFFFF'],
  accent: ['#F2C14E', '#FFCC00', '#F97316', '#E8452C', '#FF5C7A', '#E14BD8', '#8B5CF6', '#3B6CF6', '#38BDF8', '#4CC38A'],
  text: ['#FFFFFF', '#F5F5F4', '#FFF7E0', '#E8F6FF', '#CBD5E1', '#94A3B8', '#1A1A1A', '#0C1126'],
};
// as combinações de cada jogo são as do site (web/glass.css): o fundo escuro do site com o véu da 1ª cor do jogo, a 2ª cor
// no destaque e o texto branco. O fundo de cartas do vídeo usa as quatro cores (GAME_COLORS, em overlay.py)
const SITE_GAME_COLORS = { lorcana: ['#3B6CF6', '#E14BD8'], magic: ['#E8452C', '#F59E0B'], pokemon: ['#2B6FF0', '#FFCC00'] };
const siteTheme = ([g1, g2]) => [mixHex('#060914', g1, 0.16), g2, '#FFFFFF'];
const OV_THEMES = [['Padrão', '#0C1126', '#F2C14E', '#FFFFFF'], ['Lorcana', ...siteTheme(SITE_GAME_COLORS.lorcana)],
  ['Magic', ...siteTheme(SITE_GAME_COLORS.magic)], ['Pokémon', ...siteTheme(SITE_GAME_COLORS.pokemon)],
  ['Esmeralda', '#0B241C', '#4CC38A', '#F2FFF8'], ['Rubi', '#2A0A12', '#FF5C7A', '#FFFFFF'],
  ['Oceano', '#071E2E', '#38BDF8', '#E8F6FF'], ['Claro', '#F4F1EA', '#B8860B', '#1A1A1A']];
const hexHsv = h => {
  const [r, g, b] = hexRgb(h).map(v => v / 255), mx = Math.max(r, g, b), d = mx - Math.min(r, g, b);
  const hue = !d ? 0 : mx === r ? ((g - b) / d + 6) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return [hue * 60, mx ? d / mx : 0, mx];
};
const hsvHex = (h, s, v) => '#' + [5, 3, 1].map(n => {
  const k = (n + h / 60) % 6;
  return Math.round((v - v * s * Math.max(0, Math.min(k, 4 - k, 1))) * 255).toString(16).padStart(2, '0');
}).join('').toUpperCase();
const contrast = (a, b) => { const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
const normHex = t => {
  t = t.trim().replace(/^#/, '');
  if (/^[0-9a-f]{3}$/i.test(t)) t = [...t].map(ch => ch + ch).join('');
  return /^[0-9a-f]{6}$/i.test(t) ? '#' + t.toUpperCase() : null;
};
function colorsHtml(colors) {
  const c = ovColors(colors), slots = ['#AEB7C2', '#AEB7C2', '#4CC38A', '#AEB7C2', '#E39350', '#AEB7C2', '#8EC5FF'];
  return `<div class="cpick">
      <div class="cpslots" role="radiogroup" aria-label="Qual cor mudar">${Object.keys(OV_DEFAULT).map(k =>
        `<button type="button" class="cpslot" role="radio" data-slot="${k}"><i></i><span><b>${OV_LABELS[k]}</b><small></small></span></button>`).join('')}</div>
      <div class="cpsv" tabindex="0" role="slider" aria-label="Saturação e brilho (setas do teclado)"><i class="cpknob"></i></div>
      <input type="range" class="cphue" min="0" max="359" step="1" aria-label="Matiz">
      <div class="cprow"><label class="cphex"><span aria-hidden="true">#</span><input type="text" maxlength="7" spellcheck="false"
          autocomplete="off" aria-label="Código da cor"></label>
        ${'EyeDropper' in window ? '<button type="button" class="btn ghost small cpdrop" title="Pegar uma cor de qualquer lugar da tela">Conta-gotas</button>' : ''}</div>
      <p class="cpcontrast" aria-live="polite"></p>
      <div class="cpgroup"><small>Sugestões</small><div class="cpswatches"></div></div>
      <div class="cpgroup"><small>Combinações prontas</small><div class="cpthemes">${OV_THEMES.map(([name, ...t]) =>
        `<button type="button" class="cptheme" data-theme="${t.join(',')}">${t.map(x => `<i style="background:${x}"></i>`).join('')}${esc(name)}</button>`).join('')}</div></div>
      <div class="cpgroup"><small>Estilo</small><div class="kv formrows">
        ${setRow(`Painéis${infoBtn('Caixa: os painéis sólidos de sempre. Vidro: translúcidos, com o que passa atrás borrado e a borda acesa, como o site (fica melhor com o fundo de cartas). Sem caixa: só os valores, com contorno; o preço de cada carta aparece solto e voa até o total no topo.')}`,
          `<span class="seg ovpanel" role="group" aria-label="Painéis do vídeo">${OV_PANELS.map(([k, label]) =>
            `<button type="button" data-ovpanel="${k}" aria-pressed="${k === ovPanel(colors)}">${label}</button>`).join('')}</span>`)}
        ${formSwitch('ov-backdrop', 'Fundo de cartas do site', ovFlags(colors).backdrop, false, 'A capa e o resumo usam o fundo do site, com cartas nas cores do jogo, no lugar do vídeo desfocado.')}</div></div>
      ${Object.keys(OV_DEFAULT).map(k => `<input type="hidden" data-ovcolor="${k}" value="${c[k]}">`).join('')}
    </div>
    <div class="ovpreview${ovPanel(colors) !== 'solid' ? ` ${ovPanel(colors)}` : ''}${ovFlags(colors).backdrop ? ' site' : ''}" aria-hidden="true" style="${ovVars(c)}">
      <div class="ovhud"><span class="ovl"><b>BOOSTER</b><small>7/12 cartas</small></span><b class="ovtotal">${sym(S.cur)} 48,90</b>
        <span class="ovslots">${slots.map(x => `<i style="--c:${x}"></i>`).join('')}${'<i></i>'.repeat(5)}</span></div>
      <div class="ovtag"><i class="ovbar"></i><span class="ovinfo"><em>RARA</em><b>Stitch</b><small>Rock Star</small></span>
        <b class="ovprice">${sym(S.cur)} 12,30</b></div>
    </div>`;
}
const readColors = box => ({
  ...Object.fromEntries([...box.querySelectorAll('[data-ovcolor]')].map(i => [i.dataset.ovcolor, i.value.toUpperCase()])),
  ...({ glass: { glass: true }, minimal: { minimal: true } }[box.querySelector('[data-ovpanel][aria-pressed="true"]')?.dataset.ovpanel] || {}),
  ...(box.querySelector('#ov-backdrop')?.checked ? { backdrop: 'site' } : {}),
});
function setColors(box, colors) {
  box.innerHTML = colorsHtml(colors);
  const q = s => box.querySelector(s), sv = q('.cpsv'), hue = q('.cphue'), hex = q('.cphex input');
  let slot = 'panel', hsv;  // o matiz fica guardado aqui: num cinza, o código da cor não diz qual era
  const value = k => q(`[data-ovcolor="${k}"]`).value;
  const paint = (typing = false) => {
    const now = value(slot), c = readColors(box);
    q('.cpick').style.setProperty('--h', hsv[0]);
    q('.cpknob').style.cssText = `left:${hsv[1] * 100}%;top:${(1 - hsv[2]) * 100}%;background:${now}`;
    hue.value = Math.round(hsv[0]);
    if (!typing) hex.value = now.slice(1);
    box.querySelectorAll('.cpslot').forEach(b => {
      b.setAttribute('aria-checked', b.dataset.slot === slot);
      b.querySelector('i').style.background = c[b.dataset.slot];
      b.querySelector('small').textContent = c[b.dataset.slot];
    });
    q('.cpswatches').innerHTML = OV_SWATCHES[slot].map(x => `<button type="button" class="cpswatch" style="--c:${x}" data-hex="${x}"
      aria-label="${x}" aria-pressed="${x === now}"></button>`).join('');
    box.querySelectorAll('.cptheme').forEach(b => b.setAttribute('aria-pressed', b.dataset.theme === Object.values(c).join(',')));
    const rate = r => `<b class="cp-${r >= 4.5 ? 'ok' : r >= 3 ? 'warn' : 'bad'}">${r.toFixed(1).replace('.', ',')}:1 ${
      r >= 4.5 ? '✓' : r >= 3 ? '· dá para ler' : '· pouco contraste'}</b>`;  // 4,5:1 é o mínimo do WCAG para texto
    const t = contrast(c.text, c.panel), a = contrast(c.accent, c.panel);
    q('.cpcontrast').classList.toggle('cp-bad', t < 3);
    q('.cpcontrast').innerHTML = `Contraste com o fundo: texto ${rate(t)} · destaque ${rate(a)}${t < 3
      ? '<br>O texto do vídeo vai ficar difícil de ler: aumente a diferença entre ele e o fundo.' : ''}`;
    q('.ovpreview').style.cssText = ovVars(c);
    const panel = ovPanel(c);
    q('.ovpreview').classList.toggle('glass', panel === 'glass');
    q('.ovpreview').classList.toggle('minimal', panel === 'minimal');
    q('.ovpreview').classList.toggle('site', !!q('#ov-backdrop')?.checked);
  };
  const set = (color, typing) => { q(`[data-ovcolor="${slot}"]`).value = color; paint(typing); };
  const pick = k => { slot = k; hsv = hexHsv(value(k)); paint(); };
  const fromHsv = () => set(hsvHex(...hsv));
  const fromHex = color => { const h = hexHsv(color); hsv = h[1] ? h : [hsv[0], h[1], h[2]]; set(color); };
  box.querySelectorAll('.cpslot').forEach(b => b.onclick = () => pick(b.dataset.slot));
  box.querySelectorAll('#ov-backdrop').forEach(sw => { sw.onchange = () => paint(); });
  const drag = ev => {
    const r = sv.getBoundingClientRect(), k = v => Math.min(1, Math.max(0, v));
    hsv = [hsv[0], k((ev.clientX - r.left) / r.width), 1 - k((ev.clientY - r.top) / r.height)];
    fromHsv();
  };
  sv.onpointerdown = ev => { sv.setPointerCapture(ev.pointerId); drag(ev); };
  sv.onpointermove = ev => { if (sv.hasPointerCapture(ev.pointerId)) drag(ev); };
  sv.onkeydown = ev => {
    const d = { ArrowLeft: [-0.02, 0], ArrowRight: [0.02, 0], ArrowUp: [0, 0.02], ArrowDown: [0, -0.02] }[ev.key];
    if (!d) return;
    ev.preventDefault();
    hsv = [hsv[0], Math.min(1, Math.max(0, hsv[1] + d[0])), Math.min(1, Math.max(0, hsv[2] + d[1]))];
    fromHsv();
  };
  hue.oninput = () => { hsv = [+hue.value, hsv[1], hsv[2]]; fromHsv(); };
  hex.oninput = () => { const color = normHex(hex.value); if (color) { const h = hexHsv(color); hsv = h[1] ? h : [hsv[0], h[1], h[2]]; set(color, true); } };
  hex.onblur = () => paint();
  box.onclick = async ev => {
    const sw = ev.target.closest('.cpswatch'), th = ev.target.closest('.cptheme'), pn = ev.target.closest('[data-ovpanel]');
    if (sw) fromHex(sw.dataset.hex);
    if (pn) { box.querySelectorAll('[data-ovpanel]').forEach(b => b.setAttribute('aria-pressed', b === pn)); paint(); }
    if (th) {
      th.dataset.theme.split(',').forEach((x, i) => { q(`[data-ovcolor="${Object.keys(OV_DEFAULT)[i]}"]`).value = x; });
      pick(slot);
    }
    if (ev.target.closest('.cpdrop')) {
      try { const x = normHex((await new EyeDropper().open()).sRGBHex); if (x) fromHex(x); } catch {}  // Esc cancela
    }
  };
  pick(slot);
}
const colorsParam = colors => {
  if (isDefaultColors(colors)) return null;
  const f = ovFlags(colors);
  return [...Object.values(ovColors(colors)), ...(f.minimal ? ['simples'] : f.glass ? ['vidro'] : []), ...(f.backdrop ? ['fundo'] : [])].join(',');
};
// ---- o vídeo com os preços, na página da pipeline: o resumo do que está escolhido, embaixo do "Editar o vídeo" ----
const musicName = id => [...(S.meta.music?.library || []), ...(S.meta.music?.mine || [])].find(x => x.id === id)?.name || 'música';
const canDropBrand = () => !S.quota || S.quota.brand_removable;  // no plano grátis o logo do cardline fica sempre
function videoSummary(v) {  // as bolinhas das cores e uma linha curta: "suas cores · painel embaixo · os dois logos · Upbeat Loop"
  const c = v.colors, L = v.layout || {};
  const logos = v.logo && v.brand ? 'os dois logos' : v.logo ? 'o seu logo' : v.brand ? 'o logo do cardline' : 'sem logo';
  return `<span class="vdots" aria-hidden="true">${Object.values(ovColors(c)).map(x => `<i style="background:${x}"></i>`).join('')}</span>${[
    ovPanel(c) === 'minimal' ? 'sem caixa' : isDefaultColors(c) ? 'cores padrão' : 'suas cores', L.hud?.pos === 'baixo' ? 'painel embaixo' : '',
    logos, v.camera2 ? camName(v.camera2) : '', v.turn ? `girado ${v.turn === 270 ? '90° para a esquerda' : v.turn === 90 ? '90° para a direita' : '180°'}` : '', v.music ? esc(musicName(v.music)) : '', v.mute ? 'sem o som original' : ''].filter(Boolean).join(' · ')}`;
}
function scriptSummary(r) {  // o roteiro, que agora fica no Estúdio: quantos textos e falas o vídeo tem
  const n = r.narration;
  if (!n?.enabled || !n.lines?.length) return '';
  const tela = n.lines.filter(l => l.tela).length, voz = n.lines.filter(l => l.voz !== false).length;
  return ` · ${[tela ? `${tela} ${tela === 1 ? 'texto' : 'textos'}` : '', voz ? `${voz} ${voz === 1 ? 'fala' : 'falas'}` : ''].filter(Boolean).join(' e ')}`;
}
// na página da pipeline: as opções guardadas (runs.options) no formato das folhas, e a gravação do que mudou num PATCH só
const camName = c => c.hidden ? 'câmera frontal fora do vídeo' : c.mode === 'dividir' ? 'tela dividida com a câmera frontal' : 'câmera frontal no canto';
const runVideoOpts = r => {
  const o = r.options || {};
  return { overlay: o.overlay !== false, colors: o.colors || null, top_cards: !!o.top_cards, list_progress: !!o.list_progress,
    logo: o.logo || '', logo_pick: o.logo || S.meta.logo?.default || '', brand: o.brand !== false, mute: !!o.mute,
    music: o.music || '', music_volume: o.music_volume || S.meta.music?.volume || 50, layout: o.layout || null, timeline: o.timeline || null, turn: o.turn || 0,
    camera2: o.camera2 || null };
};
function saveRunVideo(r, changed) {  // vale ao gerar o vídeo de novo: ele fica desatualizado (a música refaz só a mistura)
  const body = {};
  for (const k of ['colors', 'layout', 'timeline', 'turn', 'camera2', 'top_cards', 'list_progress', 'brand', 'mute', 'music_volume', 'currency']) if (k in changed) body[k] = changed[k];
  if ('logo' in changed) body.logo = changed.logo || null;
  if ('music' in changed) body.music = changed.music || null;
  return Object.keys(body).length ? saveRunOptions(r.id, body) : null;
}
// As opções da pipeline mudam na tela na hora: o PATCH vai em segundo plano, um por vez e na ordem, e até o servidor confirmar,
// a atualização da página (que pode ter saído antes do PATCH) mostra o que a pessoa escolheu, não o que estava guardado. Se ele
// falhar, o aviso diz o que houve e a página volta ao que o servidor tem (docs/design.md, "Mudança na hora")
const runPending = new Map();  // id da pipeline → { opts, n (PATCHes em andamento), chain, until (a geração da atualização que já vê tudo) }
let refreshGen = 0;
function withPending(r, gen = refreshGen) {
  const p = r && runPending.get(r.id);
  if (!p) return r;
  if (!p.n && gen >= p.until) { runPending.delete(r.id); return r; }
  return { ...r, options: { ...r.options, ...p.opts } };
}
async function refreshPrefs() {  // o estilo mexido depois de enviar vira o da próxima pipeline (o servidor guarda; aqui só relê)
  try { const who = await api('/api/auth/me'); if (S.me?.user && who.user) S.me.prefs = who.prefs; } catch {}
}
function saveRunOptions(id, body) {
  let p = runPending.get(id);
  if (!p) runPending.set(id, p = { opts: {}, n: 0, chain: Promise.resolve(), until: Infinity });
  Object.assign(p.opts, body);
  p.n++;
  p.until = Infinity;
  if (S.run?.id === id) { S.run = withPending(S.run); renderRun(); }
  p.chain = p.chain.then(async () => {
    try { await api(`/api/runs/${id}`, json(body, 'PATCH')); }
    catch (e) {
      for (const k of Object.keys(body)) if (JSON.stringify(p.opts[k]) === JSON.stringify(body[k])) delete p.opts[k];
      notice('Não deu para guardar a mudança', e.message);
    }
    if (!--p.n) { p.until = refreshGen + 1; refresh(); refreshPrefs(); }  // a próxima atualização já sai depois do último PATCH
  });
  return p.chain;
}
// ---- o quadro do Estúdio (docs/design.md, "O quadro do Estúdio") ----
// Um quadro do vídeo, na proporção dele, com as peças por cima. Tocar escolhe a peça (a moldura tracejada); um dedo arrasta,
// dois fazem a pinça (o tamanho) e giram, e o meio dos dedos leva a peça junto. Perto do meio a peça encaixa no centro (a
// linha amarela), e perto de 0° e de 90° o giro trava reto. Cada peça diz o que aceita (`rules`: `move` true, 'y' ou false,
// `rot`, `smin` e `smax`); o que ela não aceita, o quadro avisa em vez de ficar parado sem explicar (HIG Gestures). Gesto
// nunca é o único caminho: no computador, a bolinha do canto muda o tamanho e gira, a roda do mouse muda o tamanho (com
// Shift, gira) e, no teclado, as setas movem, + e − mudam o tamanho e [ ] giram; quem chama põe os controles deslizantes.
// Peça: { key, name, html, spot: {x, y, s, r, o} (o centro em frações do quadro; o quadro muda o objeto), rules,
// w, h: a caixa da peça com tamanho 1, em frações da largura e da altura do quadro }.
function studioStage(box, { pieces, bg = '', aspect = 9 / 16, onPick = () => {}, onChange = () => {}, onDone = () => {} }) {
  let sel = null;
  box.innerHTML = `<div class="stg" tabindex="0" role="application" style="--ar:${aspect}"
      aria-label="Quadro do vídeo. Toque numa peça para escolher; arraste, faça a pinça ou gire com dois dedos. No teclado: setas movem, + e − mudam o tamanho, [ e ] giram.">
    <div class="stg-bg">${bg}</div>
    ${pieces.map(p => `<div class="stg-pc" data-k="${p.key}"><div class="stg-in">${p.html}<span class="stg-handle" aria-hidden="true"></span></div></div>`).join('')}
    <i class="stg-guide v"></i><i class="stg-guide h"></i><span class="stg-read" aria-live="polite" hidden></span><span class="stg-hint" role="status" hidden></span></div>`;
  const stg = box.querySelector('.stg'), read = stg.querySelector('.stg-read'), tip = stg.querySelector('.stg-hint');
  const piece = k => pieces.find(p => p.key === k);
  let tipT, readT;
  const hint = text => { tip.textContent = text; tip.hidden = false; clearTimeout(tipT); tipT = setTimeout(() => { tip.hidden = true; }, 1800); };
  const turnOf = r => { const v = ((Math.round(r) % 360) + 540) % 360 - 180, k = Math.round(v / 90) * 90; return Math.abs(v - k) < 4 ? k : v; };
  function place() {
    for (const p of pieces) {
      const el = stg.querySelector(`.stg-pc[data-k="${p.key}"]`), v = p.spot;
      Object.assign(el.style, { left: `${v.x * 100}%`, top: `${v.y * 100}%`, opacity: v.o ?? 1,
        transform: `translate(-50%, -50%) rotate(${v.r || 0}deg) scale(${v.s})` });
      el.style.setProperty('--s', v.s);
      el.querySelector('.stg-in').style.cssText = `width:${p.w * 100}cqw; height:${p.h * 100 / aspect}cqw`;
      el.classList.toggle('on', p.key === sel);
    }
  }
  function select(k) {
    sel = k;
    place();
    onPick(k);
  }
  function apply(p, next, tried) {  // o que a peça aceita; o resto avisa
    const R = p.rules, v = p.spot;
    v.s = Math.min(R.smax, Math.max(R.smin, next.s));
    if (tried.scale && (next.s < R.smin - .02 || next.s > R.smax + .02)) hint(`${p.name}: de ${Math.round(R.smin * 100)}% a ${Math.round(R.smax * 100)}%`);
    if (R.rot) v.r = turnOf(next.r);
    else if (tried.rot) hint(`${p.name} não gira`);
    let gx = false, gy = false;
    if (R.move) {
      const hw = p.w * v.s / 2, hh = p.h * v.s / 2;  // inteira dentro do quadro, como o servidor desenha
      if (R.move === true) v.x = hw >= .5 ? .5 : Math.min(1 - hw, Math.max(hw, next.x));  // maior que o quadro: no meio
      v.y = hh >= .5 ? .5 : Math.min(1 - hh, Math.max(hh, next.y));
      if (R.move === true && Math.abs(v.x - .5) < .02) { v.x = .5; gx = true; }
      if (Math.abs(v.y - .5) < .015) { v.y = .5; gy = true; }
    } else if (tried.move) hint(R.fixed || `${p.name} não sai do lugar`);
    stg.querySelector('.stg-guide.v').classList.toggle('on', gx && !!tried.move);
    stg.querySelector('.stg-guide.h').classList.toggle('on', gy && !!tried.move);
  }
  function show(p) {
    read.textContent = `${Math.round(p.spot.s * 100)}%${p.rules.rot ? ` · ${Math.round(p.spot.r || 0)}°` : ''}`;
    read.hidden = false;
    clearTimeout(readT);
    readT = setTimeout(() => { read.hidden = true; }, 900);
  }
  const pts = new Map();
  let g = null, blank = false;  // `blank`: o dedo começou fora das peças (com um segundo dedo, vira a pinça da escolhida)
  const begin = handle => {
    const p = piece(sel);
    if (!p) { g = null; return; }
    const b = stg.querySelector(`.stg-pc[data-k="${sel}"]`).getBoundingClientRect();
    g = { p, base: { ...p.spot }, p0: [...pts.values()].map(q => ({ ...q })), moved: false, handle, c: { x: b.left + b.width / 2, y: b.top + b.height / 2 } };
  };
  stg.addEventListener('pointerdown', ev => {
    if (ev.button > 0) return;
    const pc = ev.target.closest('.stg-pc');
    if (!pts.size) {
      blank = !pc;
      if (blank && !sel) return;
      if (pc && pc.dataset.k !== sel) select(pc.dataset.k);
    }
    stg.setPointerCapture(ev.pointerId);
    pts.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    if (blank && pts.size === 1) { g = null; return; }  // um dedo fora: espera o segundo (a pinça) ou solta (larga a peça)
    begin(pts.size === 1 && !!ev.target.closest('.stg-handle'));
  });
  stg.addEventListener('pointermove', ev => {
    if (!pts.has(ev.pointerId)) return;
    pts.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    if (!g) return;
    const R = stg.getBoundingClientRect(), cur = [...pts.values()], b = g.base, next = { ...b }, tried = {};
    if (g.handle && cur.length === 1) {  // a bolinha do canto: a distância ao centro muda o tamanho, o ângulo gira
      const a = g.p0[0], q = cur[0];
      const d0 = Math.hypot(a.x - g.c.x, a.y - g.c.y), d1 = Math.hypot(q.x - g.c.x, q.y - g.c.y);
      const ang = Math.atan2(q.y - g.c.y, q.x - g.c.x) - Math.atan2(a.y - g.c.y, a.x - g.c.x);
      next.s = b.s * d1 / Math.max(d0, 1); next.r = (b.r || 0) + ang * 180 / Math.PI;
      tried.scale = true; tried.rot = Math.abs(ang) > .2;
    } else if (cur.length === 1 && g.p0.length === 1) {
      const dx = cur[0].x - g.p0[0].x, dy = cur[0].y - g.p0[0].y;
      if (!g.moved && Math.hypot(dx, dy) < 4) return;  // como a Apple: o arraste começa depois de uns 3 pontos
      g.moved = true;
      next.x = b.x + dx / R.width; next.y = b.y + dy / R.height; tried.move = Math.hypot(dx, dy) > 10;
    } else if (cur.length >= 2 && g.p0.length >= 2) {
      const [a0, b0] = g.p0, [a1, b1] = cur;
      const d0 = Math.hypot(b0.x - a0.x, b0.y - a0.y), d1 = Math.hypot(b1.x - a1.x, b1.y - a1.y);
      const ang = Math.atan2(b1.y - a1.y, b1.x - a1.x) - Math.atan2(b0.y - a0.y, b0.x - a0.x);
      next.s = b.s * d1 / Math.max(d0, 1); next.r = (b.r || 0) + ang * 180 / Math.PI;
      next.x = b.x + ((a1.x + b1.x) - (a0.x + b0.x)) / 2 / R.width; next.y = b.y + ((a1.y + b1.y) - (a0.y + b0.y)) / 2 / R.height;
      tried.scale = Math.abs(d1 - d0) > 8; tried.rot = Math.abs(ang) > .25;
    } else return;
    apply(g.p, next, tried);
    place(); show(g.p); onChange(g.p.key);
  });
  const lift = ev => {
    if (!pts.delete(ev.pointerId)) return;
    if (pts.size) { begin(false); return; }
    stg.querySelectorAll('.stg-guide').forEach(x => x.classList.remove('on'));
    if (g) { const k = g.p.key; g = null; blank = false; onDone(k); }
    else if (blank) { blank = false; select(null); }  // o toque fora, sem pinça, larga a peça
  };
  stg.addEventListener('pointerup', lift);
  stg.addEventListener('pointercancel', lift);
  let wheelT;
  stg.addEventListener('wheel', ev => {
    const p = piece(sel);
    if (!p) return;
    ev.preventDefault();
    const v = { ...p.spot }, d = ev.deltaY || ev.deltaX;
    if (ev.shiftKey || ev.altKey) { v.r = (v.r || 0) - Math.sign(d) * 3; apply(p, v, { rot: true }); }
    else { v.s *= Math.exp(-d * (ev.ctrlKey ? .01 : .0025)); apply(p, v, { scale: true }); }
    place(); show(p); onChange(p.key);
    clearTimeout(wheelT); wheelT = setTimeout(() => onDone(p.key), 300);
  }, { passive: false });
  stg.addEventListener('keydown', ev => {
    const p = piece(sel);
    if (ev.key === 'Escape' && p) { ev.preventDefault(); ev.stopPropagation(); select(null); return; }
    if (!p) return;
    const k = ev.shiftKey ? 5 : 1, v = { ...p.spot }, tried = {};
    const mv = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[ev.key];
    if (mv) { v.x += mv[0] * .01 * k; v.y += mv[1] * .01 * k; tried.move = true; }
    else if (ev.key === '+' || ev.key === '=') { v.s *= 1 + .03 * k; tried.scale = true; }
    else if (ev.key === '-') { v.s /= 1 + .03 * k; tried.scale = true; }
    else if (ev.key === ']') { v.r = (v.r || 0) + 3 * k; tried.rot = true; }
    else if (ev.key === '[') { v.r = (v.r || 0) - 3 * k; tried.rot = true; }
    else return;
    ev.preventDefault();
    apply(p, v, tried); place(); show(p); onChange(p.key); onDone(p.key);
  });
  place();
  return { el: stg, place, select, get sel() { return sel; }, spot: k => piece(k)?.spot,
    set(k, next) { const p = piece(k); if (p) { apply(p, { ...p.spot, ...next }, {}); place(); } },
    update(next) {  // as peças novas (o desenho que voltou do servidor), sem refazer o fundo
      stg.querySelectorAll('.stg-pc').forEach(el => el.remove());
      pieces = next;
      stg.querySelector('.stg-guide').insertAdjacentHTML('beforebegin', pieces.map(p =>
        `<div class="stg-pc" data-k="${p.key}"><div class="stg-in">${p.html}<span class="stg-handle" aria-hidden="true"></span></div></div>`).join(''));
      if (!piece(sel)) sel = null;
      place();
    } };
}
// o lado do logo no vídeo (LOGO_SIZE px num vídeo de 1080 no lado menor) e a margem do canto, em frações da largura do quadro
const logoBox = (aspect, nw, nh) => {
  const L = S.meta.logo || {}, k = (aspect < 1 ? 1 : 1 / aspect) / 1080, side = (L.size || 110) * k, big = Math.max(nw, nh) || 1;
  return { w: side * nw / big, h: side * nh / big * aspect, mx: (L.margin || 20) * k, my: (L.margin || 20) * k * aspect };
};
// o lugar dos logos no Estúdio: o que a pessoa mexeu (`layout` da pipeline) por cima do padrão (os cantos de cima)
function logoSpots(layout, aspect, sizes) {
  const out = {}, L = S.meta.logo || {};
  for (const key of ['logo', 'brand']) {
    if (!sizes[key]) continue;
    const b = logoBox(aspect, ...sizes[key]), mine = layout?.[key] || {};
    const left = key === 'brand' || (L.corner || 'top-right').includes('left') && !sizes.brand;
    const top = key === 'brand' || !(L.corner || '').includes('bottom');
    const def = { x: left ? b.mx + b.w / 2 : 1 - b.mx - b.w / 2, y: top ? b.my + b.h / 2 : 1 - b.my - b.h / 2,
                  s: 1, r: 0, o: key === 'brand' ? .6 : L.opacity ?? .6 };
    out[key] = { box: b, def, spot: { ...def, ...mine } };
  }
  return out;
}
// o que mudou do padrão, no formato guardado (overlay.parse_layout); nada mexido: null
function layoutOf(spots, keep = {}) {
  const out = { ...keep };
  for (const [key, { def, spot }] of Object.entries(spots)) {
    const q = {};
    if (Math.abs(spot.x - def.x) > .002 || Math.abs(spot.y - def.y) > .002) { q.x = +spot.x.toFixed(3); q.y = +spot.y.toFixed(3); }
    if (Math.abs(spot.s - 1) >= .005) q.s = +spot.s.toFixed(2);
    if (Math.round(spot.r || 0)) q.r = Math.round(spot.r);
    if (Math.abs(spot.o - def.o) >= .005) q.o = +spot.o.toFixed(2);
    if (Object.keys(q).length) out[key] = q; else delete out[key];
  }
  return Object.keys(out).length ? out : null;
}

// ---- o Estúdio: editar o vídeo depois de identificar as cartas (docs/design.md, "O Estúdio do vídeo") ----
// Um editor de vídeo, como o CapCut e o Edits: o quadro em cima, com o painel do total, a etiqueta, os logos e os textos por
// cima; embaixo, a linha do tempo com uma barra por camada (o vídeo com um risco em cada carta, a capa e o resumo, o painel, as
// etiquetas, os textos, as vozes, a música e os efeitos), com o cursor fixo no meio; e a barra de ferramentas no pé. Tocar numa
// barra (ou numa peça do quadro) mostra os controles dela; segurar e arrastar muda quando ela entra, e as alças das pontas
// esticam. O que muda aparece na hora e se guarda sozinho, em segundo plano (`saveRunOptions`; as falas, com o roteiro), e
// "Gerar o vídeo" refaz o vídeo com o que está guardado. O painel, a etiqueta e os textos vêm desenhados pelo código do vídeo
// (`/studio`, `/studio/text`); a prévia toca a cópia leve do vídeo enviado (`/studio/video`).
const STUDIO_KEYS = ['colors', 'layout', 'timeline', 'turn', 'camera2', 'top_cards', 'list_progress', 'logo', 'logo_pick', 'brand', 'mute', 'music', 'music_volume', 'currency'];
const ICON = paths => `<svg viewBox="0 0 24 24" aria-hidden="true">${paths}</svg>`;
const STUDIO_TOOLS = [  // no celular, cada uma abre os controles embaixo, no lugar da linha do tempo (o ✓ fecha)
  ['roteiro', 'Adicionar', ICON('<circle cx="12" cy="12" r="8.5"/><path d="M12 8v8M8 12h8"/>')],
  ['video', 'Vídeo', ICON('<rect x="3.5" y="6.5" width="12" height="11" rx="2.5"/><path d="m15.5 10.5 5-3v9l-5-3"/>')],
  ['estilo', 'Estilo', ICON('<circle cx="12" cy="12" r="8.5"/><circle cx="8.3" cy="10.2" r="1.2"/><circle cx="12" cy="7.6" r="1.2"/><circle cx="15.7" cy="10.2" r="1.2"/><path d="M12 20.5a2.6 2.6 0 0 1 0-5.2h2.2"/>')],
  ['logos', 'Logos', ICON('<path d="m12 3.6 2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z"/>')],
  ['som', 'Som', ICON('<path d="M9 17.5V6.2l11-2.2v11.3"/><circle cx="6.5" cy="17.5" r="2.5"/><circle cx="17.5" cy="15.3" r="2.5"/>')],
];
const STUDIO_BAR = new Set(STUDIO_TOOLS.map(([k]) => k));  // as outras ferramentas (capa, painel, fala…) abrem pela barra da camada
const STUDIO_TAB = { hud: 'painel', tag: 'etiqueta', logo: 'logos', brand: 'logos', cam: 'camera' };  // os textos (`t3`, a fala 3) abrem a fala
const textDur = text => Math.min(4.5, Math.max(1.8, 1.3 + 0.07 * text.length));  // quanto o texto fica na tela (captions.duration)
const screenDur = l => l.tela?.dura || textDur(l.texto);  // o escolhido na linha do tempo, ou o automático
const sayDur = (l, recs) => l.gravacao ? recs[l.gravacao] || 2.5  // a gravação tem o tamanho dela; a do narrador, uma estimativa
  : Math.max(1.2, (0.42 + 0.36 * (l.texto.trim().split(/\s+/).filter(Boolean).length || 1)) / 1.08);
const turnOf = r => { const v = ((Math.round(r) % 360) + 540) % 360 - 180, k = Math.round(v / 90) * 90; return Math.abs(v - k) < 4 ? k : v; };
const SCISSORS = ICON('<circle cx="6" cy="6" r="2.6"/><circle cx="6" cy="18" r="2.6"/><path d="M8.2 7.6 20 19M8.2 16.4 20 5"/>');
const CAP_POS = { auto: 'Fora da carta', alto: 'No alto', topo: 'Em cima', meio: 'No meio', baixo: 'Embaixo', livre: 'Arrastado' };
const clock = t => { t = Math.max(0, t); const m = Math.floor(t / 60), s = t - m * 60;
  return `${m}:${s.toFixed(1).padStart(4, '0').replace('.', ',')}`; };
// a linha do tempo: as camadas, na ordem do CapCut (o vídeo, as peças por cima, os sons embaixo)
const ED_LANES = { video: ['Vídeo', '--ed-video'], cam: ['Câmera', '--ed-cam'], painel: ['Painel', '--ed-panel'], tag: ['Etiquetas', '--ed-tag'], text: ['Textos', '--ed-text'],
  logo: ['Logos', '--ed-logo'], voice: ['Voz', '--ed-voice'], music: ['Música', '--ed-music'], fx: ['Efeitos', '--ed-fx'] };
function openStudio(r, { tool: firstTool, line: firstLine = null } = {}) {
  const asked0 = !!firstTool || firstLine != null;
  firstTool ||= 'estilo';
  const d = JSON.parse(JSON.stringify(Object.fromEntries(STUDIO_KEYS.map(k => [k, ({ ...runVideoOpts(r), currency: r.options?.currency || 'USD' })[k] ?? null]))));
  const sent = JSON.parse(JSON.stringify(d));  // o que já foi para o servidor: o próximo envio leva só o que mudou disso
  const lacrados = r.kind === 'lacrados', logoDef = S.meta.logo?.default || '';
  const lim = S.meta.logo?.limits || { logo: [0.4, 2.4, 0], brand: [0.7, 1.6, 0.4] };
  const sizes = S.meta.layout_sizes || { hud: [0.8, 1.25], tag: [0.8, 1.3] };
  const cap = S.meta.captions, [tlo, thi] = cap.sizes || [40, 150], [dlo, dhi] = cap.durs || [1, 8];
  const nm = S.meta.narration || {}, noVoice = !!nm.unavailable;
  const brandSrc = `/brand/${S.game}-dark-icon.png`;
  narrSync(r);
  let scripted = !!r.narration?.enabled, scriptIntro = r.narration?.script_intro || 0;
  if (!scripted) { narr.draft = []; narr.dirty = false; }  // o roteiro desligado não aparece: pôr uma fala começa um novo
  const recs = { ...(r.narration?.rec_durs || {}) };  // a duração de cada gravação (o tamanho da barra da voz)
  let logoPick = d.logo || d.logo_pick || logoDef, pick = null, aspect = 9 / 16, curLine = firstLine;
  let data = null, plan0 = null, stage = null, spots = {}, seq = 0, holding = false, later = false, touched = false, quiet = false;
  let sizeWait = null, colorWait = null, pushWait = null, scriptWait = null, scriptSeq = 0, scriptBusy = 0, scriptChain = Promise.resolve();
  let turnHint = null, sheetOn = false;  // o giro que deixa as cartas de pé (do servidor); os controles abertos no celular
  const wideMq = matchMedia('(min-width: 900px)');  // no computador, os controles ficam sempre ao lado
  let now = 0, playing = false, vidReady = false, sel = null, pps = 24, loadWait = null, partsBusy = false, lastParts = 0;
  const undo = [], redo = [], texts = new Map(), asked = new Set(), shown = new Map();  // os desenhos dos textos e o último à vista
  $('#dlgbody').innerHTML = `<div class="ed" id="ed">
    <header class="ed-top"><button class="iconbtn close" type="button" data-close aria-label="Fechar o Estúdio (o que você mudou já fica guardado)">✕</button>
      <div class="ed-title"><h2>Editar o vídeo</h2><span class="ed-state" id="ed-state" aria-live="polite"></span></div>
      <button type="button" class="btn" id="ed-make">Gerar o vídeo</button></header>
    <div class="ed-view"><div class="ed-stage" id="ed-stage"><p class="muted small">Carregando o quadro…</p></div><div class="ed-toast" id="ed-toast" role="status" hidden></div>
      <button type="button" class="ed-hint" id="ed-hint" hidden></button>
      <div class="ed-bar"><div class="ed-when"><span class="ed-tc num" id="ed-tc"></span><span class="ed-where" id="ed-where"></span></div>
        <button type="button" class="iconbtn ed-play" id="ed-play" aria-label="Tocar a prévia">${ICON('<path d="M8 5v14l11-7z" fill="currentColor" stroke="none"/>')}</button>
        <div class="ed-acts"><button type="button" class="iconbtn" id="ed-split" aria-label="Dividir o vídeo no cursor" title="Dividir o vídeo no cursor">${SCISSORS}</button>
          <button type="button" class="iconbtn" id="ed-undo" aria-label="Desfazer" title="Desfazer" disabled>${ICON('<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>')}</button>
          <button type="button" class="iconbtn" id="ed-redo" aria-label="Refazer" title="Refazer" disabled>${ICON('<path d="m15 14 5-5-5-5"/><path d="M20 9H10a6 6 0 0 0 0 12h3"/>')}</button>
          <button type="button" class="iconbtn ed-done" id="ed-done" aria-label="Pronto: voltar à linha do tempo" title="Pronto">${ICON('<path d="m5 12.5 4.5 4.5L19 7.5"/>')}</button></div></div>
      <div class="ed-tl" id="ed-tl"><div class="ed-tlscroll" id="ed-tlscroll" tabindex="0" aria-label="Linha do tempo. Deslize para andar no vídeo; toque numa barra para editar o que ela mostra; segure para arrastar e esticar.">
          <div class="ed-tlin" id="ed-tlin"></div></div><i class="ed-cursor" aria-hidden="true"></i>
        <div class="ed-zoom"><button type="button" class="iconbtn" id="ed-zout" aria-label="Afastar a linha do tempo">${ICON('<path d="M6 12h12"/>')}</button>
          <button type="button" class="iconbtn" id="ed-zin" aria-label="Aproximar a linha do tempo">${ICON('<path d="M6 12h12M12 6v12"/>')}</button></div></div></div>
    <div class="ed-side"><div class="seg ed-tools" role="group" aria-label="Ferramentas" id="ed-tools">${STUDIO_TOOLS.map(([k, l, ico]) =>
      `<button type="button" data-tool="${k}" aria-pressed="false">${ico}<span>${l}</span></button>`).join('')}</div>
      <div class="ed-insp" id="ed-insp"></div></div>
    <input type="file" id="ed-logo-file" accept="image/png,image/jpeg,image/webp" hidden></div>`;
  const q = s => $('#dlgbody').querySelector(s);
  const lines = () => narr.draft;
  const onScreen = () => lines().map((l, i) => i).filter(i => lines()[i].tela && lines()[i].texto.trim());
  const snap = () => JSON.stringify({ d, logoPick, lines: lines(), splits });
  const remember = () => { undo.push(snap()); if (undo.length > 80) undo.shift(); redo.length = 0; syncUndo(); };
  const syncUndo = () => { q('#ed-undo').disabled = !undo.length; q('#ed-redo').disabled = !redo.length; };
  const setPart = (key, val) => {  // uma peça no `layout`; vazia sai, e o layout sem nada volta a null
    const next = { ...(d.layout || {}) };
    if (val && Object.keys(val).length) next[key] = val; else delete next[key];
    d.layout = Object.keys(next).length ? next : null;
  };
  const setTime = (key, val) => {  // a capa ou o resumo no `timeline`; o padrão sai
    const next = { ...(d.timeline || {}) };
    if (val == null) delete next[key]; else next[key] = Math.round(val * 10) / 10;
    d.timeline = Object.keys(next).length ? next : null;
  };
  // ---- os trechos do vídeo enviado: tirados e acelerados (`timeline.segments`, nos segundos do vídeo enviado) ----
  let splits = [];  // as divisões feitas no cursor (um trecho dividido e deixado em 1× não muda nada no vídeo, mas fica na linha)
  const round2 = x => Math.round(x * 100) / 100;
  const segsOf = () => d.timeline?.segments || [];
  function allPieces() {  // o vídeo enviado inteiro em trechos, na ordem: { a, b, vel, fora }
    const dur = plan0?.duration || 0, xs = new Set([0, dur]);
    for (const g of segsOf()) { xs.add(Math.min(dur, g.de)); xs.add(Math.min(dur, g.ate)); }
    for (const x of splits) if (x > 0 && x < dur) xs.add(x);
    const cuts = [...xs].sort((a, b) => a - b), out = [];
    for (let i = 0; i + 1 < cuts.length; i++) {
      const a = cuts[i], b = cuts[i + 1];
      if (b - a < 0.001) continue;
      const g = segsOf().find(g => g.de <= a + 1e-6 && b <= g.ate + 1e-6);
      out.push({ a, b, vel: g?.vel || 1, fora: !!g?.fora });
    }
    return out;
  }
  function setPieces(list) {  // guarda só o que muda algo, juntando os vizinhos iguais (as divisões continuam na linha)
    const segs = [];
    for (const x of list) {
      if (!x.fora && x.vel === 1) continue;
      const last = segs[segs.length - 1];
      if (last && Math.abs(last.ate - x.a) < 0.006 && !!last.fora === x.fora && (last.vel || 1) === x.vel) { last.ate = round2(x.b); continue; }
      segs.push(x.fora ? { de: round2(x.a), ate: round2(x.b), fora: true } : { de: round2(x.a), ate: round2(x.b), vel: x.vel });
    }
    splits = list.map(x => x.a).filter(x => x > 0);
    const next = { ...(d.timeline || {}) };
    if (segs.length) next.segments = segs; else delete next.segments;
    d.timeline = Object.keys(next).length ? next : null;
  }
  const outOf = src => {  // o instante do vídeo enviado no vídeo que sai, sem a capa (no tirado, a emenda)
    let out = 0;
    for (const x of allPieces()) {
      if (src < x.b) return x.fora ? out : out + (Math.max(src, x.a) - x.a) / x.vel;
      if (!x.fora) out += (x.b - x.a) / x.vel;
    }
    return out + Math.max(0, src - (plan0?.duration || 0));
  };
  const inOf = o => {  // o contrário: o instante do vídeo que sai (sem a capa) no vídeo enviado
    let out = 0, last = 0;
    for (const x of allPieces()) {
      if (x.fora) continue;
      const len = (x.b - x.a) / x.vel;
      if (o < out + len) return x.a + (o - out) * x.vel;
      out += len; last = x.b;
    }
    return last;
  };
  function withRemap(change) {  // os trechos mudaram: cada fala continua no mesmo ponto do vídeo enviado (presa à carta)
    const p0 = plan(), end0 = p0.intro + p0.shown;
    const keep = lines().map(l => { const T = lineT(l); return T < p0.intro ? ['capa', T] : T >= p0.summary ? ['resumo', T - p0.summary]
      : T >= end0 ? ['hold', T - end0] : ['video', inOf(T - p0.intro)]; });
    change();
    const p1 = plan();
    lines().forEach((l, i) => { const [k, v] = keep[i]; setLineT(l, k === 'capa' ? v : k === 'resumo' ? p1.summary + v
      : k === 'hold' ? p1.intro + p1.shown + v : p1.intro + outOf(v)); });
    if (lines().length) { texts.clear(); scriptChanged(); }
  }
  let toastT = 0;
  const flash = msg => { const t = q('#ed-toast'); t.textContent = msg; t.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => { t.hidden = true; }, 2200); };
  function split() {  // divide o trecho no cursor: o pedaço novo fica escolhido, para acelerar ou tirar
    const p = plan();
    if (!p || section(now) !== 'video' || now >= p.intro + p.shown) { flash('Ponha o cursor sobre o vídeo para dividir.'); return; }
    const src = round2(srcOf(now)), x = allPieces().find(x => !x.fora && src > x.a && src < x.b);
    if (!x || src - x.a < 0.2 || x.b - src < 0.2) { flash('Perto demais da ponta do trecho.'); return; }
    remember();
    splits.push(src);
    sel = `seg:${allPieces().findIndex(y => Math.abs(y.a - src) < 1e-6)}`;
    showTool('video'); renderTimeline(); openSheet();
    flash('Dividido. Escolha a velocidade do pedaço ou tire ele.');
  }
  function changePiece(k, props) {
    const ps = allPieces();
    if (!ps[k]) return;
    if (props.fora && ps.filter(x => !x.fora).length <= 1) { flash('Fica pelo menos um trecho do vídeo.'); return; }
    remember();
    withRemap(() => { Object.assign(ps[k], props); setPieces(ps); });
    push(); renderTool(); renderTimeline(); seekTo(now);
  }
  // ---- os tempos do vídeo como ele vai sair (o plano do servidor, com a capa, o resumo e os trechos daqui) ----
  function plan() {
    const p = plan0;
    if (!p) return null;
    const intro = p.default_intro > 0 ? d.timeline?.intro ?? p.default_intro : 0, outro = d.timeline?.outro ?? p.default_outro;
    const shown = outOf(p.duration), summary = intro + shown + p.hold;
    return { intro, outro, summary, shown, end: summary + outro, duration: p.duration, cards: p.cards.map(t => intro + outOf(t)),
             celebration: p.celebration_at != null ? intro + outOf(p.celebration_at) : null };
  }
  // as falas contam o tempo a partir da capa do roteiro (`script_intro`); na linha do tempo, a partir da capa de agora
  const shiftT = () => (plan()?.intro || 0) - scriptIntro;
  const lineT = l => l.t + shiftT();
  const setLineT = (l, T) => { l.t = Math.round(Math.max(0, T - shiftT()) * 100) / 100; };
  const section = T => { const p = plan(); return !p ? 'video' : T < p.intro ? 'capa' : T >= p.summary ? 'resumo' : 'video'; };
  const srcOf = T => { const p = plan(); return p ? Math.min(Math.max(0, inOf(T - p.intro)), Math.max(0, p.duration - 0.05)) : T; };
  const cardAt = T => { const p = plan(); if (!p) return -1; let k = -1; p.cards.forEach((t, i) => { if (t <= T + 0.01) k = i; }); return k; };
  const itemsOf = () => lacrados ? (r.pack_items || []).map(p => ({ name: p.set_name || p.name, color: null }))
    : (r.cards || []).map(x => { const c = r.card_info?.[x.card]; return { name: c ? cardName(c, x.lang) : '', color: c ? rar(c.rarity, r.game).color : null }; });
  // ---- guardar em segundo plano ----
  const stale = () => ['overlay', 'narrate'].some(n => S.run?.steps?.find(s => s.name === n)?.status === 'stale');
  function syncState() {
    const busy = pushWait || scriptWait || scriptBusy || runPending.get(r.id)?.n;
    q('#ed-state').textContent = busy ? 'Guardando…' : touched || stale() ? 'Guardado · o vídeo muda ao gerar' : 'O vídeo está em dia';
    const make = q('#ed-make');
    if (!make.dataset.busy) make.disabled = !touched && !stale();
  }
  function push(now = false) {  // as opções que mudaram vão num PATCH só, logo depois de a mão parar
    touched = true;
    clearTimeout(pushWait);
    pushWait = null;
    const go = () => {
      pushWait = null;
      d.logo_pick = logoPick;
      if (d.logo) d.logo = logoPick;
      const same = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
      const changed = Object.fromEntries(STUDIO_KEYS.filter(k => k !== 'logo_pick' && !same(d[k], sent[k])).map(k => [k, d[k]]));
      Object.assign(sent, JSON.parse(JSON.stringify(changed)));
      saveRunVideo(r, changed)?.then(syncState);
      syncState();
    };
    if (now) go(); else pushWait = setTimeout(go, 600);
    syncState();
  }
  function scriptChanged() {  // as falas guardam com o roteiro
    touched = true;
    narr.dirty = true;
    scriptSeq++;
    clearTimeout(scriptWait);
    scriptWait = setTimeout(saveScript, 700);
    syncState();
  }
  async function ensureScript(mode) {  // pôr a primeira fala liga o roteiro (o roteiro vazio é o seu, não o automático)
    if (scripted) return true;
    try { await saveRunOptions(r.id, { narration: true, narration_mode: noVoice ? 'texto' : mode }); }
    catch { return false; }
    scripted = true;
    return true;
  }
  function saveScript() {
    clearTimeout(scriptWait);
    scriptWait = null;
    const n = scriptSeq, body = scriptPayload();
    scriptBusy++;
    scriptChain = scriptChain.then(async () => {
      try {
        if (!body.lines.length) {  // sem nenhuma fala, o roteiro sai (a música continua)
          if (scripted) { await saveRunOptions(r.id, { narration: false }); scripted = false; }
        } else {
          await runPending.get(r.id)?.chain;  // o roteiro ligado antes de guardar a primeira fala
          await api(`/api/runs/${r.id}/narration`, json(body, 'PUT'));
        }
        if (n === scriptSeq) { narr.dirty = false; narr.base = ''; }  // mexeu de novo no meio: o rascunho continua sendo o da página
      } catch (e) { notice('Não deu para guardar o texto', e.message); }
      scriptBusy--;
      syncState();
    });
    syncState();
  }
  const flushAll = () => { flushColors(); if (pushWait) push(true); if (scriptWait) saveScript(); };
  // ---- o quadro ----
  const imgSize = src => new Promise(res => {
    const im = new Image();
    im.onload = () => res([im.naturalWidth, im.naturalHeight]);
    im.onerror = () => res(null);
    im.src = src;
  });
  async function load(quietly = false) {  // pede ao servidor o painel e a etiqueta (e o quadro, até a prévia chegar) no instante do cursor
    const n = ++seq, params = new URLSearchParams();
    params.set('colors', colorsParam(d.colors) || '');
    params.set('layout', JSON.stringify(d.layout || {}));
    params.set('currency', d.currency || 'USD');
    if (plan0) params.set('t', srcOf(now).toFixed(2));
    if (vidReady) params.set('frame', 'false');
    if (!quietly) q('#ed-stage').classList.add('loading');
    partsBusy = true;
    try {
      const res = await api(`/api/runs/${r.id}/studio?${params}`);
      if (n !== seq) return;  // outro pedido (a pessoa mexeu de novo) já saiu: este não vale mais
      const first = !plan0;
      data = res;
      plan0 = res.plan;
      if (data.size) aspect = data.size[0] / data.size[1];
      if (res.turn_hint != null) { turnHint = res.turn_hint; syncHint(); }
      if (first) {  // o começo: na fala pedida ou na carta mais valiosa
        const l = curLine != null ? lines()[curLine] : null;
        now = l ? lineT(l) + Math.min(1, screenDur(l) / 2) : plan().intro + res.t;
        renderTimeline();
        seekTo(now);
      }
      if (holding) { later = true; return; }  // o dedo ainda está no quadro: o desenho novo espera ele soltar
      await draw();
    } catch (e) {
      if (n !== seq) return;
      if (!stage) q('#ed-stage').innerHTML = `<p class="muted small">${esc(e.message)}</p>`;
      else if (!quietly) notice('Não deu para desenhar o quadro', e.message);
    } finally {
      partsBusy = false;
      lastParts = performance.now();
      if (n === seq) q('#ed-stage')?.classList.remove('loading');
    }
  }
  const loadSoon = () => { clearTimeout(loadWait); loadWait = setTimeout(() => load(), 220); };
  // os textos: o desenho vem do servidor pelo que o texto é (o texto, o estilo, a cor, o lugar, o tamanho e quanto fica); o centro
  // do arrastado e o giro são da página. Enquanto o desenho novo não chega, fica o último, no tamanho novo
  const sizeOf = l => l.tela?.tamanho || 100;
  const textKey = l => JSON.stringify([l.t, l.texto.trim(), captionOf(l).estilo, captionOf(l).cor || '', l.tela.pos || '', sizeOf(l), l.tela.dura || '',
    l.tela.pos === 'livre' ? '' : [l.tela.x, l.tela.y]]);
  function askText(i) {
    const l = lines()[i], key = textKey(l);
    if (texts.has(key) || asked.has(key)) return;
    asked.add(key);
    const c = captionOf(l), params = new URLSearchParams({ t: l.t, texto: l.texto });
    for (const k of ['estilo', 'cor', 'pos', 'tamanho', 'x', 'y', 'dura']) if (c[k] != null && c[k] !== '') params.set(k, c[k]);
    api(`/api/runs/${r.id}/studio/text?${params}`).then(res => {
      texts.set(key, { ...res, size: sizeOf(l) });
      if (lines()[i] && textKey(lines()[i]) === key && !holding) draw(); else if (holding) later = true;
    }).catch(() => {}).finally(() => asked.delete(key));
  }
  function textPiece(i) {
    const l = lines()[i], fresh = texts.get(textKey(l));
    if (fresh) shown.set(i, fresh);
    const sp = shown.get(i);
    if (!fresh) askText(i);
    if (!sp) return null;
    const free = l.tela.pos === 'livre', k = sizeOf(l) / sp.size;
    return { key: `t${i}`, name: 'O texto', html: `<img src="${sp.src}" alt="" draggable="false">`, w: sp.w, h: sp.h,
      spot: { x: free ? l.tela.x : sp.x, y: free ? l.tela.y : sp.y, s: k, r: l.tela.giro || 0, o: 1 },
      rules: { move: true, rot: true, smin: tlo / sp.size, smax: thi / sp.size } };
  }
  const visibleLines = () => onScreen().filter(i => {  // os textos que estão na tela no instante do cursor (e o escolhido, parado)
    const l = lines()[i], t0 = lineT(l);
    return (!playing && tool === 'fala' && i === curLine) || (t0 <= now + 0.05 && now < t0 + screenDur(l));
  });
  let visKey = '';
  async function draw() {
    if (!data) return;
    const on = { logo: d.logo && logoPick, brand: d.brand || !canDropBrand() };
    const dims = { logo: on.logo ? await imgSize(`/logos/${logoPick}`) : null, brand: on.brand ? await imgSize(brandSrc) : null };
    spots = logoSpots(d.layout, aspect, dims);
    const parts = [], inVideo = section(now) === 'video';
    if (data.hud && inVideo) parts.push({ key: 'hud', name: 'O painel do total', html: `<img src="${data.hud.src}" alt="" draggable="false">`,
      spot: { x: data.hud.x, y: data.hud.y, s: data.hud.s, r: 0, o: 1 }, w: data.hud.w, h: data.hud.h,
      rules: { move: 'y', rot: false, smin: sizes.hud[0], smax: sizes.hud[1] } });
    if (data.tag && inVideo) parts.push({ key: 'tag', name: 'A etiqueta', html: `<img src="${data.tag.src}" alt="" draggable="false">`,
      spot: { x: data.tag.x, y: data.tag.y, s: data.tag.s, r: 0, o: 1 }, w: data.tag.w, h: data.tag.h,
      rules: { move: false, rot: false, smin: sizes.tag[0], smax: sizes.tag[1], fixed: 'A etiqueta acompanha a carta: aqui muda o tamanho' } });
    for (const [key, x] of Object.entries(spots)) parts.push({ key, name: key === 'logo' ? 'O seu logo' : 'O logo do cardline',
      spot: x.spot, w: x.box.w, h: x.box.h, html: `<img src="${key === 'logo' ? `/logos/${esc(logoPick)}` : brandSrc}" alt="" draggable="false">`,
      rules: { move: true, rot: true, smin: lim[key][0], smax: lim[key][1] } });
    const C = data.camera, cam = d.camera2;  // a câmera frontal no canto: a peça é a moldura; o vídeo dela fica no fundo (placeCam)
    if (C && cam && !cam.hidden && cam.mode !== 'dividir' && inVideo) parts.push({ key: 'cam', name: 'A câmera frontal', html: '<span class="ed-camslot"></span>',
      w: C.box.w, h: C.box.h, spot: { x: cam.x ?? C.box.x, y: cam.y ?? C.box.y, s: cam.s || 1, r: 0, o: 1 },
      rules: { move: true, rot: false, smin: C.sizes[0], smax: C.sizes[1] } });
    const vis = visibleLines();
    visKey = vis.join(',') + '|' + section(now);
    for (const i of vis) { const p = textPiece(i); if (p) parts.push(p); }
    if (stage?.el.isConnected && stage.aspect === aspect) stage.update(parts);
    else {
      stage = studioStage(q('#ed-stage'), { pieces: parts, aspect,
        bg: `<img class="ed-frame" alt=""><video class="ed-vid" playsinline preload="auto" muted></video><video class="ed-cam" playsinline preload="auto" muted hidden></video>
          <div class="ed-cover" hidden>${r.poster ? `<img src="${esc(r.poster)}" alt="">` : ''}<span></span></div>`,
        onPick: k => {
          pick = k || null;
          if (!k || quiet) return;  // o quadro redesenhado marca de novo a peça, sem tirar a pessoa da ferramenta em que ela está
          if (k[0] === 't') { curLine = +k.slice(1); sel = `text:${curLine}`; showTool('fala'); renderTimeline(); }
          else showTool(STUDIO_TAB[k]);
        },
        onChange: k => { if (k in spots) setPart(k, layoutOf({ [k]: spots[k] })?.[k]); if (k === 'cam') placeCam(); ctlSync(); }, onDone: done });
      stage.aspect = aspect;
      wireVideo();
    }
    const fr = q('.ed-frame');
    if (fr && data.frame) fr.src = data.frame;
    const vid = q('.ed-vid');
    if (vid) vid.dataset.turn = d.turn || 0;  // a cópia leve é a do vídeo enviado, sem giro: a página gira
    cover();
    placeCam();
    if (pick && parts.some(p => p.key === pick)) { quiet = true; stage.select(pick); quiet = false; }
  }
  // a câmera frontal na prévia: a cópia leve dela no fundo, no lugar da peça (no canto) ou na metade da tela (dividida), andando
  // junto com a do vídeo (o mesmo instante menos o atraso da gravação, a mesma velocidade)
  function placeCam() {
    const v = q('.ed-cam'), C = data?.camera, cam = d.camera2, st = q('#ed-stage');
    if (!v || !st) return;
    const on = !!(C && cam && !cam.hidden) && section(now) === 'video', split = on && cam.mode === 'dividir';
    st.classList.toggle('split-v', split && C.side === 'v');
    st.classList.toggle('split-h', split && C.side === 'h');
    v.hidden = !on;
    if (on && !v.src) v.src = `/api/runs/${r.id}/studio/camera`;
    if (!on) return;
    if (split) { v.className = 'ed-cam full'; v.style.cssText = C.side === 'v' ? 'left:0;top:50%;width:100%;height:50%' : 'left:50%;top:0;width:50%;height:100%'; return; }
    const sp = stage?.spot('cam') || { x: cam.x ?? C.box.x, y: cam.y ?? C.box.y, s: cam.s || 1 }, w = C.box.w * sp.s, h = C.box.h * sp.s;
    v.className = 'ed-cam';
    v.style.cssText = `left:${(sp.x - w / 2) * 100}%;top:${(sp.y - h / 2) * 100}%;width:${w * 100}%;height:${h * 100}%`;
  }
  function syncCam() {
    const v = q('.ed-vid'), c = q('.ed-cam');
    if (!v || !c || c.hidden || c.readyState < 1) return;
    const want = Math.max(0, Math.min((c.duration || 1e9) - 0.05, v.currentTime - (d.camera2?.offset || 0)));
    if (Math.abs(c.currentTime - want) > 0.25) c.currentTime = want;
    if (c.playbackRate !== v.playbackRate) c.playbackRate = v.playbackRate;
    if (v.paused && !c.paused) c.pause(); else if (!v.paused && c.paused) c.play().catch(() => {});
  }
  function setCam(next, reload = false) {  // a camada mexida: guarda (só o que difere do canto padrão) e redesenha
    const c = { ...d.camera2, ...next };
    for (const k of Object.keys(c)) if (c[k] == null || c[k] === false) delete c[k];
    if (c.mode === 'canto') delete c.mode;
    if (c.s === 1) delete c.s;
    d.camera2 = c;
    push();
    if (reload) load(); else draw();
    renderTimeline();
  }
  function wireVideo() {  // a prévia: a cópia leve do vídeo enviado; até ela chegar, o quadro parado que o servidor manda
    const v = q('.ed-vid');
    if (!v || v.dataset.wired) return;
    v.dataset.wired = '1';
    v.addEventListener('loadeddata', () => {
      vidReady = true;
      q('.ed-stage')?.classList.add('vid');
      if (!playing) v.currentTime = srcOf(now);
    }, { once: true });
    v.addEventListener('error', () => { vidReady = false; }, { once: true });
    for (const e of ['play', 'pause', 'seeked', 'timeupdate', 'ratechange']) v.addEventListener(e, syncCam);
    q('.ed-cam')?.addEventListener('loadedmetadata', syncCam);
    v.src = `/api/runs/${r.id}/studio/video`;
  }
  function cover() {  // na capa e no resumo, a prévia mostra a capa do último vídeo gerado (o resumo, escuro) e o nome do trecho
    const c = q('.ed-cover'), p = plan();
    if (!c || !p) return;
    const s = section(now);
    c.hidden = s === 'video';
    c.classList.toggle('end', s === 'resumo');
    c.querySelector('span').textContent = s === 'capa' ? `Capa · ${fmtT(p.intro)} s` : s === 'resumo' ? `Resumo · ${fmtT(p.outro)} s` : '';
  }
  let before = null;
  function done(k) {  // o dedo soltou: o painel encaixa no alto ou embaixo; o texto guarda o lugar, o tamanho e o giro
    const sp = stage.spot(k);
    if (k === 'hud') {
      const pos = sp.y > 0.5 ? 'baixo' : 'alto';
      setPart('hud', { ...(pos === 'baixo' ? { pos } : {}), ...(Math.abs(sp.s - 1) >= 0.005 ? { s: +sp.s.toFixed(2) } : {}) });
    } else if (k === 'tag') setPart('tag', Math.abs(sp.s - 1) >= 0.005 ? { s: +sp.s.toFixed(2) } : null);
    else if (k === 'cam') {
      d.camera2 = { ...d.camera2, x: +sp.x.toFixed(4), y: +sp.y.toFixed(4) };
      if (Math.abs(sp.s - 1) >= 0.005) d.camera2.s = +sp.s.toFixed(3); else delete d.camera2.s;
    }
    else if (k[0] === 't') {
      const i = +k.slice(1), l = lines()[i], was = shown.get(i), T = { ...l.tela };
      const x0 = l.tela.pos === 'livre' ? l.tela.x : was?.x, y0 = l.tela.pos === 'livre' ? l.tela.y : was?.y;
      if (Math.abs(sp.x - x0) > 0.002 || Math.abs(sp.y - y0) > 0.002) Object.assign(T, { pos: 'livre', x: +sp.x.toFixed(3), y: +sp.y.toFixed(3) });
      const size = Math.min(thi, Math.max(tlo, Math.round((was?.size || 100) * sp.s / 5) * 5));
      if (size === 100) delete T.tamanho; else T.tamanho = size;
      const turn = turnOf(sp.r || 0);
      if (turn) T.giro = turn; else delete T.giro;
      if (JSON.stringify(T) !== JSON.stringify(l.tela)) { l.tela = T; scriptChanged(); }
    }
    if (before && before !== snap()) { undo.push(before); redo.length = 0; syncUndo(); }
    before = null;
    if (k[0] !== 't') push();
    if (k === 'hud' || k === 'tag' || k === 'cam') load(); else draw();
    renderTool();
  }
  // ---- a linha do tempo ----
  const tlEl = q('#ed-tlscroll'), tlIn = q('#ed-tlin');
  const half = () => tlEl.clientWidth / 2;
  const X = t => half() + t * pps;
  let scrolling = false;  // a rolagem que a página fez (tocar, ir a um instante) não move o cursor de novo
  function seekTo(T, { scroll = true } = {}) {
    const p = plan();
    now = Math.max(0, Math.min(p ? p.end : T, T));
    if (scroll) { scrolling = true; tlEl.scrollLeft = now * pps; requestAnimationFrame(() => { scrolling = false; }); }
    const v = q('.ed-vid');
    if (v && vidReady && !playing && section(now) === 'video') v.currentTime = srcOf(now);
    if (!vidReady && !playing) loadSoon();  // sem a prévia, o quadro vem do servidor
    syncClock();
    cover();
    const key = visibleLines().join(',') + '|' + section(now);
    if (key !== visKey) draw();
    if (!playing) loadSoon();
  }
  function syncClock() {
    const p = plan();
    if (!p) return;
    q('#ed-tc').innerHTML = `<b>${clock(now)}</b> / ${clock(p.end).replace(/,\d$/, '')}`;
    const s = section(now), k = cardAt(now), items = itemsOf();
    q('#ed-where').textContent = s === 'capa' ? 'Capa' : s === 'resumo' ? 'Resumo' : k < 0 ? 'Antes da 1ª carta'
      : `${lacrados ? 'Booster' : 'Carta'} ${k + 1}${items[k]?.name ? ` · ${items[k].name}` : ''}`;
  }
  const packLanes = list => {  // o que se sobrepõe vai para outra linha da mesma camada
    const rows = [];
    for (const it of [...list].sort((a, b) => a.a - b.a)) {
      let k = rows.findIndex(end => end <= it.a + 0.01);
      if (k < 0) { rows.push(0); k = rows.length - 1; }
      rows[k] = it.a + it.d;
      it.row = k;
    }
    return Math.max(1, rows.length);
  };
  const bar = (id, cls, a, dd, inner, { l = false, rr = false, title = '' } = {}) =>
    `<div class="ed-it ${cls}${sel === id ? ' on' : ''}" data-id="${id}" style="left:${X(a).toFixed(1)}px;width:${Math.max(8, dd * pps).toFixed(1)}px"
      ${title ? `title="${esc(title)}"` : ''}>${l ? '<i class="ed-h l" data-h="l"></i>' : ''}${inner}${rr ? '<i class="ed-h r" data-h="r"></i>' : ''}</div>`;
  const laneHead = (key, extra = '') => { const [name, c] = ED_LANES[key]; return `<span class="ed-lname" style="--c:var(${c})"><i></i>${name}${extra}</span>`; };
  function renderTimeline() {
    const p = plan();
    if (!p) return;
    const W = X(p.end) + half(), items = itemsOf();
    let h = `<div class="ed-ruler" style="width:${W}px">`;
    const step = pps >= 40 ? 1 : pps >= 16 ? 2 : pps >= 8 ? 5 : 10;
    for (let s = 0; s <= p.end + 0.001; s += step) {
      const big = Math.round(s / step) % 5 === 0;
      h += `<i class="${big ? 'big' : ''}" style="left:${X(s)}px"></i>${big ? `<span style="left:${X(s)}px">${clock(s).replace(/,\d$/, '')}</span>` : ''}`;
    }
    h += '</div>';
    // o vídeo: a capa, o vídeo enviado, o último quadro parado e o resumo, com um risco em cada carta
    h += `<div class="ed-lane main" style="width:${W}px">${laneHead('video')}`;
    if (p.intro > 0) h += bar('capa', 'capa', 0, p.intro, '<span>Capa</span>', { rr: true });
    let at = p.intro;  // cada trecho do vídeo enviado: o acelerado mais curto, com o 2× ou 4×; o tirado vira a tesoura
    allPieces().forEach((x, k) => {
      if (x.fora) { h += `<button type="button" class="ed-cutmark" data-cut="${k}" style="left:${X(at)}px" aria-label="Devolver o trecho tirado (${fmtT(x.b - x.a)} s)" title="Devolver o trecho tirado (${fmtT(x.b - x.a)} s)">${SCISSORS}</button>`; return; }
      const len = (x.b - x.a) / x.vel;
      h += bar(`seg:${k}`, `vid${x.vel > 1 ? ' fast' : ''}`, at, len, x.vel > 1 ? `<b class="ed-sp">${x.vel}×</b>` : '');
      at += len;
    });
    if (p.summary - p.intro - p.shown > 0.05) h += `<div class="ed-it hold" style="left:${X(p.intro + p.shown)}px;width:${(p.summary - p.intro - p.shown) * pps}px" title="O último quadro, parado até a soma terminar"></div>`;
    if (p.outro > 0) h += bar('resumo', 'capa', p.summary, p.outro, '<span>Resumo</span>', { rr: true });
    const lost = allPieces().filter(x => x.fora);
    p.cards.forEach((t, i) => { const off = lost.some(x => plan0.cards[i] >= x.a && plan0.cards[i] < x.b);
      h += `<span class="ed-tick${off ? ' lost' : ''}" style="left:${X(t)}px;--rc:${items[i]?.color || '#E8EBF5'}" ${off ? 'title="Num trecho tirado: a etiqueta aparece na emenda"' : ''}><b>${i + 1}</b></span>`; });
    h += '</div>';
    if (data?.camera && d.camera2) h += `<div class="ed-lane thin" style="width:${W}px">${laneHead('cam')}${bar('cam', `cam${d.camera2.hidden ? ' off' : ''}`,
      p.intro, p.summary - p.intro, `<span>${d.camera2.hidden ? 'Fora do vídeo' : d.camera2.mode === 'dividir' ? 'Tela dividida' : 'No canto'}</span>`)}</div>`;
    if (has('painel')) h += `<div class="ed-lane thin" style="width:${W}px">${laneHead('painel')}${bar('painel', 'painel', p.intro, p.summary - p.intro, '<span>Painel do total</span>')}</div>`;
    if (has('etiqueta')) h += `<div class="ed-lane thin" style="width:${W}px">${laneHead('tag')}${p.cards.map((t, i) => bar(`tag:${i}`, 'tag', t,
      Math.max(0.4, (p.cards[i + 1] ?? p.summary) - t - 0.05), `<span>${i + 1}</span>`, { title: items[i]?.name })).join('')}</div>`;
    const logos = [has('logo') && 'O seu logo', has('brand') && 'Logo do cardline'].filter(Boolean);
    if (logos.length) h += `<div class="ed-lane thin" style="width:${W}px">${laneHead('logo')}${bar('logo', 'logo', 0, p.end, `<span>${logos.join(' · ')}</span>`)}</div>`;
    // as falas: o texto na tela numa camada, a voz na outra (a mesma fala nas duas anda junto)
    const tx = onScreen().map(i => ({ i, a: lineT(lines()[i]), d: screenDur(lines()[i]) }));
    const vx = lines().map((l, i) => ({ l, i })).filter(({ l }) => lineWho(l) !== 'ninguem')
      .map(({ l, i }) => ({ i, a: lineT(l), d: sayDur(l, recs), wait: lineWho(l) === 'voce' && !l.gravacao }));
    const tRows = packLanes(tx), vRows = packLanes(vx);
    for (let k = 0; k < (tx.length ? tRows : 0); k++) h += `<div class="ed-lane" style="width:${W}px">${k ? '' : laneHead('text')}${tx.filter(x => x.row === k).map(x =>
      bar(`text:${x.i}`, 'text', x.a, x.d, `<span>${esc(lines()[x.i].texto)}</span>`, { rr: true })).join('')}</div>`;
    for (let k = 0; k < (vx.length ? vRows : 0); k++) h += `<div class="ed-lane" style="width:${W}px">${k ? '' : laneHead('voice')}${vx.filter(x => x.row === k).map(x =>
      bar(`voice:${x.i}`, `voice${x.wait ? ' wait' : ''}`, x.a, x.d, `<span>${x.wait ? 'Grave a sua voz' : lines()[x.i].gravacao ? 'Sua voz' : esc(lines()[x.i].texto || 'Narrador')}</span>`)).join('')}</div>`;
    // as camadas sem nada não aparecem: o "Adicionar" põe uma (a música vai do começo ao fim)
    if (d.music) h += `<div class="ed-lane" style="width:${W}px">${laneHead('music')}${bar('music', 'music', 0, p.end, `<span>♪ ${esc(musicName(d.music))} · ${d.music_volume}%</span>`)}</div>`;
    if (plan0.sounds || p.celebration != null) {
      h += `<div class="ed-lane thin" style="width:${W}px">${laneHead('fx')}`;
      if (plan0.sounds) p.cards.forEach(t => { h += `<span class="ed-dot" data-id="fx" style="left:${X(t)}px" title="O som da etiqueta"></span>`; });
      if (p.celebration != null) h += bar('fx', 'fx', p.celebration, 2.4, '<span>Aplausos</span>', { title: 'Os aplausos quando a soma passa do valor pago' });
      h += '</div>';
    }
    h += `<div class="ed-pad"></div><i class="ed-snap" id="ed-snap"></i>`;
    tlIn.style.width = `${W}px`;
    tlIn.innerHTML = h;
    const pad = tlIn.querySelector('.ed-pad');  // a linha do tempo tem a altura das camadas (até o limite do CSS): o resto é do quadro
    if (pad && tlEl.clientWidth) q('#ed-tl').style.setProperty('--tlh', `${pad.offsetTop + 14}px`);
  }
  // tocar abre os controles da barra (o que ela mostra); segurar (no toque) pega a barra: a fala anda com o dedo, e a barra pega
  // fica com as alças, que esticam a capa, o resumo e o texto. No mouse, arrastar move direto
  const kindOf = id => id.split(':')[0];
  const lineOf = id => lines()[+id.split(':')[1]];
  const movable = id => ['text', 'voice'].includes(kindOf(id));
  let press = null, drag = null;
  function snapTo(T, self) {
    const p = plan(), pts = [now, p.intro, p.summary, ...p.cards];
    lines().forEach((l, i) => { if (`${i}` !== self) { pts.push(lineT(l)); if (l.tela) pts.push(lineT(l) + screenDur(l)); } });
    let best = null, gap = 8 / pps;
    for (const x of pts) { const g = Math.abs(x - T); if (g < gap) { gap = g; best = x; } }
    const el = q('#ed-snap');
    if (best == null) { el.classList.remove('on'); delete el.dataset.t; return T; }
    if (el.dataset.t !== String(best)) navigator.vibrate?.(8);
    el.dataset.t = best; el.style.left = `${X(best)}px`; el.classList.add('on');
    return best;
  }
  tlEl.addEventListener('pointerdown', () => { if (playing) stopPlay(); }, true);  // mexer na linha do tempo pausa a prévia
  tlIn.addEventListener('pointerdown', ev => {
    if (ev.button > 0) return;
    const cut = ev.target.closest('[data-cut]');
    if (cut) { changePiece(+cut.dataset.cut, { fora: false }); flash('O trecho voltou.'); return; }
    const it = ev.target.closest('[data-id]');
    press = { id: it?.dataset.id || null, x: ev.clientX, pid: ev.pointerId, moved: false };
    if (!it) return;
    const id = it.dataset.id, h = ev.target.dataset.h;
    if (h && sel === id) { startDrag(h); return; }
    if (ev.pointerType !== 'mouse') press.timer = setTimeout(() => { if (press && !press.moved) grab(id); }, 320);
  });
  function grab(id) {  // segurou: a barra fica pega, com as alças; a fala já anda com o dedo
    navigator.vibrate?.(12);
    press.grabbed = true;
    if (movable(id)) { startDrag('move'); return; }
    sel = id;
    if (wideMq.matches) choose(id); else renderTimeline();
    flash(resizable(id) ? 'Puxe a alça branca para mudar quanto dura.' : 'Toque para ver os controles.');
  }
  const resizable = id => ['capa', 'resumo'].includes(id) || (kindOf(id) === 'text');
  function startDrag(mode) {
    const id = press.id, p = plan();
    before = snap();
    const l = movable(id) ? lineOf(id) : null;
    drag = { id, mode, x: press.x, l, a: l ? lineT(l) : id === 'resumo' ? p.summary : 0, d: id === 'capa' ? p.intro : id === 'resumo' ? p.outro : l ? screenDur(l) : 0 };
    choose(id);
    try { tlIn.setPointerCapture(press.pid); } catch { /* o dedo já saiu */ }
  }
  tlEl.addEventListener('touchmove', ev => { if (drag) ev.preventDefault(); }, { passive: false });
  tlIn.addEventListener('pointermove', ev => {
    if (!press) return;
    if (!drag) {
      if (Math.abs(ev.clientX - press.x) > 5) { press.moved = true; clearTimeout(press.timer); if (ev.pointerType === 'mouse' && press.id && movable(press.id)) startDrag('move'); }
      if (!drag) return;
    }
    const dt = (ev.clientX - drag.x) / pps, p = plan(), self = drag.l ? drag.id.split(':')[1] : null;
    if (drag.mode === 'move') setLineT(drag.l, snapTo(Math.max(0, drag.a + dt), self));
    else if (drag.id === 'capa') setTime('intro', Math.min(8, Math.max(1.5, snapTo(drag.d + dt, null))));
    else if (drag.id === 'resumo') setTime('outro', Math.min(8, Math.max(2, snapTo(drag.a + drag.d + dt, null) - p.summary)));
    else if (drag.l?.tela) drag.l.tela = { ...drag.l.tela, dura: Math.round(Math.min(dhi, Math.max(dlo, snapTo(drag.a + drag.d + dt, self) - drag.a)) * 10) / 10 };
    renderTimeline();
    tlIn.querySelector(`[data-id="${CSS.escape(drag.id)}"]`)?.classList.add('drag');
    syncClock();
  });
  function endPress() {
    if (press) clearTimeout(press.timer);
    if (drag) {
      const { id, l } = drag;
      drag = null;
      q('#ed-snap')?.classList.remove('on');
      if (before && before !== snap()) { undo.push(before); redo.length = 0; syncUndo(); }
      before = null;
      if (l) scriptChanged(); else push();
      renderTimeline(); renderTool(); draw();
      if (id === 'capa' || id === 'resumo') syncClock();
    } else if (press && !press.moved && !press.grabbed) {
      const id = press.id;
      if (id) { choose(id, true); goItem(id); }  // tocar: os controles do que a barra mostra
      else if (sel) { if (wideMq.matches) choose(null); else { sel = null; renderTimeline(); } }  // tocar no vazio solta a barra
    }
    press = null;
  }
  tlIn.addEventListener('pointerup', endPress);
  tlIn.addEventListener('pointercancel', () => { if (press) clearTimeout(press.timer); if (!drag) press = null; else endPress(); });
  function choose(id, open = false) {  // a barra escolhida: os controles dela no painel de baixo (`open`: no celular, abre)
    sel = id;
    if (open) openSheet();
    if (!id) { renderTimeline(); showTool(STUDIO_BAR.has(tool) ? tool : 'estilo'); return; }
    const k = kindOf(id);
    if (k === 'text' || k === 'voice') { curLine = +id.split(':')[1]; showTool('fala'); }
    else showTool({ capa: 'capa', resumo: 'resumo', seg: 'video', cam: 'camera', painel: 'painel', tag: 'etiqueta', logo: 'logos', music: 'som', fx: 'som' }[k]);
    renderTimeline();
  }
  function goItem(id) {  // tocar leva o cursor ao começo da barra (a etiqueta, à carta)
    const k = kindOf(id), p = plan();
    if (k === 'text' || k === 'voice') { const l = lineOf(id); if (l && (now < lineT(l) || now > lineT(l) + screenDur(l))) seekTo(lineT(l) + 0.3); }
    else if (k === 'tag') seekTo(p.cards[+id.split(':')[1]] + 0.6);
    else if (k === 'capa') seekTo(Math.min(p.intro - 0.1, 1));
    else if (k === 'resumo') seekTo(p.summary + 0.5);
    else if (k === 'seg') { const x = allPieces()[+id.split(':')[1]]; if (x && (srcOf(now) < x.a || srcOf(now) >= x.b)) seekTo(p.intro + outOf(x.a) + 0.05); }
  }
  tlEl.addEventListener('scroll', () => { if (!scrolling && !playing && !revealing && !sheetOn) seekTo(tlEl.scrollLeft / pps, { scroll: false }); }, { passive: true });
  const zoom = k => { const T = now; pps = Math.max(4, Math.min(120, pps * k)); renderTimeline(); seekTo(T); };
  q('#ed-zin').onclick = () => zoom(1.5);
  q('#ed-zout').onclick = () => zoom(1 / 1.5);
  tlEl.addEventListener('wheel', ev => { if (ev.ctrlKey) { ev.preventDefault(); zoom(ev.deltaY < 0 ? 1.15 : 1 / 1.15); } }, { passive: false });
  let pinch = null;  // a pinça na linha do tempo aproxima e afasta
  tlEl.addEventListener('touchstart', ev => { if (ev.touches.length === 2) pinch = { d: Math.abs(ev.touches[0].clientX - ev.touches[1].clientX) || 1, p: pps }; }, { passive: true });
  tlEl.addEventListener('touchmove', ev => {
    if (!pinch || ev.touches.length !== 2) return;
    ev.preventDefault();
    const T = now;
    pps = Math.max(4, Math.min(120, pinch.p * Math.abs(ev.touches[0].clientX - ev.touches[1].clientX) / pinch.d));
    renderTimeline(); seekTo(T);
  }, { passive: false });
  tlEl.addEventListener('touchend', () => { pinch = null; }, { passive: true });
  tlEl.addEventListener('keydown', ev => {  // no teclado: as setas andam, o espaço toca
    if (ev.key === ' ') { ev.preventDefault(); togglePlay(); return; }
    const k = { ArrowLeft: -1, ArrowRight: 1 }[ev.key];
    if (k) { ev.preventDefault(); seekTo(now + k * (ev.shiftKey ? 1 : 1 / 30)); }
  });
  // ---- tocar a prévia: a cópia leve do vídeo, os textos por cima e a música; o painel e a etiqueta atualizam de tempos em tempos ----
  let raf = 0, lastTick = 0, music = null;
  function togglePlay() { if (playing) stopPlay(); else startPlay(); }
  function startPlay() {
    const p = plan();
    if (!p) return;
    if (now >= p.end - 0.05) seekTo(0);
    playing = true;
    q('#ed-play').innerHTML = ICON('<path d="M7 5h4v14H7zM13 5h4v14h-4z" fill="currentColor" stroke="none"/>');
    q('#ed-play').setAttribute('aria-label', 'Pausar a prévia');
    if (stage) { quiet = true; stage.select(null); quiet = false; }
    const v = q('.ed-vid');
    if (v && vidReady) { v.muted = !!d.mute; if (section(now) === 'video') { v.currentTime = srcOf(now); v.play().catch(() => {}); } }
    const url = d.music && musicUrl(d.music);
    if (url) {
      music = new Audio(url);
      music.volume = Math.min(1, (d.music_volume || 50) / 100 * 0.6);
      music.addEventListener('loadedmetadata', () => { if (music) music.currentTime = now % (music.duration || 1e9); }, { once: true });
      music.play().catch(() => {});
    }
    lastTick = performance.now();
    raf = requestAnimationFrame(tick);
  }
  function stopPlay() {
    playing = false;
    cancelAnimationFrame(raf);
    const v = q('.ed-vid');
    if (v) { v.pause(); v.playbackRate = 1; }
    if (music) { music.pause(); music = null; }
    q('#ed-play').innerHTML = ICON('<path d="M8 5v14l11-7z" fill="currentColor" stroke="none"/>');
    q('#ed-play').setAttribute('aria-label', 'Tocar a prévia');
    seekTo(now);
  }
  function tick(ts) {
    const dt = Math.min(0.25, (ts - lastTick) / 1000), p = plan(), v = q('.ed-vid');
    lastTick = ts;
    const was = section(now);
    if (was === 'video' && v && vidReady && !v.paused) {
      const x = allPieces().find(x => v.currentTime >= x.a && v.currentTime < x.b);
      if (x?.fora) v.currentTime = x.b;  // o trecho tirado: pula
      else if (x) { if (v.playbackRate !== x.vel) v.playbackRate = x.vel; v.muted = !!d.mute || x.vel === 4; }
      if (v.currentTime < p.duration - 0.06) now = p.intro + outOf(v.currentTime); else now += dt;
    } else now += dt;
    if (now >= p.end) { now = p.end; stopPlay(); return; }
    const s = section(now);
    if (s !== was && v && vidReady) {
      if (s === 'video') { v.currentTime = srcOf(now); v.play().catch(() => {}); } else v.pause();
    }
    scrolling = true; tlEl.scrollLeft = now * pps; scrolling = false;
    syncClock(); cover();
    const key = visibleLines().join(',') + '|' + s;
    if (key !== visKey) draw();
    if (s === 'video' && !partsBusy && ts - lastParts > 700) load(true);  // o total e a etiqueta, sem o quadro
    raf = requestAnimationFrame(tick);
  }
  q('#ed-play').onclick = togglePlay;
  q('#ed-split').onclick = () => { if (playing) stopPlay(); split(); };
  // ---- os controles: no celular, abrem embaixo no lugar da linha do tempo e das ferramentas (o ✓ volta); no computador, ao lado ----
  function openSheet() {
    if (sheetOn) return;
    sheetOn = true;
    q('#ed').classList.add('sheet');
    if (stage) requestAnimationFrame(() => stage.place());  // o quadro encolheu
  }
  let revealing = false;  // a linha do tempo volta à tela: a rolagem que o navegador acerta sozinho não move o cursor
  function closeSheet() {
    const T = now;
    sheetOn = false;
    revealing = true;
    q('#ed').classList.remove('sheet');
    if (tool === 'estilo') flushColors();
    if (!wideMq.matches) q('#ed-tools').querySelectorAll('[data-tool]').forEach(b => b.setAttribute('aria-pressed', 'false'));
    const wasLine = tool === 'fala';
    sel = null;
    requestAnimationFrame(() => {
      if (stage) stage.place();
      renderTimeline(); seekTo(T);
      if (wasLine && !playing) draw();
      requestAnimationFrame(() => { revealing = false; });
    });
  }
  // ---- girar o vídeo (o celular deitado em cima da mesa grava sem o giro: as cartas saem de lado) ----
  const TURN_NAME = { 0: 'Sem giro', 90: '↻ 90°', 180: '180°', 270: '↺ 90°' };
  function syncHint() {
    const b = q('#ed-hint');
    b.hidden = !turnHint || (d.turn || 0) === turnHint;
    b.textContent = '↻ As cartas estão deitadas: pôr o vídeo em pé';
  }
  function setTurn(k) {
    if ((d.turn || 0) === k) return;
    remember();
    d.turn = k || 0;
    afterTurn();
    flash(k ? `Vídeo girado ${k === 270 ? '90° para a esquerda' : k === 90 ? '90° para a direita' : '180°'}. As cartas e as etiquetas giram junto.` : 'O vídeo voltou ao giro original.');
  }
  function afterTurn() {  // o quadro muda de forma: as peças e os textos vêm de novo do servidor, já com o giro guardado
    texts.clear(); shown.clear();
    push(true);
    syncHint(); renderTool();
    Promise.resolve(runPending.get(r.id)?.chain).then(() => load());
  }
  // ---- as ferramentas ----
  let tool = firstTool === 'textos' ? 'fala' : firstTool;
  function showTool(t) {
    if (tool === 'estilo' && t !== 'estilo') flushColors();  // a cor mexida agora vale antes de a ferramenta sair da tela
    tool = t;
    q('#ed-tools').querySelectorAll('[data-tool]').forEach(b => b.setAttribute('aria-pressed', b.dataset.tool === t));
    if (STUDIO_BAR.has(t) && sel) { sel = null; renderTimeline(); }
    renderTool();
    if (t === 'fala' && !playing) draw();
  }
  const range = (k, label, lo, hi, val, unit, step = 1) => `<label class="capsize"><span>${label}</span><input type="range" data-ctl="${k}" min="${lo}"
    max="${hi}" step="${step}" value="${val}" aria-label="${label}"><output>${String(val).replace('.', ',')}${unit}</output></label>`;
  const UNIT = { turn: '°', tturn: '°', intro: ' s', outro: ' s', tdur: ' s' };
  const head = (title, action = '') => `<div class="ed-head"><h3>${title}</h3>${action ? `<span class="ed-hacts">${action}</span>` : ''}</div>`;
  const outBtn = (k, label = 'Tirar do vídeo') => `<button type="button" class="linkbtn danger" data-out="${k}">${label}</button>`;
  function renderTool() {
    const box = q('#ed-insp'), L = d.layout || {}, p = plan();
    box.dataset.tool = tool;
    if (tool === 'estilo') {
      if (!box.querySelector('#ed-colors')) {
        box.innerHTML = `<div class="kv formrows">${setRow('Moeda', `<span class="seg" role="group" aria-label="Moeda do vídeo" id="ed-cur">${['USD', 'BRL']
            .filter(c => c in S.meta.rates).map(c => `<button type="button" data-cur="${c}" aria-pressed="${c === d.currency}">${sym(c)}</button>`).join('')}</span>`)}
          ${r.kind === 'abertura' ? formSwitch('ed-lists', 'Evolução das listas no vídeo', d.list_progress) : ''}</div>
          <div class="colorsui" id="ed-colors"></div>
          <button type="button" class="linkbtn" data-reset="estilo">Voltar às cores padrão</button><div id="ed-tpls"></div>`;
        setColors(q('#ed-colors'), d.colors);
      }
      renderTemplates();
      return;
    }
    if (tool === 'capa') {
      box.innerHTML = `${head('Capa', `${p && d.timeline?.intro != null ? '<button type="button" class="linkbtn" data-reset="intro">Duração padrão</button>' : ''}${outBtn('capa')}`)}
        ${p ? range('intro', 'Dura', 1.5, 8, p.intro, ' s', 0.5) : ''}
        ${r.kind === 'abertura' ? `<div class="kv formrows">${formSwitch('ed-top', 'As 3 cartas mais valiosas na capa', d.top_cards)}</div>` : ''}
        ${setNote('O booster e o valor pago, antes do vídeo. Estique a ponta da barra Capa, na linha do tempo, para ela durar mais: o vídeo e tudo o que está nele andam junto.')}`;
      return;
    }
    if (tool === 'resumo') {
      box.innerHTML = `${head('Resumo', `${p && d.timeline?.outro != null ? '<button type="button" class="linkbtn" data-reset="outro">Duração padrão</button>' : ''}${outBtn('resumo')}`)}
        ${p ? range('outro', 'Dura', 2, 8, p.outro, ' s', 0.5) : ''}
        ${setNote('As cartas mais caras, o total e o valor pago, no fim. Antes dele, o último quadro fica parado até a soma terminar.')}`;
      return;
    }
    if (tool === 'video') {
      const k = sel?.startsWith('seg:') ? +sel.slice(4) : null, x = k != null ? allPieces()[k] : null, what = lacrados ? 'booster' : 'carta';
      const inside = x && plan0 ? plan0.cards.filter(t => t >= x.a && t < x.b).length : 0;
      box.innerHTML = `${head(x ? `Trecho de ${clock(x.a)} a ${clock(x.b)} <span class="muted">· do vídeo enviado</span>` : 'O vídeo enviado',
          '<button type="button" class="linkbtn" data-fx="split">Dividir no cursor</button>')}
        ${x ? `<div class="lrow"><span class="lk">Velocidade</span><div class="seg lwho" role="group" aria-label="Velocidade do trecho">${[1, 2, 4].map(v =>
            `<button type="button" data-vel="${v}" aria-pressed="${x.vel === v}">${v}×</button>`).join('')}</div></div>
          <div><button type="button" class="linkbtn danger" data-fx="cut">Tirar este trecho</button></div>` : ''}
        ${x ? '' : `<div class="lrow"><span class="lk">Girar</span><div class="seg lwho" role="group" aria-label="Girar o vídeo">${[0, 90, 180, 270].map(k =>
            `<button type="button" data-turn="${k}" aria-pressed="${(d.turn || 0) === k}">${TURN_NAME[k]}</button>`).join('')}</div></div>
          ${turnHint && (d.turn || 0) !== turnHint ? `<p class="ed-tip">As cartas aparecem deitadas neste vídeo (o celular gravou deitado). <button type="button" class="linkbtn" data-turn="${turnHint}">Girar ${TURN_NAME[turnHint]}</button></p>` : ''}`}
        <div class="kv formrows">${formSwitch('ed-sound', 'Som original', !d.mute)}</div>
        ${setNote(x ? `${inside ? `${inside} ${inside === 1 ? what : `${what}s`} neste trecho. ` : `Nenhum${lacrados ? ' booster' : 'a carta'} neste trecho. `}${
            x.vel === 2 ? 'Em 2×, o som original acelera sem mudar o tom. ' : x.vel === 4 ? 'Em 4×, o som original fica mudo. ' : ''}Tirar ou acelerar não muda as ${what}s lidas nem o total: a ${what} de um trecho tirado aparece na emenda, e o risco dela fica vermelho.`
          : `${p ? `${fmtT(p.duration)} s, com ${p.cards.length} ${what}s: cada risco numerado é um${lacrados ? '' : 'a'}, na cor da raridade. ` : ''}Toque num trecho do vídeo na linha do tempo, ou use a tesoura para dividir no cursor, e acelere (2× ou 4×) ou tire o pedaço. Girar vira o vídeo inteiro, com as etiquetas no lugar.`)}`;
      return;
    }
    if (tool === 'painel') {
      const hud = L.hud || {};
      box.innerHTML = `${head('Painel do total', `<button type="button" class="linkbtn" data-reset="hud">Voltar ao padrão</button>${outBtn('painel')}`)}
        <div class="seg" role="group" aria-label="Onde fica o painel do total" id="ed-hudpos">${[['alto', 'No alto'], ['baixo', 'Embaixo']].map(([k, l]) =>
        `<button type="button" data-pos="${k}" aria-pressed="${(hud.pos || 'alto') === k}">${l}</button>`).join('')}</div>
        ${range('hud', 'Tamanho', Math.round(sizes.hud[0] * 100), Math.round(sizes.hud[1] * 100), Math.round((hud.s || 1) * 100), '%', 5)}
        ${setNote('Arraste o painel no quadro para cima ou para baixo: ele encaixa no alto ou embaixo. Embaixo, a etiqueta que não cabe abaixo da carta vai para cima dela.')}`;
      return;
    }
    if (tool === 'camera') {
      const c = d.camera2 || {}, C = data?.camera, mode = c.hidden ? 'fora' : c.mode || 'canto';
      box.innerHTML = `${head('Câmera frontal', mode === 'canto' && (c.x != null || c.s) ? '<button type="button" class="linkbtn" data-cam="reset">Voltar ao canto</button>' : '')}
        <div class="seg" role="group" aria-label="Onde a câmera frontal fica" id="ed-cammode">${[['canto', 'No canto'], ['dividir', 'Tela dividida'], ['fora', 'Fora do vídeo']].map(([k, l]) =>
          `<button type="button" data-cam="${k}" aria-pressed="${mode === k}">${l}</button>`).join('')}</div>
        ${mode === 'canto' && C ? range('cam', 'Tamanho', Math.round(C.sizes[0] * 100), Math.round(C.sizes[1] * 100), Math.round((c.s || 1) * 100), '%', 5) : ''}
        ${setNote(mode === 'canto' ? 'Arraste a câmera no quadro para outro lugar, ou faça a pinça para mudar o tamanho.'
          : mode === 'dividir' ? `O meio do vídeo fica ${C?.side === 'h' ? 'à esquerda' : 'em cima'} e a câmera frontal ${C?.side === 'h' ? 'à direita' : 'embaixo'}. As etiquetas acompanham as cartas na metade do vídeo.`
          : 'O vídeo sai sem a câmera frontal. A gravação fica guardada: escolha No canto ou Tela dividida para ela voltar.')}`;
      return;
    }
    if (tool === 'etiqueta') {
      box.innerHTML = `${head(lacrados ? 'Etiquetas dos boosters' : 'Etiquetas das cartas', `<button type="button" class="linkbtn" data-reset="tag">Voltar ao padrão</button>${outBtn('etiqueta')}`)}
        ${range('tag', 'Tamanho', Math.round(sizes.tag[0] * 100), Math.round(sizes.tag[1] * 100), Math.round((L.tag?.s || 1) * 100), '%', 5)}
        ${setNote(lacrados ? 'A etiqueta acompanha cada booster: aqui muda o tamanho de todas.' : 'A etiqueta acompanha cada carta: aqui muda o tamanho de todas. As cores ficam em Estilo.')}`;
      return;
    }
    if (tool === 'fala') { box.innerHTML = linePanel(); return; }
    if (tool === 'roteiro') { box.innerHTML = scriptPanel(); return; }
    if (tool === 'som') { soundPanel(box); return; }
    // logos: quais aparecem e, do escolhido, o lugar, o tamanho, o giro e a transparência (HIG Sliders: o número à vista)
    const keys = Object.keys(spots);
    if (!keys.includes(pick)) pick = keys[0] || null;
    const x = spots[pick], n = x && ctlVals(x.spot);
    box.innerHTML = `<div class="kv formrows"><div><span class="k vlogo">${logoPick ? `<img src="/logos/${esc(logoPick)}" alt="">` : ''}<label for="ed-logo">O seu logo</label></span>
        <span class="v"><input type="checkbox" role="switch" class="switch" id="ed-logo" ${d.logo ? 'checked' : ''} ${logoPick ? '' : 'disabled'}></span></div>
      ${formSwitch('ed-brand', 'Logo do cardline', d.brand || !canDropBrand(), !canDropBrand())}</div>
      <p class="kvnote">${canDropBrand() ? '' : 'No plano grátis o logo do cardline fica sempre: dá para mudar o lugar, encolher até 70% e deixar até 60% transparente. '}
        <button type="button" class="linkbtn" id="ed-logo-change">${logoPick ? 'Trocar o seu logo' : 'Escolher um logo'}</button>
        ${logoDef && logoPick !== logoDef ? '<button type="button" class="linkbtn" id="ed-logo-default">Usar o padrão</button>' : ''}</p>
      ${x ? `${keys.length > 1 ? `<div class="seg" role="group" aria-label="Qual logo" id="ed-logopick">${keys.map(k =>
        `<button type="button" data-pick="${k}" aria-pressed="${k === pick}">${k === 'logo' ? 'O seu' : 'O do cardline'}</button>`).join('')}</div>` : ''}
        ${range('size', 'Tamanho', Math.round(lim[pick][0] * 100), Math.round(lim[pick][1] * 100), n.size, '%')}
        ${range('turn', 'Giro', -180, 180, n.turn, '°')}${range('fade', 'Transparência', 0, Math.round((1 - lim[pick][2]) * 100), n.fade, '%')}
        <button type="button" class="linkbtn" data-reset="${pick}">Voltar ao canto</button>` : ''}`;
  }
  // ---- os modelos: o estilo deste vídeo guardado com um nome, para usar de novo (sem os cortes e os textos, que são deste vídeo) ----
  let tplNaming = false;
  function renderTemplates() {
    const box = q('#ed-tpls');
    if (!box) return;
    const tpls = S.me?.prefs?.templates || [], lim = S.quota?.templates;
    box.innerHTML = `<div class="kvhead"><b>Modelos</b></div>
      ${tpls.length ? `<div class="kv formrows">${tpls.map(t => setRow(esc(t.name), `<button type="button" class="linkbtn" data-tpl-use="${esc(t.id)}">Usar</button>
        <button type="button" class="linkbtn danger" data-tpl-del="${esc(t.id)}">Apagar</button>`)).join('')}</div>` : ''}
      ${tplNaming ? `<div class="ed-tplname"><input id="ed-tplname" maxlength="40" placeholder="Nome (ex.: Lorcana com narração)" aria-label="Nome do modelo">
          <button type="button" class="btn ghost small" data-tpl="save">Guardar</button><button type="button" class="linkbtn" data-tpl="cancel">Cancelar</button></div>`
        : '<button type="button" class="linkbtn" data-tpl="new">Guardar este estilo como modelo</button>'}
      ${setNote(`O modelo guarda as cores, o lugar das peças, a capa e o resumo, o som e o roteiro. Os cortes e os textos ficam só neste vídeo.${
        lim != null ? ` O seu plano guarda ${lim} modelos.` : ''} Na nova pipeline, escolha o modelo em “Estilo do vídeo”.`)}`;
    if (tplNaming) q('#ed-tplname')?.focus();
  }
  const styleOf = () => ({ currency: d.currency, colors: d.colors, layout: d.layout, top_cards: d.top_cards, list_progress: d.list_progress,
    timeline: d.timeline ? { intro: d.timeline.intro, outro: d.timeline.outro } : null, logo: !!d.logo, logo_name: d.logo || null,
    brand: d.brand, mute: d.mute, music: d.music || null, music_volume: d.music_volume, narration: scripted, narration_mode: narrMode });
  function useTemplate(t) {  // aplica o estilo do modelo a este vídeo (os cortes e os textos ficam)
    const st = t.style || {};
    remember();
    d.colors = st.colors || null; d.layout = st.layout || null;
    const segs = d.timeline?.segments, tl = { ...(st.timeline || {}), ...(segs ? { segments: segs } : {}) };
    d.timeline = Object.keys(tl).length ? tl : null;
    d.top_cards = !!st.top_cards; d.list_progress = !!st.list_progress; d.mute = !!st.mute;
    d.brand = st.brand !== false || !canDropBrand();
    if (st.logo && (st.logo_name || logoPick)) { logoPick = st.logo_name || logoPick; d.logo = logoPick; } else d.logo = '';
    d.music = st.music && musicUrl(st.music) ? st.music : ''; d.music_volume = st.music_volume || S.meta.music?.volume || 50;
    if (st.currency) d.currency = st.currency;
    q('#ed-insp').innerHTML = '';
    renderTool(); renderTimeline(); push(); load();
    flash(`Modelo “${t.name}” aplicado.`);
  }
  function anchorName(T) {  // onde a fala está: na capa, numa carta ou no resumo
    const s = section(T), k = cardAt(T), items = itemsOf();
    return s === 'capa' ? 'na capa' : s === 'resumo' ? 'no resumo' : k < 0 ? 'antes da 1ª carta'
      : `na ${lacrados ? 'booster' : 'carta'} ${k + 1}${items[k]?.name ? `, ${esc(items[k].name)}` : ''}`;
  }
  // a fala tem duas camadas: o texto na tela e a voz (o narrador ou a sua gravação). Cada barra abre só os controles dela: o texto
  // não pergunta quem fala, e a voz não mostra o estilo do texto. A fala que tem as duas avisa e leva à outra
  const lineMode = () => sel?.startsWith('voice:') ? 'voice' : sel?.startsWith('text:') ? 'text' : curL()?.tela ? 'text' : 'voice';
  const moveNote = what => setNote(wideMq.matches ? `Arraste a barra na linha do tempo para mudar quando ${what} entra.`
    : `Para mudar quando ${what} entra, volte à linha do tempo (✓) e segure a barra até ela vibrar: ela anda com o dedo.`);
  function linePanel() {
    const l = lines()[curLine];
    if (!l) { tool = 'roteiro'; return scriptPanel(); }
    const T = lineT(l), who = lineWho(l), voiced = who !== 'ninguem', where = `<span class="muted">· ${clock(T)}, ${anchorName(T)}</span>`;
    if (lineMode() === 'text' && l.tela) {
      const st = captionOf(l).estilo, cor = l.tela.cor || cap.default_color[st], pos = l.tela.pos || cap.default_pos[st];
      return `${head(`Texto ${where}`, `<button type="button" class="linkbtn danger" data-fx="${voiced ? 'untext' : 'del'}">${voiced ? 'Tirar da tela' : 'Apagar'}</button>`)}
        <textarea class="ed-text" rows="2" maxlength="${cap.max_chars}" data-tf="texto" aria-label="O texto" placeholder="Escreva o que aparece na tela">${esc(l.texto)}</textarea>
        <div class="kv formrows">${setRow('<label for="ed-tstyle">Estilo</label>', `<select id="ed-tstyle" data-tf="estilo">${Object.entries(cap.styles).map(([k, label]) =>
            `<option value="${k}" ${k === st ? 'selected' : ''}>${esc(label)}</option>`).join('')}</select>`)}
          ${setRow('<label for="ed-tpos">Lugar</label>', `<select id="ed-tpos" data-tf="pos">${cap.positions.filter(k => k !== 'livre' || k === pos).map(k =>
            `<option value="${k}" ${k === pos ? 'selected' : ''}>${CAP_POS[k] || k}</option>`).join('')}</select>`)}</div>
        <div class="cpswatches capcolors" role="group" aria-label="Cor do texto">${cap.palette.map(x =>
          `<button type="button" class="cpswatch" style="--c:${x}" data-tcor="${x}" aria-pressed="${x === cor}" title="${x}" aria-label="Cor ${x}"></button>`).join('')}</div>
        ${range('tsize', 'Tamanho', tlo, thi, sizeOf(l), '%', 5)}${range('tturn', 'Giro', -180, 180, l.tela.giro || 0, '°')}
        ${range('tdur', 'Na tela', dlo, dhi, Math.round(screenDur(l) * 10) / 10, ' s', 0.1)}
        ${l.tela.dura ? '<button type="button" class="linkbtn" data-fx="autodur">Tempo automático</button>' : ''}
        ${voiced ? `<p class="ed-tip">${who === 'voce' ? 'Você também fala neste ponto.' : 'O narrador também fala este texto.'} <button type="button" class="linkbtn" data-fx="tovoice">Ver a voz</button></p>` : ''}
        ${moveNote('o texto')}`;
    }
    const mine = who !== 'voce' ? '' : rec?.i === curLine
      ? `<button type="button" class="recbtn live" data-fx="rec">Parar</button><span class="muted">Gravando…</span>`
      : l.gravacao ? `<button type="button" class="btn ghost small" data-fx="listen">▶ Ouvir</button><button type="button" class="linkbtn" data-fx="rec">Gravar de novo</button>`
      : '<button type="button" class="recbtn" data-fx="rec">Gravar</button><span class="muted">Até 1 minuto.</span>';
    const whoBtn = (k, label) => `<button type="button" data-who="${k}" aria-pressed="${who === k}" ${k === 'narrador' && noVoice && who !== k ? 'disabled' : ''}>${label}</button>`;
    return `${head(`${who === 'voce' ? 'A sua voz' : 'Narrador'} ${where}`, `<button type="button" class="linkbtn danger" data-fx="${l.tela ? 'unvoice' : 'del'}">${l.tela ? 'Tirar a voz' : 'Apagar'}</button>`)}
      <div class="lrow"><span class="lk">Quem fala</span><div class="seg lwho" role="group" aria-label="Quem fala">${whoBtn('narrador', 'Narrador')}${whoBtn('voce', 'Você')}</div></div>
      ${mine ? `<div class="lsub">${mine}</div>` : ''}
      ${who === 'voce' ? '' : `<textarea class="ed-text" rows="2" maxlength="${l.tela ? cap.max_chars : 160}" data-tf="texto" aria-label="O que o narrador diz" placeholder="Escreva o que o narrador diz">${esc(l.texto)}</textarea>`}
      ${l.tela ? `<p class="ed-tip">O texto também aparece na tela. <button type="button" class="linkbtn" data-fx="totext">Ver o texto</button></p>`
        : who === 'narrador' && l.texto.trim() ? '<button type="button" class="linkbtn" data-fx="alsotext">Mostrar também na tela</button>' : ''}
      ${moveNote('a fala')}`;
  }
  // o Adicionar: cada camada que o vídeo pode ter. As do cursor entram onde ele está; as outras valem para o vídeo todo, e a que já
  // está nele abre os controles dela (o "Tirar do vídeo" fica lá)
  const ADD_GROUPS = [
    ['No cursor', [
      ['texto', 'Texto', 'Aparece na tela', ICON('<path d="M5 7V5h14v2M12 5v14M9 19h6"/>')],
      ['fala', 'Narrador', 'A voz do narrador fala', ICON('<rect x="9" y="3.5" width="6" height="11" rx="3"/><path d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v2.5"/>')],
      ['gravar', 'A sua voz', 'Grave pelo microfone', ICON('<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="3.5" fill="currentColor" stroke="none"/>')]]],
    ['No vídeo todo', [
      ['musica', 'Música de fundo', 'Do começo ao fim', ICON('<path d="M9 17.5V6.2l11-2.2v11.3"/><circle cx="6.5" cy="17.5" r="2.5"/><circle cx="17.5" cy="15.3" r="2.5"/>')],
      ['painel', 'Painel do total', 'A soma, no alto ou embaixo', ICON('<rect x="3.5" y="5" width="17" height="7" rx="2.5"/><path d="M7 8.5h5M15 8.5h2"/>')],
      ['etiqueta', 'Etiquetas', lacrados ? 'O valor de cada booster' : 'O preço de cada carta', ICON('<path d="M3.5 12.2V4.5h7.7l9.3 9.3-7.7 7.7z"/><circle cx="8" cy="9" r="1.5"/>')],
      ['logo', 'O seu logo', 'Num canto, o vídeo todo', ICON('<rect x="4" y="4" width="16" height="16" rx="4"/><path d="m7.5 16 3.5-4 2.5 3 1.5-2 2 3"/>')],
      ['brand', 'Logo do cardline', 'No canto de cima', ICON('<path d="m12 3.6 2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z"/>')],
      ['camera', 'Câmera frontal', 'A sua reação', ICON('<circle cx="12" cy="9" r="3.5"/><path d="M5 20a7 7 0 0 1 14 0"/>')]]],
    ['Antes e depois do vídeo', [
      ['capa', 'Capa', 'O booster e o valor pago', ICON('<rect x="5" y="3.5" width="14" height="17" rx="2.5"/><path d="M9 9h6M9 12.5h4"/>')],
      ['resumo', 'Resumo', 'As mais caras e o total', ICON('<path d="M4.5 19.5h15M7 16V11M12 16V6M17 16v-7"/>')]]],
  ];
  function has(k) {  // a camada está no vídeo?
    const p = plan(), L = d.layout || {};
    return { musica: !!d.music, painel: !L.hud?.off, etiqueta: !L.tag?.off, logo: !!d.logo, brand: !!d.brand || !canDropBrand(),
      camera: !!d.camera2 && !d.camera2.hidden, capa: !!p && p.intro > 0, resumo: !!p && p.outro > 0 }[k] ?? false;
  }
  function canAdd(k) {  // a que não dá para pôr neste vídeo some do Adicionar
    if (k === 'fala') return !noVoice;
    if (k === 'camera') return !!data?.camera && !!d.camera2;
    if (k === 'capa') return (plan0?.default_intro || 0) > 0;
    return true;
  }
  function addTile([k, label, sub, ico]) {
    const on = has(k), fixed = k === 'brand' && !canDropBrand();
    const note = k === 'musica' && d.music ? esc(musicName(d.music)) : on ? (fixed ? 'Fica no plano grátis' : 'No vídeo · mudar') : sub;
    return `<button type="button" data-add="${k}" class="${on ? 'on' : ''}">${ico}<span><b>${label}</b><small>${note}</small></span>${on ? '<i class="ed-ok" aria-label="no vídeo"></i>' : ''}</button>`;
  }
  function scriptPanel() {  // o Adicionar, e embaixo o roteiro inteiro: a voz, todas as falas, o automático
    const n = lines().length, modes = Object.entries(nm.modes || { voz: 'Narrador' });
    const groups = ADD_GROUPS.map(([title, list]) => [title, list.filter(([k]) => canAdd(k))]).filter(([, list]) => list.length);
    const top = `${head('Adicionar')}${groups.map(([title, list], gi) => `<p class="ed-sub">${title}${gi ? '' : ` <span class="muted">· ${clock(now)}, ${anchorName(now)}</span>`}</p>
      <div class="ed-addgrid">${list.map(addTile).join('')}</div>`).join('')}`;
    const modeSeg = `<div class="seg" role="group" aria-label="O que o roteiro automático escreve" id="ed-nmode">${modes.map(([k, label]) =>
      `<button type="button" data-nmode="${k}" aria-pressed="${k === (narrMode || 'voz')}" ${noVoice && k !== 'texto' ? 'disabled' : ''}>${esc(label)}</button>`).join('')}</div>`;
    if (!scripted) return `${top}${head('Ou um roteiro pronto')}<p class="ed-empty">O cardline escreve: um narrador de trailer comenta a abertura e textos aparecem nas cartas raras e no desfecho, sem spoiler.</p>
      ${modeSeg}<button type="button" class="btn ghost" data-rt="auto">Escrever o roteiro e gerar o vídeo</button>
      ${noVoice ? setNote(`Para usar o narrador, ${esc(nm.unavailable)}.`) : ''}`;
    const voiced = lines().some(l => lineWho(l) === 'narrador');
    return `${top}${head(`Roteiro <span class="muted">· ${n} ${n === 1 ? 'fala' : 'falas'}</span>`, '<button type="button" class="linkbtn danger" data-rt="off">Tirar tudo</button>')}
      ${voiced ? `<div class="kv formrows">${setRow('<label for="ed-voice">Voz do narrador</label>', `<span class="musicpick"><select id="ed-voice" class="grow">${voiceOptions(narr.voice)}</select>
        <button type="button" class="btn ghost small" data-rt="voice-play" title="Ouvir esta voz" aria-label="Ouvir a amostra da voz">▶</button></span>`)}</div>` : ''}
      <p class="ed-sub">Todas as falas</p><div class="ed-adds">${noVoice ? '' : '<button type="button" class="btn ghost small" data-all="ambos">Narrador e texto</button><button type="button" class="btn ghost small" data-all="voz">Só o narrador</button>'}
        <button type="button" class="btn ghost small" data-all="texto">Só o texto</button></div>
      <details class="ed-more"><summary>Escrever outro roteiro</summary>${modeSeg}<button type="button" class="btn ghost" data-rt="new">Escrever outro e gerar o vídeo</button>
        ${setNote('O roteiro novo toma o lugar destas falas. As suas gravações ficam guardadas.')}</details>`;
  }
  let narrMode = r.narration?.mode || (noVoice ? 'texto' : 'voz');
  function soundPanel(box) {
    const p = plan();
    box.innerHTML = `${head('Som', d.music ? outBtn('musica', 'Tirar a música') : '')}<div class="kv formrows">${formSwitch('ed-sound', 'Som original', !d.mute)}
      ${setRow('<label for="ed-music">Música</label>', `<span class="musicpick"><select id="ed-music" class="grow">${musicOptions(d.music || '')}</select>
        <button type="button" class="btn ghost small" id="ed-music-play" title="Ouvir a música" aria-label="Ouvir a música">▶</button></span>`)}
      <div id="ed-vol-row" ${d.music ? '' : 'hidden'}><span class="k">Volume</span><span class="v">${volumeControl('ed-vol', d.music_volume, false,
        '<button type="button" class="btn ghost small" id="ed-preview" title="Ouvir 10 s do vídeo com a música neste volume">Ouvir</button>')}</span></div></div>
      <p class="kvnote">Sem o som original, ficam os efeitos e as falas. A música fica baixinha do começo ao fim e abaixa quando alguém fala.
        Os efeitos: o som de cada etiqueta${p?.celebration != null ? ' e os aplausos quando a soma passa do valor pago' : ''}.
        <button type="button" class="linkbtn danger" id="ed-music-del" ${/^u[0-9a-f]{12}$/.test(d.music || '') ? '' : 'hidden'}>Apagar esta música</button></p>`;
    q('#ed-music').dataset.prev = d.music || '';
  }
  const ctlVals = v => ({ size: Math.round(v.s * 100), turn: Math.round(v.r || 0), fade: Math.round((1 - v.o) * 100) });
  function ctlSync() {  // durante o gesto, só os números das ferramentas
    const k = pick, sp = stage?.spot(k);
    if (!sp) return;
    const vals = k in spots ? ctlVals(sp) : k[0] === 't' ? { tsize: Math.round((shown.get(+k.slice(1))?.size || 100) * sp.s / 5) * 5, tturn: turnOf(sp.r || 0) }
      : { [k]: Math.round(sp.s * 100) };
    for (const [c, val] of Object.entries(vals)) {
      const i = q(`#ed-insp [data-ctl="${c}"]`);
      if (i) { i.value = val; i.nextElementSibling.textContent = `${val}${UNIT[c] || '%'}`; }
    }
  }
  function addMusic() {  // a música vai do começo ao fim: sem música, entra a primeira da biblioteca, e os controles dela abrem
    if (!d.music) {
      const first = S.meta.music?.library?.[0]?.id;
      if (!first) { flash('Nenhuma música na biblioteca.'); return; }
      remember(); d.music = first; push();
      flash('A música entrou do começo ao fim. Troque a faixa e o volume aqui.');
    }
    sel = 'music'; showTool('som'); renderTimeline(); openSheet();
  }
  function addLayer(k) {  // põe a camada (ou, se ela já está, só abre os controles dela)
    const tools = { painel: 'painel', etiqueta: 'etiqueta', logo: 'logos', brand: 'logos', camera: 'camera', capa: 'capa', resumo: 'resumo' };
    const ids = { painel: 'painel', etiqueta: 'tag:0', logo: 'logo', brand: 'logo', camera: 'cam', capa: 'capa', resumo: 'resumo' };
    if (!has(k)) {
      if (k === 'logo' && !logoPick) { q('#ed-logo-file').value = ''; q('#ed-logo-file').click(); showTool('logos'); return; }
      remember();
      const L = d.layout || {}, on = x => { const v = { ...(L[x] || {}) }; delete v.off; return v; };
      if (k === 'painel') setPart('hud', on('hud'));
      else if (k === 'etiqueta') setPart('tag', on('tag'));
      else if (k === 'logo') d.logo = logoPick;
      else if (k === 'brand') d.brand = true;
      else if (k === 'camera') { setCam({ hidden: null }, true); }
      else if (k === 'capa') setTime('intro', null);
      else if (k === 'resumo') setTime('outro', null);
      push();
      if (k === 'painel' || k === 'etiqueta') load(); else draw();
      flash(`${{ painel: 'O painel do total', etiqueta: 'As etiquetas', logo: 'O seu logo', brand: 'O logo do cardline', camera: 'A câmera frontal', capa: 'A capa', resumo: 'O resumo' }[k]} entrou no vídeo.`);
    }
    sel = has(k) ? ids[k] : null;
    showTool(tools[k]); renderTimeline(); openSheet();
    if (k === 'capa') seekTo(Math.min(plan().intro - 0.1, 1)); else if (k === 'resumo') seekTo(plan().summary + 0.5);
  }
  function takeOut(k) {  // o "Tirar do vídeo" do painel de uma camada; ela volta pelo Adicionar
    remember();
    const L = d.layout || {};
    if (k === 'painel') setPart('hud', { ...(L.hud || {}), off: true });
    else if (k === 'etiqueta') setPart('tag', { ...(L.tag || {}), off: true });
    else if (k === 'capa') setTime('intro', 0);
    else if (k === 'resumo') setTime('outro', 0);
    else if (k === 'musica') d.music = '';
    push();
    sel = null;
    showTool('roteiro'); renderTimeline(); seekTo(Math.min(now, plan().end));
    if (k === 'painel' || k === 'etiqueta') load(); else draw();
    flash(`${{ painel: 'O painel do total saiu', etiqueta: 'As etiquetas saíram', capa: 'A capa saiu', resumo: 'O resumo saiu', musica: 'A música saiu' }[k]} do vídeo. Para pôr de volta, use o Adicionar.`);
  }
  // ---- pôr uma fala no cursor, gravar e ouvir ----
  async function addLine(kind) {
    if (!await ensureScript(kind === 'texto' ? 'texto' : 'ambos')) return;
    remember();
    const l = { t: 0, texto: kind === 'texto' ? 'Seu texto' : '', voz: kind === 'fala', who: kind === 'gravar' ? 'voce' : kind === 'fala' ? 'narrador' : 'ninguem',
                tela: kind === 'texto' ? { estilo: 'destaque' } : null, gravacao: null };
    setLineT(l, now);
    lines().push(l);
    lines().sort((a, b) => a.t - b.t);
    shown.clear();  // os índices das falas mudaram
    curLine = lines().indexOf(l);
    sel = `${kind === 'texto' ? 'text' : 'voice'}:${curLine}`;
    if (kind !== 'gravar') scriptChanged();
    showTool('fala'); openSheet(); renderTimeline(); draw();
    if (kind === 'gravar') recordAt(curLine);
    else q('#ed-insp .ed-text')?.focus();
  }
  let rec = null, listener = null;
  async function recordAt(i) {  // a voz de quem abre: grava pelo microfone (até 1 minuto), envia e põe na fala
    if (rec) { rec.recorder.stop(); return; }
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) { notice('Este navegador não grava', 'Abra o cardline.com.br (com https) num navegador atualizado.'); return; }
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch { notice('Sem acesso ao microfone', 'Libere o microfone para o cardline nas permissões do navegador e tente de novo.'); return; }
    const recorder = new MediaRecorder(stream), chunks = [], started = Date.now(), line = lines()[i];
    rec = { i, recorder };
    recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
    recorder.onstop = async () => {
      stream.getTracks().forEach(t => t.stop());
      clearInterval(rec.timer);
      rec = null;
      const blob = new Blob(chunks, { type: recorder.mimeType || 'audio/webm' });
      try {
        const res = await api(`/api/runs/${r.id}/narration/recording`, { method: 'POST', body: blob, headers: { 'Content-Type': blob.type } });
        Object.assign(line, { gravacao: res.gravacao, voz: true, who: 'voce' });
        recs[res.gravacao] = res.dur;
        scriptChanged();
      } catch (e) { notice('Não deu para guardar a gravação', e.message); }
      renderTool(); renderTimeline();
    };
    recorder.start();
    rec.timer = setInterval(() => {
      const secs = (Date.now() - started) / 1000, b = q('#ed-insp [data-fx="rec"]');
      if (b) b.textContent = `Parar · ${Math.floor(secs)} s`;
      if (secs >= 60 && recorder.state === 'recording') recorder.stop();
    }, 250);
    renderTool();
  }
  function listenAt(i) {
    if (listener) { listener.pause(); listener = null; return; }
    listener = new Audio(`/api/runs/${r.id}/narration/recording/${lines()[i].gravacao}`);
    listener.onended = () => { listener = null; };
    listener.play().catch(() => { listener = null; });
  }
  // ---- os eventos ----
  q('#ed-tools').addEventListener('click', ev => { const b = ev.target.closest('[data-tool]'); if (b) { sel = null; showTool(b.dataset.tool); renderTimeline(); openSheet(); } });
  q('#ed-done').onclick = closeSheet;
  q('#ed-hint').onclick = () => { if (turnHint) setTurn(turnHint); };
  const fingers = new Set();
  q('#ed-stage').addEventListener('pointerdown', ev => { if (playing) stopPlay(); before ??= snap(); holding = true; fingers.add(ev.pointerId); }, true);
  const release = ev => {  // os dedos saíram do quadro (o gesto já foi entregue ao `done`): o desenho que chegou no meio entra agora
    fingers.delete(ev.pointerId);
    if (!holding || fingers.size) return;
    holding = false;
    before = null;
    if (later) { later = false; draw(); }
  };
  q('#ed').addEventListener('pointerup', release);
  q('#ed').addEventListener('pointercancel', release);
  q('#ed-stage').addEventListener('keydown', () => { before ??= snap(); }, true);
  q('#ed-stage').addEventListener('wheel', () => { before ??= snap(); }, { capture: true, passive: true });
  const insp = q('#ed-insp');
  const curL = () => lines()[curLine];
  insp.addEventListener('click', async ev => {
    if (ev.target.closest('#ed-colors')) { colorsChanged(); return; }  // as combinações e as amostras são toques
    const b = ev.target.closest('button');
    if (!b) return;
    if (b.dataset.cur) {
      if (b.dataset.cur === d.currency) return;
      remember(); d.currency = b.dataset.cur;
      b.parentElement.querySelectorAll('[data-cur]').forEach(x => x.setAttribute('aria-pressed', x === b));
      push(); load();
    } else if (b.dataset.pos) {
      remember();
      setPart('hud', { ...(b.dataset.pos === 'baixo' ? { pos: 'baixo' } : {}), ...(d.layout?.hud?.s ? { s: d.layout.hud.s } : {}) });
      renderTool(); push(); load();
    } else if (b.dataset.pick) { pick = b.dataset.pick; stage?.select(pick); renderTool(); }
    else if (b.dataset.cam) {
      remember();
      const k = b.dataset.cam;
      if (k === 'reset') setCam({ x: null, y: null, s: null }, true);
      else setCam({ hidden: k === 'fora' || null, mode: k === 'fora' ? d.camera2?.mode : k }, true);
      renderTool();
    }
    else if (b.dataset.reset) {
      remember();
      const k = b.dataset.reset;
      if (k === 'estilo') { d.colors = null; setColors(q('#ed-colors'), null); push(); load(); return; }
      if (k === 'intro' || k === 'outro') { setTime(k, null); push(); renderTool(); renderTimeline(); seekTo(now); return; }
      setPart(k, null);
      renderTool(); push();
      if (k === 'hud' || k === 'tag') load(); else draw();
    } else if (b.dataset.tcor) {
      const l = curL();
      remember(); l.tela = { ...l.tela, cor: b.dataset.tcor };
      b.parentElement.querySelectorAll('[data-tcor]').forEach(x => x.setAttribute('aria-pressed', x === b));
      scriptChanged(); draw();
    } else if (b.dataset.who) {  // quem fala: o narrador e ninguém tiram a gravação da fala (ela fica guardada para voltar a "Você")
      const l = curL(), who = b.dataset.who;
      if (who === lineWho(l)) return;
      remember();
      if (l.gravacao) l.kept = l.gravacao;
      l.gravacao = who === 'voce' ? l.kept || null : null;
      l.who = who;
      l.voz = who === 'narrador' || !!l.gravacao;
      sel = `${who === 'ninguem' ? 'text' : 'voice'}:${curLine}`;
      scriptChanged(); renderTool(); renderTimeline();
    } else if (b.dataset.tpl === 'new') { tplNaming = true; renderTemplates(); }
    else if (b.dataset.tpl === 'cancel') { tplNaming = false; renderTemplates(); }
    else if (b.dataset.tpl === 'save') {
      flushColors();
      b.disabled = true;
      try {
        const t = await api('/api/templates', json({ name: q('#ed-tplname').value, style: styleOf() }));
        S.me.prefs = { ...S.me.prefs, templates: [t, ...(S.me.prefs?.templates || []).filter(x => x.id !== t.id)] };
        tplNaming = false; renderTemplates(); flash(`Modelo “${t.name}” guardado.`);
      } catch (e) { b.disabled = false; notice('Não deu para guardar o modelo', e.message); }
    } else if (b.dataset.tplUse) { const t = (S.me?.prefs?.templates || []).find(x => x.id === b.dataset.tplUse); if (t) useTemplate(t); }
    else if (b.dataset.tplDel) {
      const t = (S.me?.prefs?.templates || []).find(x => x.id === b.dataset.tplDel);
      if (!t || !await ask(`Apagar o modelo “${t.name}”?`, { ok: 'Apagar', danger: true, text: 'Os vídeos feitos com ele ficam como estão.' })) return;
      try { await api(`/api/templates/${t.id}`, { method: 'DELETE' }); } catch (e) { notice(e.message); return; }
      S.me.prefs = { ...S.me.prefs, templates: (S.me.prefs?.templates || []).filter(x => x.id !== t.id) };
      renderTemplates();
    } else if (b.dataset.vel) changePiece(+sel.slice(4), { vel: +b.dataset.vel });
    else if (b.dataset.fx === 'split') split();
    else if (b.dataset.fx === 'cut') { const k = +sel.slice(4); changePiece(k, { fora: true }); sel = null; showTool('video'); renderTimeline(); }
    else if (b.dataset.fx === 'rec') recordAt(curLine);
    else if (b.dataset.fx === 'listen') listenAt(curLine);
    else if (b.dataset.fx === 'del') {
      remember(); lines().splice(curLine, 1); curLine = null; sel = null;
      texts.clear(); shown.clear();
      scriptChanged(); showTool('roteiro'); renderTimeline(); draw();
      if (!wideMq.matches) closeSheet();
    } else if (b.dataset.fx === 'untext' || b.dataset.fx === 'unvoice') {  // a fala fica só com a outra camada
      const l = curL(); remember();
      if (b.dataset.fx === 'untext') { l.oldTela = l.tela; l.tela = null; sel = `voice:${curLine}`; }
      else { if (l.gravacao) l.kept = l.gravacao; l.gravacao = null; l.who = 'ninguem'; l.voz = false; sel = `text:${curLine}`; }
      texts.clear(); shown.clear();
      scriptChanged(); renderTool(); renderTimeline(); draw();
    } else if (b.dataset.fx === 'tovoice' || b.dataset.fx === 'totext') {
      sel = `${b.dataset.fx === 'tovoice' ? 'voice' : 'text'}:${curLine}`; renderTool(); renderTimeline();
    } else if (b.dataset.fx === 'alsotext') {
      const l = curL(); remember(); l.tela = l.oldTela || { estilo: 'destaque' }; sel = `text:${curLine}`;
      scriptChanged(); renderTool(); renderTimeline(); draw();
    } else if (b.dataset.fx === 'autodur') {
      const l = curL(); remember(); const T = { ...l.tela }; delete T.dura; l.tela = T;
      scriptChanged(); renderTool(); renderTimeline(); draw();
    } else if (b.dataset.add === 'musica') addMusic();
    else if (['texto', 'fala', 'gravar'].includes(b.dataset.add)) { if (playing) stopPlay(); addLine(b.dataset.add); }
    else if (b.dataset.add) addLayer(b.dataset.add);
    else if (b.dataset.out) takeOut(b.dataset.out);
    else if (b.dataset.turn != null) setTurn(+b.dataset.turn);
    else if (b.dataset.all) {  // aplica quem fala e o texto na tela a todas de uma vez (as gravações ficam onde há voz)
      remember(); applyAll(b.dataset.all); scriptChanged(); renderTool(); renderTimeline(); draw();
    } else if (b.dataset.nmode) {
      narrMode = b.dataset.nmode;
      b.parentElement.querySelectorAll('[data-nmode]').forEach(x => x.setAttribute('aria-pressed', x === b));
    } else if (b.dataset.rt === 'voice-play') playVoice(q('#ed-voice').value, b);
    else if (b.dataset.rt === 'auto' || b.dataset.rt === 'new') {  // o roteiro automático é escrito ao gerar o vídeo
      if (b.dataset.rt === 'new' && !await ask(narr.dirty ? 'Descartar as suas falas e escrever outro roteiro?' : 'Escrever outro roteiro no lugar deste?',
        { ok: 'Escrever outro', danger: true, text: `O roteiro novo: ${NARR_LABEL[narrMode](lacrados).toLowerCase()}.` })) return;
      b.disabled = true;
      flushAll();
      try {
        await Promise.all([runPending.get(r.id)?.chain, scriptChain]);
        await api(`/api/runs/${r.id}`, json({ narration: true, narration_mode: narrMode }, 'PATCH'));
        await api(`/api/runs/${r.id}/narration/new`, { method: 'POST' });  // o automático no lugar do que houver
        narr.dirty = false; narr.base = '';
        await api(`/api/runs/${r.id}/rerun`, json({ from_step: null }));
      } catch (e) { b.disabled = false; notice('Não deu para escrever o roteiro', e.message); return; }
      $('#dlg').close();
      refresh();
    } else if (b.dataset.rt === 'off') {
      if (!await ask('Tirar todos os textos e falas?', { ok: 'Tirar', danger: true,
        text: 'O vídeo sai sem roteiro (a música continua). As suas gravações ficam guardadas para quando você ligar de novo.' })) return;
      remember();
      lines().length = 0; curLine = null; sel = null; texts.clear(); shown.clear();
      scriptChanged(); renderTool(); renderTimeline(); draw();
    } else if (b.id === 'ed-logo-change') { q('#ed-logo-file').value = ''; q('#ed-logo-file').click(); }
    else if (b.id === 'ed-logo-default') { remember(); logoPick = logoDef; d.logo = logoDef; renderTool(); push(); draw(); }
    else if (b.id === 'ed-music-play') {
      playMusic(q('#ed-music').value, b);
      if (musicPlayer) musicPlayer.volume = Math.min(1, (q('#ed-vol')?.value || 50) / 100);  // sem o vídeo, só uma ideia
    } else if (b.id === 'ed-preview') {  // a prévia com o vídeo usa a música guardada na pipeline: espera ela chegar lá
      flushAll();
      await runPending.get(r.id)?.chain;
      previewSound(b, q('#ed-vol').value, srcOf(now) + (plan()?.intro || 0));
    } else if (b.id === 'ed-music-del') {  // tira a música enviada da conta (a biblioteca fica)
      const id = q('#ed-music').value, m = S.meta.music.mine.find(x => x.id === id);
      if (!m || !await ask(`Apagar “${m.name}”?`, { ok: 'Apagar', danger: true,
        text: 'Ela sai das suas músicas. As pipelines que a usam ficam sem música quando o vídeo for refeito.' })) return;
      try { await api(`/api/music/${id}`, { method: 'DELETE' }); } catch (e) { notice(e.message); return; }
      S.meta.music.mine = S.meta.music.mine.filter(x => x.id !== id);
      remember(); d.music = ''; push(); renderTool(); renderTimeline();
    }
  });
  insp.addEventListener('keydown', ev => { if (ev.target.id === 'ed-tplname' && ev.key === 'Enter') { ev.preventDefault(); q('#ed-tpls [data-tpl="save"]')?.click(); } });
  insp.addEventListener('change', async ev => {
    const t = ev.target;
    if (t.id === 'ed-top' || t.id === 'ed-lists') { remember(); d[t.id === 'ed-top' ? 'top_cards' : 'list_progress'] = t.checked; push(); return; }
    if (t.id === 'ed-logo') { remember(); d.logo = t.checked ? logoPick : ''; renderTool(); renderTimeline(); push(); draw(); return; }
    if (t.id === 'ed-brand') { remember(); d.brand = t.checked; renderTool(); renderTimeline(); push(); draw(); return; }
    if (t.id === 'ed-sound') { remember(); d.mute = !t.checked; push(); return; }
    if (t.id === 'ed-voice') { narr.voice = t.value; scriptChanged(); return; }
    if (t.id === 'ed-onscreen') {
      const l = curL();
      remember();
      if (t.checked) l.tela = l.oldTela || { estilo: 'destaque' };  // ligar de novo volta ao estilo de antes
      else { l.oldTela = l.tela; l.tela = null; }
      sel = `${l.tela ? 'text' : 'voice'}:${curLine}`;
      scriptChanged(); renderTool(); renderTimeline(); draw();
      return;
    }
    if (t.id === 'ed-music') {
      const value = await chooseMusic(t);
      if (value == null) return;  // desistiu de enviar: fica a de antes
      remember(); d.music = value; push(); renderTool(); renderTimeline();
      return;
    }
    if (t.id === 'ed-vol') { remember(); d.music_volume = +t.value; push(); renderTimeline(); return; }
    if (t.dataset.tf === 'estilo' || t.dataset.tf === 'pos') {
      const l = curL(), T = { ...l.tela, [t.dataset.tf]: t.value };
      if (t.dataset.tf === 'estilo') {  // outro estilo: a cor e o lugar voltam aos dele, se eram os do anterior
        const old = l.tela.estilo || 'destaque';
        if (!l.tela.cor || l.tela.cor === cap.default_color[old]) T.cor = cap.default_color[t.value];
        if (!l.tela.pos || l.tela.pos === cap.default_pos[old]) T.pos = cap.default_pos[t.value];
      }
      if (t.dataset.tf === 'pos') { delete T.x; delete T.y; }
      remember(); l.tela = T; scriptChanged(); renderTool(); draw();
      return;
    }
    if (t.dataset.ctl && inputAt != null) {  // o controle deslizante soltou: uma mudança só no desfazer, e guarda
      if (inputAt !== snap()) { undo.push(inputAt); redo.length = 0; syncUndo(); }
      inputAt = null;
      const k = t.dataset.ctl;
      if (k === 'tsize' || k === 'tturn' || k === 'tdur') { textSlider(k, +t.value, true); return; }
      if (k === 'intro' || k === 'outro') { push(); renderTool(); return; }
      if (k === 'cam') { push(); load(); renderTool(); return; }
      push();
    }
  });
  // as cores: valem no estado na hora (trocar de ferramenta ou fechar não as perde), e o quadro pede o painel e a etiqueta de
  // novo quando o dedo para
  function flushColors() {
    clearTimeout(colorWait);
    const box = q('#ed-colors');
    if (!box) return false;
    const c = readColors(box), next = isDefaultColors(c) ? null : c;
    if (JSON.stringify(next) === JSON.stringify(d.colors)) return false;
    remember(); d.colors = next; push();
    return true;
  }
  const colorsChanged = () => {
    clearTimeout(colorWait);
    colorWait = setTimeout(() => { if (flushColors()) load(); }, 350);
  };
  function textSlider(k, val, end) {  // o tamanho, o giro e quanto o texto fica: a peça muda com o dedo; ao soltar, a fala guarda
    const i = curLine, l = lines()[i], sp = shown.get(i);
    if (!l?.tela) return;
    if (k === 'tdur') {
      l.tela = { ...l.tela, dura: Math.round(val * 10) / 10 };
      renderTimeline();
      if (end) scriptChanged();
      return;
    }
    if (!end) {
      if (k === 'tsize' && sp) stage?.set(`t${i}`, { s: val / sp.size });
      if (k === 'tturn') stage?.set(`t${i}`, { r: val });
      return;
    }
    const T = { ...l.tela };
    if (k === 'tsize') { if (val === 100) delete T.tamanho; else T.tamanho = val; }
    else { const v = turnOf(val); if (v) T.giro = v; else delete T.giro; }
    l.tela = T;
    scriptChanged(); draw();
  }
  let inputAt = null, textWait = null;
  insp.addEventListener('input', ev => {
    const t = ev.target, k = t.dataset.ctl;
    if (t.closest('#ed-colors')) { colorsChanged(); return; }
    if (t.dataset.tf === 'texto') {  // o texto: a linha do tempo muda na hora, o desenho quando a mão para
      const l = curL();
      if (!inputAt) inputAt = snap();
      l.texto = t.value;
      scriptChanged(); renderTimeline();
      clearTimeout(textWait);
      textWait = setTimeout(() => { if (inputAt && inputAt !== snap()) { undo.push(inputAt); redo.length = 0; syncUndo(); } inputAt = null; draw(); }, 500);
      return;
    }
    if (t.id === 'ed-vol') {  // o número acompanha o dedo; a música tocando, também o volume
      t.nextElementSibling.textContent = `${t.value}%`;
      if (musicPlayer) musicPlayer.volume = Math.min(1, t.value / 100);
      return;
    }
    if (!k) return;
    if (inputAt == null) inputAt = snap();
    const val = +t.value;
    t.nextElementSibling.textContent = `${String(val).replace('.', ',')}${UNIT[k] || '%'}`;
    if (k === 'tsize' || k === 'tturn' || k === 'tdur') { textSlider(k, val, false); return; }
    if (k === 'intro' || k === 'outro') { setTime(k, val); renderTimeline(); seekTo(now); return; }
    if (k === 'cam') {
      stage?.set('cam', { s: val / 100 });
      placeCam();
      d.camera2 = { ...d.camera2, ...(val !== 100 ? { s: val / 100 } : {}) };
      if (val === 100) delete d.camera2.s;
      return;
    }
    if (k === 'hud' || k === 'tag') {
      setPart(k, { ...(k === 'hud' && d.layout?.hud?.pos ? { pos: d.layout.hud.pos } : {}), ...(val !== 100 ? { s: val / 100 } : {}) });
      clearTimeout(sizeWait);
      sizeWait = setTimeout(load, 300);
      return;
    }
    const x = spots[pick];
    if (!x || !stage) return;
    if (k === 'size') stage.set(pick, { s: val / 100 });
    if (k === 'turn') stage.set(pick, { r: val });
    if (k === 'fade') { x.spot.o = 1 - val / 100; stage.place(); }
    setPart(pick, layoutOf({ [pick]: x })?.[pick]);
  });
  q('#ed-logo-file').onchange = async ev => {
    const f = ev.target.files[0];
    if (!f) return;
    try {
      const name = (await api('/api/logos', { method: 'POST', body: f, headers: { 'Content-Type': 'application/octet-stream' } })).logo;
      remember(); logoPick = name; d.logo = name; renderTool(); renderTimeline(); push(); draw();
    } catch (e) { notice('Não deu para usar o logo', e.message); }
  };
  function restore(state) {
    const back = JSON.parse(state), script = JSON.stringify(back.lines) !== JSON.stringify(lines()), turned = (back.d.turn || 0) !== (d.turn || 0);
    Object.assign(d, back.d);
    if (turned) { syncUndo(); if (script) { narr.draft = back.lines; scriptChanged(); } afterTurn(); renderTimeline(); return; }
    logoPick = back.logoPick;
    splits = back.splits || [];
    if (script) { narr.draft = back.lines; texts.clear(); shown.clear(); if (curLine != null && !lines()[curLine]) { curLine = null; sel = null; } }
    syncUndo();
    if (tool === 'estilo') q('#ed-insp').innerHTML = '';
    renderTool(); push(); renderTimeline();
    if (script) scriptChanged();
    load();
  }
  q('#ed-undo').onclick = () => { if (undo.length) { redo.push(snap()); restore(undo.pop()); } };
  q('#ed-redo').onclick = () => { if (redo.length) { undo.push(snap()); restore(redo.pop()); } };
  q('#ed-make').onclick = async ev => {  // gera o vídeo com o que está guardado (espera o que ainda está indo para o servidor)
    const b = ev.currentTarget;
    flushAll();
    b.dataset.busy = '1';
    b.disabled = true;
    b.textContent = 'Guardando…';
    await Promise.all([runPending.get(r.id)?.chain, scriptChain]);
    try { await api(`/api/runs/${r.id}/rerun`, json({ from_step: null })); }
    catch (e) { delete b.dataset.busy; b.textContent = 'Gerar o vídeo'; syncState(); notice('Não deu para gerar o vídeo', e.message); return; }
    $('#dlg').close();
    refresh();
  };
  $('#dlg').className = 'dlg eddlg';
  if (!$('#dlg').open) $('#dlg').showModal();
  new ResizeObserver(() => { if (plan() && tlEl.clientWidth) { renderTimeline(); seekTo(now); } }).observe(tlEl);
  $('#dlg').addEventListener('close', () => {  // fechar guarda o que falta (nada se perde) e para a música
    flushAll();
    seq++;
    playing = false;
    cancelAnimationFrame(raf);
    if (music) { music.pause(); music = null; }
    if (rec) rec.recorder.stop();
    if (listener) { listener.pause(); listener = null; }
    if (musicPlayer) { musicPlayer.pause(); musicPlayer = null; }
    if (soundPreview) { soundPreview.pause(); soundPreview = null; }
    const v = q('.ed-vid');
    if (v) { v.pause(); v.removeAttribute('src'); v.load(); }
    renderRun();
  }, { once: true });
  syncState();
  if (curLine != null && lines()[curLine]) { sel = `${lines()[curLine].tela ? 'text' : 'voice'}:${curLine}`; tool = 'fala'; }
  showTool(tool);
  if (asked0) openSheet();  // pediu uma ferramenta ou uma fala: os controles já abertos; senão, no celular, a linha do tempo
  else if (!wideMq.matches) q('#ed-tools').querySelectorAll('[data-tool]').forEach(b => b.setAttribute('aria-pressed', 'false'));
  load();
}

// ---- nova pipeline ----
// no cadastro (uma coleção, um fichário), as cartas podem ser de vários sets: o seletor vai somando sets; sem nenhum,
// o scan detecta todos os sets do vídeo ou da foto. Na abertura, é um set só (o do booster).
let newSets = [], newSetsAuto = true;
// abertura: um set só (o select). Cadastro: o mesmo editor de sets da pipeline: o Automático e uma linha ligada por set que
// você adicionar (com o Automático ligado entram a mais; sem ele, o scan procura só nesses)
function renderNewSets() {
  const cadastro = newKind() === 'cadastro', sets = gameSets().filter(s => s.booster).reverse();
  if (!cadastro) {
    const keep = $('#new-set').value;
    $('#new-set').innerHTML = '<option value="">Automático</option>' + sets.map(s => `<option value="${esc(s.code)}">${esc(s.short)} · ${esc(s.name)}</option>`).join('');
    $('#new-set').value = keep;
  }
  const box = $('#new-sets');
  patch(box, !cadastro ? '' : setsEditorHtml({ auto: newSetsAuto, rows: newSets.map(code => ({ code, on: true, sub: newSetsAuto ? 'incluído por você' : 'escolhido por você' })) }));
}
$('#new-sets').addEventListener('change', ev => {
  const t = ev.target;
  if (!t.matches('[data-sets-auto]')) return;
  if (!t.checked && !newSets.length) { t.checked = true; notice('Adicione pelo menos um set antes de desligar o Automático.'); return; }
  newSetsAuto = t.checked;
  renderNewSets();
});
$('#new-sets').addEventListener('click', async ev => {
  if (!ev.target.closest('[data-sets-open]')) return;
  const codes = await chooseSets({ game: S.game, auto: newSetsAuto, rows: newSets.map(code => ({ code, on: true, sub: newSetsAuto ? 'incluído por você' : 'escolhido por você' })) });
  if (codes) newSets = codes;
  renderNewSets();
});
function renderNewMode() {
  patchModes($('#new-mode'), modePickerHtml(newMode, false, 'new-video-mode'));
}
bindModePicker($('#new-mode'), mode => { newMode = mode; });
// ---- escolher listas: um diálogo com o componente de lista (`cardListRow`), só com as chaves (docs/design.md, "Escolher listas") ----
// O filtro da coleção e as pipelines de cadastro abrem o mesmo diálogo. `keys` são os ids das listas ligadas ('new' é a lista nova do
// cadastro, que só nasce quando a pipeline é enviada). O ✕ cancela; o botão principal confirma. Devolve {keys, draft} ou null.
// Opções: title, ok, lists, keys, draft; `exclusive` (a regra da lista exclusiva), `canCreate` (a "+ Nova lista"), `clear` ("Limpar
// a escolha"), note (a frase do rodapé) e label (o rótulo da chave, para o leitor de tela).
function pickLists(keys, key, exclusive) {  // liga ou desliga uma lista, respeitando a regra da exclusiva
  if (keys.includes(key)) return keys.filter(k => k !== key);
  return exclusive(key) ? [key] : [...keys.filter(k => !exclusive(k)), key];
}
const pickSub = l => `${listKind(l).toLowerCase()}${l.exclusive ? ', exclusiva' : ''}`;
const listProgress = l => `<span class="num">${l.have} de ${l.total}</span>`;
function listPickerHtml(keys, draft, open, o) {
  const rows = o.lists.map(l => cardListRow(l, null, false, { link: false, sub: pickSub(l), state: listProgress(l), switchAttrs: `data-pick="${l.id}"`,
    checked: keys.includes(l.id), switchLabel: o.label ? o.label(l) : `Pôr as cartas em ${l.name}` }));
  if (draft) rows.push(kv(`${esc(draft.name)} <span class="muted">· ${draft.kind === 'deck' ? 'deck, exclusivo' : 'coleção'}, nova</span>`,
    `<button type="button" class="linkbtn" data-newlist-drop aria-label="Tirar a lista nova">Tirar</button><input type="checkbox" role="switch" class="switch" data-pick="new" ${keys.includes('new') ? 'checked' : ''} aria-label="Pôr as cartas na lista nova">`));
  return (rows.length ? cardListsDl(rows) : '<p class="kvnote">Você ainda não tem listas deste jogo.</p>')
    + (open ? `<span class="inline newlistform"><input id="newlist-name" maxlength="60" placeholder="Nome da lista" aria-label="Nome da lista nova">
        <span class="seg" role="group" aria-label="Tipo"><button type="button" data-newlist-kind="colecao" aria-pressed="true">Coleção</button><button type="button" data-newlist-kind="deck" aria-pressed="false">Deck</button></span>
        <button type="button" class="btn ghost small" data-newlist-save>Criar</button></span>`
      : o.canCreate && !draft ? '<button type="button" class="linkbtn" data-newlist-make>+ Nova lista</button>' : '')
    + (o.clear && keys.length ? ' <button type="button" class="linkbtn" data-pick-clear>Limpar a escolha</button>' : '');
}
function chooseLists(o) {
  return new Promise(resolve => {
    let keys = [...(o.keys || [])], draft = o.draft || null, open = false, done = false;
    const exclusive = k => k === 'new' ? draft?.kind === 'deck' : !!(o.exclusive && o.lists.find(l => l.id === +k)?.exclusive);
    $('#dlgbody').innerHTML = `<form class="editcard" id="lists-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>${esc(o.title)}</h2>
      <div id="lists-rows"></div>
      ${o.note ? `<p class="kvnote">${esc(o.note)}</p>` : ''}
      <div class="actions"><button class="btn" type="submit">${esc(o.ok || 'Escolher')}</button></div>
    </form>`;
    const form = $('#lists-form'), draw = () => patch($('#lists-rows'), listPickerHtml(keys, o.canCreate ? draft : null, open, o));
    const save = () => {  // a lista nova só ganha o nome e o tipo aqui: ela nasce com a pipeline
      const name = $('#newlist-name').value.trim();
      if (!name) { $('#newlist-name').focus(); return; }
      draft = { name, kind: form.querySelector('[data-newlist-kind][aria-pressed="true"]').dataset.newlistKind }; open = false;
      keys = pickLists(keys.filter(k => k !== 'new'), 'new', exclusive);
      draw();
    };
    form.onclick = ev => {
      const t = ev.target.closest('[data-pick], [data-pick-clear], [data-newlist-make], [data-newlist-drop], [data-newlist-kind], [data-newlist-save]');
      if (!t) return;
      if (t.dataset.pick) keys = pickLists(keys, t.dataset.pick === 'new' ? 'new' : +t.dataset.pick, exclusive);
      else if (t.dataset.pickClear !== undefined) keys = [];
      else if (t.dataset.newlistMake !== undefined) { open = true; draw(); $('#newlist-name')?.focus(); return; }
      else if (t.dataset.newlistDrop !== undefined) { draft = null; keys = keys.filter(k => k !== 'new'); }
      else if (t.dataset.newlistKind) { form.querySelectorAll('[data-newlist-kind]').forEach(b => b.setAttribute('aria-pressed', b === t)); return; }
      else if (t.dataset.newlistSave !== undefined) { save(); return; }
      draw();
    };
    form.onsubmit = ev => {
      ev.preventDefault();
      if (open && document.activeElement?.id === 'newlist-name') { save(); return; }  // o Enter no nome cria a lista, não fecha o diálogo
      done = true;
      $('#dlg').close();
    };
    draw();
    $('#dlg').className = 'dlg narrow';
    $('#dlg').addEventListener('close', () => resolve(done ? { keys, draft } : null), { once: true });
    if (!$('#dlg').open) $('#dlg').showModal();
  });
}
// as listas escolhidas, como linhas só para ver (o nome, o tipo e o progresso); quem muda é o botão que abre o diálogo
function chosenListsHtml(lists, keys, draft, link = false) {
  const rows = lists.filter(l => keys.includes(l.id)).map(l => cardListRow(l, null, false, { link, sub: pickSub(l), state: listProgress(l) }));
  if (draft && keys.includes('new')) rows.push(kv(`${esc(draft.name)} <span class="muted">· ${draft.kind === 'deck' ? 'deck, exclusivo' : 'coleção'}, nova</span>`, ''));
  return rows.length ? cardListsDl(rows) : '';
}
// o campo que abre o diálogo, com cara de seletor e dizendo o que está escolhido: "Todas as listas" ou "Nenhuma lista", o nome da
// lista ou "2 listas". É o mesmo do filtro da coleção (`.fieldbtn`); devolve o miolo (`html`) e os nomes
function fieldInner(names, none, unit) {
  return { names, html: `<span>${esc(names.length === 0 ? none : names.length === 1 ? names[0] : `${names.length} ${unit}`)}</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>` };
}
const listsField = (keys, lists, draft, none) => fieldInner(keys.map(k => k === 'new' ? draft?.name : lists.find(l => l.id === k)?.name).filter(Boolean), none, 'listas');
const listsFieldBtn = (attr, f, label) => `<button type="button" class="fieldbtn" ${attr} aria-haspopup="dialog" aria-label="${esc(f.names.length ? `${label}: ${f.names.join(', ')}` : label)}">${f.html}</button>`;
let newLists = [], newListDraft = null;
const NEW_LISTS_NOTE = 'As cartas entram nas listas marcadas, além da coleção. Uma lista exclusiva fica sozinha; várias, só as compartilhadas.';
const OUTSIDE_LISTS_NOTE = 'Fora da coleção, as cartas entram só nas listas marcadas: um deck vira a lista do que falta. Uma lista exclusiva fica sozinha; várias, só as compartilhadas.';
function syncCollectionOption() {  // desligada, as cartas ficam só na pipeline e nas listas (o deck de outra pessoa)
  const inside = $('#opt-collection').checked;
  $('#collection-label').textContent = inside ? 'As cartas entram na sua coleção e nas listas escolhidas'
    : 'As cartas ficam só na pipeline e nas listas escolhidas: escolha ou crie um deck para ver o que falta';
}
$('#opt-collection').addEventListener('change', syncCollectionOption);
function renderNewLists() {
  const ls = (S.lists?.lists || []).filter(l => l.game === S.game);
  patch($('#new-lists'), newKind() === 'cadastro' ? listsFieldBtn('data-lists-open', listsField(newLists, ls, newListDraft, 'Nenhuma lista'), 'Adicionar as cartas a listas') : '');
}
$('#new-lists').addEventListener('click', async ev => {
  if (!ev.target.closest('[data-lists-open]')) return;
  const done = await chooseLists({ title: 'Adicionar as cartas a listas', ok: 'Escolher', note: $('#opt-collection').checked ? NEW_LISTS_NOTE : OUTSIDE_LISTS_NOTE, exclusive: true, canCreate: true,
    lists: (S.lists?.lists || []).filter(l => l.game === S.game), keys: newLists, draft: newListDraft });
  if (done) { newLists = done.keys; newListDraft = done.draft; }
  renderNewLists();
});
function prepareNew() {
  const sets = gameSets().filter(s => s.booster).reverse();
  $('#new-game').textContent = G().short;
  newSets = []; newSetsAuto = true; newMode = ''; newLists = []; newListDraft = null;
  $('#opt-collection').checked = true;  // sempre ligada: desligar vale para um vídeo (o deck de outra pessoa), não fica lembrado
  syncCollectionOption();
  renderNewSets();
  renderNewMode();
  renderNewLists();
  loadLists().then(() => { renderNewLists(); renderExport(); });
  $('#new-nosets').hidden = sets.length > 0;
  $('#new-nosets').innerHTML = sets.length ? '' : `Nenhum set de ${esc(G().short)} baixado ainda: o reconhecimento precisa das imagens.
    ${S.me?.admin ? 'Baixe os sets que você vai abrir em <a href="#/admin/sets">Admin → Sets</a>.' : 'Peça para o administrador baixar os sets.'}`;
  // começa com as opções da última pipeline criada (guardadas na conta); a liberação para os parceiros, não: ela vale
  // por vídeo e precisa ser ligada a cada envio
  newTpl = '';
  newVideo = videoFrom(S.me?.prefs || {});
  $('#opt-verify').checked = S.meta.verify.available && ((S.me?.prefs || {}).verify ?? S.meta.verify.default);
  const fm = S.meta.foil;
  $('#opt-foil').checked = !fm.unavailable && !!(S.me?.prefs || {}).detect_foil;
  $('#opt-foil').disabled = !!fm.unavailable;
  $('#opt-partners').checked = false;
  loadSealedBoosters();
  applyKind();
}
// o estilo do vídeo da nova pipeline: o da última (as preferências) ou o de um modelo por cima delas
let newTpl = '';
function videoFrom(last) {
  const logoDef = S.meta.logo?.default || '', logoName = last.logo_name || logoDef;
  setNewCurrency(last.currency || S.meta.currency);
  const v = {
    overlay: last.overlay ?? true, colors: last.colors || null, top_cards: !!last.top_cards, list_progress: !!last.list_progress,
    logo: (last.logo ?? !!logoDef) ? logoName : '', logo_pick: logoName, brand: last.brand !== false || !canDropBrand(),
    mute: !!last.mute, music: musicUrl(last.music) ? last.music : '',  // a enviada que foi apagada não volta
    music_volume: last.music_volume || S.meta.music?.volume || 50,
    narration: !!last.narration, narration_mode: S.meta.narration?.unavailable ? 'texto' : last.narration_mode || 'voz',
    layout: last.layout || null, timeline: last.timeline ? { intro: last.timeline.intro, outro: last.timeline.outro } : null,
  };
  if (logoName && logoName !== logoDef) {  // o logo da última pode não existir mais: volta ao padrão
    const probe = new Image();
    probe.onerror = () => {
      if (newVideo.logo_pick !== logoName) return;
      Object.assign(newVideo, { logo_pick: logoDef, logo: newVideo.logo ? logoDef : '' });
      renderNewVideo();
    };
    probe.src = `/logos/${logoName}`;
  }
  return v;
}
const NARR_LABEL = {
  voz: s => `Um narrador comenta ${s ? 'a pilha de selados' : 'a abertura'} sem dar spoiler (voz em português, ~2 min a mais)`,
  texto: s => `Textos curtos na tela ${s ? 'na abertura e no desfecho' : 'nas cartas raras e no desfecho'}, no estilo que você escolher depois`,
  ambos: () => 'O narrador e os textos na tela, juntos (~2 min a mais)',
};
// a nova pipeline é a etapa de antes: só o que a leitura das cartas precisa. O vídeo sai no estilo da última pipeline (as
// opções de `newVideo`, guardadas na conta) e se ajusta depois, no Estúdio da página da pipeline, em cima do vídeo de
// verdade (docs/design.md, "Antes e depois de enviar")
let newVideo = {};
function renderNewVideo() {
  const kind = newKind(), v = newVideo, tpls = S.me?.prefs?.templates || [], tpl = tpls.find(t => t.id === newTpl);
  patch($('#new-video'), formSwitch('opt-overlay', 'Gerar o vídeo', v.overlay) + (v.overlay && tpls.length
    ? setRow('<label for="opt-tpl">Estilo do vídeo</label>', `<select id="opt-tpl"><option value="">Como a última pipeline</option>${tpls.map(t =>
      `<option value="${esc(t.id)}" ${t.id === newTpl ? 'selected' : ''}>${esc(t.name)}</option>`).join('')}</select>`) : ''));
  $('#new-video-note').textContent = !v.overlay ? 'Sem o vídeo, a pipeline só identifica, precifica e registra.'
    : `${kind === 'lacrados' ? 'A etiqueta de cada booster, o total da pilha e o resumo por set' : 'As etiquetas de cada carta, o total do booster e o resumo'},
      ${tpl ? `no estilo do modelo “${tpl.name}”` : 'no estilo da sua última pipeline'}. Depois de identificar as cartas, você ajusta tudo no Estúdio, em cima do seu vídeo.`;
}
$('#new-video').addEventListener('change', ev => {
  if (ev.target.id === 'opt-tpl') {  // o modelo por cima das preferências (o que ele não guarda vem da última pipeline)
    newTpl = ev.target.value;
    const tpl = (S.me?.prefs?.templates || []).find(t => t.id === newTpl), overlay = newVideo.overlay;
    newVideo = { ...videoFrom({ ...(S.me?.prefs || {}), ...(tpl?.style || {}) }), overlay };
    renderNewVideo();
    return;
  }
  if (ev.target.id !== 'opt-overlay') return;
  newVideo.overlay = ev.target.checked;
  renderNewVideo();
});
// ---- booster dos selados: o valor de registro e o set vêm dele, e ele sai do estoque ----
let sealedBoosters = [];
async function loadSealedBoosters() {
  try { sealedBoosters = await api(`/api/sealed/boosters?game=${S.game}`); } catch { sealedBoosters = []; }
  $('#from-sealed-box').hidden = !sealedBoosters.length || newKind() !== 'abertura';
  $('#from-sealed').innerHTML = '<option value="">Compra nova</option>' + sealedBoosters.map(x =>
    `<option value="${x.id}">Selado: ${esc(setTitle(x.set_code))} · ${esc(x.name)} (${x.qty} ${x.qty === 1 ? 'fechado' : 'fechados'})</option>`).join('');
  pickSealedBooster();
}
const sealedNote = x => `${x.paid != null ? `Registrado por ${sym(x.paid_currency)} ${nf.format(x.paid)} cada` : `Valia ${money(x.registered_usd)} cada quando foi registrado`}; sai do estoque ao enviar (volta se a pipeline for excluída).`;
const pickedSealed = () => newKind() === 'abertura' ? sealedBoosters.find(b => String(b.id) === $('#from-sealed').value) : null;
function pickSealedBooster() {
  const x = pickedSealed(), qty = $('#from-sealed-qty');
  qty.hidden = !x || x.qty < 2;
  if (!x) { syncPaidNote(); return; }
  qty.max = x.qty;
  const n = Math.min(x.qty, Math.max(1, parseInt(qty.value, 10) || 1));
  qty.value = n;
  if (x.paid != null) {  // o valor que você informou ao registrar; sem ele, o preço de mercado do registro
    setNewCurrency(x.paid_currency);
    $('#paid').value = nf.format(x.paid * n);
  } else if (x.registered_usd != null) {
    $('#paid').value = nf.format(x.registered_usd * n * (S.meta.rates[newCurrency] ?? 1));
  }
  if ([...$('#new-set').options].some(o => o.value === x.set_code)) $('#new-set').value = x.set_code;
  syncPaidNote();
}
$('#from-sealed').onchange = pickSealedBooster;
$('#from-sealed-qty').oninput = pickSealedBooster;
// moeda escolhida uma vez: a do valor pago é a do vídeo
let newCurrency = 'BRL';
function setNewCurrency(cur) {
  newCurrency = cur === 'USD' ? 'USD' : 'BRL';
  document.querySelectorAll('[data-newcur]').forEach(b => b.setAttribute('aria-pressed', b.dataset.newcur === newCurrency));
  syncPaidNote();
}
document.querySelectorAll('[data-newcur]').forEach(b => b.onclick = () => setNewCurrency(b.dataset.newcur));
// valor pago em branco, na abertura: o servidor usa o preço de mercado do booster (o último carregado do TCGplayer),
// um por booster, depois de identificar o set; com o set escolhido, a página já mostra quanto é
const boosterPrices = new Map();  // set → promessa do { usd } (null: sem preço)
async function syncPaidNote() {
  const note = $('#paid-note'), code = $('#new-set').value, kind = newKind(), x = pickedSealed();
  const more = `Mais de um booster ${photoPicked() ? 'na foto' : 'no vídeo'}? Informe o total. A moeda vale também para o vídeo.`;
  if (x) { note.textContent = sealedNote(x); return; }
  if (kind !== 'abertura') {
    note.textContent = `${more} Dá para deixar em branco e preencher depois.`;
    $('#paid').placeholder = '34,90';
    return;
  }
  if (code && !boosterPrices.has(code)) boosterPrices.set(code, api(`/api/sealed/booster?set=${encodeURIComponent(code)}`).catch(() => null));
  const price = code ? await boosterPrices.get(code) : null;
  if (code !== $('#new-set').value || newKind() !== 'abertura' || pickedSealed()) return;  // mudou enquanto carregava
  const each = price ? price.usd * (S.meta.rates[newCurrency] ?? 1) : null;
  $('#paid').placeholder = each != null ? nf.format(each) : '34,90';
  note.textContent = `${more} ${!code ? 'Em branco, vale o preço de mercado do booster no TCGplayer, um por booster.'
    : each != null ? `Em branco, vale o preço de mercado do booster: ${sym(newCurrency)} ${nf.format(each)} cada.`
    : 'Este set não tem preço de mercado do booster: em branco, o valor fica para preencher depois.'}`;
}
$('#new-set').addEventListener('change', syncPaidNote);
document.addEventListener('input', ev => { if (ev.target.id === 'sp-when' && S.run) renderSocial(S.run); });
// o tipo é um seletor (Abertura, Cadastro, Selados), com a frase do que ele faz embaixo
let newKindValue = 'abertura';
const newKind = () => newKindValue;
const KIND_NOTE = {
  abertura: 'Identifica as cartas do booster, compara com o valor pago e gera o vídeo com os preços.',
  cadastro: 'Para cartas que você já tem, de vários sets: um vídeo passando as cartas ou as páginas de um fichário, ou uma foto. Identifica, precifica e registra na coleção, sem valor pago e sem vídeo.',
  lacrados: 'Para boosters fechados: um vídeo colocando um por um na pilha, ou uma foto deles lado a lado. Identifica o set de cada um e registra nos selados com o preço de mercado.',
  deck: 'Para mostrar um deck ou uma coleção da aba Listas: a imagem com as cartas e o valor total, ou o vídeo da pilha tirada carta a carta. Sem enviar nada.',
};
const markNewKind = () => $('#new-kind').querySelectorAll('input').forEach(i => { i.checked = i.value === newKindValue; });
bindModePicker($('#new-kind'), kind => {
  if (kind === newKindValue) return;
  newKindValue = kind;
  applyKind();
});
function applyKind() {  // cada campo diz em que tipos de pipeline ele vale (data-kinds)
  if (typeof renderNewLists === 'function') queueMicrotask(renderNewLists);
  const kind = newKind();
  markNewKind();
  document.querySelectorAll('#new-form [data-kinds]').forEach(el => { el.hidden = !el.dataset.kinds.split(' ').includes(kind); });
  if (!sealedBoosters.length) $('#from-sealed-box').hidden = true;
  $('#kind-note').textContent = KIND_NOTE[kind];
  if (kind === 'deck') renderExport();
  const row = $('#new-kind'), card = row.querySelector('input:checked')?.closest('.modecard');  // a marcada à vista no carrossel (o link do Exportar)
  if (card) {
    const a = row.getBoundingClientRect(), b = card.getBoundingClientRect();
    if (b.right > a.right || b.left < a.left) row.scrollLeft += b.left - a.left - 2;
  }
  $('#foil-row').hidden = kind === 'abertura' && S.game === 'lorcana';  // a foil do Lorcana vem da estrutura do booster
  const selados = kind === 'lacrados';
  $('#new-pack-title').textContent = selados ? 'Os boosters' : 'O booster';
  $('#paid-label').textContent = selados ? 'Pago, total' : 'Pago';
  renderNewSets();
  syncDrop();
  syncNewQuota();
  syncPaidNote();
  renderNewVideo();
  syncUrl();
}
// ---- exportar uma lista (a pipeline deck): a imagem ou o vídeo, com o fundo escolhido; o Exportar da página da lista abre aqui ----
const EXP_BG = [['padrao', 'Padrão', 'As cores do jogo, com as cartas do site bem apagadas'], ['liso', 'Liso', 'Só as cores do jogo, sem desenho'],
  ['carta', 'Arte da carta mais cara', 'A ilustração dela, desfocada'], ['mesa', 'Mesa', 'Um playmat com as luzes do quarto desfocadas atrás'],
  ['foto', 'Minha imagem', 'Uma imagem sua, um pouco escurecida']];
const EXP_OUT = { image: 'Imagem', video: 'Vídeo', carousel: 'Carrossel' };
// o carrossel (as páginas para postar em sequência no Instagram): as opções que a pipeline guarda em options.carousel
const CAR_DEFAULTS = { theme: 'dark', stats: true, cover: null, lang: 'pt', qr: false, scale: 1 };
const carOpts = r => ({ ...CAR_DEFAULTS, ...(r.options?.carousel || {}) });
const EXP = { list: null, output: 'image', bg: null, photo: null, style: 'desenho', template: null, format: null, sleeve: null };
// o realista precisa de um modelo: um vídeo em chroma key enviado pelo administrador (as mãos, com o fundo e a sleeve
// escolhidos aqui) ou uma filmagem base (um cadastro em pilha marcado); o primeiro é o padrão, e com mais de um, escolhe
const realOk = () => !!S.meta?.video_bases?.length;
const baseLabel = b => `${b.name}${b.private ? ' (só você)' : ''}`;
const sameId = (a, b) => a != null && b != null && String(a) === String(b);  // o modelo "m3" ou o número da filmagem (125)
const modelOf = id => (S.meta?.video_bases || []).find(b => sameId(b.id, id)) || S.meta?.video_bases?.[0];
const expChroma = () => EXP.output === 'video' && EXP.style === 'realista' && modelOf(EXP.template)?.kind === 'chroma';
const expBg = () => EXP.bg || (expChroma() ? 'mesa' : 'padrao');  // sem escolher, o padrão do estilo (o playmat no realista)
// a sleeve do realista com um modelo em chroma key: as cores mais comuns ou outra (o seletor de cor do aparelho)
const SLEEVES = [['#16161A', 'Preta'], ['#ECECEA', 'Branca'], ['#2453B8', 'Azul'], ['#B3202A', 'Vermelha'], ['#1F8A4C', 'Verde'],
  ['#6B3FA0', 'Roxa'], ['#2FB5C0', 'Turquesa'], ['#C9A23F', 'Dourada'], ['#E06A9A', 'Rosa']];
const SLEEVE_DEFAULT = '#16161A';
const sleeveOf = c => (c || SLEEVE_DEFAULT).toUpperCase();
const sleeveName = c => SLEEVES.find(([k]) => k === sleeveOf(c))?.[1] || `Outra (${sleeveOf(c)})`;
const swatch = c => `<i class="slvswatch" style="--c:${esc(sleeveOf(c))}" aria-hidden="true"></i>`;
function sleeveMenu(now, set) {
  now = sleeveOf(now);
  const other = !SLEEVES.some(([c]) => c === now);
  return [...SLEEVES.map(([c, name]) => ({ title: name, icon: swatch(c), on: now === c, run: () => set(c) })),
    { title: 'Outra cor', text: 'Escolher no seletor de cores', icon: swatch(other ? now : '#8A8A8A'), on: other,
      run: () => { const inp = $('#sleeve-other'); inp.value = now.toLowerCase(); inp.onchange = () => set(inp.value.toUpperCase()); inp.click(); } }];
}
MENUS['exp-sleeve'] = () => sleeveMenu(EXP.sleeve, c => { EXP.sleeve = c; renderExport(); });
const EXP_FMT = { feed: 'Feed 3:4', stories: 'Stories 9:16' };  // a proporção da imagem (o vídeo é sempre 9:16)
const expFormat = () => EXP.format || (S.me?.prefs?.deck_format === 'stories' ? 'stories' : 'feed');  // sem escolher, a da última imagem
const expSend = () => ({ video: 'Gerar o vídeo', carousel: 'Gerar o carrossel' })[EXP.output] || 'Gerar a imagem';
const exportable = () => (S.lists?.lists || []).filter(l => l.total > 0);
function renderExport() {
  const sel = $('#exp-list'), ls = exportable();
  if (EXP.list == null && ls.length === 1) EXP.list = ls[0].id;
  const opts = '<option value="">Escolher a lista</option>' + ['deck', 'colecao'].map(k => {
    const of = ls.filter(l => l.kind === k);
    return of.length ? `<optgroup label="${LIST_KIND[k][1]}">${of.map(l => `<option value="${l.id}" data-text="${esc(plural(l.total, 'carta', 'cartas'))}">${esc(l.name)}</option>`).join('')}</optgroup>` : '';
  }).join('');
  if (sel.innerHTML !== opts) sel.innerHTML = opts;
  sel.value = EXP.list != null && ls.some(l => l.id === EXP.list) ? String(EXP.list) : '';
  const bg = $('#exp-bg');
  if (!bg.options.length) bg.innerHTML = EXP_BG.map(([k, label, text]) => `<option value="${k}" data-text="${esc(text)}">${label}</option>`).join('');
  bg.value = expBg();
  document.querySelectorAll('[data-expout]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.expout === EXP.output)));
  document.querySelectorAll('[data-expstyle]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.expstyle === EXP.style)));
  document.querySelectorAll('[data-expfmt]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.expfmt === expFormat())));
  $('#exp-format-row').hidden = EXP.output !== 'image';
  const car = EXP.output === 'carousel';
  if (EXP.style === 'realista' && !realOk()) EXP.style = 'desenho';
  const real = EXP.output === 'video' && EXP.style === 'realista';
  $('#exp-style-row').hidden = EXP.output !== 'video' || !realOk();
  const bases = S.meta?.video_bases || [];
  $('#exp-template-row').hidden = !real || bases.length < 2;
  const tsel = $('#exp-template'), topts = bases.map(b => `<option value="${esc(String(b.id))}">${esc(baseLabel(b))}</option>`).join('');
  if (tsel.innerHTML !== topts) tsel.innerHTML = topts;
  if (!bases.some(b => sameId(b.id, EXP.template))) EXP.template = bases[0]?.id ?? null;
  if (EXP.template != null) tsel.value = String(EXP.template);
  const chroma = expChroma(), filmed = real && !chroma;  // a filmagem base tem o fundo e a sleeve dela
  $('#exp-sleeve-row').hidden = !chroma;
  $('#exp-sleeve').innerHTML = `${swatch(EXP.sleeve)}<span>${esc(sleeveName(EXP.sleeve))}</span>${MENU_CHEVRON}`;
  $('#exp-bg-row').hidden = filmed || car;  // o carrossel tem o fundo do tema dele (escuro ou creme)
  $('#exp-photo-row').hidden = expBg() !== 'foto' || filmed || car;
  $('#exp-photo-name').textContent = EXP.photo ? EXP.photo.name : 'Nenhuma';
  $('#exp-note').textContent = !S.lists ? 'Carregando as suas listas…' : !ls.length ? 'Crie um deck ou uma coleção na aba Listas e ponha as cartas nela.'
    : car ? 'Uma capa com a arte da carta de destaque e as páginas da lista, com as cartas, a quantidade de cada, a contagem por tipo e a curva de custo. Para postar em sequência no feed (1080×1440, 3:4). O tema, a capa e o resto mudam na página da exportação.'
    : EXP.output === 'video' ? (chroma
      ? 'Mãos de verdade tirando as cartas da pilha, com as cartas da lista na sleeve e o fundo que você escolher, o total somando e o som do deslizar. Em pé (1080×1920). Leva uns minutos.'
      : EXP.style === 'realista'
      ? 'Uma filmagem de verdade de uma pilha (a mão, a luz e o som de quem gravou), com as cartas da lista no lugar das filmadas. Em pé (1080×1920). Leva uns minutos.'
      : 'O vídeo em pé (1080×1920), a pilha tirada carta a carta com o total somando, e a imagem no fim. Leva uns minutos.')
      : expFormat() === 'stories' ? 'A imagem de tela cheia (1080×1920, 9:16), para Stories e para o editor do Instagram com música: as cartas com a quantidade e o preço, e o valor total embaixo, longe dos botões do Instagram.'
      : 'A imagem do feed do Instagram (1080×1440, 3:4): as cartas com a quantidade e o preço, e o valor total embaixo.';
  if (newKind() === 'deck') $('#send').textContent = expSend();
}
$('#exp-list').onchange = () => { EXP.list = +$('#exp-list').value || null; syncUrl(); };
$('#exp-bg').onchange = () => { EXP.bg = $('#exp-bg').value; renderExport(); };
$('#exp-template').onchange = () => {
  const v = $('#exp-template').value;
  EXP.template = !v ? null : /^\d+$/.test(v) ? +v : v;
  renderExport();
};
$('#exp-photo').onchange = () => { EXP.photo = $('#exp-photo').files[0] || null; renderExport(); };
document.addEventListener('click', ev => {
  const st = ev.target.closest('[data-expstyle]');
  const fm = ev.target.closest('[data-expfmt]');
  if (fm) { EXP.format = fm.dataset.expfmt; renderExport(); return; }
  if (st) { EXP.style = st.dataset.expstyle; renderExport(); return; }
  const b = ev.target.closest('[data-expout]');
  if (!b) return;
  EXP.output = b.dataset.expout;
  renderExport(); syncUrl();
});
// cria a exportação (o Exportar da lista e o formulário): com "Minha imagem", a imagem vai junto, antes de a pipeline começar
async function exportList(listId, output, bg = null, photo = null, style = 'desenho', template = null, format = null, sleeve = null) {
  const q = new URLSearchParams({ output, currency: S.cur || '' });
  if (output === 'image' && format) q.set('format', format);  // sem ela (o menu da lista), o servidor usa a da última imagem
  const real = output === 'video' && style === 'realista', chroma = real && modelOf(template)?.kind === 'chroma';
  // o fundo do padrão de cada estilo não vai; a filmagem base tem o fundo e a sleeve dela
  if (bg && output !== 'carousel' && (!real || chroma) && bg !== (chroma ? 'mesa' : 'padrao')) q.set('background', bg);
  if (real) { q.set('style', style); if (template != null) q.set('template', template); if (chroma && sleeve) q.set('sleeve', sleeve); }
  const made = await api(`/api/lists/${listId}/deck-run?${q}`, photo ? { method: 'POST', body: photo } : { method: 'POST' });
  if (made.held) notice(made.message);
  await refresh();
  location.hash = `#/pipelines/${made.id}`;
  return made;
}
const partnersRequired = () => !!S.quota?.partners;  // grátis e Premium: a abertura só sai com o vídeo liberado para os parceiros
function syncNewQuota() {
  const kind = newKind(), free = !!S.quota?.limits;
  $('#new-quota').hidden = !free;
  $('#new-quota').textContent = !free ? '' : quotaText(kind) + (quotaLeft(kind) ? ''
    : ' O limite de hoje já foi usado: a nova pipeline vai ficar aguardando, e você coloca para rodar quando ele liberar.');
  const need = kind === 'abertura' && partnersRequired() && !$('#opt-partners').checked;
  $('#partners-label').textContent = "O vídeo original da abertura pode ser editado e usado nos perfis parceiros do cardline, com a"
    + " narração, a marca d'água e o conteúdo de cada perfil. A chave não muda depois do envio."
    + (partnersRequired() ? ` Obrigatório no plano ${S.quota.name.toLowerCase()}.` : '');
  $('#send').disabled = need || !!S.uploading;
  $('#send').title = need ? 'No plano grátis, a abertura precisa liberar o vídeo para os perfis parceiros' : '';
  syncVerify();
}
function syncVerify() {  // a conferência com IA precisa do Ollama no servidor e não faz parte do plano grátis
  const v = S.meta.verify, plan = S.quota?.verify !== false, box = $('#opt-verify'), fm = S.meta.foil;
  box.disabled = !v.available || !plan;
  if (box.disabled) box.checked = false;
  $('#check-note').textContent = [!plan ? `A IA local não faz parte do plano ${S.quota.name.toLowerCase()}.`
    : v.available ? `A IA local (${v.model}) lê o nome e o número de cada recorte, ~1 s por carta.` : 'A IA local precisa do Ollama rodando no servidor, e ele não foi encontrado.',
    $('#foil-row').hidden ? '' : fm.unavailable ? `Para sugerir as foil, ${fm.unavailable}.`
      : 'As foil sugeridas aparecem em Para conferir, e o acabamento só muda quando você confirma (~30 s a mais).'].filter(Boolean).join(' ');
}
$('#opt-partners').onchange = syncNewQuota;
// o termo de uso dos vídeos pelos parceiros: a mesma página de cardline.com.br/termos, num popup
async function showTerms() {
  let article = null;
  try { article = new DOMParser().parseFromString(await (await fetch('/termos')).text(), 'text/html').querySelector('#termo'); }
  catch { /* sem rede: fica o link */ }
  $('#dlgbody').innerHTML = `<div class="terms"><button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    ${article ? article.innerHTML : '<p>Não deu para carregar o termo agora.</p>'}
    <div class="actions"><a class="btn ghost" href="/termos" target="_blank" rel="noopener">Abrir em outra aba</a></div></div>`;
  $('#dlg').className = 'dlg termsbox';
  $('#dlg').showModal();
  $('#dlgbody').scrollTop = 0;
}
document.addEventListener('click', ev => { if (ev.target.closest('[data-terms]')) { ev.preventDefault(); showTerms(); } });
// o cadastro e os selados aceitam uma foto no lugar do vídeo (uma página de fichário, as cartas ou os boosters na
// mesa); sem o HEIC no accept, o iPhone converte a foto para JPEG ao enviar
const isPhoto = f => /^image\//.test(f?.type || '') || /\.(jpe?g|png|webp)$/i.test(f?.name || '');
const PHOTO_KINDS = ['cadastro', 'lacrados'];
// as mídias escolhidas (ou gravadas aqui): cada uma vira uma pipeline com as opções do formulário. A gravação com as duas
// câmeras traz a frontal junto (`cam`, que vira a camada da câmera frontal no vídeo) e quanto ela começou depois (`offset`, s)
S.files = [];
let mediaSeq = 0;
const photoPicked = () => S.files.length > 0 && S.files.every(m => isPhoto(m.file)) && PHOTO_KINDS.includes(newKind());
const PHOTO_TIP = { cadastro: 'as cartas inteiras e sem reflexo', lacrados: 'os boosters lado a lado, sem um cobrir o outro' };
const mb = n => `${(n / 1048576).toFixed(n < 10485760 ? 1 : 0).replace('.', ',')} MB`;
const mmss = s => { s = Math.round(s); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
function mediaRow(m) {
  const sub = [m.dur != null ? mmss(m.dur) : '', mb(m.file.size + (m.cam?.size || 0)), m.cam ? 'com a câmera frontal' : '',
    m.held ? 'enviada, aguardando o limite' : ''].filter(Boolean).join(' · ');
  return `<li class="mediarow${m.error ? ' bad' : ''}" data-media="${m.key}">
    <span class="dropicon" aria-hidden="true">${isPhoto(m.file) ? `<img src="${m.url}" alt="">` : `<video src="${m.url}#t=0.5" muted playsinline preload="metadata"></video>`}
      ${m.cam ? '<i class="mediacam"></i>' : ''}</span>
    <span class="droptext"><strong>${esc(m.file.name)}</strong><small class="muted">${esc(sub)}</small>
      ${m.error ? `<small class="error">${m.error}</small>` : ''}</span>
    <button type="button" class="iconbtn" data-unmedia="${m.key}" aria-label="Tirar ${esc(m.file.name)}" ${S.uploading ? 'disabled' : ''}>✕</button></li>`;
}
function syncDrop() {
  const kind = newKind(), photo = PHOTO_KINDS.includes(kind), n = S.files.length;
  $('#file').accept = photo ? 'video/*,image/jpeg,image/png,image/webp' : 'video/*';
  const list = $('#media-list');
  list.hidden = !n;
  list.innerHTML = S.files.map(mediaRow).join('');
  list.querySelectorAll('video').forEach(v => {
    const m = S.files.find(x => x.key === +v.closest('[data-media]').dataset.media);
    v.onloadedmetadata = () => { if (m && m.dur == null && isFinite(v.duration)) { m.dur = v.duration; v.closest('li').outerHTML = mediaRow(m); } };
  });
  $('#drop-title').textContent = n ? (photo ? 'Mais vídeos ou fotos' : 'Mais vídeos') : photo ? 'Escolher os vídeos ou as fotos' : 'Escolher os vídeos';
  $('#drop-sub').textContent = n ? 'Cada um vira uma pipeline' : photo
    ? `MP4 ou MOV, ou fotos JPEG ou PNG com ${PHOTO_TIP[kind]}. Cada um vira uma pipeline.` : 'MP4 ou MOV, como sai da câmera do celular. Cada um vira uma pipeline.';
  $('#rec-sub').textContent = kind === 'cadastro' ? 'Pela câmera do aparelho' : 'Pela câmera do aparelho, com a frontal junto quando der';
  const note = $('#media-note');
  note.hidden = n < 2;
  note.textContent = n < 2 ? '' : `${n} ${photo ? 'mídias' : 'vídeos'}: cada um vira uma pipeline, com as mesmas opções de baixo${
    kind === 'cadastro' ? '' : ' (o valor pago vale para cada um)'}. Eles sobem um de cada vez.`;
  $('#send').textContent = kind === 'deck' ? expSend()
    : (kind === 'cadastro' ? 'Enviar e cadastrar' : kind === 'lacrados' ? 'Enviar e registrar' : 'Enviar e processar') + (n > 1 ? ` (${n})` : '');
  // a foto não gera vídeo: some o grupo do vídeo
  document.querySelectorAll('#new-form [data-video]').forEach(el => {
    el.hidden = !el.dataset.kinds.split(' ').includes(kind) || photoPicked();
  });
  if (kind === 'lacrados') syncPaidNote();
}
function addMedia(files, extra = {}) {
  const list = [...files || []].filter(Boolean);
  if (!list.length) return;
  for (const f of list) S.files.push({ key: ++mediaSeq, file: f, url: URL.createObjectURL(f), dur: extra.dur ?? null, cam: null, offset: 0, ...extra });
  syncDrop();
  $('#new-error').hidden = true;
}
const pickFile = f => addMedia([f]);  // o vídeo compartilhado da galeria entra como mais um
function dropMedia(key) {
  const m = S.files.find(x => x.key === key);
  if (!m) return;
  URL.revokeObjectURL(m.url);
  S.files = S.files.filter(x => x !== m);
  syncDrop();
}
function clearMedia() { S.files.forEach(m => URL.revokeObjectURL(m.url)); S.files = []; syncDrop(); }
$('#file').onchange = e => { addMedia(e.target.files); e.target.value = ''; };
$('#media-list').addEventListener('click', ev => { const b = ev.target.closest('[data-unmedia]'); if (b && !S.uploading) dropMedia(+b.dataset.unmedia); });
const drop = $('#drop');
drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('over'); });
drop.addEventListener('dragleave', () => drop.classList.remove('over'));
drop.addEventListener('drop', e => { e.preventDefault(); drop.classList.remove('over'); addMedia(e.dataTransfer.files); });
function newError(html) { $('#new-error').innerHTML = html; $('#new-error').hidden = false; }
// ---- gravar pelo cardline (docs/design.md, "Várias mídias e gravar"): a câmera de trás e, quando o aparelho deixa, a frontal
// junto, como o Dual do Instagram. Cada câmera grava o próprio arquivo (MediaRecorder): a de trás é o vídeo da pipeline, e a
// frontal vira a camada dela no vídeo (no canto; no Estúdio dá para mudar o lugar, o tamanho ou dividir a tela). O som vai só
// na de trás. Sem as duas ao mesmo tempo (o iPhone, boa parte dos Android), grava uma só, e dá para trocar qual ----
const REC_TYPES = ['video/mp4;codecs=avc1.640028,mp4a.40.2', 'video/mp4;codecs=avc1,mp4a.40.2', 'video/mp4', 'video/webm;codecs=vp9,opus', 'video/webm'];
const recType = () => REC_TYPES.find(t => window.MediaRecorder?.isTypeSupported?.(t)) || '';
const recName = (type, tag = '') => { const d = new Date(), p = n => String(n).padStart(2, '0');
  return `gravacao-${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}${tag}.${/mp4/.test(type) ? 'mp4' : 'webm'}`; };
async function openRecorder() {
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
    notice('Não dá para gravar aqui', location.protocol === 'https:' ? 'Este navegador não grava vídeo pela página. Grave com a câmera do aparelho e escolha o vídeo.'
      : 'A câmera só abre pelo endereço seguro (https://cardline.com.br). Pela rede de casa, grave com a câmera do aparelho e escolha o vídeo.');
    return;
  }
  const canDual = newKind() !== 'cadastro';  // o cadastro não gera vídeo: a frontal não teria onde aparecer
  let back = null, front = null, facing = 'environment', dual = false, dualOk = false, recs = [], t0 = 0, tick = 0, lock = null, result = null;
  $('#dlgbody').innerHTML = `<div class="recview" id="recview">
    <header class="ed-top"><button class="iconbtn close" type="button" data-close aria-label="Fechar sem gravar">✕</button>
      <div class="ed-title"><h2 id="rec-title">Gravar</h2><span class="ed-state" id="rec-state" aria-live="polite">Abrindo a câmera…</span></div>
      <button type="button" class="btn ghost small" id="rec-dual" aria-pressed="false" aria-label="Gravar com as duas câmeras" hidden>2 câmeras</button></header>
    <div class="recstage" id="rec-stage"><video class="recmain" id="rec-main" playsinline muted autoplay></video>
      <video class="recpip" id="rec-pip" playsinline muted autoplay hidden></video>
      <video class="recreview" id="rec-review" playsinline controls hidden></video></div>
    <div class="recbar" id="rec-bar">
      <button type="button" class="iconbtn" id="rec-flip" aria-label="Trocar de câmera" title="Trocar de câmera">${ICON('<path d="M4 8h3l1.6-2.2h6.8L17 8h3v11H4z"/><path d="M9.5 13.5a2.5 2.5 0 0 0 4.6 1.3M14.5 12.5a2.5 2.5 0 0 0-4.6-1.3"/>')}</button>
      <button type="button" class="recbtn" id="rec-go" aria-label="Começar a gravar" disabled><i></i></button>
      <span class="recspace"></span></div>
    <div class="recdone" id="rec-done" hidden><button type="button" class="btn ghost" id="rec-again">Gravar de novo</button>
      <button type="button" class="btn" id="rec-use">Usar este vídeo</button></div></div>`;
  $('#dlg').className = 'dlg eddlg recdlg';
  if (!$('#dlg').open) $('#dlg').showModal();
  const q = s => $('#dlgbody').querySelector(s), state = t => { q('#rec-state').textContent = t; };
  const stop = s => s?.getTracks().forEach(t => t.stop());
  const live = s => !!s && s.getVideoTracks().every(t => t.readyState === 'live' && !t.muted);
  async function open() {
    stop(back); stop(front); back = front = null;
    try {
      back = await navigator.mediaDevices.getUserMedia({ audio: true, video: { facingMode: { ideal: facing },
        width: { ideal: 1920 }, height: { ideal: 1080 }, frameRate: { ideal: 30 } } });
    } catch (e) {
      state('');
      q('#rec-stage').innerHTML = `<p class="recmsg">${e.name === 'NotAllowedError' ? 'A câmera foi negada. Libere a câmera e o microfone para o cardline nas permissões do navegador e abra de novo.'
        : `A câmera não abriu (${esc(e.message || e.name)}).`}</p>`;
      return;
    }
    q('#rec-main').srcObject = back;
    if (canDual && facing === 'environment' && dual !== null) {  // tenta a frontal junto: vale se as duas continuam vivas
      front = await frontCamera(back);
      if (front) await new Promise(r => setTimeout(r, 700));
      dualOk = !!front && live(back) && live(front);
      if (!dualOk) { stop(front); front = null; if (!live(back)) return open(); }
      if (dual === false && dualOk && !open.asked) { dual = true; open.asked = true; }  // na primeira vez, já liga
    }
    q('#rec-dual').hidden = !dualOk;
    syncPip();
    q('#rec-go').disabled = false;
    state(dualOk && dual ? 'A frontal entra no canto do vídeo' : canDual && facing === 'environment' && !dualOk
      ? 'Este aparelho não grava as duas câmeras juntas' : 'Pronto para gravar');
  }
  async function frontCamera(main) {  // a frontal pelo lado (facingMode); sem ele (webcam, câmera sem lado), outra câmera do aparelho
    const size = { width: { ideal: 1280 }, height: { ideal: 720 } };
    try { return await navigator.mediaDevices.getUserMedia({ video: { facingMode: { exact: 'user' }, ...size } }); } catch { /* tenta pelo aparelho */ }
    const mainId = main.getVideoTracks()[0]?.getSettings().deviceId;
    const others = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput' && d.deviceId && d.deviceId !== mainId)
      .sort((a, b) => /front|frontal|user|selfie/i.test(b.label) - /front|frontal|user|selfie/i.test(a.label));
    for (const d of others.slice(0, 2)) {
      try { return await navigator.mediaDevices.getUserMedia({ video: { deviceId: { exact: d.deviceId }, ...size } }); } catch { /* a próxima */ }
    }
    return null;
  }
  function syncPip() {
    const on = !!(front && dual && dualOk);
    q('#rec-pip').hidden = !on;
    q('#rec-dual').setAttribute('aria-pressed', on);
    q('#rec-dual').textContent = on ? '2 câmeras' : '1 câmera';
    q('#rec-pip').srcObject = on ? front : null;
    q('#rec-flip').style.visibility = on ? 'hidden' : '';  // some sem tirar o lugar: o botão de gravar fica no meio
    q('#rec-main').classList.toggle('mirror', facing === 'user');
  }
  function clock() {
    const s = Math.floor((performance.now() - t0) / 1000);
    q('#rec-title').textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
  }
  function record() {
    const type = recType(), list = [{ stream: back, bits: 10e6 }];
    if (front && dual && dualOk) list.push({ stream: new MediaStream(front.getVideoTracks()), bits: 2.5e6 });
    recs = list.map(({ stream, bits }) => {
      const r = new MediaRecorder(stream, { ...(type ? { mimeType: type } : {}), videoBitsPerSecond: bits });
      const x = { r, parts: [], at: 0 };
      r.ondataavailable = e => { if (e.data.size) x.parts.push(e.data); };
      r.onstart = () => { x.at = performance.now(); };
      return x;
    });
    recs.forEach(x => x.r.start(1000));
    t0 = performance.now();
    tick = setInterval(clock, 250);
    clock();
    navigator.wakeLock?.request('screen').then(l => { lock = l; }).catch(() => {});
    q('#rec-go').classList.add('on');
    q('#rec-go').setAttribute('aria-label', 'Parar de gravar');
    q('#rec-flip').disabled = true;
    q('#rec-dual').disabled = true;
    q('.close').hidden = true;
    state('Gravando');
  }
  async function finish() {
    clearInterval(tick);
    lock?.release().catch(() => {}); lock = null;
    await Promise.all(recs.map(x => new Promise(res => { x.r.onstop = res; x.r.stop(); })));
    const type = recs[0].r.mimeType || recType() || 'video/webm', name = recName(type);
    const file = new File(recs[0].parts, name, { type: type.split(';')[0] });
    const cam = recs[1] ? new File(recs[1].parts, recName(type, '-frontal'), { type: type.split(';')[0] }) : null;
    result = { file, cam, offset: recs[1] ? (recs[1].at - recs[0].at) / 1000 : 0, dur: (performance.now() - t0) / 1000 };
    stop(back); stop(front); back = front = null;
    const rv = q('#rec-review');
    rv.src = URL.createObjectURL(file);
    rv.hidden = false;
    q('#rec-main').hidden = q('#rec-pip').hidden = true;
    q('#rec-bar').hidden = true;
    q('#rec-done').hidden = false;
    q('.close').hidden = false;
    q('#rec-title').textContent = 'Gravado';
    state(`${mmss(result.dur)} · ${mb(file.size + (cam?.size || 0))}${cam ? ' · com a câmera frontal' : ''}`);
  }
  q('#rec-go').onclick = () => { if (recs.length && recs[0].r.state === 'recording') finish(); else record(); };
  q('#rec-flip').onclick = () => { facing = facing === 'environment' ? 'user' : 'environment'; q('#rec-go').disabled = true; open(); };
  q('#rec-dual').onclick = () => { dual = !dual; syncPip(); state(dual ? 'A frontal entra no canto do vídeo' : 'Só a câmera de trás'); };
  q('#rec-again').onclick = () => {
    URL.revokeObjectURL(q('#rec-review').src);
    result = null; recs = [];
    q('#rec-review').hidden = true; q('#rec-review').removeAttribute('src');
    q('#rec-main').hidden = false; q('#rec-bar').hidden = false; q('#rec-done').hidden = true;
    q('#rec-go').classList.remove('on'); q('#rec-go').setAttribute('aria-label', 'Começar a gravar');
    q('#rec-flip').disabled = false; q('#rec-dual').disabled = false;
    q('#rec-title').textContent = 'Gravar';
    open();
  };
  q('#rec-use').onclick = () => { const x = result; result = null; $('#dlg').close(); if (x) addMedia([x.file], { cam: x.cam, offset: x.offset, dur: x.dur }); };
  $('#dlg').addEventListener('close', () => {
    clearInterval(tick);
    recs.forEach(x => { if (x.r.state !== 'inactive') x.r.stop(); });
    stop(back); stop(front);
    lock?.release().catch(() => {});
    const rv = q('#rec-review');
    if (rv?.src) URL.revokeObjectURL(rv.src);
  }, { once: true });
  open();
}
$('#rec-open').onclick = openRecorder;
// o vídeo vai em partes (o Cloudflare, no plano grátis, recusa requisições com mais de 100 MB), cada uma com até
// 3 tentativas; uma parte que o servidor já tinha (a resposta se perdeu) não é enviada de novo
function sendPart(url, blob, onProgress) {  // XHR: o fetch não informa o progresso do envio
  return new Promise((resolve, reject) => {
    const xhr = S.xhr = new XMLHttpRequest();
    xhr.open('PUT', url);
    xhr.setRequestHeader('Content-Type', 'application/octet-stream');
    xhr.upload.onprogress = e => onProgress(e.loaded);
    xhr.onload = () => {
      let body = null; try { body = JSON.parse(xhr.responseText); } catch {}
      if (xhr.status >= 200 && xhr.status < 300) { resolve(body); return; }
      const d = body?.detail;
      reject(Object.assign(new Error(typeof d === 'string' ? d : d?.message || `Falha no envio (${xhr.status}).`), { status: xhr.status, detail: d }));
    };
    xhr.onerror = () => reject(Object.assign(new Error('Falha de conexão durante o envio.'), { network: true }));
    xhr.send(blob);
  });
}
async function uploadVideo(file, onProgress) {
  const { id, chunk } = await api('/api/uploads', json({ filename: file.name, size: file.size }));
  let offset = 0;
  while (offset < file.size) {
    for (let attempt = 1; ; attempt++) {
      try {
        offset = (await sendPart(`/api/uploads/${id}?offset=${offset}`, file.slice(offset, offset + chunk), n => onProgress(offset + n))).size;
        break;
      } catch (e) {
        if (e.status === 409 && e.detail?.size != null) { offset = e.detail.size; break; }
        if (!(e.network || e.status >= 500) || attempt >= 3) throw e;
        await new Promise(r => setTimeout(r, 2000 * attempt));
      }
    }
  }
  return id;
}
// as opções do formulário, iguais para todas as mídias (a foto não gera vídeo, então ela vai sem as opções dele)
function newParams(file) {
  const paidRaw = $('#paid').value.trim(), paid = paidRaw ? parseMoney(paidRaw) : null, kind = newKind(), photo = isPhoto(file);
  const params = new URLSearchParams({ filename: file.name, kind, verify: $('#opt-verify').checked, game: S.game,
    detect_foil: $('#opt-foil').checked && kind !== 'lacrados' && !$('#foil-row').hidden,
    partners: kind === 'abertura' && $('#opt-partners').checked });
  if (kind === 'abertura' || kind === 'lacrados') {
    const v = newVideo, video = v.overlay && !photo;  // a foto não gera vídeo
    params.set('paid_currency', newCurrency);
    params.set('overlay', video);
    params.set('narration', video && v.narration);
    if (video && v.narration) params.set('narration_mode', v.narration_mode);
    params.set('mute', video && v.mute);
    if (video && v.music) { params.set('music', v.music); params.set('music_volume', v.music_volume); }
    params.set('brand', v.brand || !canDropBrand());
    params.set('currency', newCurrency);
    if (paid != null) params.set('paid', paid);
    params.set('logo', video ? v.logo || '' : '');
    const colors = video && colorsParam(v.colors);
    if (colors) params.set('colors', colors);
    if (video && v.layout) params.set('layout', JSON.stringify(v.layout));  // o lugar dos logos mexidos no quadro
    if (video && v.timeline && (v.timeline.intro != null || v.timeline.outro != null)) params.set('timeline', JSON.stringify(v.timeline));  // a capa e o resumo
    if (kind === 'abertura') { params.set('top_cards', video && v.top_cards); params.set('list_progress', video && v.list_progress); }
    if (kind === 'abertura' && $('#from-sealed').value) { params.set('sealed_id', $('#from-sealed').value); params.set('sealed_qty', $('#from-sealed-qty').value || 1); }
  }
  const hint = kind === 'cadastro' ? newSets.join(',') : $('#new-set').value;
  if (hint) params.set(kind === 'cadastro' && newSetsAuto ? 'more_sets' : 'set_hint', hint);  // no cadastro automático, os sets entram a mais
  if (kind === 'cadastro' && newMode && !photo) params.set('video_mode', newMode);
  if (kind === 'cadastro') {  // as listas em que as cartas entram, além da coleção (ou só elas, com a coleção desligada)
    if (!$('#opt-collection').checked) params.set('collection', 'false');
    const ids = newLists.filter(k => k !== 'new');
    if (ids.length) params.set('lists', ids.join(','));
    if (newListDraft && newLists.includes('new')) { params.set('new_list', newListDraft.name); params.set('new_list_kind', newListDraft.kind); }
  }
  return params;
}
$('#new-form').onsubmit = async ev => {
  ev.preventDefault();
  if (S.uploading) return;
  const kind = newKind();
  if (kind === 'deck') {  // exportar: nada para enviar, só a lista, o formato e o fundo
    if (!EXP.list) { newError('Escolha a lista.'); return; }
    if (expBg() === 'foto' && !EXP.photo) { newError('Escolha a imagem de fundo.'); return; }
    $('#send').disabled = true; $('#new-error').hidden = true;
    try {
      await exportList(EXP.list, EXP.output, expBg(), EXP.photo, EXP.style, EXP.template, expFormat(), EXP.sleeve); EXP.photo = null; $('#exp-photo').value = '';
      if (EXP.output === 'image' && S.me?.prefs) S.me.prefs = { ...S.me.prefs, deck_format: expFormat() };
    }
    catch (e) { newError(esc(e.message)); }
    $('#send').disabled = false;
    return;
  }
  if (!S.files.length) { newError({ cadastro: 'Escolha o vídeo ou a foto das cartas.', lacrados: 'Escolha o vídeo ou a foto dos boosters.' }[kind]
    || 'Escolha o vídeo da abertura.'); return; }
  if (!PHOTO_KINDS.includes(kind) && S.files.some(m => isPhoto(m.file))) { newError('A abertura precisa do vídeo: a foto vale no cadastro de coleção e nos selados.'); return; }
  const paidRaw = $('#paid').value.trim();
  if (paidRaw && parseMoney(paidRaw) == null) { newError('Valor pago inválido.'); return; }
  const queue = [...S.files], many = queue.length > 1, made = [], fails = [];
  let held = 0, listIds = null;  // a lista nova do cadastro nasce no primeiro envio; os outros entram nela
  S.uploading = true; $('#upload').hidden = false; $('#send').disabled = true; $('#new-error').hidden = true;
  syncDrop();
  for (const [k, m] of queue.entries()) {
    const total = m.file.size + (m.cam?.size || 0), lead = many ? `${k + 1} de ${queue.length} · ` : '';
    const show = sent => {
      const p = total ? Math.min(1, sent / total) : 0;
      $('#upload-bar').style.width = `${(p * 100).toFixed(1)}%`;
      $('#upload-text').textContent = lead + (p < 1 ? `Enviando ${(p * 100).toFixed(0)}% (${(sent / 1048576).toFixed(0)} de ${(total / 1048576).toFixed(0)} MB)`
        : isPhoto(m.file) ? 'Conferindo a foto…' : 'Conferindo o vídeo…');
    };
    m.error = null;
    show(0);
    const params = newParams(m.file), ups = [];
    if (listIds) { params.delete('new_list'); params.delete('new_list_kind'); params.set('lists', listIds.join(',')); }
    try {
      ups.push(await uploadVideo(m.file, show));
      params.set('upload', ups[0]);
      if (m.cam && params.get('overlay') === 'true') {  // a câmera frontal: só a abertura e os selados geram vídeo
        ups.push(await uploadVideo(m.cam, n => show(m.file.size + n)));
        params.set('camera2', ups[1]);
        params.set('camera2_offset', (m.offset || 0).toFixed(3));
      }
      show(total);
      const body = await api('/api/runs?' + params, { method: 'POST' });
      ups.length = 0;
      if (body.lists?.length && params.has('new_list')) listIds = body.lists;
      if (S.me && body.prefs) S.me.prefs = body.prefs;  // a próxima nova pipeline começa com estas opções
      if (body.held) held++;
      made.push(body.id);
      URL.revokeObjectURL(m.url);
      S.files = S.files.filter(x => x !== m);
    } catch (e) {
      m.error = e.detail?.run_id ? `${esc(e.detail.message)} <a href="#/pipelines/${e.detail.run_id}">Abrir pipeline #${e.detail.run_id}</a>` : esc(e.message);
      fails.push(m);
      ups.forEach(id => api(`/api/uploads/${id}`, { method: 'DELETE' }).catch(() => {}));  // não deixa o vídeo parado no servidor
    }
    syncDrop();
  }
  S.uploading = false; S.xhr = null; $('#upload').hidden = true;
  loadQuota();
  if (!fails.length) {
    $('#new-form').reset();
    clearMedia();
    location.hash = made.length === 1 ? `#/pipelines/${made[0]}` : '#/pipelines';
    if (held) notice(held === 1 ? 'Uma pipeline ficou aguardando' : `${held} pipelines ficaram aguardando`,
      'O limite de hoje do plano já foi usado: coloque para rodar quando ele liberar.');
    await refresh();
  } else {
    syncDrop();
    newError(fails.length === 1 && !many ? fails[0].error : made.length
      ? `${made.length} ${made.length === 1 ? 'pipeline criada' : 'pipelines criadas'}; ${fails.length === 1 ? 'uma mídia não foi' : `${fails.length} mídias não foram`}: veja na lista.`
      : 'Nenhuma mídia foi enviada: veja o motivo de cada uma na lista.');
    if (made.length) refresh();
  }
  syncNewQuota();
};
window.addEventListener('beforeunload', e => { if (S.uploading) e.preventDefault(); });
// "Compartilhar" um vídeo da galeria para o cardline instalado: o service worker (sw.js) o guardou no aparelho, e aqui
// ele vira o arquivo escolhido da Nova pipeline. Vale por 6 h (o mesmo prazo dos envios pela metade).
async function takeSharedVideo() {
  if (!('caches' in window) || RO()) return false;
  let file = null;
  try {
    const cache = await caches.open('cardline-compartilhado'), res = await cache.match('/compartilhado');
    if (!res) return false;
    await cache.delete('/compartilhado');
    if (Date.now() - Number(res.headers.get('X-Hora')) < 6 * 3600e3) {
      file = new File([await res.blob()], decodeURIComponent(res.headers.get('X-Nome') || 'video.mp4'), { type: res.headers.get('Content-Type') || 'video/mp4' });
    }
  } catch (e) { console.warn(e); }
  if (!file) return false;
  history.replaceState(null, '', location.pathname + location.search + '#/nova');
  await route();
  pickFile(file);
  return true;
}

// ---- gráfico: gasto vs valor das cartas ----
const SERIES = [  // cor segue a série (slots validados), nunca a posição
  { key: 'spent', label: 'Gasto', color: 'var(--s-spent)' },
  { key: 'open', label: 'Valor na abertura', color: 'var(--s-open)' },
  { key: 'now', label: 'Valor hoje', color: 'var(--s-now)' },
];
const runTime = r => new Date(r.recorded_at || r.created_at).getTime();
function chartPoints() {
  const runs = S.runs.filter(r => r.kind === 'abertura' && r.paid_usd != null && r.value_now != null && r.n_cards)
    .sort((a, b) => runTime(a) - runTime(b));
  const pts = [{ label: 'início', spent: 0, open: 0, now: 0 }];
  let spent = 0, open = 0, now = 0;
  for (const r of runs) {
    spent += r.paid_usd; open += r.value_open ?? 0; now += r.value_now ?? 0;
    pts.push({ label: `#${r.id}`, run: r, spent, open, now });
  }
  return pts;
}
function niceStep(max, n = 4) {
  const raw = max / n, mag = 10 ** Math.floor(Math.log10(raw)), f = raw / mag;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * mag;
}
function renderChart() {
  const wrap = $('#chart');
  patch($('#chart-legend'), SERIES.map(s => `<li><i style="--c:${s.color}"></i>${s.label}</li>`).join(''));
  const pts = chartPoints(), rate = S.meta.rates[S.cur] ?? 1;
  if (pts.length < 2) {
    patch(wrap, '<p class="muted chartempty">Informe o valor pago nas pipelines para comparar o gasto com o valor das cartas.</p>');
    patch($('#chart-table'), '');
    return;
  }
  if (!chartWidth) return;  // ainda sem layout: o ResizeObserver chama de novo
  const W = Math.max(280, chartWidth), H = 210, m = { l: 66, r: 96, t: 12, b: 28 };
  const pw = W - m.l - m.r, ph = H - m.t - m.b;
  const top = (() => { const max = Math.max(...pts.flatMap(p => SERIES.map(s => p[s.key]))) * rate || 1; const st = niceStep(max); return { st, v: Math.ceil(max / st) * st }; })();
  const x = i => m.l + i * pw / (pts.length - 1);
  const y = usd => m.t + ph - usd * rate / top.v * ph;
  const digits = top.st < 1 ? 2 : Number.isInteger(top.st) ? 0 : 1;  // passo 2,5 → 7,5 e não "8"
  const tickFmt = v => `${sym(S.cur)} ${v.toLocaleString('pt-BR', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
  let svg = '';
  for (let v = 0; v <= top.v + 1e-9; v += top.st) {
    const yy = (m.t + ph - v / top.v * ph).toFixed(1);
    svg += `<line class="grid" x1="${m.l}" x2="${W - m.r}" y1="${yy}" y2="${yy}"/><text class="tick" x="${m.l - 8}" y="${yy}" text-anchor="end" dominant-baseline="middle">${tickFmt(v)}</text>`;
  }
  const every = Math.ceil(pts.length / Math.max(2, Math.floor(pw / 56)));
  pts.forEach((p, i) => { if (i % every === 0 || i === pts.length - 1) svg += `<text class="tick" x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle">${esc(p.label)}</text>`; });
  const now = SERIES.find(s => s.key === 'now') || SERIES[0];  // a área fica sob o valor de hoje
  svg += areaUnder(`chart-${now.key}`, pts.map((p, i) => [x(i), y(p[now.key])]), now.color, m.t + ph);
  for (const s of SERIES) svg += `<polyline points="${pts.map((p, i) => `${x(i).toFixed(1)},${y(p[s.key]).toFixed(1)}`).join(' ')}" fill="none" stroke="${s.color}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>`;
  const last = pts.at(-1), lx = x(pts.length - 1);
  for (const s of SERIES) svg += `<circle cx="${lx.toFixed(1)}" cy="${y(last[s.key]).toFixed(1)}" r="4.5" fill="${s.color}" stroke="var(--dot-ring)" stroke-width="2"/>`;
  const placed = [];  // rótulos no fim só onde não colidem; o resto fica na legenda, tooltip e tabela
  for (const s of [SERIES[0], SERIES[2], SERIES[1]]) {
    const yy = y(last[s.key]);
    if (placed.every(l => Math.abs(l - yy) >= 15)) { placed.push(yy); svg += `<text class="endlabel" x="${(lx + 10).toFixed(1)}" y="${yy.toFixed(1)}" dominant-baseline="middle">${money(last[s.key])}</text>`; }
  }
  const summary = `Acumulado: gasto ${money(last.spent)}, cartas valiam ${money(last.open)} na abertura e valem ${money(last.now)} hoje.`;
  const changed = patch(wrap, `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" tabindex="0" aria-label="${esc(summary)} Use as setas para ver cada abertura.">${svg}
    <line class="xhair" id="xhair" y1="${m.t}" y2="${m.t + ph}" visibility="hidden"/><rect x="${m.l - 12}" y="0" width="${pw + 24}" height="${H}" fill="transparent"/></svg>
    <div class="tip" id="chart-tip" hidden></div>`);
  renderChartTable(pts);
  if (!changed) return;
  const el = wrap.querySelector('svg'), tip = $('#chart-tip'), hair = $('#xhair');
  let idx = pts.length - 1;
  const show = i => {
    idx = Math.max(0, Math.min(pts.length - 1, i));
    const p = pts[idx], xx = x(idx);
    hair.setAttribute('x1', xx); hair.setAttribute('x2', xx); hair.setAttribute('visibility', 'visible');
    tip.replaceChildren();
    const head = document.createElement('div'); head.className = 't-head';
    head.textContent = p.run ? `Até a pipeline #${p.run.id} · ${dt(p.run.recorded_at || p.run.created_at)}` : 'Início';
    tip.append(head);
    for (const s of SERIES) {
      const row = document.createElement('div'); row.className = 't-row';
      const key = document.createElement('i'); key.style.setProperty('--c', s.color);
      const val = document.createElement('b'); val.textContent = money(p[s.key]);
      const name = document.createElement('span'); name.textContent = s.label;
      row.append(key, val, name); tip.append(row);
    }
    if (p.run) {
      const foot = document.createElement('div'); foot.className = 't-row t-foot';
      const val = document.createElement('b'); val.textContent = money(p.now - p.spent, true); val.className = cls(p.now - p.spent);
      const name = document.createElement('span'); name.textContent = 'resultado acumulado';
      foot.append(val, name); tip.append(foot);
    }
    tip.hidden = false;
    const tw = tip.offsetWidth;
    tip.style.left = `${Math.max(0, Math.min(W - tw, xx + 12 + tw > W ? xx - 12 - tw : xx + 12))}px`;  // sempre dentro do gráfico
  };
  const hide = () => { tip.hidden = true; hair.setAttribute('visibility', 'hidden'); };
  const nearest = ev => { const r = el.getBoundingClientRect(); return Math.round((ev.clientX - r.left - m.l) / (pw / (pts.length - 1))); };
  el.addEventListener('pointermove', ev => show(nearest(ev)));
  el.addEventListener('pointerdown', ev => show(nearest(ev)));
  el.addEventListener('pointerleave', hide);
  el.addEventListener('focus', () => show(idx));
  el.addEventListener('blur', hide);
  el.addEventListener('keydown', ev => {
    if (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') { ev.preventDefault(); show(idx + (ev.key === 'ArrowRight' ? 1 : -1)); }
    if (ev.key === 'Escape') hide();
  });
}
function renderChartTable(pts) {
  const rows = pts.filter(p => p.run).map(p => p.run);
  const tot = rows.reduce((a, r) => ({ paid: a.paid + r.paid_usd, open: a.open + (r.value_open ?? 0), now: a.now + r.value_now }), { paid: 0, open: 0, now: 0 });
  const line = (label, date, paid, open, now) => `<td>${label}</td><td>${date}</td><td class="r">${money(paid)}</td><td class="r">${money(open)}</td><td class="r">${money(now)}</td><td class="r ${cls(now - paid)}">${money(now - paid, true)}</td>`;
  patch($('#chart-table'), `<table><thead><tr><th>Abertura</th><th>Data</th><th class="r">Pago</th><th class="r">Na abertura</th><th class="r">Hoje</th><th class="r">Resultado</th></tr></thead>
    <tbody>${rows.map(r => `<tr>${line(`<a href="#/pipelines/${r.id}">#${r.id}</a>`, dtShort(r.recorded_at || r.created_at), r.paid_usd, r.value_open, r.value_now)}</tr>`).join('')}</tbody>
    <tfoot><tr>${line('Total', '', tot.paid, tot.open, tot.now)}</tr></tfoot></table>`);
}
// redesenha quando a largura real do painel muda (layout inicial, rotação do celular, janela)
let chartWidth = 0;
new ResizeObserver(([entry]) => {
  const w = Math.round(entry.contentRect.width);
  if (Math.abs(w - chartWidth) > 2) { chartWidth = w; if (S.meta) renderChart(); }
}).observe($('#chart'));

// ---- gráficos por data (valor da coleção, visualizações): um ponto por dia, eixo de tempo proporcional ----
const chartWidths = new Map();
function watchWidth(el, render) {  // redesenha quando a largura real do painel muda
  new ResizeObserver(([entry]) => {
    const w = Math.round(entry.contentRect.width);
    if (Math.abs(w - (chartWidths.get(el) || 0)) > 2) { chartWidths.set(el, w); if (S.meta) render(); }
  }).observe(el);
}
const dayLabel = d => d.split('-').reverse().slice(0, 2).join('/');  // "2026-10-08" → "08/10"
const dayShort = d => { const [y, m, dd] = d.split('-'); return `${dd}/${m}/${y.slice(2)}`; };  // "2026-10-08" → "08/10/26"
const dayTime = d => new Date(`${d}T12:00:00`).getTime();
// rows: [{ day: 'AAAA-MM-DD', v: { chave: valor } }]; display: valor → unidade do eixo; fmt: valor → texto;
// uma série com `points` é só de marcadores (sem a linha ligando os dias)
// a área sob a linha principal: a cor dela, sumindo para baixo (dá corpo ao gráfico sem pesar). O id vem do gráfico e
// da série, para o HTML não mudar à toa (o patch() redesenharia a cada atualização)
function areaUnder(id, pts, color, base) {
  if (pts.length < 2) return '';
  const d = `M${pts[0][0].toFixed(1)},${base.toFixed(1)} ${pts.map(([a, b]) => `L${a.toFixed(1)},${b.toFixed(1)}`).join(' ')} L${pts.at(-1)[0].toFixed(1)},${base.toFixed(1)}Z`;
  return `<defs><linearGradient id="area-${id}" x1="0" x2="0" y1="0" y2="1"><stop offset="0" style="stop-color:${color};stop-opacity:.26"/>
    <stop offset="1" style="stop-color:${color};stop-opacity:0"/></linearGradient></defs><path class="area" d="${d}" fill="url(#area-${id})"/>`;
}
function timeChart({ wrap, rows, series, display, fmt, axis, what, minStep = 0 }) {
  const width = chartWidths.get(wrap);
  if (!width) return false;
  // no mínimo 200 px: o detalhe da carta, no celular de 320 px, tem uns 240 px
  const W = Math.max(200, width), H = 210, m = { l: 66, r: 92, t: 12, b: 28 };
  const pw = W - m.l - m.r, ph = H - m.t - m.b;
  const t0 = dayTime(rows[0].day), span = dayTime(rows.at(-1).day) - t0 || 1;
  const x = i => rows.length === 1 ? m.l + pw / 2 : m.l + (dayTime(rows[i].day) - t0) / span * pw;
  const max = Math.max(...rows.flatMap(r => series.map(s => display(r.v[s.key] ?? 0)))) || 1;
  const st = Math.max(minStep, niceStep(max)), top = Math.ceil(max / st) * st;
  const y = v => m.t + ph - display(v) / top * ph;
  let svg = '';
  for (let v = 0; v <= top + 1e-9; v += st) {
    const yy = (m.t + ph - v / top * ph).toFixed(1);
    svg += `<line class="grid" x1="${m.l}" x2="${W - m.r}" y1="${yy}" y2="${yy}"/><text class="tick" x="${m.l - 8}" y="${yy}" text-anchor="end" dominant-baseline="middle">${axis(v, st)}</text>`;
  }
  let lastX = -1e9;  // datas no eixo só onde cabem (a última sempre)
  rows.forEach((r, i) => {
    const xx = x(i);
    if (xx - lastX >= 48 && (i === rows.length - 1 || x(rows.length - 1) - xx >= 48)) { svg += `<text class="tick" x="${xx.toFixed(1)}" y="${H - 8}" text-anchor="middle">${dayLabel(r.day)}</text>`; lastX = xx; }
    else if (i === rows.length - 1) svg += `<text class="tick" x="${xx.toFixed(1)}" y="${H - 8}" text-anchor="middle">${dayLabel(r.day)}</text>`;
  });
  const dots = pw / rows.length >= 14;  // com espaço, um marcador por dia; apertado (celular, muitos dias), só o último
  const main = series.find(s => !s.points), mi = main ? rows.map((r, i) => r.v[main.key] != null ? i : -1).filter(i => i >= 0) : [];
  if (mi.length > 1) svg += areaUnder(`${wrap.id}-${main.key}`, mi.map(i => [x(i), y(rows[i].v[main.key])]), main.color, m.t + ph);
  for (const s of series) {
    const idx = rows.map((r, i) => r.v[s.key] != null ? i : -1).filter(i => i >= 0);
    if (idx.length > 1 && !s.points) svg += `<polyline points="${idx.map(i => `${x(i).toFixed(1)},${y(rows[i].v[s.key]).toFixed(1)}`).join(' ')}" fill="none" stroke="${s.color}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>`;
    for (const i of dots || s.points ? idx : idx.slice(-1)) {
      const end = i === idx.at(-1) || s.points;  // o ponto de hoje (e os de compra) maiores; os do caminho, discretos
      svg += `<circle cx="${x(i).toFixed(1)}" cy="${y(rows[i].v[s.key]).toFixed(1)}" r="${end ? 4.5 : 2.5}" fill="${s.color}" stroke="var(--dot-ring)" stroke-width="${end ? 2 : 1}"/>`;
    }
  }
  const placed = [];  // rótulo no fim de cada linha só onde não colide; o resto fica na legenda, tooltip e tabela
  for (const s of series) {
    const i = rows.map(r => r.v[s.key]).findLastIndex(v => v != null);
    if (i < 0) continue;
    const yy = y(rows[i].v[s.key]);
    if (placed.every(l => Math.abs(l - yy) >= 15)) { placed.push(yy); svg += `<text class="endlabel" x="${(x(i) + 10).toFixed(1)}" y="${yy.toFixed(1)}" dominant-baseline="middle">${fmt(rows[i].v[s.key])}</text>`; }
  }
  const last = rows.at(-1);
  const summary = `${what}: ${series.map(s => `${s.label} ${fmt(last.v[s.key])}`).join(', ')} em ${dayLabel(last.day)}.`;
  const changed = patch(wrap, `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" tabindex="0" aria-label="${esc(summary)} Use as setas para ver cada dia.">${svg}
    <line class="xhair" y1="${m.t}" y2="${m.t + ph}" visibility="hidden"/><rect x="${m.l - 12}" y="0" width="${pw + 24}" height="${H}" fill="transparent"/></svg>
    <div class="tip" hidden></div>`);
  if (!changed) return true;
  const el = wrap.querySelector('svg'), tip = wrap.querySelector('.tip'), hair = wrap.querySelector('.xhair');
  let idx = rows.length - 1;
  const show = i => {
    idx = Math.max(0, Math.min(rows.length - 1, i));
    const r = rows[idx], xx = x(idx);
    hair.setAttribute('x1', xx); hair.setAttribute('x2', xx); hair.setAttribute('visibility', 'visible');
    tip.replaceChildren();
    const head = document.createElement('div'); head.className = 't-head';
    head.textContent = new Date(`${r.day}T12:00:00`).toLocaleDateString('pt-BR');
    tip.append(head);
    for (const s of series) {
      const row = document.createElement('div'); row.className = 't-row';
      const key = document.createElement('i'); key.style.setProperty('--c', s.color);
      const val = document.createElement('b'); val.textContent = fmt(r.v[s.key]);
      const name = document.createElement('span'); name.textContent = s.label;
      row.append(key, val, name); tip.append(row);
    }
    tip.hidden = false;
    const tw = tip.offsetWidth;
    tip.style.left = `${Math.max(0, Math.min(W - tw, xx + 12 + tw > W ? xx - 12 - tw : xx + 12))}px`;  // sempre dentro do gráfico
  };
  const hide = () => { tip.hidden = true; hair.setAttribute('visibility', 'hidden'); };
  const nearest = ev => {  // o dia mais perto do ponteiro (os dias não são igualmente espaçados)
    const px = ev.clientX - el.getBoundingClientRect().left;
    return rows.reduce((b, _, i) => Math.abs(x(i) - px) < Math.abs(x(b) - px) ? i : b, 0);
  };
  el.addEventListener('pointermove', ev => show(nearest(ev)));
  el.addEventListener('pointerdown', ev => show(nearest(ev)));
  el.addEventListener('pointerleave', hide);
  el.addEventListener('focus', () => show(idx));
  el.addEventListener('blur', hide);
  el.addEventListener('keydown', ev => {
    if (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') { ev.preventDefault(); show(idx + (ev.key === 'ArrowRight' ? 1 : -1)); }
    if (ev.key === 'Escape') hide();
  });
  return true;
}
const moneyAxis = (v, st) => {  // passo 2,5 → 7,5 e não "8"
  const digits = st < 1 ? 2 : Number.isInteger(st) ? 0 : 1;
  return `${sym(S.cur)} ${v.toLocaleString('pt-BR', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
};
function renderValueChart() {
  const wrap = $('#value-chart');
  const rows = (S.history?.value || []).map(p => ({ day: p.day, cards: p.cards, v: { cards: p.cards_usd, sealed: p.sealed_usd } }));
  const series = [{ key: 'cards', label: 'Cartas', color: 'var(--s-now)' },
    ...(rows.some(r => r.v.sealed) ? [{ key: 'sealed', label: 'Selados', color: 'var(--s-sealed)' }] : [])];
  patch($('#value-legend'), series.length > 1 ? series.map(s => `<li><i style="--c:${s.color}"></i>${s.label}</li>`).join('') : '');
  $('#value-tabledetails').hidden = !rows.length;
  if (!rows.length) {
    patch(wrap, '<p class="muted chartempty">O primeiro ponto aparece quando os preços forem atualizados ou uma pipeline registrar cartas.</p>');
    patch($('#value-table'), '');
    return;
  }
  const rate = () => S.meta.rates[S.cur] ?? 1;
  timeChart({ wrap, rows, series, display: v => v * rate(), fmt: v => money(v), axis: moneyAxis, what: 'Valor da coleção' });
  patch($('#value-table'), `<table><thead><tr><th>Data</th>${series.map(s => `<th class="r">${s.label}</th>`).join('')}<th class="r">Cartas na coleção</th></tr></thead>
    <tbody>${rows.slice().reverse().map(r => `<tr><td>${dayShort(r.day)}</td>${series.map(s => `<td class="r">${money(r.v[s.key])}</td>`).join('')}<td class="r">${fmtInt(r.cards)}</td></tr>`).join('')}</tbody></table>`);
}
watchWidth($('#value-chart'), renderValueChart);
function renderViewsChart() {
  const wrap = $('#views-chart'), data = S.history?.views || [];
  const series = NETS.filter(n => data.some(d => d.views[n.key] != null));  // a rede nomeia a linha: legenda mesmo com uma
  patch($('#views-legend'), series.map(s => `<li><i style="--c:${s.color}"></i>${s.label}</li>`).join(''));
  $('#views-tabledetails').hidden = !data.length;
  if (!data.length) {
    patch(wrap, '<p class="muted chartempty">Os pontos aparecem quando os números dos vídeos forem lidos (↻ Atualizar números, no gráfico acima).</p>');
    patch($('#views-table'), '');
    return;
  }
  const rows = data.map(d => ({ day: d.day, v: d.views }));
  timeChart({ wrap, rows, series, display: v => v, fmt: fmtInt, axis: v => v.toLocaleString('pt-BR'), what: 'Visualizações', minStep: 1 });
  const total = r => series.reduce((t, s) => t + (r.v[s.key] ?? 0), 0);
  patch($('#views-table'), `<table><thead><tr><th>Data</th>${series.map(s => `<th class="r">${s.label}</th>`).join('')}${series.length > 1 ? '<th class="r">Total</th>' : ''}</tr></thead>
    <tbody>${rows.slice().reverse().map(r => `<tr><td>${dayShort(r.day)}</td>${series.map(s => `<td class="r">${fmtInt(r.v[s.key])}</td>`).join('')}${series.length > 1 ? `<td class="r">${fmtInt(total(r))}</td>` : ''}</tr>`).join('')}</tbody></table>`);
}
watchWidth($('#views-chart'), renderViewsChart);
async function loadHistory() {
  try { S.history = await api(`/api/history?game=${S.game}`); } catch (e) { console.warn(e); return; }
  renderValueChart(); renderViewsChart(); renderHomeValue();
}

// ---- tarefas de fundo das Estatísticas: preços e números das redes (rodam no servidor; a página só acompanha) ----
S.tasks = {};
const taskSeen = {};  // tarefas que esta página viu rodando: só delas mostra a mensagem do fim
let taskTimer = null;
const TASK_UI = {
  prices: { btn: '#refresh-prices', status: '#refresh-status', idle: '↻ Atualizar preços', busy: '↻ Atualizando preços…' },
  social: { btn: '#yt-refresh', status: '#yt-refresh-status', idle: '↻ Atualizar números', busy: '↻ Atualizando números…' },
};
function renderTasks() {
  for (const [name, ui] of Object.entries(TASK_UI)) {
    const t = S.tasks[name] || {}, btn = $(ui.btn), status = $(ui.status);
    btn.disabled = !!t.running || !quotaLeft('atualizacao');
    btn.textContent = t.running ? ui.busy : ui.idle;
    const text = t.running ? `${t.message || 'Começando'}…` : taskSeen[name] ? t.message || '' : '';
    patch(status, esc(text) + (text && t.job ? ` <a href="#/atualizacoes/${t.job}">ver na aba Pipelines</a>` : ''));
    status.classList.toggle('taskerr', t.ok === false);
  }
}
async function pollTasks() {
  clearTimeout(taskTimer);
  if (RO()) return;
  let st;
  try { st = await api('/api/tasks'); } catch { return; }
  const finished = Object.keys(st).filter(k => S.tasks[k]?.running && !st[k].running);
  for (const k of Object.keys(st)) if (st[k].running) taskSeen[k] = true;
  S.tasks = st;
  renderTasks();
  if (finished.includes('prices')) { S.meta = await api('/api/meta'); await refresh(true); }
  else if (finished.length) await refresh();
  if (Object.values(st).some(t => t.running)) taskTimer = setTimeout(pollTasks, 1500);
}
async function startTask(name, query = '') {
  try {
    const st = await api(`/api/tasks/${name}${query}`, { method: 'POST' });
    if (st.running) { S.tasks[name] = st; taskSeen[name] = true; renderTasks(); }
  } catch (e) {
    S.tasks[name] = { ...(S.tasks[name] || {}), running: false, ok: false, message: e.message };
    taskSeen[name] = true;
    renderTasks();
    return;
  }
  pollTasks();
}
$('#refresh-prices').onclick = () => startTask('prices');
$('#yt-refresh').onclick = () => startTask('social');

// ---- selados: boosters, caixas e decks fechados, cotados pelo TCGplayer ----
S.sealed = null;
let colTab = store.get('coltab', 'cartas');
function renderColTabs() {
  document.querySelectorAll('[data-coltab]').forEach(b => b.setAttribute('aria-pressed', b.dataset.coltab === colTab));
  $('#col-cartas').hidden = colTab !== 'cartas';
  $('#col-lacrados').hidden = colTab !== 'lacrados';
  $('#col-listas').hidden = colTab !== 'listas';
  $('#sealed-count').textContent = S.sealed?.qty ? `(${S.sealed.qty})` : '';
  $('#lists-count').textContent = S.lists?.lists.length ? `(${S.lists.lists.length})` : '';
  const ncards = entries.reduce((n, e) => n + e.qty, 0);  // as cópias, como nas Estatísticas
  $('#cards-count').textContent = ncards ? `(${ncards})` : '';
}
document.querySelectorAll('[data-coltab]').forEach(b => b.onclick = () => {
  colTab = b.dataset.coltab; store.set('coltab', colTab); S.listId = null; S.listAdd = false; S.storageId = null; renderColTabs(); syncUrl();
  if (colTab === 'lacrados') loadSealed();
  if (colTab === 'listas') { renderLists(); loadLists(); }
});
async function loadSealed() {
  try { S.sealed = await api(`/api/sealed?game=${S.game}`); } catch (e) { console.warn(e); return; }
  renderSealed(); renderSealedResumo(); renderColTabs();
}
const paidEach = x => x.paid == null ? null : `${sym(x.paid_currency)} ${nf.format(x.paid)}`;
function sealedResult(value, paid) {  // valor de hoje sobre o pago
  if (paid == null || value == null) return '';
  return `<span class="${cls(value - paid)}">${money(value - paid, true)} (${pctTxt(value, paid)})</span>`;
}
// as compras do mesmo produto (set e nome) viram uma linha só; cada compra (uma linha de `sealed`) guarda a quantidade
// e quanto se pagou por unidade, para registrar outra leva com outro preço
function sealedGroups() {
  const by = new Map();
  for (const x of S.sealed?.items || []) {
    const key = `${x.set_code}|${x.name}`;
    if (!by.has(key)) by.set(key, { key, name: x.name, set_code: x.set_code, lots: [] });
    by.get(key).lots.push(x);
  }
  return [...by.values()].map(g => {
    const ls = g.lots, paid = ls.filter(x => x.paid_total_usd != null), sum = (a, f) => a.reduce((n, x) => n + (f(x) ?? 0), 0);
    const priced = ls.find(x => x.product_id != null) || ls[0];
    const qty = sum(ls, x => x.qty), value = sum(ls, x => x.value_usd);
    return { ...g, qty, value_usd: value, usd: priced.usd ?? (qty ? value / qty : null), image: ls.find(x => x.image)?.image,
      product_id: priced.product_id, paid_usd: paid.length ? sum(paid, x => x.paid_total_usd) : null, paid_all: paid.length === ls.length,
      value_of_paid_usd: sum(paid, x => x.value_usd), in_trade: sum(ls, x => x.in_trade), trade: ls.find(x => x.trade)?.trade };
  }).sort((a, b) => b.value_usd - a.value_usd || a.name.localeCompare(b.name));
}
// a foto do TCGplayer vem com fundo branco: o servidor a recorta (/lacrados/<produto>_<largura>.webp); se ele não
// conseguir, vale a original
function sealedImg(src, big = false, cls = '') {
  if (!src) return `<span class="${cls ? cls + ' ' : ''}noimg"></span>`;
  const m = /tcgplayer-cdn\.tcgplayer\.com\/product\/(\d+)_\d+w\.jpg/.exec(src);
  const url = m ? `/lacrados/${m[1]}_${big ? 400 : 200}.webp` : src;
  return `<img${cls ? ` class="${cls}"` : ''} src="${esc(url)}" alt="" loading="lazy"${m ? ` data-fallback="${esc(src)}" onerror="if(this.dataset.fallback){this.src=this.dataset.fallback;delete this.dataset.fallback}"` : ''}>`;
}
function renderSealedTip() {
  patch($('#sealed-tip'), RO()
    ? tipGroup(tipCard('lacrados', 'Selados', `Boosters, caixas, decks e boxes selados de @${esc(S.viewAs.handle)}.`))
    : tipGroup(
      tipCard('lacrados', 'Selados', 'Aqui ficam seus pacotes selados:<br>boosters, caixas, decks e boxes.'),
      tipCard('lacrados-cadastro', 'Como cadastrar',
        `Use a <a href="#/nova?jogo=${S.game}&tipo=lacrados">pipeline de registro de selados</a> (vídeo ou foto) para cadastrar vários de uma vez.`,
        'Use <a href="#" data-sealed-add>Adicionar&nbsp;único</a>, no botão logo abaixo, para cadastrar um só.')));
}
function renderSealed() {
  renderSealedTip();
  const d = S.sealed;
  if (!d) return;
  const groups = sealedGroups();
  patch($('#sealed-list'), groups.length ? `<section class="panel tradegroup"><div class="blockhead"><h3>Itens</h3><span class="kindchip">${d.qty}</span><span class="sum num">${money(d.value_usd)}</span></div>
  <ul class="slist">${groups.map(g => `
    <li><button class="sealedrow" data-sealed-open="${esc(g.key)}">
      <span class="simg">${sealedImg(g.image)}</span>
      <span class="sinfo"><b>${esc(g.name)}</b><span class="muted">${esc(setTitle(g.set_code))}</span>
        <span class="muted small">${g.qty} × ${money(g.usd)}</span></span>
      <span class="sval"><b class="num">${money(g.value_usd)}</b>${sealedResult(g.value_of_paid_usd, g.paid_usd)}</span>
    </button>${RO() ? `<div class="rowint">${sealedInterest(g)}</div>` : ''}</li>`).join('')}</ul></section>`
    : `<p class="empty">Nenhum selado ainda.${RO() ? '' : ' Use “+ Adicionar”.'}</p>`);
  if ($('#dlg').open && openSealedKey) openSealed(openSealedKey, true);
}
function sealedInterest(g) {  // no selado de outra pessoa: põe uma unidade na negociação, como as cartas (da compra que ainda tem)
  const n = g.in_trade || 0, lot = g.lots.find(x => (x.in_trade || 0) < x.qty);
  const on = n ? `<a class="btn ghost small tileint on" href="${tradeHref(g.trade)}">✓ Na negociação${g.qty > 1 ? ` (${n}/${g.qty})` : ''}</a>` : '';
  const more = lot ? `<button class="btn ghost small tileint" data-sealed-interest="${lot.id}">${!S.me?.user ? 'Entrar para negociar' : n ? '+ Mais um' : 'Tenho interesse'}</button>` : '';
  return on + more;
}
// o detalhe do selado: a foto grande, o valor de hoje e as compras, cada uma com a quantidade e o pago
let openSealedKey = null;
// o pago por unidade numa linha do formulário: o valor e a moeda (opcional)
const paidRow = (id, paid, cur, info = '') => setRow(`<label for="${id}-paid">Pago, cada</label>${info ? infoBtn(info) : ''}`,
  `<input type="text" id="${id}-paid" class="money" inputmode="decimal" placeholder="0,00" value="${paid != null ? nf.format(paid) : ''}">
   <select id="${id}-cur" class="cur" aria-label="Moeda"><option value="BRL">R$</option><option value="USD" ${cur === 'USD' ? 'selected' : ''}>US$</option></select>`);
function lotForm(x) {  // uma compra nova (sem x) ou a edição de uma
  const cur = x?.paid_currency || (S.cur === 'USD' ? 'USD' : 'BRL');
  return `<form class="lotform" id="lot-form" data-lot="${x?.id ?? ''}">
    <b>${x ? 'Editar a compra' : 'Nova compra'}</b>
    <div class="kv formrows">${setRow('Quantidade', qtyStepper('lot-qty', x?.qty ?? 1))}${paidRow('lot', x?.paid, cur)}</div>
    <div class="actions"><button class="btn ghost" type="button" data-lot-cancel>Cancelar</button><button class="btn">${x ? 'Salvar' : 'Adicionar compra'}</button></div>
  </form>`;
}
function openSealed(key, keep = false) {
  const g = sealedGroups().find(x => x.key === key);
  if (!g) { if ($('#dlg').open && openSealedKey === key) $('#dlg').close(); openSealedKey = null; return; }
  if (keep && $('#lot-form')) return;  // um formulário aberto não some com o polling
  openSealedKey = key;
  const own = !RO(), tcg = g.product_id ? `https://www.tcgplayer.com/product/${g.product_id}` : null;
  const lots = g.lots.map(x => {
    const where = x.run_id ? `<a href="#/pipelines/${x.run_id}" onclick="document.getElementById('dlg').close()">Pipeline de selados #${x.run_id}</a> · ${dt(x.added_at)}`
      : `Adicionada em ${dt(x.added_at)}`;
    return `<li><div class="lotline"><b>${x.qty} ×</b> ${paidEach(x) ? `pago ${paidEach(x)} cada` : '<span class="muted">sem o valor pago</span>'}
        ${sealedResult(x.value_usd, x.paid_total_usd)}</div>
      <span class="muted small">${where}</span>
      ${own ? `<span class="copyactions"><button class="linkbtn" data-lot-edit="${x.id}">Editar</button>
        <button class="linkbtn danger" data-lot-del="${x.id}">Remover</button></span>` : ''}</li>`;
  }).join('');
  const changed = patch($('#dlgbody'), `
    <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <div class="body">
      <div class="sealedart">${sealedImg(g.image, true)}</div>
      <div>
        <h2>${esc(g.name)}</h2>
        <p class="sub">${esc(setTitle(g.set_code))}</p>
        ${kvHead('Valor de hoje', tcg ? `<a class="linkbtn" href="${esc(tcg)}" target="_blank" rel="noopener">TCGplayer ↗</a>` : '')}
        <dl class="kv">
          ${kv('Mercado, cada', money(g.usd))}
          ${kv('Na coleção', `${g.qty} × · ${money(g.value_usd)}`, true)}
          ${g.paid_usd != null ? kv(g.paid_all ? 'Pago' : 'Pago (das compras com valor)', money(g.paid_usd)) + kv('Resultado', sealedResult(g.value_of_paid_usd, g.paid_usd)) : ''}
        </dl>
        ${own ? '' : `<div class="cardactions">${sealedInterest(g)}</div>`}
        ${g.product_id != null ? `<section class="cardchart"><div class="charthead"><b class="copieshead">Valor do selado</b>
          <ul class="legend" id="sealed-legend"></ul></div>
          <div class="chartwrap" id="sealed-chart"><p class="muted chartempty">Carregando os preços…</p></div></section>` : ''}
        <p class="error" id="lot-error" hidden></p>
        ${kvHead((g.lots.length > 1 ? `Compras (${g.lots.length})` : 'Compras') + (own ? infoBtn('Comprou outra leva por outro preço? Use “+ Nova compra”: cada compra guarda a quantidade e quanto você pagou por unidade.') : ''), own && g.product_id != null ? '<button class="btn ghost small" data-lot-new>+ Nova compra</button>' : '')}
        <div id="lot-slot"></div>
        <ul class="copies lots">${lots}</ul>
      </div>
    </div>`);
  $('#dlg').className = 'dlg sealeddlg';
  if (!$('#dlg').open) $('#dlg').showModal();
  if (changed && g.product_id != null) sealedChart(g);
  $('#dlgbody').onclick = async ev => {
    const fail = err => { $('#lot-error').textContent = err.message; $('#lot-error').hidden = false; };
    const want = ev.target.closest('[data-sealed-interest]');
    if (want) { await wantSealed(want); return; }
    const b = ev.target.closest('[data-lot-new], [data-lot-edit], [data-lot-del], [data-lot-cancel]');
    if (!b) return;
    if (b.dataset.lotCancel !== undefined) { $('#lot-slot').innerHTML = ''; return; }
    if (b.dataset.lotNew !== undefined || b.dataset.lotEdit) {
      const x = g.lots.find(l => String(l.id) === b.dataset.lotEdit);
      $('#lot-slot').innerHTML = lotForm(x);
      $('#lot-qty').focus();
      $('#lot-form').onsubmit = async ev2 => {
        ev2.preventDefault();
        $('#lot-error').hidden = true;
        const raw = $('#lot-paid').value.trim(), paid = raw ? parseMoney(raw) : null, qty = parseInt($('#lot-qty').value, 10);
        if (!(qty >= 1)) { fail(new Error('Informe a quantidade (1 ou mais).')); return; }
        if (raw && paid == null) { fail(new Error('Valor pago inválido.')); return; }
        try {
          if (x) await api(`/api/sealed/${x.id}`, json({ qty, paid, paid_currency: $('#lot-cur').value }, 'PATCH'));
          else await api('/api/sealed', json({ set_code: g.set_code, product_id: g.product_id, qty, paid, paid_currency: $('#lot-cur').value }));
          $('#lot-slot').innerHTML = '';
          await loadSealed();
        } catch (err) { fail(err); }
      };
      return;
    }
    const x = g.lots.find(l => String(l.id) === b.dataset.lotDel);
    if (!await ask('Remover esta compra dos selados?', { text: `${x.qty} × ${x.name}`, ok: 'Remover', danger: true })) return;
    try { await api(`/api/sealed/${x.id}`, { method: 'DELETE' }); await loadSealed(); } catch (err) { fail(err); }
  };
}
// o preço de mercado do selado a cada atualização, com o pago por unidade de cada compra (no dia em que entrou)
async function sealedChart(g) {
  const wrap = $('#sealed-chart');
  let prices;
  try { prices = await api(`/api/sealed/prices?product=${g.product_id}`); }
  catch (err) { patch(wrap, `<p class="muted chartempty">${esc(err.message)}</p>`); return; }
  if (!wrap.isConnected) return;  // o diálogo já mostra outro selado
  const days = new Map(prices.map(p => [p.day, { market: p.usd }]));
  for (const x of g.lots) {
    const day = (x.added_at || '').slice(0, 10);
    if (!day || x.paid_usd == null) continue;
    const v = days.get(day) || {};
    v.paid = v.paid == null ? x.paid_usd : Math.min(v.paid, x.paid_usd);  // duas compras no mesmo dia: o ponto mais baixo
    days.set(day, v);
  }
  const rows = [...days].sort(([a], [b]) => a.localeCompare(b)).map(([day, v]) => ({ day, v }));
  const series = [{ key: 'market', label: 'Mercado', color: 'var(--s-now)' },
    ...(rows.some(r => r.v.paid != null) ? [{ key: 'paid', label: 'Pago, cada', color: 'var(--s-spent)', points: true }] : [])];
  patch($('#sealed-legend'), series.map(s => `<li><i style="--c:${s.color}"></i>${s.label}</li>`).join(''));
  if (!rows.length) { patch(wrap, '<p class="muted chartempty">Ainda não há preço deste selado.</p>'); return; }
  chartWidths.set(wrap, Math.round(wrap.getBoundingClientRect().width));
  const rate = () => S.meta.rates[S.cur] ?? 1;
  timeChart({ wrap, rows, series, display: v => v * rate(), fmt: v => money(v), axis: moneyAxis, what: 'Valor do selado' });
}
async function wantSealed(b) {  // "Tenho interesse" num selado de outra pessoa
  if (!S.me?.user) { store.set('return', `/@${PROFILE}${location.hash}`); location.href = '/'; return; }
  b.disabled = true;
  try { if (await tradeAdd({ owner: S.viewAs.id, sealed: +b.dataset.sealedInterest }, S.viewAs.handle)) { await refresh(true); await loadSealed(); } }
  catch (e) { notice(e.message); }
  b.disabled = false;
}
function renderSealedResumo() {
  const d = S.sealed;
  if (!d) return;
  if (!d.items.length) { patch($('#sealed-resumo'), `<p class="muted chartempty">Nenhum selado na coleção.${RO() ? '' : ' Adicione em Coleção → Selados.'}</p>`); return; }
  const all = d.items.every(x => x.paid != null);  // o resultado compara só o que tem valor pago
  const tiles = [['Valor hoje', money(d.value_usd)], ['Itens', d.qty],
    ...(d.paid_usd != null ? [[all ? 'Pago' : 'Pago (dos informados)', money(d.paid_usd)], ['Resultado', sealedResult(d.value_of_paid_usd, d.paid_usd)]] : [])];
  patch($('#sealed-resumo'), `<div class="sealedtiles">${tiles.map(([k, v]) => `<div><small>${k}</small><b class="num">${v}</b></div>`).join('')}</div>
    <ul class="sealedtop">${d.items.slice(0, 5).map(x => `<li>${sealedImg(x.image)}
      <span><b>${esc(x.name)}</b><small class="muted">${esc(setTitle(x.set_code))} · ${x.qty}×</small></span><b class="num">${money(x.value_usd)}</b></li>`).join('')}</ul>
    ${d.items.length > 5 ? `<p class="muted small">e mais ${d.items.length - 5} na Coleção → Selados.</p>` : ''}`);
}
$('#sealed-goto').onclick = () => { colTab = 'lacrados'; store.set('coltab', colTab); };
let sealedProducts = [];
const sealedSet = {};  // o set escolhido da última vez, por jogo
async function loadSealedProducts() {
  const sel = $('#sealed-product');
  sel.disabled = true; sel.innerHTML = '<option>Buscando os produtos…</option>';
  pickSealedProduct();
  let list;
  try { list = await api(`/api/sealed/products?set=${encodeURIComponent($('#sealed-set').value)}`); }
  catch (e) { list = null; if (sel.isConnected) sel.innerHTML = `<option>${esc(e.message)}</option>`; }
  if (!sel.isConnected) return;  // o diálogo fechou enquanto buscava
  sealedProducts = list || [];
  if (list) sel.innerHTML = list.length ? list.map(p => `<option value="${p.product_id}">${esc(p.name)}</option>`).join('')
    : '<option>Nenhum selado deste set no TCGplayer</option>';
  sel.disabled = !sealedProducts.length;
  pickSealedProduct();
}
function pickSealedProduct() {  // o produto escolhido aparece em cima, com a foto e o preço de mercado
  const p = sealedProducts.find(x => String(x.product_id) === $('#sealed-product').value);
  $('#sealed-preview').hidden = !p?.image;
  if (p?.image) { const m = /product\/(\d+)_/.exec(p.image); $('#sealed-preview').src = m ? `/lacrados/${m[1]}_200.webp` : p.image; }
  $('#sealed-name').textContent = p ? p.name : 'Escolha o set e o produto';
  $('#sealed-price').textContent = p ? (p.usd != null ? `Mercado hoje: ${money(p.usd)} cada` : 'Sem preço de mercado no TCGplayer agora') : '';
  $('#sealed-save').disabled = !p;
}
// adicionar um selado: o diálogo em linhas, como o "Adicionar carta" (o produto em cima, as escolhas embaixo)
function sealedForm() {
  const sets = gameSets().reverse().sort((a, b) => (b.booster ? 1 : 0) - (a.booster ? 1 : 0));
  $('#dlgbody').innerHTML = `<form class="editcard" id="sealed-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Adicionar selado</h2>
      <div class="sealedpick"><img id="sealed-preview" alt="" hidden><span><b id="sealed-name"></b><small id="sealed-price"></small></span></div>
      <div><div class="kv formrows">
        ${setRow('<label for="sealed-set">Set</label>', `<select id="sealed-set" class="grow">${sets.map(x => `<option value="${esc(x.code)}">${esc(x.name)}</option>`).join('')}</select>`)}
        ${setRow('<label for="sealed-product">Produto</label>', '<select id="sealed-product" class="grow" disabled></select>')}
        ${setRow('Quantidade', qtyStepper('sealed-qty'))}
        ${paidRow('sealed', null, S.cur === 'USD' ? 'USD' : 'BRL', 'O pago é por unidade e opcional. Com ele, o selado entra no resultado da coleção.')}
      </div></div>
      <div class="actions"><button class="btn" id="sealed-save" disabled>Adicionar aos selados</button></div>
      <p class="error" id="sealed-error" hidden></p>
    </form>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  if (sealedSet[S.game] && sets.some(x => x.code === sealedSet[S.game])) $('#sealed-set').value = sealedSet[S.game];
  $('#sealed-set').onchange = () => { sealedSet[S.game] = $('#sealed-set').value; loadSealedProducts(); };
  $('#sealed-product').onchange = pickSealedProduct;
  const fail = msg => { $('#sealed-error').textContent = msg; $('#sealed-error').hidden = false; };
  $('#sealed-form').onsubmit = async ev => {
    ev.preventDefault();
    const raw = $('#sealed-paid').value.trim(), paid = raw ? parseMoney(raw) : null;
    if (raw && paid == null) { fail('Valor pago inválido.'); return; }
    $('#sealed-save').disabled = true;
    try {
      await api('/api/sealed', json({ set_code: $('#sealed-set').value, product_id: +$('#sealed-product').value,
        qty: Math.max(1, parseInt($('#sealed-qty').value, 10) || 1), paid, paid_currency: $('#sealed-cur').value }));
      $('#dlg').close();
      await loadSealed();
    } catch (e) { fail(e.message); $('#sealed-save').disabled = false; }
  };
  loadSealedProducts();
}
MENUS['list-add'] = () => [  // o "+ Adicionar" das listas: uma lista à mão, ou várias cartas pela pipeline de cadastro
  { title: 'Adicionar único', text: 'Manual: crie a lista e adicione as cartas dentro dela.', run: () => listForm() },
  { title: 'Adicionar múltiplos', text: 'Via pipeline: envie uma foto ou um vídeo e já coloque as cartas em uma lista nova ou existente.',
    href: `#/nova?jogo=${S.game}&tipo=cadastro` }];
// o Exportar da página de uma lista: a imagem ou o vídeo já saem (o fundo padrão); o fundo e o resto se escolhem na nova pipeline
MENUS['list-export'] = btn => {
  const l = S.lists?.lists.find(x => x.id === S.listId);
  if (!l) return [];
  const go = output => async () => {
    btn.disabled = true;
    try { await exportList(l.id, output); } catch (e) { notice(e.message); }
    btn.disabled = false;
  };
  return [
    { title: 'Imagem', text: 'As cartas com a quantidade e o preço, e o valor total embaixo. Para o feed.', run: go('image') },
    { title: 'Vídeo', text: 'A pilha tirada carta a carta, com o total somando. Em pé, para Reels e Shorts.', run: go('video') },
    { title: 'Carrossel', text: 'A capa e as páginas da lista, com a contagem por tipo e a curva de custo. Para postar em sequência no feed.', run: go('carousel') },
    { title: 'Escolher o fundo', text: 'Liso, a arte da carta mais cara ou uma imagem sua, antes de gerar.',
      href: `#/nova?jogo=${l.game || S.game}&tipo=deck&lista=${l.id}` }];
};
// o fundo da exportação, na página da pipeline: "Minha imagem" pede a imagem (e, se já tem, troca por outra)
// o modelo do realista: o escolhido ou, sem escolha, o primeiro (o padrão)
const runTemplate = r => modelOf(r?.options?.template);
const runTemplateName = r => { const b = runTemplate(r); return b ? baseLabel(b) : 'Padrão'; };
// o realista com um modelo em chroma key: o fundo (o playmat, sem escolher) e a cor da sleeve são escolhidos
const runChroma = r => r?.options?.style === 'realista' && runTemplate(r)?.kind === 'chroma';
// o fundo em uso: o escolhido ou o padrão (no vídeo realista em chroma key, o playmat)
const runBg = r => r?.options?.background || (r?.options?.output === 'video' && runChroma(r) ? 'mesa' : 'padrao');
MENUS['deck-sleeve'] = () => sleeveMenu(S.run?.options?.sleeve, async c => {
  try { await api(`/api/runs/${S.run.id}`, json({ sleeve: c }, 'PATCH')); await refresh(); } catch (e) { notice(e.message); }
});
MENUS['deck-template'] = () => {
  const r = S.run, now = runTemplate(r)?.id;
  return (S.meta?.video_bases || []).map(b => ({ title: baseLabel(b), on: sameId(b.id, now), run: async () => {
    try { await api(`/api/runs/${r.id}`, json({ template: b.id }, 'PATCH')); await refresh(); } catch (e) { notice(e.message); }
  } }));
};
MENUS['deck-bg'] = () => {
  const r = S.run, now = runBg(r);
  const set = async bg => {
    if (bg === 'foto') { $('#r-deckphoto').click(); return; }
    try { await api(`/api/runs/${r.id}`, json({ background: bg }, 'PATCH')); await refresh(); } catch (e) { notice(e.message); }
  };
  return EXP_BG.map(([k, title, text]) => ({ title, text: k === 'foto' && now === 'foto' ? 'Toque para trocar por outra imagem' : text, on: k === now, run: () => set(k) }));
};
document.addEventListener('change', async ev => {  // o nome do modelo (a filmagem base), na página do cadastro
  if (!ev.target.id?.startsWith('run-base-name-') || !S.run) return;
  try { await api(`/api/runs/${S.run.id}`, json({ base_name: ev.target.value }, 'PATCH')); S.meta = await api('/api/meta'); await refresh(); }
  catch (e) { notice(e.message); }
});
document.addEventListener('change', async ev => {  // a imagem de fundo escolhida na página da pipeline: sobe e marca para gerar de novo
  if (ev.target.id !== 'r-deckphoto' || !S.run) return;
  const f = ev.target.files[0];
  ev.target.value = '';
  if (!f) return;
  try { await api(`/api/runs/${S.run.id}/background`, { method: 'PUT', body: f }); await refresh(); } catch (e) { notice(e.message); }
});
MENUS['sealed-add'] = () => [  // o "+ Adicionar" dos selados: um só, à mão, ou vários, pela pipeline
  { title: 'Adicionar único', text: 'Manual: escolha o produto, a quantidade e o valor pago.', run: sealedForm },
  { title: 'Adicionar múltiplos', text: 'Via pipeline: envie uma foto ou um vídeo dos boosters.', href: `#/nova?jogo=${S.game}&tipo=lacrados` }];
$('#sealed-tip').addEventListener('click', ev => {  // o link do card abre o mesmo diálogo do botão
  if (ev.target.closest('[data-sealed-add]')) { ev.preventDefault(); sealedForm(); }
});
$('#sealed-list').addEventListener('click', ev => {
  const want = ev.target.closest('[data-sealed-interest]');
  if (want) { wantSealed(want); return; }
  const row = ev.target.closest('[data-sealed-open]');
  if (row) openSealed(row.dataset.sealedOpen);
});
$('#dlg').addEventListener('close', () => { openSealedKey = null; });

// ---- sets: base de coleções, ícones e sincronização ----
S.sets = [];
let syncTimer = null, syncState = null, setsQuery = '';
async function loadSets() {
  const game = S.game;
  try { S.sets = await api(`/api/sets?game=${game}`); S.setsGame = game; } catch (e) { console.warn(e); }
  renderSets();
  if (!RO()) pollSync();
}
function renderSets() {
  const lorcana = S.game === 'lorcana';
  $('.setsintro').hidden = !lorcana;  // o texto sobre o ícone dos sets é de Lorcana
  if (!S.sets || S.setsGame !== S.game) { patch($('#sets-grid'), '<p class="empty">Carregando…</p>'); return; }
  const fmtDay = d => d ? d.split('-').reverse().join('/') : '—';
  // baixando agora e na fila: os outros sets continuam com o botão (o pedido entra na fila)
  const loading = new Set(syncState?.running ? syncState.sets || [] : []);
  const queued = new Map((syncState?.queue || []).flatMap(q => q.sets.map(code => [code, q.id])));
  const icon = x => x.icon ? `<img src="${esc(x.icon)}" alt="Booster de ${esc(x.name)}" loading="lazy">`
    : x.symbol ? `<img class="setsymbol${/\.svg/.test(x.symbol) ? ' mono' : ''}" src="${esc(x.symbol)}" alt="Símbolo de ${esc(x.name)}" loading="lazy">` : setHex(x.code, 'big');
  const card = x => `
    <article class="panel setcard${x.booster ? '' : ' minor'}">
      <div class="seticonbox">${icon(x)}</div>
      <div class="setinfo">
        <h3>${esc(x.name)}</h3>${x.name_pt && x.name_pt !== x.name ? `<p class="setpt">${esc(x.name_pt)}</p>` : ''}
        <p class="muted">Set ${esc(x.short)} · ${x.released_at > new Date().toISOString().slice(0, 10) ? 'lança em ' : ''}${fmtDay(x.released_at)}${x.booster ? '' : ' · promo/outros'}${!lorcana && !x.cards && x.official ? ` · ${x.official} cartas` : ''}</p>
        ${lorcana || x.cards ? `<p class="setstats"><span>${x.cards} cartas no catálogo${x.tokens ? ` e ${x.tokens} ${x.tokens === 1 ? 'ficha' : 'fichas'}` : ''}</span>
          <span>${x.owned ? `${x.owned} na coleção (${x.owned_unique} únicas)` : 'nenhuma na coleção'}</span></p>
        <p class="${x.recognized ? 'ok' : 'muted'}">${x.recognized ? '✓ reconhecido em vídeo' : x.booster ? 'ainda não reconhecido em vídeo: sincronize' : 'não reconhecido em vídeo (sem booster)'}</p>
        <div class="seticonactions">
          <button class="linkbtn" data-icon-upload="${esc(x.code)}" data-admin>Trocar ícone</button>
          ${x.icon_source === 'manual' ? `<button class="linkbtn" data-icon-reset="${esc(x.code)}" data-admin>${x.booster ? 'Usar a foto do booster' : 'Voltar ao selo'}</button>` : ''}
          <span class="muted">${x.icon_source === 'manual' ? 'ícone enviado por você' : x.icon ? 'foto do booster (TCGplayer)' : 'selo com o número do set'}</span>
        </div>` : `<p class="muted">Ainda não baixado: sem cartas, preços nem reconhecimento.</p>
        <div class="seticonactions">${loading.has(x.code) ? '<span class="muted">Baixando…</span>'
          : queued.has(x.code) ? `<span class="muted">Na fila</span> <button class="linkbtn" data-sync-cancel="${queued.get(x.code)}" data-admin>Tirar da fila</button>`
          : `<button class="btn ghost small" data-set-download="${esc(x.code)}" data-admin>Baixar</button>`}</div>`}
      </div>
    </article>`;
  const q = norm(setsQuery.trim());
  const shown = S.sets.filter(x => !q || norm(`${x.name} ${x.name_pt || ''} ${x.short}`).includes(q));
  const intro = lorcana ? '' : `<div class="setsfind"><input type="search" id="sets-q" value="${esc(setsQuery)}" placeholder="Buscar set (nome ou código)" aria-label="Buscar set">
    <p class="muted">Baixe os sets que você abre: o cardline busca as cartas, os preços e as imagens em inglês e português e
      monta o reconhecimento em vídeo (1 a 3 minutos por set).${S.game === 'magic' ? ' Magic só saiu em português até Modern Horizons 3 (2024).' : ''}</p></div>`;
  const groups = lorcana
    ? [['Sets de booster', shown.filter(x => x.booster)], ['Promos e outros', shown.filter(x => !x.booster)]]
    : [['Baixados', shown.filter(x => x.cards)], ['Sets de booster', shown.filter(x => !x.cards && x.booster)],
       ['Outros sets (promos, Commander, Signature Spellbook...)', shown.filter(x => !x.cards && !x.booster)]];
  const html = groups.filter(([, list]) => list.length).map(([title, list]) =>
    `<h3 class="setsgroup">${title}</h3><div class="setsgrid-inner">${list.map(card).join('')}</div>`).join('');
  const grid = $('#sets-grid'), focused = document.activeElement?.id === 'sets-q', caret = focused ? document.activeElement.selectionStart : 0;
  patch(grid, intro + (html || '<p class="empty">Nenhum set com esse nome.</p>'));
  if (focused) { const el = $('#sets-q'); el.focus(); el.setSelectionRange(caret, caret); }  // a busca não perde o foco
}
// Magic e Pokémon: a lista só traz os sets de booster e os baixados; com 2 letras ou mais, a busca também pede ao servidor os
// outros (promos, Commander, Signature Spellbook...), para achar e baixar
let setsFetchTimer = null;
async function refetchSets() {
  const game = S.game, q = setsQuery.trim();
  try {
    const list = await api(`/api/sets?game=${game}${q.length >= 2 ? `&q=${encodeURIComponent(q)}` : ''}`);
    if (game === S.game && q === setsQuery.trim()) { S.sets = list; S.setsGame = game; renderSets(); }
  } catch (e) { console.warn(e); }
}
$('#sets-grid').addEventListener('input', ev => {
  if (ev.target.id !== 'sets-q') return;
  setsQuery = ev.target.value; renderSets();
  if (S.game !== 'lorcana') { clearTimeout(setsFetchTimer); setsFetchTimer = setTimeout(refetchSets, 250); }
});
async function pollSync() {
  clearTimeout(syncTimer);
  let st;
  try { st = await api('/api/sets/sync'); } catch { return; }
  const was = syncState;
  syncState = st;
  const box = $('#sync-status'), btn = $('#sync-sets'), queue = st.queue || [];
  // a sincronização inteira rodando ou na fila trava o botão; com um set baixando, ela entra na fila
  const full = st.running && !st.sets?.length, fullQueued = queue.some(q => !q.sets.length);
  btn.disabled = full || fullQueued;
  btn.textContent = full ? 'Sincronizando…' : fullQueued ? 'Sincronização na fila' : 'Sincronizar';
  if (st.running || st.finished_at || queue.length) {
    const last = ((st.log || '').trim().split('\n').filter(Boolean).slice(-1)[0] || '').replace(/\s+/g, ' ').trim();
    const what = st.sets?.length ? `Baixando ${st.sets.map(shortCode).join(', ')}` : 'Sincronizando';
    const waiting = queue.map(q => q.sets.length ? q.sets.map(shortCode).join(', ') : 'sincronização inteira');
    box.hidden = false;
    box.className = `syncstatus ${st.running ? 'running' : st.ok === false ? 'failed' : 'ok'}`;
    box.textContent = (st.running ? `${what}${last ? `: ${last}` : '…'}` : st.ok === false ? `A sincronização falhou: ${last}`
      : st.finished_at ? `${st.sets?.length ? 'Set baixado' : 'Sincronizado'} em ${dt(st.finished_at)}.` : '')
      + (waiting.length ? ` Na fila: ${waiting.join(' · ')}.` : '');
  }
  const shown = s => JSON.stringify([s?.running ? s.job : null, s?.queue || []]);
  if (shown(was) !== shown(st)) renderSets();
  if (was?.running && (!st.running || st.job !== was.job)) {  // um terminou: sets, cartas, preços e ícones mudaram
    S.meta = await api('/api/meta');
    S.sets = await api(`/api/sets?game=${S.game}`); S.setsGame = S.game;
    renderSets();
    await refresh(true);
  }
  if (st.running || queue.length) syncTimer = setTimeout(pollSync, 1500);
}
$('#sets-grid').addEventListener('click', async ev => {
  const b = ev.target.closest('[data-set-download]'), out = ev.target.closest('[data-sync-cancel]');
  if (!b && !out) return;
  (b || out).disabled = true;
  try {
    if (b) await api(`/api/sets/${encodeURIComponent(b.dataset.setDownload)}/download`, { method: 'POST' });  // com outro rodando, entra na fila
    else await api(`/api/sets/sync/${out.dataset.syncCancel}`, { method: 'DELETE' });
  } catch (e) { notice(e.message); }
  pollSync();
});
$('#sync-sets').onclick = async () => {
  try { await api('/api/sets/sync', { method: 'POST' }); } catch (e) { notice(e.message); }
  pollSync();
};
let iconTarget = null;
$('#sets-grid').addEventListener('click', async ev => {
  const up = ev.target.closest('[data-icon-upload]'), reset = ev.target.closest('[data-icon-reset]');
  if (up) { iconTarget = up.dataset.iconUpload; $('#icon-file').value = ''; $('#icon-file').click(); }
  if (reset) {
    try { await api(`/api/sets/${encodeURIComponent(reset.dataset.iconReset)}/icon`, { method: 'DELETE' }); } catch (e) { notice(e.message); }
    await reloadIcons();
  }
});
$('#icon-file').onchange = async ev => {
  const f = ev.target.files[0];
  if (!f || !iconTarget) return;
  try {
    await api(`/api/sets/${encodeURIComponent(iconTarget)}/icon`, { method: 'POST', body: f, headers: { 'Content-Type': 'application/octet-stream' } });
  } catch (e) { notice(e.message); }
  await reloadIcons();
};
async function reloadIcons() {
  S.meta = await api('/api/meta');
  S.sets = await api(`/api/sets?game=${S.game}`); S.setsGame = S.game;
  renderAll();
}

// ---- gráfico: valor médio do booster por coleção (pelas cartas, não pelo preço de compra) ----
const SET_SERIES = [  // mesmas cores do gráfico de gasto: a cor segue a medida
  { key: 'open', label: 'Na abertura', color: 'var(--s-open)' },
  { key: 'now', label: 'Hoje', color: 'var(--s-now)' },
];
let setWidth = 0;
function setAverages() {  // cada pacote é um booster; a coleção dele vem da maioria das cartas
  const by = {};
  for (const r of S.runs.filter(r => !r.options?.partner_video)) for (const p of r.pack_values || []) {  // vídeo de parceiro: os boosters não são seus
    const g = by[p.set] ||= { set: p.set, packs: [], runs: new Set() };
    g.packs.push(p); g.runs.add(r.id);
  }
  const order = S.meta.sets.map(s => s.code);  // ordem de lançamento
  const avg = (ps, k) => ps.reduce((a, p) => a + p[k], 0) / ps.length;
  return Object.values(by).map(g => ({ ...g, n: g.packs.length, open: avg(g.packs, 'value_open'), now: avg(g.packs, 'value_now'),
    best: Math.max(...g.packs.map(p => p.value_now)) })).sort((a, b) => order.indexOf(a.set) - order.indexOf(b.set));
}
function renderSetChart() {
  const groups = setAverages(), rate = S.meta.rates[S.cur] ?? 1;
  patch($('#set-legend'), groups.length ? SET_SERIES.map(s => `<li><i style="--c:${s.color}"></i>${s.label}</li>`).join('') : '');
  $('#set-tabledetails').hidden = !groups.length;
  if (!groups.length) {
    patch($('#set-chart'), '<p class="muted chartempty">Abra boosters (pipeline de abertura) para ver o valor médio por coleção.</p>');
    patch($('#set-table'), '');
    return;
  }
  if (!setWidth) return;  // ainda sem layout: o ResizeObserver chama de novo
  const W = setWidth, H = 230, m = { l: 66, r: 8, t: 22, b: 46 }, pw = W - m.l - m.r, ph = H - m.t - m.b;
  const max = Math.max(...groups.flatMap(g => [g.open, g.now])) * rate || 1;
  const st = niceStep(max), top = Math.ceil(max / st) * st;
  const digits = st < 1 ? 2 : Number.isInteger(st) ? 0 : 1;
  const tickFmt = v => `${sym(S.cur)} ${v.toLocaleString('pt-BR', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
  const y = v => m.t + ph - v / top * ph;
  const slot = pw / groups.length, bw = Math.min(48, (slot * 0.7 - 2) / 2);
  let svg = '';
  for (let v = 0; v <= top + 1e-9; v += st) {
    svg += `<line class="grid" x1="${m.l}" x2="${W - m.r}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/><text class="tick" x="${m.l - 8}" y="${y(v).toFixed(1)}" text-anchor="end" dominant-baseline="middle">${tickFmt(v)}</text>`;
  }
  groups.forEach((g, i) => {
    const cx = m.l + slot * (i + 0.5);
    SET_SERIES.forEach((s, k) => {
      const v = g[s.key] * rate, x0 = cx - (2 * bw + 2) / 2 + k * (bw + 2), y0 = y(v), h = m.t + ph - y0, rr = Math.min(4, h, bw / 2);
      if (h > 0) svg += `<path d="M${x0.toFixed(1)},${(m.t + ph).toFixed(1)}V${(y0 + rr).toFixed(1)}Q${x0.toFixed(1)},${y0.toFixed(1)} ${(x0 + rr).toFixed(1)},${y0.toFixed(1)}H${(x0 + bw - rr).toFixed(1)}Q${(x0 + bw).toFixed(1)},${y0.toFixed(1)} ${(x0 + bw).toFixed(1)},${(y0 + rr).toFixed(1)}V${(m.t + ph).toFixed(1)}Z" fill="${s.color}"/>`;
      if (bw >= 34) svg += `<text class="barlabel" x="${(x0 + bw / 2).toFixed(1)}" y="${(y0 - 6).toFixed(1)}" text-anchor="middle">${nf.format(v)}</text>`;
    });
    // o nome cabe na coluna ou vira o código do set; a contagem encolhe para "10×" (o toque e a tabela dizem tudo)
    const name = setTitle(g.set), room = Math.floor(slot / 7), label = name.length <= room ? name : room >= 8 ? name.slice(0, room - 1) + '…' : shortCode(g.set);
    svg += `<text class="tick" x="${cx.toFixed(1)}" y="${H - 26}" text-anchor="middle">${esc(label)}</text>
      <text class="tick" x="${cx.toFixed(1)}" y="${H - 10}" text-anchor="middle">${slot >= 76 ? `${g.n} ${g.n === 1 ? 'booster' : 'boosters'}` : `${g.n}×`}</text>
      <rect class="hit" data-i="${i}" x="${(cx - slot / 2).toFixed(1)}" y="0" width="${slot.toFixed(1)}" height="${H}" fill="transparent"/>`;
  });
  const summary = groups.map(g => `${setTitle(g.set)}: ${money(g.open)} na abertura, ${money(g.now)} hoje (${g.n} ${g.n === 1 ? 'booster' : 'boosters'})`).join('; ');
  const changed = patch($('#set-chart'), `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Valor médio do booster por coleção. ${esc(summary)}">${svg}</svg>
    <div class="tip" id="set-tip" hidden></div>`);
  patch($('#set-table'), `<table><thead><tr><th>Coleção</th><th class="r">Boosters</th><th class="r">Média na abertura</th><th class="r">Média hoje</th><th class="r">Melhor booster (hoje)</th></tr></thead>
    <tbody>${groups.map(g => `<tr><td><span class="setref">${setIcon(g.set, 'seticon small')}${esc(setTitle(g.set))}</span></td><td class="r">${g.n}</td>
      <td class="r">${money(g.open)}</td><td class="r">${money(g.now)} <small class="${cls(g.now - g.open)}">${pctTxt(g.now, g.open)}</small></td><td class="r">${money(g.best)}</td></tr>`).join('')}</tbody></table>`);
  if (!changed) return;
  const tip = $('#set-tip'), wrap = $('#set-chart');
  wrap.querySelectorAll('.hit').forEach(hit => {
    const show = () => {
      const g = groups[+hit.dataset.i];
      tip.replaceChildren();
      const head = document.createElement('div'); head.className = 't-head';
      head.textContent = `${setTitle(g.set)} · ${g.n} ${g.n === 1 ? 'booster' : 'boosters'} em ${g.runs.size} ${g.runs.size === 1 ? 'pipeline' : 'pipelines'}`;
      tip.append(head);
      for (const s of SET_SERIES) {
        const row = document.createElement('div'); row.className = 't-row';
        const key = document.createElement('i'); key.style.setProperty('--c', s.color);
        const val = document.createElement('b'); val.textContent = money(g[s.key]);
        const name = document.createElement('span'); name.textContent = `média ${s.label.toLowerCase()}`;
        row.append(key, val, name); tip.append(row);
      }
      const foot = document.createElement('div'); foot.className = 't-row t-foot';
      const val = document.createElement('b'); val.textContent = money(g.best);
      const name = document.createElement('span'); name.textContent = 'melhor booster, hoje';
      foot.append(val, name); tip.append(foot);
      tip.hidden = false;
      const box = hit.getBoundingClientRect(), host = wrap.getBoundingClientRect();
      const x = box.left - host.left + box.width / 2, tw = tip.offsetWidth;
      tip.style.left = `${Math.max(0, Math.min(host.width - tw, x - tw / 2))}px`;
      tip.style.top = '8px';
    };
    hit.addEventListener('pointerenter', show);
    hit.addEventListener('pointerdown', show);
    hit.addEventListener('pointerleave', () => { tip.hidden = true; });
  });
}
new ResizeObserver(([entry]) => {
  const w = Math.round(entry.contentRect.width);
  if (Math.abs(w - setWidth) > 2) { setWidth = w; if (S.meta) renderSetChart(); }
}).observe($('#set-chart'));

// ---- redes: postar (YouTube, Instagram, TikTok), vincular e acompanhar os números ----
const PRIVACY = { public: 'Público', unlisted: 'Não listado', private: 'Privado' };
const NETS = [  // cor segue a rede (slots validados da paleta); uma escala por gráfico
  { key: 'youtube', label: 'YouTube', color: 'var(--net-youtube)' },
  { key: 'instagram', label: 'Instagram', color: 'var(--net-instagram)' },
  { key: 'tiktok', label: 'TikTok', color: 'var(--net-tiktok)' },
];
const fmtInt = n => n == null ? '—' : n.toLocaleString('pt-BR');
let ytLogin = null, ytLoginTimer = null;
const sp = { key: null, recent: null, recentLoading: false, share: null, editing: {} };  // estado local do painel

function ytConnectBox() {  // configuração e conexão do canal do YouTube (no painel e nas Estatísticas)
  const m = S.meta.youtube || {};
  if (m.connected) return '';
  if (!m.configured && !S.me?.admin) return '<div class="ytbox"><p>O administrador ainda não configurou o cliente OAuth do Google.</p></div>';
  if (!m.configured) return `<div class="ytbox"><p>Para postar e acompanhar os números, cole o cliente OAuth do Google
      (tipo "TVs e dispositivos de entrada limitada"; o passo a passo está no README).</p>
    <div class="ytclient"><input id="yt-client-id" placeholder="ID do cliente (…apps.googleusercontent.com)" autocomplete="off">
      <input id="yt-client-secret" placeholder="Chave secreta" type="password" autocomplete="off">
      <button class="btn small" data-yt="client">Salvar</button></div></div>`;
  const login = ytLogin && ytLogin.status === 'waiting' ? ytLogin : null;
  if (!login) return `<div class="ytbox"><p>Conecte o seu canal para postar e acompanhar visualizações e reações.</p>
    ${ytLogin?.status === 'error' ? `<p class="error">${esc(ytLogin.error)}</p>` : ''}
    <button class="btn small" data-yt="connect">Conectar o canal do YouTube</button></div>`;
  const until = new Date(login.expires_at * 1000).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  return `<div class="ytbox ytcode"><p>Abra <a href="${esc(login.verification_url)}" target="_blank" rel="noopener">${esc(login.verification_url.replace(/^https?:\/\/(www\.)?/, ''))}</a>
      (no celular ou no computador), entre na conta do canal e digite o código:</p>
    <div class="coderow"><b class="code">${esc(login.user_code)}</b><button class="btn ghost small" data-yt="copy-code">Copiar</button></div>
    <p class="muted small">Esperando a autorização… o código vale até ${until}.</p></div>`;
}
async function ytPollLogin() {
  clearTimeout(ytLoginTimer);
  try {
    const st = await api('/api/youtube');
    ytLogin = st.login;
    S.meta.youtube = { configured: st.configured, connected: st.connected, channel: st.channel };
    if (st.connected) { ytLogin = null; renderAll(); refreshSocialStats(0); return; }
  } catch (e) { console.warn(e); }
  renderAll();
  if (ytLogin?.status === 'waiting') ytLoginTimer = setTimeout(ytPollLogin, 3000);
}
async function ytSync() {  // a situação das redes muda fora da página (token salvo, servidor reiniciado)
  try {
    const [st, ig] = await Promise.all([api('/api/youtube'), api('/api/instagram')]);
    const now = { configured: st.configured, connected: st.connected, channel: st.channel };
    if (JSON.stringify([now, ig]) !== JSON.stringify([S.meta.youtube, S.meta.instagram])) {
      S.meta.youtube = now; S.meta.instagram = ig; renderAll();
    }
    if (st.login?.status === 'waiting' && !ytLoginTimer) { ytLogin = st.login; ytPollLogin(); }
  } catch (e) { console.warn(e); }
}
async function refreshSocialStats(maxAge) {  // em segundo plano: as Estatísticas mostram que está lendo
  if (RO()) return;
  if (maxAge && S.me?.plan !== 'admin') return;  // no grátis, os números só pelo botão (conta no limite do dia)
  if (!S.runs.some(r => Object.keys(r.posts || {}).length)) return;
  if (!S.meta?.youtube?.connected && !S.meta?.instagram?.connected) return;
  await startTask('social', maxAge ? `?max_age=${maxAge}` : '');
}

function numbersLine(p) {
  const parts = [[p.views, 'visualizações'], [p.likes, 'curtidas'], [p.comments, 'comentários'], [p.shares, 'compartilhamentos'], [p.saves, 'salvamentos']]
    .filter(([v], i) => v != null || i < 3).map(([v, label]) => `<span><b>${fmtInt(v)}</b> ${label}</span>`);
  const when = p.fetched_at ? `${p.manual ? 'informado' : 'lido'} em ${dt(p.fetched_at)}` : 'sem números ainda';
  return `<div class="netnums">${parts.join('')}</div><p class="muted small">${when}</p>`;
}
function netRowHtml(r, n) {
  const post = r.posts?.[n.key], job = r.post_jobs?.[n.key], sched = r.scheduled?.[n.key];
  const verb = $('#sp-when')?.value ? 'Programar' : 'Postar';
  const ytm = S.meta.youtube || {}, ig = S.meta.instagram || {};
  const head = (extra = '') => `<div class="nethead"><i class="netdot" style="--c:${n.color}"></i><b>${n.label}</b>${extra}`;
  const editing = sp.editing[n.key];
  if (job?.status === 'sending') {
    const pct = Math.round((job.progress || 0) * 100);
    return `${head(`<span class="muted small">${esc(job.message || 'Publicando')}… ${pct}%</span></div>`)}<div class="bar"><i style="width:${pct}%"></i></div>`;
  }
  if (editing === 'numbers') return `${head('</div>')}<div class="netform">
      ${['views:Visualizações', 'likes:Curtidas', 'comments:Comentários', 'shares:Compartilhamentos'].map(x => { const [k, label] = x.split(':');
        return `<label>${label}<input type="number" min="0" inputmode="numeric" data-num="${k}" value="${post?.[k] ?? ''}"></label>`; }).join('')}
      <div class="ytactions"><button class="btn small" data-sp="save-numbers" data-net="${n.key}">Salvar números</button>
        <button class="linkbtn" data-sp="cancel" data-net="${n.key}">Cancelar</button></div></div>`;
  if (editing === 'token') return `${head('</div>')}<div class="netform">
      <p class="muted small">Gere o token no painel do app na Meta (Instagram → Configuração da API com login do Instagram),
        com as permissões instagram_business_basic, instagram_business_content_publish e instagram_business_manage_insights.</p>
      <textarea id="ig-token" rows="3" placeholder="Token do Instagram (IG…)" autocomplete="off"></textarea>
      <div class="ytactions"><button class="btn small" data-sp="save-token">Salvar token</button>
        <button class="linkbtn" data-sp="cancel" data-net="instagram">Cancelar</button></div></div>`;
  if (post) {
    const soon = upcoming(post.scheduled_at);  // programado no YouTube: privado até a data
    const locked = n.key === 'youtube' && post.via === 'api' && post.privacy === 'private' && !soon;
    const auto = (n.key === 'youtube' && ytm.connected) || (n.key === 'instagram' && ig.connected && post.post_id);
    const chip = soon ? `<span class="chip" title="${esc(dt(soon))}">Programado · ${dtShort(soon)}</span>`
      : n.key === 'youtube' && post.privacy ? `<span class="chip">${esc(PRIVACY[post.privacy] || post.privacy)}</span>` : '';
    return `${head(`${chip}
        <span class="spacer"></span><a href="${esc(post.url)}" target="_blank" rel="noopener">Abrir ↗</a></div>`)}
      ${soon ? '<p class="muted small">Fica privado até lá; o próprio YouTube publica na data, mesmo com o PC desligado.</p>' : numbersLine(post)}
      ${locked ? '<p class="warnbox">O YouTube travou este vídeo como privado: ele foi enviado por um projeto da API que ainda não passou pela auditoria do Google. Para publicar, poste pelo app e vincule o novo link (desvinculando este).</p>' : ''}
      <div class="ytactions">${auto ? `<button class="linkbtn" data-sp="stats" data-net="${n.key}">Atualizar números</button>`
        : `<button class="linkbtn" data-sp="numbers" data-net="${n.key}">Informar números</button>`}
        <span class="spacer"></span><button class="linkbtn" data-sp="unlink" data-net="${n.key}">Desvincular</button></div>`;
  }
  if (sched && sched.status !== 'failed') {  // Instagram: a API não programa, o cardline publica na hora
    return `${head(`<span class="chip" title="${esc(dt(sched.publish_at))}">Programado · ${dtShort(sched.publish_at)}</span><span class="spacer"></span></div>`)}
      <p class="muted small">O cardline publica nessa hora: deixe o PC ligado e o túnel (ngrok) aberto.</p>
      ${sched.error ? `<p class="warnbox">${esc(sched.error)} Tento de novo a cada 30 s, até 1 h depois da hora marcada.</p>` : ''}
      <div class="ytactions"><span class="spacer"></span><button class="linkbtn" data-sp="unschedule" data-net="${n.key}">Cancelar a programação</button></div>`;
  }
  const failed = sched?.status === 'failed'
    ? `<p class="error">A publicação programada para ${dt(sched.publish_at)} não saiu: ${esc(sched.error)} <button class="linkbtn" data-sp="unschedule" data-net="${n.key}">Descartar</button></p>`
    : job?.status === 'failed' ? `<p class="error">${esc(job.error)}</p>` : '';
  if (n.key === 'youtube') return `${head(`<span class="spacer"></span>${ytm.connected ? `<button class="btn small" data-sp="post" data-net="youtube">${verb} no YouTube</button>` : ''}</div>`)}
    ${failed}${ytm.connected ? `<p class="muted small">${esc(ytm.channel?.title || 'canal conectado')} · pela API, o YouTube deixa o vídeo privado até o seu projeto passar pela auditoria do Google · <button class="linkbtn" data-yt="disconnect">desconectar</button></p>` : ytConnectBox()}`;
  if (n.key === 'instagram') return `${head(`<span class="spacer"></span>${ig.connected ? `<button class="btn small" data-sp="post" data-net="instagram">${verb} no Instagram</button>` : '<button class="btn ghost small" data-sp="token">Conectar o Instagram</button>'}</div>`)}
    ${failed}${ig.connected ? `<p class="muted small">@${esc(ig.username || '')} · o Reel sai público; o Instagram baixa o vídeo pelo túnel · <button class="linkbtn" data-sp="ig-disconnect">desconectar</button></p>` : ''}`;
  return `${head('<span class="spacer"></span></div>')}<p class="muted small">Sem API (o TikTok exige aprovar o app): compartilhe o vídeo, poste pelo app e vincule o link; os números você informa aqui.${verb === 'Programar' ? ' Para programar, use o agendamento do próprio TikTok.' : ''}</p>`;
}
// as redes na página da pipeline: só onde o vídeo já está, com o botão que abre o pop-up de publicar (o formulário inteiro mora
// nele, para a página ficar limpa para quem não posta)
function renderSocial(r) {
  const box = $('#r-yt');
  if (r.kind === 'cadastro' || !r.overlay || RO()) { patch(box, ''); if (sp.key && socialOpen()) $('#dlg').close(); sp.key = null; return; }
  const posted = NETS.filter(n => r.posts?.[n.key]), sending = NETS.filter(n => r.post_jobs?.[n.key]?.status === 'sending');
  const planned = NETS.filter(n => !r.posts?.[n.key] && r.scheduled?.[n.key] && r.scheduled[n.key].status !== 'failed');
  const failed = NETS.some(n => r.post_jobs?.[n.key]?.status === 'failed' || r.scheduled?.[n.key]?.status === 'failed');
  const chips = [...posted.map(n => { const p = r.posts[n.key], soon = upcoming(p.scheduled_at);
      return `<a class="netchip" href="${esc(p.url)}" target="_blank" rel="noopener"><i class="netdot" style="--c:${n.color}"></i>${n.label}<small>${
        soon ? `programado · ${dtShort(soon)}` : p.views != null ? `${fmtInt(p.views)} visualizações` : 'abrir ↗'}</small></a>`; }),
    ...planned.map(n => `<span class="netchip"><i class="netdot" style="--c:${n.color}"></i>${n.label}<small>programado · ${dtShort(r.scheduled[n.key].publish_at)}</small></span>`),
    ...sending.map(n => `<span class="netchip"><i class="netdot" style="--c:${n.color}"></i>${n.label}<small>publicando… ${Math.round((r.post_jobs[n.key].progress || 0) * 100)}%</small></span>`)];
  patch(box, `<section class="panel netsum" aria-labelledby="netsum-title"><div class="blockhead"><h3 id="netsum-title">Nas redes</h3></div>
    ${chips.length ? `<div class="netchips">${chips.join('')}</div>` : '<p class="muted small">Poste no YouTube, no Instagram ou no TikTok, ou compartilhe o vídeo pelo celular.</p>'}
    ${failed ? '<p class="error small">Uma publicação não saiu: abra para ver o motivo.</p>' : ''}
    <button type="button" class="btn ghost" data-sp="open">${posted.length ? 'Redes: números e mais posts' : 'Publicar nas redes'}</button></section>`);
  if (socialOpen()) renderSocialForm(r);
}
const socialOpen = () => $('#dlg').open && !!$('#dlgbody .ytpanel');
function openSocial(r) {
  sp.key = null;
  $('#dlgbody').innerHTML = '<div class="editcard ytdlg"><button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button><div id="sp-form"></div></div>';
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  renderSocialForm(r);
}
function renderSocialForm(r) {
  const box = $('#sp-form');
  if (!box) return;
  if (sp.key !== r.id) {  // o formulário é montado uma vez por pipeline: as atualizações não apagam o que foi digitado
    sp.key = r.id; sp.recent = null; sp.share = null; sp.editing = {};
    const sug = r.post_suggestion || {};
    box.innerHTML = `<div class="ytpanel"><h2>Publicar nas redes</h2>
      <label class="ytfield">Título (YouTube)<input id="sp-title" maxlength="100" value="${esc(sug.title || '')}"></label>
      <label class="ytfield">Legenda<textarea id="sp-caption" rows="4" maxlength="2200">${esc(sug.caption || '')}</textarea></label>
      <label class="ytfield">Tags (YouTube, separadas por vírgula)<input id="sp-tags" value="${esc((sug.tags || []).join(', '))}"></label>
      <div class="ytrow"><label class="ytfield" id="sp-variant-box">Versão<select id="sp-variant"><option value="narrado">com narração</option><option value="overlay">sem narração</option></select></label>
        <label class="ytfield">Visibilidade no YouTube<select id="sp-privacy">${Object.entries(PRIVACY).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></label></div>
      <div class="ytrow ytwhen"><label class="ytfield">Programar a publicação (opcional)<input type="datetime-local" id="sp-when"></label>
        <button class="linkbtn" data-sp="when-clear" id="sp-when-clear" hidden>Publicar agora</button></div>
      <p class="muted small" id="sp-when-note" hidden>YouTube: o vídeo sobe agora, fica privado e o próprio YouTube publica na data, mesmo com o PC desligado.
        Instagram: a API não programa, então o cardline publica na hora marcada (deixe o PC ligado e o túnel aberto).</p>
      <div class="netrows">${NETS.map(n => `<div class="netrow" id="net-${n.key}"></div>`).join('')}</div>
      <div class="ytactions"><button class="btn ghost" data-sp="share" id="sp-share">Compartilhar o vídeo</button></div>
      <p class="muted small">No celular, abre o compartilhamento com o vídeo (escolha YouTube, Instagram ou TikTok) e copia a legenda;
        no computador, baixa o vídeo. Depois de postar pelo app, vincule o link aqui.</p>
      <div class="ytlink"><b>Já postou?</b> Cole o link do vídeo no YouTube, do Reel ou do TikTok.
        <div class="ytrow"><input id="sp-url" placeholder="https://…"><button class="btn ghost small" data-sp="link">Vincular</button></div>
        <div id="sp-recent"></div></div></div>`;
    box._html = null;
  }
  $('#sp-variant-box').hidden = !r.narrated;
  const when = $('#sp-when');
  when.min = localInput(new Date(Date.now() + 5 * 60e3));
  $('#sp-when-clear').hidden = $('#sp-when-note').hidden = !when.value;
  $('#sp-privacy').disabled = !!when.value;  // programado: privado até a data, público depois
  for (const n of NETS) {
    const el = $(`#net-${n.key}`);
    if (el && !(sp.editing[n.key] && el.querySelector('.netform'))) patch(el, netRowHtml(r, n));
  }
  const share = $('#sp-share');
  if (share) share.textContent = sp.share?.file ? 'Abrir o compartilhamento' : sp.share?.loading ? 'Preparando o vídeo…' : 'Compartilhar o vídeo';
  if (S.meta.youtube?.connected && !r.posts?.youtube && !sp.recent && !sp.recentLoading) loadRecent();
  renderRecent(r);
}
async function loadRecent() {
  sp.recentLoading = true;
  try { sp.recent = await api('/api/youtube/recent'); } catch (e) { sp.recent = { error: e.message }; }
  sp.recentLoading = false;
  if (S.run) renderRecent(S.run);
}
function renderRecent(r) {
  const el = $('#sp-recent');
  if (!el) return;
  if (!S.meta.youtube?.connected || r.posts?.youtube || !sp.recent) { patch(el, ''); return; }
  if (sp.recent.error) { patch(el, `<p class="muted small">${esc(sp.recent.error)}</p>`); return; }
  patch(el, sp.recent.length ? `<p class="muted small">Últimos vídeos do seu canal:</p><ul class="ytrecent">${sp.recent.slice(0, 5).map(v => `<li>
      ${v.thumbnail ? `<img src="${esc(v.thumbnail)}" alt="" loading="lazy">` : '<span class="noimg"></span>'}
      <span><b>${esc(v.title)}</b><small class="muted">${dt(v.published_at)}</small></span>
      <button class="btn ghost small" data-sp="link-id" data-vid="${esc(v.id)}">Vincular</button></li>`).join('')}</ul>` : '');
}
function captionFor(network) {
  const caption = $('#sp-caption').value.trim(), tags = network ? S.run.post_suggestion?.hashtags?.[network] : '#shorts #reels #fyp';
  return tags ? `${caption}\n\n${tags}` : caption;
}
async function spShare(r) {  // pelo app: YouTube, Instagram e TikTok publicam normalmente (sem a trava das APIs)
  const variant = $('#sp-variant').value;
  const src = variant === 'narrado' && r.narrated ? r.narrated : r.overlay;
  const text = captionFor(null);
  try { await navigator.clipboard.writeText(text); } catch { /* sem permissão: o usuário copia à mão */ }
  if (sp.share?.file) {  // segundo toque: o arquivo já está pronto e o compartilhamento abre na hora
    const file = sp.share.file;
    try { await navigator.share({ files: [file], title: $('#sp-title').value, text }); }
    catch (e) {
      if (e.name === 'AbortError') return;
      const a = document.createElement('a');  // o aparelho recusou o arquivo: baixa, para postar pela galeria
      a.href = URL.createObjectURL(file); a.download = file.name; document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 60e3);
      notice('O celular não abriu o compartilhamento', 'Baixei o vídeo e copiei a legenda: poste pelo app da rede, escolhendo o vídeo na galeria, e depois vincule o link aqui.');
    }
    return;
  }
  const probe = new File([''], 'video.mp4', { type: 'video/mp4' });
  if (navigator.canShare?.({ files: [probe] })) {  // celular: baixa primeiro (o compartilhamento precisa do toque)
    sp.share = { loading: true };
    renderSocial(r);
    try {
      // a versão para compartilhar: abaixo de 50 MB, o limite do Chrome do Android
      const res = await fetch(`/api/runs/${r.id}/share?variant=${variant}`);
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || `erro ${res.status}`);
      const blob = await res.blob();
      sp.share = { file: new File([blob], `cardline-${r.id}.mp4`, { type: 'video/mp4' }) };
    } catch (e) { sp.share = null; notice('Não consegui baixar o vídeo', e.message); }
    renderSocial(r);
    return;
  }
  const a = document.createElement('a');  // computador: baixa o vídeo
  a.href = src; a.download = `cardline-${r.id}.mp4`; document.body.append(a); a.click(); a.remove();
  notice('O vídeo está sendo baixado e a legenda foi copiada', 'Poste pelo YouTube Studio, Instagram ou TikTok e depois vincule o link aqui.');
}
document.addEventListener('click', async ev => {
  const b = ev.target.closest('[data-yt], [data-sp]');
  if (!b) return;
  const action = b.dataset.yt || b.dataset.sp, net = b.dataset.net, r = S.run, id = S.runId;
  try {
    if (b.dataset.yt) {  // conexão do YouTube (painel e Estatísticas)
      if (action === 'client') {
        S.meta.youtube = await api('/api/youtube/client', json({ client_id: $('#yt-client-id').value, client_secret: $('#yt-client-secret').value }));
        renderAll(); return;
      }
      if (action === 'connect') { b.disabled = true; ytLogin = await api('/api/youtube/connect', { method: 'POST' }); renderAll(); ytPollLogin(); return; }
      if (action === 'copy-code') { if (await copyText(ytLogin.user_code)) b.textContent = 'Copiado'; return; }
      if (action === 'disconnect') {
        if (!await ask('Desconectar o canal do YouTube?', { ok: 'Desconectar',
          text: 'Os vídeos vinculados continuam, mas os números param de atualizar.' })) return;
        S.meta.youtube = await api('/api/youtube/disconnect', { method: 'POST' }); sp.recent = null; renderAll(); return;
      }
      return;
    }
    if (action === 'open') { openSocial(r); return; }
    if (action === 'share') { await spShare(r); return; }
    if (action === 'when-clear') { $('#sp-when').value = ''; renderSocial(r); return; }
    if (action === 'token') { sp.editing.instagram = 'token'; renderSocial(r); $('#ig-token')?.focus(); return; }
    if (action === 'numbers') { sp.editing[net] = 'numbers'; renderSocial(r); return; }
    if (action === 'cancel') { delete sp.editing[net]; renderSocial(r); return; }
    if (action === 'save-token') {
      b.disabled = true;
      S.meta.instagram = await api('/api/instagram/token', json({ token: $('#ig-token').value }));
      delete sp.editing.instagram; renderAll(); return;
    }
    if (action === 'ig-disconnect') {
      if (!await ask('Desconectar o Instagram?', { ok: 'Desconectar',
        text: 'Os Reels vinculados continuam, mas os números param de atualizar.' })) return;
      S.meta.instagram = await api('/api/instagram/disconnect', { method: 'POST' }); renderAll(); return;
    }
    if (action === 'save-numbers') {
      const body = {};
      document.querySelectorAll(`#net-${net} [data-num]`).forEach(i => { if (i.value !== '') body[i.dataset.num] = Number(i.value); });
      b.disabled = true;
      await api(`/api/runs/${id}/posts/${net}`, json(body, 'PATCH'));
      delete sp.editing[net];
    }
    if (action === 'stats') { b.disabled = true; await api(`/api/social/stats?run=${id}`, { method: 'POST' }); }
    if (action === 'post') {
      b.disabled = true;
      const when = $('#sp-when').value;  // horário do aparelho; vai com o fuso
      await api(`/api/runs/${id}/posts/${net}`, json({ title: $('#sp-title').value, caption: $('#sp-caption').value,
        privacy: $('#sp-privacy').value, variant: $('#sp-variant').value,
        tags: $('#sp-tags').value.split(',').map(t => t.trim()).filter(Boolean),
        publish_at: when ? new Date(when).toISOString() : null }));
    }
    if (action === 'unschedule') {
      const s = r.scheduled?.[net], label = NETS.find(n => n.key === net).label;
      if (s?.status !== 'failed' && !await ask(`Cancelar a publicação programada no ${label}?`,
        { text: `Ela sairia em ${dt(s?.publish_at)}.`, ok: 'Cancelar a publicação', cancel: 'Manter' })) return;
      b.disabled = true;
      await api(`/api/runs/${id}/scheduled/${net}`, { method: 'DELETE' });
    }
    if (action === 'link' || action === 'link-id') {
      const url = action === 'link' ? $('#sp-url').value : `https://youtu.be/${b.dataset.vid}`;
      if (!url.trim()) return;
      b.disabled = true;
      await api(`/api/runs/${id}/posts`, json({ url }, 'PUT'));
      if (action === 'link') $('#sp-url').value = '';
    }
    if (action === 'unlink') {
      if (!await ask(`Desvincular o post do ${NETS.find(n => n.key === net).label} desta abertura?`, { text: 'Ele continua na rede.', ok: 'Desvincular' })) return;
      await api(`/api/runs/${id}/posts/${net}`, { method: 'DELETE' });
      sp.recent = null;
    }
    await refresh();
  } catch (e) { notice(e.message); b.disabled = false; }
});

// ---- gráfico: abertura vs visualizações e reações nas redes ----
let ytWidth = 0;
// quando o vídeo saiu na rede: a hora programada (YouTube) ou a da publicação; vinculado à mão, a do vínculo
const postTime = p => p?.scheduled_at || p?.published_at || p?.posted_at || null;
const pubTime = r => Object.values(r.posts || {}).map(postTime).filter(Boolean).sort((a, b) => new Date(a) - new Date(b))[0] || null;
// a cor do vídeo n (na ordem de publicação): o matiz anda pelo ângulo de ouro, então vizinhos nunca se parecem e
// dezenas de vídeos ganham cores diferentes; o tom (mais vivo no escuro, mais escuro no claro) vem do tema
const videoColor = n => `oklch(var(--vid-l) var(--vid-c) ${Math.round((n * 137.508 + 25) % 360)})`;
function renderSocialChart() {
  const card = $('#yt-card');
  if (!card) return;
  const runs = S.runs.filter(r => Object.keys(r.posts || {}).length).sort((a, b) => runTime(a) - runTime(b));
  const nets = NETS.filter(n => runs.some(r => r.posts[n.key]));
  patch($('#yt-connect-resumo'), S.meta.youtube?.connected || !S.meta.youtube?.configured ? '' : ytConnectBox());
  patch($('#yt-legend'), '');  // a cor é do vídeo: quem faz de legenda é a tabela, com o mesmo ponto colorido
  $('#yt-tabledetails').hidden = !runs.length;
  // "Atualizar números": lê de novo todos os vídeos que a API alcança (rede conectada e post com ID na rede)
  const canRead = S.meta.youtube?.connected || S.meta.instagram?.connected;
  S.ytReadable = !!(runs.length && canRead);  // o botão e a hora da leitura ficam na barra de atualizar
  renderStatTabs();
  if (runs.length && canRead) {
    const posts = runs.flatMap(r => Object.entries(r.posts));
    const reads = posts.filter(([n, p]) => p.post_id && S.meta[n]?.connected).map(([, p]) => p.fetched_at);
    const oldest = reads.every(Boolean) && reads.length ? reads.reduce((a, b) => new Date(a) < new Date(b) ? a : b) : null;
    patch($('#yt-read-when'), (oldest ? `Números lidos em ${dt(oldest)}.` : reads.length ? 'Há vídeos sem números lidos.' : '') +
      (posts.some(([n]) => n === 'tiktok') ? ' Os do TikTok são informados à mão, em cada pipeline.' : ''));
  }
  if (!runs.length) {
    patch($('#yt-charts'), '<p class="muted chartempty">Poste ou vincule o vídeo de uma abertura (na página da pipeline) para acompanhar as visualizações e reações aqui.</p>');
    patch($('#yt-table'), '');
    return;
  }
  if (!ytWidth) return;
  // uma barra por dia de publicação, empilhada por vídeo (as redes do vídeo somadas), cada vídeo com a sua cor; o
  // toque mostra cada vídeo do dia. Vídeo programado que ainda não saiu fica fora das barras (só na tabela).
  const react = p => p ? (p.likes ?? 0) + (p.comments ?? 0) : null;
  const sum = (r, value) => nets.reduce((t, n) => t + (value(r.posts[n.key]) ?? 0), 0);
  const result = r => r.paid_usd ? (r.value_now - r.paid_usd) / r.paid_usd : null;
  const pctRes = res => `${res >= 0 ? '+' : '−'}${Math.abs(res * 100).toFixed(0)}%`;
  const now = Date.now();
  const videos = runs.map(r => ({ r, at: pubTime(r) })).filter(v => v.at && new Date(v.at).getTime() <= now)
    .sort((a, b) => new Date(a.at) - new Date(b.at));
  const later = runs.length - videos.length;
  const color = Object.fromEntries(videos.map((v, i) => [v.r.id, videoColor(i)]));
  const dayOf = at => { const d = new Date(at); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
  const days = [];
  for (const v of videos) {
    const day = dayOf(v.at);
    if (days.at(-1)?.day !== day) days.push({ day, videos: [] });
    days.at(-1).videos.push(v);
  }
  const hhmm = at => new Date(at).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  const multiples = [{ title: 'Visualizações', value: p => p?.views }, { title: 'Reações (curtidas + comentários)', value: react }];
  const wide = ytWidth >= 640, W = wide ? Math.floor((ytWidth - 24) / 2) : ytWidth, H = 200;
  const m = { l: 44, r: 8, t: 10, b: 28 }, pw = W - m.l - m.r, ph = H - m.t - m.b;
  const html = !days.length ? '<p class="muted chartempty">Nenhum vídeo publicado ainda: os programados aparecem aqui quando saírem.</p>'
    : multiples.map(mp => {
      const max = Math.max(1, ...days.map(d => d.videos.reduce((t, v) => t + sum(v.r, mp.value), 0)));
      const st = Math.max(1, Math.ceil(niceStep(max))), top = Math.ceil(max / st) * st;
      const slot = pw / days.length, bw = Math.max(6, Math.min(48, slot * 0.7));
      const y = v => m.t + ph - v / top * ph;
      let svg = '';
      for (let v = 0; v <= top; v += st) svg += `<line class="grid" x1="${m.l}" x2="${W - m.r}" y1="${y(v).toFixed(1)}" y2="${y(v).toFixed(1)}"/><text class="tick" x="${m.l - 6}" y="${y(v).toFixed(1)}" text-anchor="end" dominant-baseline="middle">${fmtInt(v)}</text>`;
      let lastLabel = -1e9;
      days.forEach((d, i) => {
        const cx = m.l + slot * (i + 0.5), x0 = cx - bw / 2;
        let base = 0;
        const parts = d.videos.map(v => ({ v, val: sum(v.r, mp.value) })).filter(x => x.val > 0);
        parts.forEach(({ v, val }, k) => {
          const gap = k < parts.length - 1 && y(base) - y(base + val) > 3 ? 1 : 0;  // uma fresta separa um vídeo do de cima
          const y1 = y(base + val) + gap, y0 = y(base), rr = k === parts.length - 1 ? Math.min(5, (y0 - y1), bw / 2) : 0;
          svg += `<path d="M${x0.toFixed(1)},${y0.toFixed(1)}V${(y1 + rr).toFixed(1)}Q${x0.toFixed(1)},${y1.toFixed(1)} ${(x0 + rr).toFixed(1)},${y1.toFixed(1)}H${(x0 + bw - rr).toFixed(1)}Q${(x0 + bw).toFixed(1)},${y1.toFixed(1)} ${(x0 + bw).toFixed(1)},${(y1 + rr).toFixed(1)}V${y0.toFixed(1)}Z" style="fill:${v.r.id in color ? color[v.r.id] : 'var(--muted)'}"/>`;
          base += val;
        });
        if (cx - lastLabel >= 40 || i === days.length - 1) {  // as datas só onde cabem
          svg += `<text class="tick" x="${cx.toFixed(1)}" y="${H - 8}" text-anchor="middle">${dayLabel(d.day)}</text>`;
          lastLabel = cx;
        }
        svg += `<rect class="hit" data-i="${i}" x="${(cx - slot / 2).toFixed(1)}" y="0" width="${slot.toFixed(1)}" height="${H}" fill="transparent"/>`;
      });
      const label = `${mp.title} por dia de publicação: ${days.map(d => `${dayLabel(d.day)}: ${d.videos.map(v => `#${v.r.id} ${fmtInt(sum(v.r, mp.value))}`).join(', ')}`).join('; ')}`;
      return `<figure class="ytmultiple"><figcaption>${mp.title}</figcaption><svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}">${svg}</svg></figure>`;
    }).join('') + (later ? `<p class="muted small ytlater">${later === 1 ? '1 vídeo programado ainda não saiu' : `${later} vídeos programados ainda não saíram`}: entra${later === 1 ? '' : 'm'} no dia em que for${later === 1 ? '' : 'em'} publicado${later === 1 ? '' : 's'}.</p>` : '');
  const changed = patch($('#yt-charts'), html + '<div class="tip" id="yt-tip" hidden></div>');
  // no celular a tabela vira lista (cada vídeo em duas linhas): o .brk quebra a linha e o data-label nomeia o número.
  // A mais vista primeiro; o ponto antes do número da pipeline é a cor do vídeo nas barras.
  const rows = runs.flatMap(r => NETS.filter(n => r.posts[n.key]).map(n => ({ r, n, p: r.posts[n.key] })))
    .sort((a, b) => (b.p.views ?? -1) - (a.p.views ?? -1));
  patch($('#yt-table'), `<table class="stack"><thead><tr><th>Abertura</th><th>Publicação</th><th>Rede</th><th class="r">Resultado</th><th class="r">Visualizações</th><th class="r">Curtidas</th><th class="r">Comentários</th><th class="r">Compart.</th></tr></thead>
    <tbody>${rows.map(({ r, n, p }) => { const res = result(r), at = postTime(p); return `<tr>
      <td>${r.id in color ? `<i class="vdot" style="--c:${color[r.id]}"></i>` : '<i class="vdot none"></i>'}<a href="#/pipelines/${r.id}">#${r.id}</a></td><td>${at ? `${dtShort(at)}${new Date(at).getTime() > now ? ' <small class="muted">(programado)</small>' : ''}` : '—'}</td>
      <td><a href="${esc(p.url)}" target="_blank" rel="noopener">${n.label}</a>${p.manual ? ' <small class="muted">(informado)</small>' : ''}</td>
      <td class="brk" aria-hidden="true"></td>
      <td class="r res ${res == null ? 'nil' : cls(res)}" data-label="no booster">${res == null ? '—' : pctRes(res)}</td>
      <td class="r" data-label="${p.views === 1 ? 'visualização' : 'visualizações'}">${fmtInt(p.views)}</td>
      <td class="r${p.likes ? '' : ' nil'}" data-label="${p.likes === 1 ? 'curtida' : 'curtidas'}">${fmtInt(p.likes)}</td>
      <td class="r${p.comments ? '' : ' nil'}" data-label="${p.comments === 1 ? 'comentário' : 'comentários'}">${fmtInt(p.comments)}</td>
      <td class="r${p.shares ? '' : ' nil'}" data-label="compart.">${fmtInt(p.shares)}</td></tr>`; }).join('')}</tbody></table>`);
  if (!changed || !days.length) return;
  const tip = $('#yt-tip'), wrap = $('#yt-charts');
  wrap.querySelectorAll('.hit').forEach(hit => {
    const show = () => {
      const d = days[+hit.dataset.i];
      tip.replaceChildren();
      const head = document.createElement('div'); head.className = 't-head';
      head.textContent = `${new Date(`${d.day}T12:00:00`).toLocaleDateString('pt-BR')} · ${d.videos.length} ${d.videos.length === 1 ? 'vídeo' : 'vídeos'}`;
      tip.append(head);
      for (const v of d.videos.slice().reverse()) {  // na ordem da pilha: o de cima primeiro
        const r = v.r, res = result(r);
        const row = document.createElement('div'); row.className = 't-row';
        const dot = document.createElement('i'); dot.className = 'vdot'; dot.style.setProperty('--c', color[r.id]);
        const val = document.createElement('b'); val.textContent = fmtInt(sum(r, p => p?.views));
        const name = document.createElement('span');
        const perNet = nets.filter(n => r.posts[n.key]).map(n => `${n.label} ${fmtInt(r.posts[n.key].views)}`).join(', ');
        const nr = sum(r, react);
        name.textContent = `#${r.id} às ${hhmm(v.at)} · ${fmtInt(nr)} ${nr === 1 ? 'reação' : 'reações'}${nets.length > 1 ? ` (${perNet})` : ''}${res != null ? ` · booster ${pctRes(res)}` : ''}`;
        row.append(dot, val, name); tip.append(row);
      }
      tip.hidden = false;
      const box = hit.getBoundingClientRect(), host = wrap.getBoundingClientRect();
      const x = box.left - host.left + box.width / 2, tw = tip.offsetWidth;
      tip.style.left = `${Math.max(0, Math.min(host.width - tw, x - tw / 2))}px`;
      tip.style.top = `${box.top - host.top + 8}px`;
    };
    hit.addEventListener('pointerenter', show);
    hit.addEventListener('pointerdown', show);
    hit.addEventListener('pointerleave', () => { tip.hidden = true; });
  });
}
new ResizeObserver(([entry]) => {
  const w = Math.round(entry.contentRect.width);
  if (Math.abs(w - ytWidth) > 2) { ytWidth = w; if (S.meta) renderSocialChart(); }
}).observe($('#yt-charts'));

// ---- plano: o grátis tem um limite por dia de cada tipo de pipeline e de atualizações ----
S.quota = null;
const QUOTA_WHAT = { abertura: ['abertura de booster', 'aberturas de booster'], cadastro: ['cadastro de coleção', 'cadastros de coleção'],
  lacrados: ['registro de selados', 'registros de selados'], deck: ['exportação de lista', 'exportações de lista'], atualizacao: ['atualização', 'atualizações'] };
const quotaLeft = what => !S.quota?.limits || (S.quota.used[what] || 0) < S.quota.limits[what];
function planText() {  // "Plano grátis: por dia, 2 aberturas de booster, 1 cadastro de coleção..."
  const q = S.quota;
  if (!q) return '';
  if (q.plan === 'admin') return `Plano ${q.name.toLowerCase()}`;
  if (!q.limits) return `Plano ${q.name.toLowerCase()}: pipelines, atualizações e listas de cartas sem limite`
    + (q.verify ? '.' : '; sem a conferência das cartas com IA.');
  const parts = Object.entries(q.limits).map(([k, n]) => `${n} ${n === 1 ? QUOTA_WHAT[k][0] : QUOTA_WHAT[k][1]}`);
  return `Plano ${q.name.toLowerCase()}: por dia, ${parts.slice(0, -1).join(', ')} e ${parts.at(-1)}`
    + (q.lists != null ? `; até ${q.lists} listas de cartas` : '; listas de cartas sem limite')
    + (q.verify ? '.' : '; sem a conferência das cartas com IA.');
}
function quotaText(what) {  // "Hoje: 1 de 2 aberturas de booster (plano grátis)."
  if (!S.quota?.limits) return '';
  const lim = S.quota.limits[what], used = Math.min(S.quota.used[what] || 0, lim), [one, many] = QUOTA_WHAT[what];
  return `Hoje: ${used} de ${lim} ${lim === 1 ? one : many} (plano ${S.quota.name.toLowerCase()}).`;
}
async function loadQuota() {
  if (RO()) return;
  try { S.quota = await api('/api/quota'); } catch { return; }
  renderQuota();
}
function renderQuota() {
  const free = !!S.quota?.limits;
  $('#quota-updates').hidden = !free;
  $('#quota-updates').textContent = free ? quotaText('atualizacao') : '';
  const out = free && !quotaLeft('atualizacao');
  for (const b of ['#refresh-prices', '#yt-refresh']) if (out) { $(b).disabled = true; $(b).title = 'O limite de atualizações de hoje já foi usado'; }
  if (currentView() === 'nova') {  // no plano grátis o logo do cardline fica sempre
    syncNewQuota();
    if (!canDropBrand()) newVideo.brand = true;
    renderNewVideo();
  }
}

// ---- painel do administrador: os números da plataforma, as contas e os vídeos liberados para os parceiros ----
async function loadAdmin() {
  if (!S.me?.admin) { patch($('#view-admin'), '<p class="empty">Só o administrador vê este painel.</p>'); return; }
  const models = api('/api/admin/video-models').catch(() => null);  // sem a lista dos modelos, o resto do painel aparece
  try { S.admin = await api('/api/admin/stats'); } catch (e) { patch($('#view-admin'), `<p class="empty">${esc(e.message)}</p>`); return; }
  S.adminModels = await models;
  renderAdmin();
}
// os modelos do vídeo em chroma key (os do realista e os de desenho): a linha com a capa, o nome e se já foi preparado; tocar abre a edição
function modelsSection() {
  const m = S.adminModels;
  if (!m) return '';
  return `<section><div class="toolbar"><h3 class="grouphead">Modelos do vídeo (${m.items.length})</h3><span class="spacer"></span>
      <button type="button" class="btn ghost small" data-model-add>+ Enviar modelo</button></div>
    ${m.items.length ? `<ul class="panel slist runlist">${m.items.map(x => `<li><button type="button" class="runrow modelrow" data-model-edit="${esc(x.id)}">
        ${x.poster ? `<img class="modelposter" src="${esc(x.poster)}" alt="" loading="lazy">` : '<span class="runfan blank"></span>'}
        <span class="rinfo"><span class="rtitle"><b>${esc(x.name)}</b></span>
          <small>${x.style === 'desenho' ? 'Desenho · ' : 'Realista · '}${x.ready ? 'Pronto' : 'Prepara na primeira exportação'}${x.private ? ' · só para você' : ''}</small></span>
      </button></li>`).join('')}</ul>` : ''}
    <p class="kvnote">Um vídeo curto (até ${m.max_seconds} s) de mãos tirando cartas de uma pilha, com as cartas de uma cor só (como um verde)
      num fundo liso de outra (como um rosa): só as mãos ficam, e o cardline põe o fundo, a sleeve e as cartas da lista.
      O primeiro da lista é o padrão de quem exporta. Um modelo de desenho (mãos de desenho animado) entra no estilo Desenho, no lugar do polegar desenhado.</p></section>`;
}
function modelForm(x) {  // enviar um modelo (sem x) ou mudar o nome e quem usa
  $('#dlgbody').innerHTML = `<form class="editcard" id="model-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>${x ? 'Modelo do vídeo' : 'Enviar modelo'}</h2>
      <div class="kv formrows">
        ${x ? '' : setRow('Vídeo', `<label class="btn ghost small filebtn">Escolher<input type="file" id="model-file" accept="video/mp4,video/quicktime,video/webm,.mp4,.mov,.m4v,.webm" hidden></label>
          <span class="muted exphoto" id="model-file-name">Nenhum</span>`)}
        ${setRow('<label for="model-name">Nome</label>', `<input id="model-name" class="grow" maxlength="40" value="${esc(x?.name || '')}" placeholder="Ex.: Duas mãos">`)}
        ${setRow('Estilo', `<span class="seg" role="group" aria-label="Estilo do modelo">${[['realista', 'Realista'], ['desenho', 'Desenho']].map(([k, label]) =>
          `<button type="button" data-model-style="${k}" aria-pressed="${(x?.style || 'realista') === k}">${label}</button>`).join('')}</span>`)}
        ${x ? formSwitch('model-private', 'Só para mim', x.private, false, 'As outras contas não veem este modelo (para testar antes de liberar).') : ''}
      </div>
      <p class="kvnote">${x ? (x.ready ? 'Pronto: as exportações já usam este modelo.' : 'O cardline prepara o modelo na primeira exportação com ele (uns segundos).')
        : `As cartas de uma cor só (verde) num fundo liso de outra (rosa), a pilha sozinha no meio do primeiro quadro e as mãos tirando uma carta por vez para os lados. Até ${S.adminModels?.max_seconds || 90} s e ${S.adminModels?.max_mb || 80} MB.`}</p>
      <div class="actions"><button class="btn" id="model-save">${x ? 'Salvar' : 'Enviar'}</button></div>
      ${x ? '<p class="formdel"><button type="button" class="linkbtn danger" id="model-del">Apagar o modelo</button></p>' : ''}
      <p class="error" id="model-error" hidden></p>
    </form>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  const fail = e => { $('#model-error').textContent = e.message; $('#model-error').hidden = false; $('#model-save').disabled = false; };
  if (!x) $('#model-file').onchange = () => { $('#model-file-name').textContent = $('#model-file').files[0]?.name || 'Nenhum'; };
  const styles = [...$('#model-form').querySelectorAll('[data-model-style]')];
  styles.forEach(b => { b.onclick = () => styles.forEach(o => o.setAttribute('aria-pressed', String(o === b))); });
  const style = () => $('#model-form [data-model-style][aria-pressed="true"]')?.dataset.modelStyle || 'realista';
  $('#model-form').onsubmit = async ev => {
    ev.preventDefault();
    $('#model-save').disabled = true; $('#model-error').hidden = true;
    try {
      if (x) await api(`/api/admin/video-models/${x.id}`, json({ name: $('#model-name').value, private: $('#model-private').checked, style: style() }, 'PATCH'));
      else {
        const f = $('#model-file').files[0];
        if (!f) throw new Error('Escolha o vídeo do modelo.');
        $('#model-save').textContent = 'Enviando…';
        const ext = (f.name.split('.').pop() || 'mp4').toLowerCase();
        await api(`/api/admin/video-models?${new URLSearchParams({ name: $('#model-name').value, ext, style: style() })}`, { method: 'POST', body: f });
      }
      $('#dlg').close();
      S.meta = await api('/api/meta');
      loadAdmin();
    } catch (e) { if (!x) $('#model-save').textContent = 'Enviar'; fail(e); }
  };
  if (x) $('#model-del').onclick = async () => {
    if (!await ask(`Apagar o modelo “${x.name}”?`, { ok: 'Apagar', danger: true,
      text: 'Os vídeos já gerados continuam; as exportações novas usam outro modelo.' })) return;
    try { await api(`/api/admin/video-models/${x.id}`, { method: 'DELETE' }); $('#dlg').close(); S.meta = await api('/api/meta'); loadAdmin(); }
    catch (e) { fail(e); }
  };
}
function renderAdmin() {
  const a = S.admin;
  if (!a) { patch($('#view-admin'), '<p class="empty">Carregando…</p>'); return; }
  const sum = o => Object.values(o || {}).reduce((x, n) => x + n, 0);
  const NET = { youtube: 'YouTube', instagram: 'Instagram', tiktok: 'TikTok' };
  const KIND = { abertura: ['abertura', 'aberturas'], cadastro: ['cadastro', 'cadastros'], lacrados: ['registro de selados', 'registros de selados'] };
  const GAME = Object.fromEntries(S.meta.games.map(g => [g.key, g.short]));
  const name = (nm, n) => Array.isArray(nm) ? nm[n === 1 ? 0 : 1] : nm;  // [singular, plural] ou um nome só
  const list = (o, names) => Object.entries(o || {}).filter(([, n]) => n).map(([k, n]) => `${fmtInt(n)} ${esc(name(names[k], n) || k)}`).join(' · ') || '—';
  // os números em cartões, como os das Estatísticas, e as contas como linhas, no padrão das listas
  const usage = u => u.plan !== 'free' ? 'sem limite'  // o administrador e, por enquanto, o Premium
    : Object.entries(S.quota?.limits || { abertura: 2, cadastro: 1, lacrados: 1, atualizacao: 2 }).map(([k, lim]) =>
      `<span class="${u.used_today[k] >= lim ? 'down' : ''}" title="${esc(QUOTA_WHAT[k][1])} hoje">${{ abertura: 'A', cadastro: 'C', lacrados: 'L', atualizacao: 'U' }[k]} ${u.used_today[k]}/${lim}</span>`).join('');
  const plan = p => ({ admin: 'Administrador', free: 'Grátis', premium: 'Premium' }[p] || p);
  const planAction = u => u.plan === 'admin' ? ''
    : u.plan === 'premium' ? `<button type="button" class="linkbtn" data-plan-user="${u.id}" data-plan="free">Voltar ao grátis</button>`
    : `<button type="button" class="btn ghost small" data-plan-user="${u.id}" data-plan="premium">Tornar Premium</button>`;
  const count = p => a.users.filter(u => u.plan === p).length;
  patch($('#view-admin'), `<div class="toolbar"><h2>Admin</h2><span class="spacer"></span>
      <button class="linkbtn" data-admin-reload>↻ Atualizar</button></div>
    <div class="stats">
      ${statCard('Publicados pelo cardline', fmtInt(sum(a.videos.api)), list(a.videos.api, NET))}
      ${statCard('Vinculados', fmtInt(sum(a.videos.link)), sum(a.videos.link) ? list(a.videos.link, NET) : 'postados pelo app')}
      ${statCard('Vídeos gerados', fmtInt(a.videos.rendered), `${fmtInt(a.videos.narrated)} narrados`)}
      ${statCard('Cartas registradas', fmtInt(a.cards.total), `${list(a.cards.by_game, GAME)} · ${fmtInt(a.cards.sealed)} selados`)}
      ${statCard('Pipelines', fmtInt(sum(a.runs.executed)), `${list(a.runs.executed, KIND)} · ${fmtInt(a.runs.today)} hoje`)}
      ${statCard('Contas', fmtInt(a.users.length), [count('free') && `${count('free')} grátis`, count('premium') && `${count('premium')} premium`].filter(Boolean).join(' · '))}
    </div>
    <section><h3 class="grouphead">Contas</h3><ul class="panel slist runlist">${a.users.map(u => `<li><div class="runrow userrow">
        ${avatar(u, 'row')}
        <span class="rinfo"><span class="rtitle"><b>${esc(u.name || u.email)}</b></span>${u.name ? `<small>${esc(u.email)}</small>` : ''}
          ${u.handle ? `<small><a href="/@${encodeURIComponent(u.handle)}#/colecao" title="Abre a conta só para ver, mesmo com o perfil privado">@${esc(u.handle)} ›</a></small>` : ''}
          <small><span>${fmtInt(u.runs)} ${u.runs === 1 ? 'pipeline' : 'pipelines'}</span> · <span>${fmtInt(u.cards)} cartas</span> · <span>último acesso ${u.last_seen ? dtShort(u.last_seen) : '—'}</span></small>
          <small class="usage">${usage(u)}</small></span>
        <span class="uplan"><b>${plan(u.plan)}</b>${planAction(u)}</span>
      </div></li>`).join('')}</ul>
      <p class="kvnote">Uso de hoje (feito/limite): A aberturas, C cadastros, L registros de selados, U atualizações.
        O Premium tem as listas de cartas sem limite; os outros limites dele ainda são os do grátis.</p>
      <p class="error" id="plan-error" hidden></p></section>
    <section><h3 class="grouphead">Vídeos liberados para os parceiros (${a.partner_videos.length})</h3>
      ${a.partner_videos.length ? `<ul class="panel slist partnervideos">${a.partner_videos.map(v => `<li>
        ${v.poster ? `<img src="${esc(v.poster)}" alt="" loading="lazy">` : '<span class="noimg"></span>'}
        <span><b>#${v.id}</b> · ${esc(GAME[v.game] || v.game)} · ${esc(v.email || '—')}<br>
          <span class="muted small">${dt(v.recorded_at || v.created_at)} · ${esc(v.video_name)}${v.status === 'held' ? ' · aguardando o limite' : ''}
            ${v.terms ? ` · <button type="button" class="linkbtn" data-terms>termo de ${esc(v.terms.split('-').reverse().join('/'))}</button>` : ''}</span>
          ${v.copies?.length ? `<br><span class="small">Pipelines de parceiro: ${v.copies.map(x => `${x.mine ? `<a href="#/pipelines/${x.id}">#${x.id}</a>` : `#${x.id}`}
            (${esc(x.user || '—')}, ${esc((STATUS[x.status] || x.status).toLowerCase())})`).join(' · ')}</span>` : ''}</span>
        ${v.video ? `<span class="partneractions"><button type="button" class="btn ghost small" data-partner-run="${v.id}" title="Roda o vídeo original de novo numa conta, com o logo, a narração e as redes dela">Nova pipeline</button>
          <a class="btn ghost small" href="${esc(v.video)}" download="cardline-${v.id}.${esc(v.video.split('.').pop())}" title="O vídeo como foi enviado, sem overlay nem narração">Baixar original</a></span>`
          : '<span class="muted small">vídeo original não encontrado</span>'}</li>`).join('')}</ul>`
        : '<p class="kvnote">Nenhum vídeo liberado ainda. No plano grátis, toda abertura de booster libera o vídeo.</p>'}</section>
    ${modelsSection()}`);
}
$('#view-admin').addEventListener('click', async ev => {
  if (ev.target.closest('[data-admin-reload]')) loadAdmin();
  const pl = ev.target.closest('[data-plan-user]');
  if (pl) {  // tornar Premium ou voltar ao grátis: a linha mostra o plano novo na hora
    pl.disabled = true;
    try { await api(`/api/admin/users/${pl.dataset.planUser}`, json({ plan: pl.dataset.plan }, 'PATCH')); $('#plan-error').hidden = true; }
    catch (e) { $('#plan-error').textContent = e.message; $('#plan-error').hidden = false; pl.disabled = false; return; }
    loadAdmin();
  }
  const p = ev.target.closest('[data-partner-run]');
  if (p) newPartnerRun(+p.dataset.partnerRun);
  if (ev.target.closest('[data-model-add]')) modelForm(null);
  const md = ev.target.closest('[data-model-edit]');
  if (md) modelForm(S.adminModels?.items.find(x => x.id === md.dataset.modelEdit));
});
// ---- a fila do servidor (Admin → Fila): a pipeline rodando e as que esperam, de todas as contas. Arrastar pelo ⠿ muda
// a ordem; "Tirar" deixa a pipeline interrompida (o dono põe de volta com "Continuar"); "Parar" mata a que está rodando ----
let queueTimer = null;
async function loadQueue() {
  clearTimeout(queueTimer);
  if (currentView() !== 'fila') return;
  if (!S.me?.admin) { patch($('#view-fila'), '<p class="empty">Só o administrador vê a fila.</p>'); return; }
  if (!$('#view-fila')._dragging) {
    try { S.queue = await api('/api/admin/queue'); } catch (e) { patch($('#view-fila'), `<p class="empty">${esc(e.message)}</p>`); return; }
    renderQueue();
  }
  queueTimer = setTimeout(loadQueue, S.queue?.running.length || S.queue?.queued.length ? 2000 : 8000);
}
const since = a => {  // "3min", "1h 05min": há quanto tempo a pipeline roda
  const m = Math.max(0, Math.round((Date.now() - new Date(a)) / 60e3));
  return m < 60 ? `${m}min` : `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, '0')}min`;
};
function queueRunRow(r, running) {
  const href = r.mine || !r.user?.handle ? `#/pipelines/${r.id}` : `/@${encodeURIComponent(r.user.handle)}#/pipelines/${r.id}`;
  const who = r.user ? (r.mine ? 'você' : r.user.handle ? `@${esc(r.user.handle)}` : esc(r.user.name || '?')) : 'sem dono';
  const game = S.meta.games.find(g => g.key === r.game)?.short || r.game;
  const p = Math.round((r.progress ?? 0) * 100);
  return `<a class="runrow queuerow" href="${href}">
    ${r.user ? avatar(r.user, 'row') : '<span class="runfan blank"></span>'}
    <span class="rinfo">
      <span class="rtitle"><b>${RUN_NAME[r.kind] || r.kind} #${r.id}</b></span>
      <small><span>${who}</span> · <span>${esc(game)}</span> · ${running ? `<span>começou ${dtShort(r.started_at)}</span> · <span>há ${since(r.started_at)}</span>`
        : `<span>entrou ${dtShort(r.released_at || r.created_at)}</span>`}</small>
      ${running ? `<div class="bar"><i style="width:${p}%"></i></div><small>${esc([r.step_label, r.message].filter(Boolean).join(' · '))}</small>`
        : r.resume_label ? `<small>reprocessa a partir de “${esc(r.resume_label)}”</small>` : ''}
    </span></a>`;
}
function renderQueue() {
  const q = S.queue, box = $('#view-fila');
  if (!q) { patch(box, '<p class="empty">Carregando…</p>'); return; }
  if (box._dragging) return;
  patch(box, `<div class="toolbar"><h2>Fila</h2></div>
    <section class="panel tradegroup"><div class="blockhead"><h3>Rodando</h3></div>
      ${q.running.length ? `<ul class="slist runlist listrows">${q.running.map(r => `<li>${queueRunRow(r, true)}
        <button type="button" class="btn ghost small danger qact" data-queue-stop="${r.id}">Parar</button></li>`).join('')}</ul>`
        : '<p class="kvnote">Nenhuma pipeline rodando agora.</p>'}</section>
    <section class="panel tradegroup"><div class="blockhead"><h3>Na fila</h3>${q.queued.length ? `<span class="kindchip">${q.queued.length}</span>` : ''}</div>
      ${q.queued.length ? `<ul class="slist runlist listrows" id="queue-list">${q.queued.map(r => `<li data-lid="${r.id}">
        <button type="button" class="draghandle" data-drag aria-label="Mover a pipeline #${r.id} na fila (setas para cima e para baixo)" title="Arraste para mudar a ordem">${GRIP}</button>
        ${queueRunRow(r, false)}
        <button type="button" class="linkbtn qact" data-queue-out="${r.id}">Tirar</button></li>`).join('')}</ul>`
        : '<p class="kvnote">Nenhuma pipeline esperando.</p>'}</section>
    ${q.queued.length > 1 ? '<p class="kvnote">Arraste pelo ⠿ para mudar a ordem: a de cima roda primeiro. As que entrarem depois vão para o fim.</p>' : ''}
    <p class="error" id="queue-error" hidden></p>`);
}
async function queueAct(call) {  // a resposta já é a fila nova
  try { S.queue = await call(); $('#queue-error').hidden = true; }
  catch (e) { $('#queue-error').textContent = e.message; $('#queue-error').hidden = false; }
  renderQueue();
}
sortable($('#view-fila'), async (ul, focus) => {
  const ids = [...ul.children].map(li => +li.dataset.lid);
  if (ids.join() === S.queue.queued.map(r => r.id).join()) return;
  S.queue.queued.sort((a, b) => ids.indexOf(a.id) - ids.indexOf(b.id));  // na hora, sem esperar o servidor
  await queueAct(() => api('/api/admin/queue', json({ ids }, 'PUT')));
  if (focus) document.querySelector(`#view-fila [data-lid="${focus}"] [data-drag]`)?.focus();
});
$('#view-fila').addEventListener('click', async ev => {
  const out = ev.target.closest('[data-queue-out]'), stop = ev.target.closest('[data-queue-stop]');
  const r = (out || stop) && [...S.queue.running, ...S.queue.queued].find(x => x.id === +(out || stop).dataset[out ? 'queueOut' : 'queueStop']);
  if (!r) return;
  const other = r.mine ? '' : ' O dono recebe um aviso.';
  if (out && await ask(`Tirar a pipeline #${r.id} da fila?`, { ok: 'Tirar',
    text: `Ela fica interrompida e não roda. “Continuar”, na página dela, põe de volta no fim da fila.${other}` })) {
    out.disabled = true;
    queueAct(() => api(`/api/admin/queue/${r.id}`, { method: 'DELETE' }));
  }
  if (stop && await ask(`Parar a pipeline #${r.id}?`, { ok: 'Parar', danger: true,
    text: `O que ela está fazendo agora se perde. Ela fica interrompida e “Continuar” recomeça do último ponto guardado.${other}` })) {
    stop.disabled = true; stop.textContent = 'Parando…';
    queueAct(() => api(`/api/admin/queue/${r.id}/stop`, { method: 'POST' }));
  }
});
// o vídeo original liberado para os parceiros roda de novo numa conta (a sua ou a de um parceiro), com o logo, a
// narração e as redes dela; as cartas não entram na coleção dessa conta, e a pipeline não conta no limite do dia
function newPartnerRun(source) {
  const nm = S.meta.narration;
  $('#dlgbody').innerHTML = `<form class="editcard" id="prun-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Nova pipeline com o vídeo #${source}</h2>
      <p class="muted">O vídeo original, sem overlay nem narração, roda de novo na conta escolhida, com o logo, a narração e
        as redes dela. As cartas não entram na coleção dessa conta, e a pipeline não conta no limite do dia.</p>
      <div class="kv formrows">${setRow('<label for="prun-user">Conta</label>', `<select id="prun-user">${S.admin.users.map(u => `<option value="${u.id}"${u.plan === 'admin' ? ' selected' : ''}>${
        esc(u.name || u.email)}${u.plan === 'admin' ? ' (você)' : ''}</option>`).join('')}</select>`)}
        ${formSwitch('prun-narration', `Narrar o vídeo ${BETA}`, !nm.unavailable, !!nm.unavailable)}</div>
      ${nm.unavailable ? `<p class="muted small">Narração indisponível: ${esc(nm.unavailable)}</p>` : ''}
      <div class="actions"><button class="btn" id="prun-save">Criar pipeline</button></div>
      <p class="error" id="prun-error" hidden></p>
    </form>`;
  $('#dlg').className = 'dlg narrow';
  $('#dlg').showModal();
  $('#prun-form').onsubmit = async ev => {
    ev.preventDefault();
    $('#prun-save').disabled = true;
    try {
      const out = await api('/api/admin/partner-runs', json({ source, user_id: +$('#prun-user').value, narration: $('#prun-narration').checked }));
      $('#dlg').close();
      if (out.user_id === S.me?.user?.id) location.hash = `#/pipelines/${out.id}`;
      else loadAdmin();
    } catch (e) {
      $('#prun-error').hidden = false;
      $('#prun-error').textContent = e.detail?.run_id ? `${e.detail.message} (pipeline #${e.detail.run_id})` : e.message;
      $('#prun-save').disabled = false;
    }
  };
}

// ---- conta: entrar com o Google, compartilhar e ver a coleção de quem compartilhou ----
async function copyText(text) {  // pelo IP da rede de casa (http) não há navigator.clipboard: vai pelo jeito antigo
  try { await navigator.clipboard.writeText(text); return true; } catch {}
  const t = Object.assign(document.createElement('textarea'), { value: text });
  t.style.cssText = 'position:fixed;opacity:0';
  document.body.append(t);
  t.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch {}
  t.remove();
  return ok;
}
const GOOGLE_G = `<svg viewBox="0 0 48 48" width="18" height="18" aria-hidden="true">
  <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/>
  <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/>
  <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/>
  <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>`;
const login = { info: null, timer: null, error: null, google: true, web: false, public: null };
function showLogin(who) {  // sem sessão: a página vira a tela de entrada
  if (who) Object.assign(login, { google: who.google, web: who.web, public: who.public || null });
  S.loggedOut = true;
  clearTimeout(timer);
  if ($('#dlg').open) $('#dlg').close();
  $('#app').hidden = true;
  $('#login').hidden = false;
  renderLogin();
}
function renderLogin() {
  const box = $('#login-body'), l = login.info;
  if (login.web) {  // no endereço público (https): a entrada de sempre, escolhendo a conta no Google
    patch(box, `<p>Entre com a sua conta do Google para ver e cuidar da sua coleção.</p>
      ${login.error ? `<p class="error">${esc(login.error)}</p>` : ''}
      <a class="btn googlebtn" href="/api/auth/google">${GOOGLE_G}Fazer login com o Google</a>`);
    return;
  }
  if (!login.google) {
    patch(box, `<p>Para entrar, falta configurar o cliente OAuth do Google. No computador do servidor, rode
      <code>uv run cardline google</code> (o passo a passo está no README) e recarregue a página.</p>`);
    return;
  }
  if (l?.done) { patch(box, '<p>Entrando…</p>'); return; }
  if (l) {
    const until = new Date(l.expires_at * 1000).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
    patch(box, `<ol class="loginsteps">
        <li>Abra <a href="${esc(l.verification_url)}" target="_blank" rel="noopener">${esc(l.verification_url.replace(/^https?:\/\/(www\.)?/, ''))}</a>
          no celular ou no computador.</li>
        <li>Entre com a sua conta do Google e digite o código:</li></ol>
      <div class="coderow"><b class="code">${esc(l.user_code)}</b><button class="btn ghost small" data-login="copy">Copiar</button></div>
      <p class="muted small">Esperando a autorização… o código vale até ${until}.</p>
      <button class="linkbtn" data-login="cancel">Cancelar</button>`);
    return;
  }
  patch(box, `<p>Entre com a sua conta do Google para ver e cuidar da sua coleção.</p>
    ${login.error ? `<p class="error">${esc(login.error)}</p>` : ''}
    <button class="btn googlebtn" data-login="start">${GOOGLE_G}Entrar com o Google</button>
    <p class="muted small">Por este endereço, sem https, o Google só aceita a entrada por código: ele mostra um código
      para digitar em google.com/device.${login.public ? ` Para entrar pelo botão do Google, abra
      <a href="${esc(login.public)}">${esc(login.public.replace(/^https?:\/\//, ''))}</a>.` : ''}</p>`);
}
async function loginStart() {
  login.error = null;
  try { login.info = await api('/api/auth/start', { method: 'POST' }); } catch (e) { login.error = e.message; }
  renderLogin();
  if (login.info) login.timer = setTimeout(loginPoll, 3000);
}
async function loginPoll() {
  const l = login.info;
  if (!l) return;
  try {
    const st = await api('/api/auth/poll', json({ id: l.id }));
    if (login.info !== l) return;  // cancelou enquanto esperava
    if (st.status === 'done') { l.done = true; renderLogin(); location.reload(); return; }
  } catch (e) {
    if (login.info === l) { login.info = null; login.error = e.message; renderLogin(); }
    return;
  }
  login.timer = setTimeout(loginPoll, Math.max(2, l.interval) * 1000);
}
$('#login').addEventListener('click', async ev => {
  const b = ev.target.closest('[data-login]');
  if (!b) return;
  if (b.dataset.login === 'start') { b.disabled = true; loginStart(); }
  if (b.dataset.login === 'cancel') { clearTimeout(login.timer); login.info = null; renderLogin(); }
  if (b.dataset.login === 'copy' && await copyText(login.info.user_code)) b.textContent = 'Copiado';
});

const userName = u => u.name || u.email || (u.handle ? `@${u.handle}` : '?');  // de perfil alheio, nunca o e-mail
function avatar(u, cls = '') {  // a foto da conta do Google, ou a inicial
  return u.picture ? `<img class="avatar ${cls}" src="${esc(u.picture)}" alt="" referrerpolicy="no-referrer">`
    : `<span class="avatar ${cls}" aria-hidden="true">${esc(userName(u)[0].toUpperCase())}</span>`;
}
function applyAccount() {
  const u = S.me?.user, v = S.viewAs;
  document.body.classList.toggle('readonly', RO());
  document.body.classList.toggle('signedin', !!u);  // a moeda e o tema saem do topo e vão para o menu da foto
  document.body.classList.toggle('admin', !!S.me?.admin && !RO());
  const btn = $('#account');
  btn.hidden = !u;
  $('#bell').hidden = !u;
  $('#signin').hidden = !!u;
  if (u) {
    btn.innerHTML = avatar(u);
    btn.title = `${userName(u)}: perfil, compartilhamento e conta`;
    btn.setAttribute('aria-label', `Conta de ${userName(u)}`);
  }
  $('#viewbanner').hidden = !v;
  $('#viewbanner').innerHTML = v ? `${avatar(v, 'small')}<span class="vbtext">Perfil de <b>${esc(v.name || '@' + v.handle)}</b>
      <span class="muted">@${esc(v.handle)}</span>: só visualização${S.me?.admin ? ' (nas pipelines, como administrador, você edita e reprocessa)' : ''}.</span><span class="vbtrade"></span>
    <a class="btn small" href="${u ? `/@${esc(u.handle)}` : '/'}">${u ? 'Voltar para a minha coleção' : 'Criar a minha coleção'}</a>` : '';
}
// ---- avisos: a pipeline que terminou e o que a outra pessoa fez numa negociação ----
// O sino do topo mostra os não lidos. Com a aba em segundo plano, o aviso novo também sai como notificação do
// navegador (se a pessoa deixou): enquanto o cardline estiver aberto, ele chega mesmo sem olhar a página.
S.notes = null;
let notesSeen = null;  // o aviso mais novo já mostrado: os de antes de abrir a página não viram notificação
const canNotify = () => 'Notification' in window && window.isSecureContext;
async function loadNotes() {
  let d;
  try { d = await api('/api/notifications'); } catch { return; }
  const newest = d.items[0]?.id || 0;
  if (notesSeen !== null && !pushSub && canNotify() && Notification.permission === 'granted' && document.hidden) {
    for (const n of d.items.filter(x => x.id > notesSeen && !x.read_at).reverse()) {
      try {
        const note = new Notification('Cardline', { body: n.text, tag: `cardline-${n.id}` });
        note.onclick = () => { window.focus(); goNote(n); note.close(); };
      } catch {}  // o celular só notifica por service worker: lá fica o sino
    }
  }
  notesSeen = Math.max(notesSeen ?? 0, newest);
  S.notes = d;
  renderBell();
}
function renderBell() {
  const n = S.notes?.unread || 0;
  $('#bell').hidden = !S.me?.user;
  $('#bell-badge').hidden = !n;
  $('#bell-badge').textContent = n > 9 ? '9+' : n;
  $('#bell').setAttribute('aria-label', n ? `Avisos: ${n} não ${n === 1 ? 'lido' : 'lidos'}` : 'Avisos');
  document.title = n ? `(${n}) Cardline` : 'Cardline';
}
function goNote(n) {  // o aviso abre a tela dele, no seu endereço (no perfil de outra pessoa, volta para o seu)
  if (!n.link) return;
  if (n.link.startsWith('/')) location.href = n.link;  // o aviso do administrador abre a página de outra conta (só para ver)
  else if (RO()) location.href = `/@${S.me.user.handle}${n.link}`;
  else location.hash = n.link;
}
// ---- os avisos no celular, com o cardline fechado (Web Push): o service worker (sw.js) mostra e abre a tela ----
const pushSupported = () => 'serviceWorker' in navigator && 'PushManager' in window && window.isSecureContext;
const isIOS = () => /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
const installed = () => matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
let pushReg = null, pushSub = null;
function urlKey(b64) {  // a chave pública VAPID (base64 de URL) nos bytes que o pushManager pede
  const s = atob(b64.replace(/-/g, '+').replace(/_/g, '/') + '='.repeat((4 - b64.length % 4) % 4));
  return Uint8Array.from(s, ch => ch.charCodeAt(0));
}
async function pushInit() {  // ao abrir: o service worker, e se este aparelho já recebe (da conta que entrou agora)
  if (!pushSupported() || !S.me?.user) return;
  try {
    pushReg = await navigator.serviceWorker.register('/sw.js');
    pushSub = await pushReg.pushManager.getSubscription();
    if (pushSub && Notification.permission === 'granted') await api('/api/push', json(pushSub.toJSON()));
  } catch (e) { console.warn(e); }
}
async function pushOn() {
  if (await Notification.requestPermission() !== 'granted') {
    throw new Error('As notificações ficaram bloqueadas para o cardline neste navegador: libere nas configurações do site e tente de novo.');
  }
  pushReg ||= await navigator.serviceWorker.register('/sw.js');
  await navigator.serviceWorker.ready;
  const { key } = await api('/api/push');
  pushSub = await pushReg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlKey(key) });
  await api('/api/push', json(pushSub.toJSON()));
}
async function pushOff() {  // desativar e sair da conta: este aparelho para de receber
  const sub = pushSub;
  pushSub = null;
  if (!sub) return;
  try { await api('/api/push/remove', json({ endpoint: sub.endpoint })); } catch {}
  try { await sub.unsubscribe(); } catch {}
}
const BELL = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 1.5h-15z"/><path d="M10 20a2 2 0 0 0 4 0"/></svg>';
const NOTE_ICONS = {
  pipeline: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="3"/><path d="m10 9 5 3-5 3z"/></svg>',
  trade: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h14l-3.5-3.5M20 16H6l3.5 3.5"/></svg>',
  admin: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 5 6v5c0 4.5 3 8 7 10 4-2 7-5.5 7-10V6z"/><path d="m9.5 12 2 2 3.5-4"/></svg>',
  pet: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.5c3.6 0 6.5 4.6 6.5 9.2a6.5 6.5 0 0 1-13 0c0-4.6 2.9-9.2 6.5-9.2z"/><path d="M9.5 13h.01M14.5 13h.01"/></svg>',
};
const ago = s => {  // "há 5 min", "ontem"; depois de uma semana, a data
  const m = Math.round((Date.now() - new Date(s)) / 60000);
  if (m < 1) return 'agora';
  if (m < 60) return `há ${m} min`;
  const h = Math.round(m / 60);
  if (h < 24) return `há ${h} h`;
  const d = Math.round(h / 24);
  return d === 1 ? 'ontem' : d < 7 ? `há ${d} dias` : dtShort(s);
};
function pushBox() {  // o pedido para receber os avisos no aparelho, ou o estado dele
  const box = (text, acts = '', cls = '') => `<div class="notesask${cls}"><span class="askicon">${BELL}</span>
    <span class="asktext">${text}</span>${acts ? `<span class="pushacts">${acts}</span>` : ''}</div>`;
  if (!pushSupported()) {
    if (isIOS() && !installed()) return box(`No iPhone, os avisos chegam com o cardline instalado: toque em
      <b>Compartilhar</b> → <b>Adicionar à Tela de Início</b>, abra o cardline pelo ícone e ative aqui.`);
    return canNotify() && Notification.permission === 'default' ? box(`Avisar também pelo navegador quando o
      cardline estiver aberto em outra aba?`, '<button class="btn small" id="notes-allow">Ativar</button>') : '';
  }
  if (Notification.permission === 'denied') return box(`As notificações estão bloqueadas para o cardline neste
    navegador. Libere nas configurações do site para receber os avisos no celular.`, '', ' off');
  if (pushSub) return box('<b>Avisos ativos neste aparelho</b>, mesmo com o cardline fechado.',
    '<button class="btn ghost small" id="push-test">Testar</button><button class="btn ghost small" id="push-off">Desativar</button>', ' on');
  return box('Receber os avisos neste aparelho, mesmo com o cardline fechado?', '<button class="btn small" id="push-on">Ativar</button>');
}
navigator.serviceWorker?.addEventListener('message', ev => {  // tocou no aviso com o cardline aberto: vai para a tela dele
  if (ev.data?.open) location.href = ev.data.open;
});
function openNotes() {
  const items = S.notes?.items || [];
  const fresh = items.filter(n => !n.read_at).length;
  $('#dlgbody').innerHTML = `<div class="editcard notes">
    <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <div class="noteshead"><h2>Avisos</h2>${fresh ? `<span class="notesnew">${fresh} ${fresh === 1 ? 'novo' : 'novos'}</span>` : ''}</div>
    <div id="push-box">${pushBox()}</div>
    <p class="muted small" id="push-msg" role="status" hidden></p>
    ${items.length ? `<ul class="noteslist">${items.map((n, i) => {
      const kind = ['pipeline', 'admin', 'pet'].includes(n.kind) ? n.kind : 'trade', bad = /falhou/i.test(n.text);
      return `<li class="${kind}${bad ? ' bad' : ''}${n.read_at ? '' : ' unread'}"><button type="button" data-note="${i}">
        <span class="noteicon">${NOTE_ICONS[kind]}</span>
        <span class="notebody"><span class="notetext">${esc(n.text)}${n.count > 1 ? ` <span class="muted">(e mais ${n.count - 1} ${n.count === 2 ? 'mudança' : 'mudanças'})</span>` : ''}</span>
          <small class="muted" title="${esc(dt(n.created_at))}">${ago(n.created_at)}</small></span>
        ${n.read_at ? '' : '<i class="notedot" aria-label="novo"></i>'}</button></li>`;
    }).join('')}</ul>`
      : `<div class="notesempty"><span class="askicon">${BELL}</span><p class="muted">Nenhum aviso ainda. Aqui aparecem as pipelines que
        terminaram e o que mudou nas suas negociações.</p></div>`}
  </div>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  $('#dlgbody').onclick = async ev => {
    const b = ev.target.closest('[data-note]');
    if (b) { $('#dlg').close(); goNote(items[+b.dataset.note]); return; }
    if (ev.target.id === 'notes-allow') { await Notification.requestPermission(); openNotes(); return; }
    const act = ev.target.closest('#push-on, #push-off, #push-test');
    if (!act) return;
    const say = msg => { $('#push-msg').textContent = msg; $('#push-msg').hidden = !msg; };
    act.disabled = true;
    try {
      if (act.id === 'push-on') { await pushOn(); say('Pronto: toque em Testar para ver o aviso chegar.'); }
      if (act.id === 'push-off') { await pushOff(); say('Este aparelho não recebe mais os avisos.'); }
      if (act.id === 'push-test') { await api('/api/push/test', { method: 'POST' }); say('Aviso de teste enviado: ele chega em alguns segundos.'); }
    } catch (e) { say(e.message); }
    act.disabled = false;
    patch($('#push-box'), pushBox());
  };
  if (S.notes?.unread) {  // abriu: os avisos ficam lidos (o destaque continua até fechar)
    api('/api/notifications/read', { method: 'POST' }).then(() => { S.notes.unread = 0; S.notes.items.forEach(n => n.read_at ||= 'agora'); renderBell(); }).catch(() => {});
  }
}
$('#bell').onclick = openNotes;
$('#signin').onclick = () => { if (PROFILE) store.set('return', `/@${PROFILE}${location.hash}`); };  // depois de entrar, volta para o perfil
function showNotice(html) {  // perfil privado ou inexistente: a página vira um aviso, no lugar da entrada
  S.loggedOut = true;
  $('#app').hidden = true;
  $('#login').hidden = false;
  patch($('#login-body'), html);
}
function showPrivate(prof, who) {
  const email = who?.user?.email;
  const asked = prof.follow === 'pending';
  // entrou: o pedido para seguir (como no Instagram); aceito, o perfil abre para você
  const follow = who?.user ? `<p>${asked ? `Você pediu para seguir <b>@${esc(prof.handle)}</b>. Quando o pedido for aceito, o perfil abre aqui.`
      : 'Ou peça para seguir: aceito o pedido, você vê o perfil e acompanha a atividade no seu Início.'}</p>
    <div class="actions"><a class="btn ghost" href="/@${esc(who.user.handle)}">Ir para a minha coleção</a>
      <button type="button" class="btn${asked ? ' ghost' : ''}" id="private-follow">${asked ? 'Cancelar o pedido' : 'Pedir para seguir'}</button></div>
    <p class="error" id="private-error" hidden></p>` : '';
  showNotice(`<h2 class="noticetitle">Perfil privado</h2>
    <p>O perfil <b>@${esc(prof.handle)}</b> é privado. Para ver a coleção e as pipelines, peça para o dono
      <b>tornar o perfil público</b> ou <b>compartilhar com você</b>${email ? ` (com o e-mail ${esc(email)})` : ''}: as duas opções
      ficam no menu da foto do perfil, no canto de cima da página.</p>
    ${who?.user ? follow
      : `<p class="muted small">Se ele já compartilhou com você, entre com a sua conta do Google.</p>
         <a class="btn googlebtn" href="/" data-return="/@${esc(prof.handle)}${esc(location.hash)}">${GOOGLE_G}Entrar</a>`}`);
  $('#login-body [data-return]')?.addEventListener('click', ev => store.set('return', ev.currentTarget.dataset.return));
  if ($('#private-follow')) $('#private-follow').onclick = async ev => {
    ev.target.disabled = true;
    try { prof.follow = (await api(`/api/follow/${encodeURIComponent(prof.handle)}`, { method: asked ? 'DELETE' : 'POST' })).follow; showPrivate(prof, who); }
    catch (e) { ev.target.disabled = false; $('#private-error').textContent = e.message; $('#private-error').hidden = false; }
  };
}
function renderShares() {  // o e-mail que você digitou, ou a conta com quem negocia (dela, só o nome e o endereço)
  const mine = S.me.my_shares;
  patch($('#share-list'), mine.length ? mine.map(x => x.user
    ? setRow(`<span class="shareuser">${avatar(x.user, 'small')}<span><b>${esc(userName(x.user))}</b><small class="muted">@${esc(x.user.handle)} · pela negociação</small></span></span>`,
      `<button class="linkbtn" data-unshare-user="${x.user.id}" aria-label="Parar de compartilhar com @${esc(x.user.handle)}">Remover</button>`)
    : setRow(`<span class="shareemail">${esc(x.email)}</span>`,
      `<button class="linkbtn" data-unshare="${esc(x.email)}" aria-label="Parar de compartilhar com ${esc(x.email)}">Remover</button>`)).join('')
    : setRow('<span class="muted">Ninguém ainda</span>', ''));
}
// o plano no menu da foto: a cota pode ainda não ter chegado (a Coleção não pede), então chega depois e preenche
const usageRow = (label, used, limit) => {  // o uso de um limite: "1 de 2" e a barra, que fica vermelha quando acaba
  const full = used >= limit;
  return `<div class="usagerow"><span class="k">${label}</span><span class="v ${full ? 'down' : ''}">${Math.min(used, limit)} de ${limit}</span>
    <div class="bar${full ? ' full' : ''}" role="progressbar" aria-label="${label}" aria-valuemin="0" aria-valuemax="${limit}" aria-valuenow="${Math.min(used, limit)}"><i style="width:${Math.min(100, Math.round(used / limit * 100))}%"></i></div></div>`;
};
function planRow() {  // o plano com o "i" que explica; no grátis, uma barra de uso para cada limite (por dia, e as listas)
  if (S.me.admin) return setRow(`Plano${infoBtn('Administrador: cuida dos sets e do cliente OAuth do Google, sem limite de pipelines.')}`, 'Administrador');
  const q = S.quota;
  if (!q) return '';
  const head = setRow(`Plano${infoBtn(q.limits ? 'Os limites por dia voltam à meia-noite.' + (q.verify ? '' : ' A conferência das cartas com IA não faz parte do plano grátis.') : planText())}`, esc(q.name));
  if (!q.limits) return head;
  return head + Object.entries(q.limits).map(([k, n]) => usageRow(`${QUOTA_WHAT[k][1][0].toUpperCase()}${QUOTA_WHAT[k][1].slice(1)} hoje`, q.used[k] || 0, n)).join('')
    + (q.lists != null ? usageRow('Listas de cartas', q.lists_used || 0, q.lists) : '');
}
function openAccount() {
  // os ajustes da conta em grupos, como os Ajustes do iPhone: quem você é, o seu perfil e quem vê, as preferências deste
  // aparelho e a conta. Cada ação fica no grupo dela (docs/design.md, "Ajustes da conta")
  const u = S.me.user, others = S.me.shared_with_me;
  $('#dlgbody').innerHTML = `<div class="editcard account">
    <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <div class="acctop"><button type="button" class="photobtn" id="photo-pick" aria-label="Trocar a foto do perfil"
        title="Trocar a foto">${avatar(u, 'big')}<span class="photobadge" aria-hidden="true">${CAMERA}</span></button>
      <b>${esc(userName(u))}</b>${u.name ? `<span class="muted">${esc(u.email)}</span>` : ''}
      <span class="photoactions"><button type="button" class="linkbtn" id="photo-pick2">Trocar a foto</button>${u.photo
        ? '<button type="button" class="linkbtn" id="photo-google">Voltar à foto do Google</button>' : ''}</span>
      <input type="file" id="photo-file" accept="image/*" hidden></div>
    <section>${kvHead('Perfil', '<button type="button" class="linkbtn" id="profile-copy">Copiar o link</button>')}<div class="kv">
      ${setRow('Nome', `<span id="profile-name">${esc(userName(u))}</span><button type="button" class="linkbtn" id="name-edit">Mudar</button>`)}
      <form class="kvform" id="name-form" hidden><input id="name-input" value="${esc(u.name || '')}" maxlength="60"
          autocomplete="off" aria-label="Nome do perfil"><button class="btn ghost small">Salvar</button></form>
      ${setRow('Endereço', `<a href="/@${esc(u.handle)}" id="profile-link" target="_blank" rel="noopener" title="${esc(profileUrl(u.handle))}">@${esc(u.handle)}</a>
        <button type="button" class="linkbtn" id="profile-edit">Mudar</button>`)}
      <form class="kvform" id="handle-form" hidden><span class="handleat">@</span><input id="handle-input" value="${esc(u.handle)}"
          autocomplete="off" spellcheck="false" aria-label="Endereço do perfil"><button class="btn ghost small">Salvar</button></form>
      ${setRow(`<label for="profile-public">Perfil público</label>${infoBtn('', 'O que o perfil público mostra')}`, `<input type="checkbox" role="switch" class="switch" id="profile-public" ${u.public ? 'checked' : ''}>`)}
      ${formSwitch('profile-ranked', 'Aparecer nos rankings', u.ranked, false, 'Ligado, quem pode ver o seu perfil vê a sua posição e os seus números nos rankings do Início. Desligado, só você vê onde ficaria.')}
    </div><p class="error" id="profile-error" hidden></p></section>
    <section>${kvHead('Compartilhado com' + infoBtn('Mesmo com o perfil privado, quem você adicionar entra com a conta do Google e vê a sua coleção, os selados, as pipelines e as estatísticas, sem poder mudar nada.'))}<div class="kv"><div class="rows" id="share-list"></div>
      <form class="kvform" id="share-form"><input type="email" id="share-email" placeholder="e-mail do Google"
          autocomplete="off" required aria-label="E-mail para compartilhar"><button class="btn ghost small" id="share-add">Compartilhar</button></form></div>
      <p class="error" id="share-error" hidden></p></section>
    ${others.length ? `<section>${kvHead('Compartilhados com você')}<div class="kv">
      ${others.map(o => `<div><a class="viewitem" href="/@${esc(o.handle)}">${avatar(o, 'small')}
        <span><b>${esc(userName(o))}</b><small class="muted">@${esc(o.handle)} · só visualização</small></span><span class="chev" aria-hidden="true">›</span></a></div>`).join('')}
    </div></section>` : ''}
    ${prefsSection()}
    <section>${kvHead('Conta')}<div class="kv">
      <div class="rows" id="acct-plan">${planRow()}</div>
      ${S.me.admin ? setRow('Painel', '<a href="#/admin" data-close>Admin e sets ›</a>', 'adminlink') : ''}
      <div><button type="button" class="linkbtn" id="logout">Sair</button></div>
    </div></section>
    ${S.me.admin ? '' : `<section><div class="kv"><div><button type="button" class="linkbtn danger" id="account-delete">Excluir minha conta</button>${infoBtn('Apaga para sempre a conta, as pipelines com os vídeos, a coleção, os selados, os logos, os compartilhamentos e o acesso ao YouTube e ao Instagram. Antes de excluir, o cardline pede para você confirmar.', 'O que a exclusão apaga')}</div></div></section>`}
  </div>`;
  renderShares();
  if (!S.me.admin) loadQuota().then(() => {  // o uso de hoje, sempre fresco ao abrir
    if (!$('#acct-plan')) return;
    patch($('#acct-plan'), planRow());
  });
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();  // "Voltar" da exclusão da conta volta para cá com o diálogo aberto
  const fail = msg => { $('#share-error').textContent = msg; $('#share-error').hidden = !msg; };
  $('#share-form').onsubmit = async ev => {
    ev.preventDefault();
    $('#share-add').disabled = true;
    try {
      S.me.my_shares = (await api('/api/shares', json({ email: $('#share-email').value }))).mine;
      $('#share-email').value = '';
      fail('');
      renderShares();
    } catch (e) { fail(e.message); }
    $('#share-add').disabled = false;
  };
  $('#logout').onclick = async () => {
    await pushOff();  // quem sai da conta não recebe mais os avisos dela neste aparelho
    try { await api('/api/auth/logout', { method: 'POST' }); } catch {}
    location.href = '/';
  };
  if ($('#account-delete')) $('#account-delete').onclick = confirmDeleteAccount;
  $('#photo-pick').onclick = $('#photo-pick2').onclick = () => $('#photo-file').click();
  $('#photo-file').onchange = ev => { if (ev.target.files[0]) editPhoto(ev.target.files[0]); };
  if ($('#photo-google')) $('#photo-google').onclick = async () => {
    try { setPhoto(await api('/api/profile/photo', { method: 'DELETE' })); } catch (e) { perr(e.message); }
  };
  const perr = msg => { $('#profile-error').textContent = msg; $('#profile-error').hidden = !msg; };
  const publicLabel = () => { $('#profile-public').closest('div').querySelector('.infobtn').dataset.info = $('#profile-public').checked
    ? 'Público: qualquer pessoa com o link vê a sua coleção, os selados e as pipelines.'
    : 'Privado: só você, quem está em "Compartilhado com" e os seguidores que você aceitou. Quem abrir o link pode pedir para seguir.';
    if (infoOpen) { const b = infoOpen; closeInfo(); openInfo(b); } };
  publicLabel();
  $('#profile-public').onchange = async ev => {
    try { S.me.user.public = (await api('/api/profile', json({ public: ev.target.checked }, 'PATCH'))).public; perr(''); }
    catch (e) { ev.target.checked = !ev.target.checked; perr(e.message); }
    publicLabel();
  };
  $('#profile-ranked').onchange = async ev => {
    try { S.me.user.ranked = (await api('/api/profile', json({ ranked: ev.target.checked }, 'PATCH'))).ranked; perr(''); S.ranks = S.youRank = null; loadHome(); }
    catch (e) { ev.target.checked = !ev.target.checked; perr(e.message); }
  };
  $('#profile-copy').onclick = async ev => { if (await copyText(`https://${profileUrl(S.me.user.handle)}`)) ev.target.textContent = 'Copiado'; };
  $('#profile-edit').onclick = () => { $('#handle-form').hidden = false; $('#handle-input').focus(); };
  $('#name-edit').onclick = () => { $('#name-form').hidden = false; $('#name-input').focus(); };
  $('#name-form').onsubmit = async ev => {
    ev.preventDefault();
    try {
      S.me.user.name = (await api('/api/profile', json({ name: $('#name-input').value }, 'PATCH'))).name;
      applyAccount();
      openAccount();
    } catch (e) { perr(e.message); }
  };
  $('#handle-form').onsubmit = async ev => {
    ev.preventDefault();
    try {
      S.me.user.handle = (await api('/api/profile', json({ handle: $('#handle-input').value }, 'PATCH'))).handle;
      $('#profile-link').textContent = `@${S.me.user.handle}`;
      $('#profile-link').title = profileUrl(S.me.user.handle);
      $('#profile-link').href = `/@${S.me.user.handle}`;
      history.replaceState(null, '', `/@${S.me.user.handle}${location.hash}`);  // a página é o endereço novo
      $('#handle-form').hidden = true;
      perr('');
    } catch (e) { perr(e.message); }
  };
}
// ---- a foto do perfil: a pessoa escolhe a imagem, enquadra no círculo (arrastar, zoom, pinça) e a página manda o
// quadrado já recortado (o servidor reduz e guarda em WebP) ----
const CAMERA = '<svg viewBox="0 0 24 24"><path d="M4 8.5A1.5 1.5 0 0 1 5.5 7h2l1.5-2h6l1.5 2h2A1.5 1.5 0 0 1 20 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5z"/><circle cx="12" cy="12.5" r="3.5"/></svg>';
function setPhoto(r) {  // a resposta do servidor: a foto vale no topo e no menu na hora
  Object.assign(S.me.user, { picture: r.picture, photo: r.photo });
  applyAccount();
  openAccount();
}
async function editPhoto(file) {
  let img;
  try { img = await createImageBitmap(file, { imageOrientation: 'from-image' }); }  // a foto do celular de pé
  catch {
    try { img = await new Promise((ok, fail) => { const i = new Image(); i.onload = () => ok(i); i.onerror = fail; i.src = URL.createObjectURL(file); }); }
    catch { $('#profile-error').textContent = 'Não deu para abrir essa imagem. Tente uma foto JPG ou PNG.'; $('#profile-error').hidden = false; return; }
  }
  $('#dlgbody').innerHTML = `<div class="editcard photoedit">
    <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <h2>Foto do perfil</h2>
    <p class="muted">Arraste para enquadrar e ajuste o zoom (no celular, também com dois dedos). O que fica dentro do
      círculo é a sua foto.</p>
    <div class="cropper"><canvas id="crop" width="640" height="640" aria-label="Enquadrar a foto"></canvas></div>
    <label class="zoomrow"><span aria-hidden="true">−</span><input type="range" id="crop-zoom" min="1" max="5" step="0.01" value="1"
      aria-label="Zoom"><span aria-hidden="true">+</span></label>
    <p class="center"><button type="button" class="linkbtn" id="photo-other">Escolher outra foto</button></p>
    <p class="error" id="photo-error" hidden></p>
    <div class="actions"><button type="button" class="btn ghost" id="photo-back">Voltar</button>
      <button type="button" class="btn" id="photo-save">Salvar a foto</button></div>
    <input type="file" id="photo-file2" accept="image/*" hidden></div>`;
  const cv = $('#crop'), ctx = cv.getContext('2d'), N = cv.width;
  const iw = img.width, ih = img.height, cover = N / Math.min(iw, ih);  // zoom 1: a imagem cobre o quadrado inteiro
  let zoom = 1, cx = iw / 2, cy = ih / 2;  // o ponto da imagem que fica no meio
  const clamp = () => {
    const half = N / 2 / (cover * zoom);  // meia janela, em pixels da imagem
    cx = Math.min(Math.max(cx, half), iw - half);
    cy = Math.min(Math.max(cy, half), ih - half);
  };
  const draw = (c = ctx, size = N) => {
    const k = size / N, s = cover * zoom * k;
    c.fillStyle = '#fff';
    c.fillRect(0, 0, size, size);
    c.drawImage(img, size / 2 - cx * s, size / 2 - cy * s, iw * s, ih * s);
  };
  const setZoom = (z, px = N / 2, py = N / 2) => {  // o zoom mantém parado o ponto embaixo do dedo (ou do mouse)
    z = Math.min(5, Math.max(1, z));
    const s0 = cover * zoom, s1 = cover * z;
    cx += (px - N / 2) / s0 - (px - N / 2) / s1;
    cy += (py - N / 2) / s0 - (py - N / 2) / s1;
    zoom = z;
    $('#crop-zoom').value = z;
    clamp(); draw();
  };
  draw();
  $('#crop-zoom').oninput = ev => setZoom(+ev.target.value);
  const toCanvas = ev => { const r = cv.getBoundingClientRect(); return [(ev.clientX - r.left) * N / r.width, (ev.clientY - r.top) * N / r.height]; };
  const pts = new Map();
  let pinch = null;
  cv.onpointerdown = ev => { cv.setPointerCapture(ev.pointerId); pts.set(ev.pointerId, toCanvas(ev)); pinch = null; };
  cv.onpointermove = ev => {
    if (!pts.has(ev.pointerId)) return;
    const prev = pts.get(ev.pointerId), cur = toCanvas(ev);
    pts.set(ev.pointerId, cur);
    if (pts.size === 1) {  // arrastar: a imagem acompanha o dedo
      cx -= (cur[0] - prev[0]) / (cover * zoom);
      cy -= (cur[1] - prev[1]) / (cover * zoom);
      clamp(); draw();
    } else if (pts.size === 2) {  // pinça: a distância entre os dedos é o zoom
      const [a, b] = [...pts.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      if (pinch) setZoom(zoom * d / pinch, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
      pinch = d;
    }
  };
  cv.onpointerup = cv.onpointercancel = ev => { pts.delete(ev.pointerId); pinch = null; };
  cv.onwheel = ev => { ev.preventDefault(); setZoom(zoom * Math.exp(-ev.deltaY / 400), ...toCanvas(ev)); };
  $('#photo-back').onclick = openAccount;
  $('#photo-other').onclick = () => $('#photo-file2').click();
  $('#photo-file2').onchange = ev => { if (ev.target.files[0]) editPhoto(ev.target.files[0]); };
  $('#photo-save').onclick = async ev => {
    ev.target.disabled = true;
    const out = document.createElement('canvas');
    out.width = out.height = 512;
    draw(out.getContext('2d'), 512);
    const blob = await new Promise(ok => out.toBlob(ok, 'image/jpeg', 0.92));
    try { setPhoto(await api('/api/profile/photo', { method: 'PUT', body: blob, headers: { 'Content-Type': 'image/jpeg' } })); }
    catch (e) { $('#photo-error').textContent = e.message; $('#photo-error').hidden = false; ev.target.disabled = false; }
  };
}
// excluir a conta: confirma digitando o endereço do perfil (não tem volta)
function confirmDeleteAccount() {
  const u = S.me.user;
  $('#dlgbody').innerHTML = `<form class="editcard account" id="delete-form">
    <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <h2>Excluir a conta</h2>
    <p>Isso não tem volta. Saem do cardline a sua conta, as pipelines com todos os vídeos, a coleção, os selados, o
      histórico de valor, os logos, os compartilhamentos que você fez e o acesso ao YouTube e ao Instagram.</p>
    <p class="muted">O que você publicou nas suas redes continua lá: apague direto na rede. Os vídeos de abertura já
      liberados para os perfis parceiros seguem o <a href="/termos" target="_blank" rel="noopener">termo de uso</a>.</p>
    <label class="confirmfield">Para confirmar, digite o endereço do seu perfil: <b>@${esc(u.handle)}</b>
      <input id="delete-confirm" autocomplete="off" spellcheck="false" autocapitalize="off" placeholder="@${esc(u.handle)}"></label>
    <p class="error" id="delete-error" hidden></p>
    <div class="actions"><button type="button" class="btn ghost" id="delete-back">Voltar</button>
      <button class="btn danger" id="delete-go" disabled>Excluir para sempre</button></div>
  </form>`;
  const typed = () => $('#delete-confirm').value.trim().toLowerCase().replace(/^@/, '');
  $('#delete-confirm').oninput = () => { $('#delete-go').disabled = typed() !== u.handle.toLowerCase(); };
  $('#delete-back').onclick = openAccount;
  $('#delete-form').onsubmit = async ev => {
    ev.preventDefault();
    $('#delete-go').disabled = true;
    $('#delete-go').textContent = 'Excluindo…';
    try {
      await api('/api/account', json({ confirm: typed() }, 'DELETE'));
    } catch (e) {
      $('#delete-error').textContent = e.message; $('#delete-error').hidden = false;
      $('#delete-go').textContent = 'Excluir para sempre'; $('#delete-go').disabled = false;
      return;
    }
    location.replace('/?conta_excluida=1');  // recarrega sem nada da conta na memória da página
  };
  $('#delete-confirm').focus();
}
$('#account').onclick = openAccount;
document.addEventListener('click', async ev => {
  const un = ev.target.closest('[data-unshare], [data-unshare-user]');
  if (un) {
    const path = un.dataset.unshareUser ? `/api/shares/user/${un.dataset.unshareUser}` : `/api/shares/${encodeURIComponent(un.dataset.unshare)}`;
    try { S.me.my_shares = (await api(path, { method: 'DELETE' })).mine; renderShares(); }
    catch (e) { $('#share-error').textContent = e.message; $('#share-error').hidden = false; }
  }
});

// ---- listas: coleções para completar e decks (as regras ficam em lists.py) ----
// A coleção vale a carta exata; o deck vale o nome, em qualquer impressão. O que você tem fica reservado (fora das
// negociações) e o que falta é a sua lista de procura: quem vê a sua coleção vê o que falta nas listas públicas.
S.lists = null; S.listId = null; S.listAdd = false; S.listBoard = false; S.offers = null;  // listBoard: o lado (deck ou side) que a página do deck de Magic mostra
const LIST_KIND = { colecao: ['Coleção', 'Coleções'], deck: ['Deck', 'Decks'] };
const LOCK = '<svg class="lockico" viewBox="0 0 24 24" aria-hidden="true"><rect x="5.5" y="10.5" width="13" height="10" rx="2.5"/><path d="M8.5 10.5V8a3.5 3.5 0 0 1 7 0v2.5"/></svg>';
async function loadLists() {
  if (currentView() === 'colecao') loadStorages();
  try {
    S.lists = await api(`/api/lists?game=${S.game}`);
    // as suas listas, para o filtro da coleção: no seu perfil são as mesmas; no de outra pessoa, vêm à parte
    S.myLists = !RO() ? S.lists : S.me?.user ? await api(`/api/my-lists?game=${S.game}`) : null;
  } catch (e) { console.warn(e); return; }
  if (openEntry && $('#dlg').open && $('#cardpane')) redrawPane?.();  // as listas do exemplar no detalhe aberto
  if (currentView() === 'colecao' && colTab === 'cartas' && F.lists.length) renderCollection();
  if (currentView() === 'colecao') renderLists();
  if (currentView() === 'run') renderRun();
  renderColTabs();
}
const sameName = (a, b) => a && b && a.name.toLowerCase() === b.name.toLowerCase() && (a.version || '').toLowerCase() === (b.version || '').toLowerCase();
function listMember(l, cardId, c, cards = S.lists.cards, side = false) {  // a carta na lista: a exata (coleção) ou outra impressão dela (deck)
  const list = side ? l.side.cards : l.cards;
  return list.find(x => x.card === cardId) || (l.kind === 'deck' ? list.find(x => sameName(cards[x.card], c)) : null);
}
const listPrice = (l, c) => l.foil_only ? (c.usd_foil ?? c.usd) : (c.usd ?? c.usd_foil);
function listFan(l) {
  const imgs = l.cover.map(id => S.lists.cards[id]).filter(Boolean).map(c => img(c));
  return imgs.length ? `<span class="runfan n${imgs.length}">${imgs.reverse().join('')}</span>` : '<span class="runfan blank"></span>';
}
const GRIP = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="9" cy="6" r="1.6"/><circle cx="15" cy="6" r="1.6"/><circle cx="9" cy="12" r="1.6"/><circle cx="15" cy="12" r="1.6"/><circle cx="9" cy="18" r="1.6"/><circle cx="15" cy="18" r="1.6"/></svg>';
const CHEVRON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>';
const FUNNEL = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16l-6.2 7.4V18l-3.6 1.6v-7.2z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>';
const nint = n => n.toLocaleString('pt-BR');  // contagem, sem casas decimais
const listKind = l => l.kind === 'deck' ? 'Deck' : 'Coleção';
const listUrl = (l, add) => `#/colecao/listas/${l.id}${add ? '/adicionar' : ''}?jogo=${S.game}`;
const addLabel = l => l.has_side ? 'cartas' : l.kind === 'deck' ? 'ao deck' : 'à coleção';  // "Adicionar cartas" (Magic: o deck e o side ficam na tela) / "ao deck" / "à coleção"
// Três estados da carta numa lista (docs/design.md, "Tem, em outra lista, falta"): TEM (cópia que completa a lista), EM OUTRA LISTA
// (o dono tem a carta, mas uma lista exclusiva de cima na ordem ficou com a cópia) e FALTA (não tem). A barra mostra os três.
const listName = id => S.lists?.lists.find(x => x.id === id)?.name || '?';
const busyWhere = (ids, n) => ids?.length === 1 ? `em ${listName(ids[0])}` : ids?.length > 1 ? `em ${ids.length} listas` : (n ? 'em outra lista' : '');
const busyWhereOf = l => l.busy_in?.length === 1 ? `em ${l.busy_in[0].name}` : l.busy_in?.length > 1 ? `em ${l.busy_in.length} listas` : 'em outra lista';
// "14 de 19 · 5 em Moxfield · faltam 2": só diz "faltam" do que o dono realmente não tem
function listCount(label, have, total, busy, where, noun = 'completo') {
  const left = total - have, miss = left - busy;
  return `<span>${label ? `${label}: ` : ''}${have} de ${total}</span>${!total ? ' · <span>vazio</span>' : ''}`
    + (busy ? ` · <span class="busytxt">${LOCK}${busy} ${where}</span>` : '')
    + (miss > 0 ? ` · <span>${miss === 1 ? 'falta 1' : `faltam ${miss}`}</span>` : '')
    + (total && !left ? ` · <span class="up">${noun}</span>` : '');
}
function listBar(have, busy, total) {  // a barra: o que tem, o que está em outra lista (listrado) e o que falta (vazio)
  const pct = n => total ? Math.round(n / total * 100) : 0, a = pct(have), b = Math.min(100 - a, pct(busy));
  const label = `${have} de ${total}${busy ? `, ${busy} em outra lista` : ''}`;
  return `<div class="bar stack" role="img" aria-label="${label}"><i class="have" style="width:${a}%"></i>${b ? `<i class="busy" style="width:${b}%"></i>` : ''}</div>`;
}
function boardLine(label, have, total, busy = 0, where = '') {  // "Deck: 40 de 100 · faltam 60" e a barra, de uma das listas
  return `<small>${listCount(label, have, total, busy, where)}</small>${listBar(have, busy, total)}`;
}
function listRow(l) {
  const left = l.total - l.have + (l.has_side ? l.side.total - l.side.have : 0);
  return `<li data-lid="${l.id}">${RO() ? '' : `<button type="button" class="draghandle" data-drag aria-label="Mover “${esc(l.name)}” na ordem (setas para cima e para baixo)" title="Arraste para mudar a ordem">${GRIP}</button>`}
    <a class="runrow listrow" href="#/colecao/listas/${l.id}?jogo=${S.game}">
    ${listFan(l)}
    <span class="rinfo">
      <span class="rtitle"><b>${esc(l.name)}</b><span class="kindchip ${l.kind}">${listKind(l)}</span></span>
      <small>${l.exclusive ? '<span>exclusiva</span> · ' : ''}<span>alterada em ${new Date(l.updated_at).toLocaleDateString('pt-BR')}</span></small>
      ${l.has_side ? boardLine('Deck', l.have, l.total, l.busy, busyWhereOf(l)) + boardLine('Side', l.side.have, l.side.total, l.side.busy, busyWhereOf(l))
        : `<small>${listCount('', l.have, l.total, l.busy, busyWhereOf(l), 'completa')}</small>`}
      ${left ? `<small class="svalm"><span><b class="num">${money(l.missing_usd)}</b> para completar</span></small>` : ''}
      ${l.has_side ? '' : listBar(l.have, l.busy, l.total)}
    </span>
    ${left ? `<span class="sval"><b class="num">${money(l.missing_usd)}</b><small>para completar</small></span>` : ''}
  </a>${RO() ? '' : `<button type="button" class="listdel" data-list-del="${l.id}" aria-label="Excluir a lista “${esc(l.name)}”" title="Excluir a lista">${TRASH}</button>`}</li>`;
}
function renderLists() {
  const box = $('#col-listas');
  if (colTab !== 'listas') return;
  if (!S.lists) { patch(box, '<p class="empty">Carregando as listas…</p>'); return; }
  if (S.storageId) { renderStorage(); return; }
  if (S.listId) { renderList(); return; }
  if (box._dragging) return;  // no meio do arraste, a visão geral não se redesenha
  box.dataset.list = '';  // a visão geral substitui a página da lista
  LV = null;
  const ls = S.lists.lists, who = RO() ? `@${esc(S.viewAs.handle)}` : '';
  const ex = G().list_examples || [];
  const head = (RO()
    ? tipGroup(tipCard('listas', 'Listas', `As listas de ${who}: o que falta nelas é o que ${who} procura.`))
    : tipGroup(
      tipCard('listas', 'Listas', 'Aqui ficam seus decks, suas coleções e onde você guarda as cartas (o fichário preto, a caixa azul).',
        ex.length ? `Exemplos de coleção: ${esc(ex.join(', '))}.` : ''),
      tipCard('listas-cadastro', 'Como cadastrar',
        'Use <a href="#" data-list-new>Adicionar&nbsp;único</a>, no botão logo abaixo, para criar uma lista e, dentro dela, cadastrar as cartas à mão em “Adicionar cartas”.',
        `Use a <a href="#/nova?jogo=${S.game}&tipo=cadastro">pipeline de cadastro de coleção</a> (vídeo ou foto) para cadastrar seus decks ou
          coleções e já colocá-los em uma lista nova ou existente.`),
      // com mais de uma lista, a ordem importa (as exclusivas): o aviso é um card, que se fecha como os outros
      ls.length > 1 ? tipCard('listas-ordem', 'Ordem das listas',
        'Arraste pelo ⠿ para mudar a ordem: entre as listas exclusivas, a de cima pega as cartas primeiro.') : ''))
    + (RO() ? '' : `<div class="toolbar addbar"><button class="btn ghost" data-menu="list-add" aria-haspopup="menu" aria-expanded="false">+ Adicionar ${MENU_CHEVRON}</button></div>`);
  const limit = !RO() && S.lists.limit != null
    ? `<p class="kvnote">Plano grátis: ${S.lists.count} de ${S.lists.limit} listas, somando todos os jogos. No Premium, sem limite.</p>` : '';
  if (!ls.length) {
    patch(box, head + `<p class="empty">${RO() ? `Nenhuma lista de ${esc(G().short)}.`
      : `Nenhuma lista de ${esc(G().short)} ainda. Use “+ Adicionar”.`}</p>` + storagesBlock() + limit);
    return;
  }
  const missing = ls.reduce((s, l) => s + (l.missing_usd || 0), 0);  // o que falta para completar, somando as listas
  patch(box, head + `<section class="panel tradegroup"><div class="blockhead"><h3>Listas</h3><span class="kindchip">${ls.length}</span>
    ${missing ? `<span class="sum num">${money(missing)}<small>para completar</small></span>` : ''}</div>
    <ul class="slist runlist listrows">${ls.map(listRow).join('')}</ul></section>` + storagesBlock() + limit);
}
// ---- o armazenamento (docs/design.md, "Armazenamento"): onde as cartas ficam guardadas, o terceiro tipo da aba Listas.
// O fichário, a caixa e o deck box são desenhados em 3D (CSS) na cor escolhida, com a foto do objeto na frente: a pessoa
// reconhece qual é. O fichário que veio de um vídeo tem as páginas e os bolsos dele (o fichário folheado) ----
S.storages = null; S.storageId = null; S.storage = null;
const STORE_KINDS = { fichario: 'Fichário', caixa: 'Caixa', deckbox: 'Deck box', outro: 'Outro' };
const STORE_COLORS = ['#1c1c1e', '#2f5fb3', '#2f8f5b', '#b3362f', '#7a2e8c', '#c98a1b', '#e2dccd', '#6b6b70'];
function storageObj(st, size = '') {
  const ph = st.photo ? `;--ph:url('${esc(st.photo)}')` : '';
  return `<span class="obj3d ${esc(st.container)}${size ? ` ${size}` : ''}${st.photo ? ' photo' : ''}" style="--c:${esc(st.color)}${ph}" aria-hidden="true">
    <span class="body"><i class="f front"></i><i class="f back"></i><i class="f left"></i><i class="f right"></i><i class="f top"></i><i class="f bottom"></i></span></span>`;
}
const storageUrl = st => `#/colecao/listas/lugar/${st.id}?jogo=${S.game}`;
async function loadStorages() {
  try { S.storages = (await api(`/api/storages?game=${S.game}`)).storages; } catch (e) { console.warn(e); return; }
  if (currentView() === 'colecao') renderLists();
}
async function loadStorage(id) {
  try { S.storage = await api(`/api/storages/${id}`); } catch (e) { S.storage = { error: e.message, id }; }
  if (currentView() === 'colecao' && S.storageId === id) renderLists();
}
function storageRow(st) {
  return `<li><a class="runrow listrow storerow" href="${storageUrl(st)}">${storageObj(st, 'mini')}
    <span class="rinfo"><span class="rtitle"><b>${esc(st.name)}</b><span class="kindchip lugar">${STORE_KINDS[st.container]}</span></span>
      <small><span>${plural(st.copies, 'carta', 'cartas')}</span>${st.pages ? ` · <span>${plural(st.pages, 'página', 'páginas')}</span>` : ''}</small>
      <small class="svalm"><span><b class="num">${money(st.value)}</b> hoje</span></small></span>
    <span class="sval"><b class="num">${money(st.value)}</b><small>hoje</small></span></a></li>`;
}
function storagesBlock() {
  if (!S.storages?.length) return '';
  const total = S.storages.reduce((t, st) => t + st.value, 0);
  return `<section class="panel tradegroup"><div class="blockhead"><h3>Armazenamento</h3><span class="kindchip">${S.storages.length}</span>
    <span class="sum num">${money(total)}<small>guardado</small></span></div>
    <ul class="slist runlist listrows">${S.storages.map(storageRow).join('')}</ul></section>`;
}
// a página do lugar: o objeto em 3D, o que tem e quanto vale, o fichário folheado (com as páginas do vídeo) ou as cartas
function renderStorage() {
  const box = $('#col-listas'), st = S.storage;
  box.dataset.list = '';
  const back = `#/colecao/listas?jogo=${S.game}`;
  if (!st || st.id !== S.storageId) { patch(box, '<p class="empty">Carregando…</p>'); return; }
  if (st.error) { patch(box, `<div class="runtitle">${crumbs([[back, 'Listas']], 'Não encontrado')}</div><p class="empty">${esc(st.error)}</p>`); return; }
  const key = `st${st.id}`;
  const act = i => `data-store-card="${i}"`;
  let body = '';
  const placed = st.items.filter(x => x.page && x.slot), loose = st.items.filter(x => !(x.page && x.slot));
  if (placed.length) {
    const L = st.layout || { cols: 3, rows: 3, sides: {} }, pages = new Map(), items = [];
    for (const x of placed) {
      const here = pages.get(x.page) || Array(L.cols * L.rows).fill(null);
      pages.set(x.page, here);
      if (here[x.slot - 1] != null) continue;
      here[x.slot - 1] = items.length;
      items.push({ ...x, name: x.name });
    }
    const bk = { cols: L.cols, rows: L.rows, items,  // sem a capa: o objeto já está no topo da página
                 pages: [...pages].sort((a, b) => a[0] - b[0]).map(([n, pockets]) => ({ n, side: L.sides?.[n] || null, pockets })) };
    bindBook(box, key, bk, i => `data-store-card="${st.items.indexOf(bk.items[i])}"`, () => { box._html = null; renderStorage(); });
    body += `<section class="panel listgroup"><div class="blockhead"><h3>Páginas</h3><span class="kindchip">${bk.pages.length}</span></div>
      ${bookHtml(bk, key, i => `data-store-card="${st.items.indexOf(bk.items[i])}"`)}</section>`;
  }
  if (loose.length) {
    const face = bookFace();
    body += `<section class="panel listgroup"><div class="blockhead"><h3>${placed.length ? 'Sem página' : 'Cartas'}</h3><span class="kindchip">${loose.length}</span></div>
      <ul class="storegrid">${loose.map(x => { const src = face === 'ref' ? (x.img || x.crop) : (x.media || x.crop || x.img);
        return `<li><button type="button" data-store-card="${st.items.indexOf(x)}" aria-label="${esc(x.name)}">${src ? `<img loading="lazy" src="${esc(src)}" alt="">` : ''}</button></li>`; }).join('')}</ul></section>`;
  }
  if (!st.items.length) body = `<p class="empty">Nada guardado aqui ainda.${RO() ? '' : ' Use “+ Guardar cartas”.'}</p>`;
  patch(box, `<div class="runtitle">${crumbs([[back, 'Listas']], esc(st.name))}</div>
    <section class="panel storehead">${storageObj(st, 'big')}
      <div class="storeinfo"><h2>${esc(st.name)}</h2><p><span class="kindchip lugar">${STORE_KINDS[st.container]}</span></p>
        <div class="storenums"><div><small>Cartas</small><b class="num">${nint(st.copies)}</b></div><div><small>Valor hoje</small><b class="num">${money(st.value)}</b></div></div>
        ${RO() ? '' : `<div class="listcta"><button class="btn" data-menu="store-add" aria-haspopup="menu" aria-expanded="false">+ Guardar cartas ${MENU_CHEVRON}</button>
          <button class="btn ghost" data-store-edit>Editar</button></div>`}</div></section>${body}`);
}
MENUS['store-add'] = () => [
  { title: 'De um vídeo do fichário', text: 'As cartas de uma pipeline de cadastro, cada uma na página e no bolso em que o vídeo mostrou.', run: () => storePick('run') },
  { title: 'De um deck ou coleção', text: 'Os exemplares que completam uma lista sua (o deck guardado nesta caixa).', run: () => storePick('list') }];
// escolher de onde vêm as cartas: as pipelines de cadastro do jogo, ou as listas
async function storePick(from) {
  const st = S.storage;
  let rows;
  if (from === 'run') {
    const runs = (S.runs || []).filter(r => r.kind === 'cadastro' && (r.game || 'lorcana') === S.game && r.status === 'done');
    rows = runs.map(r => ({ id: r.id, title: `#${r.id} · ${esc(r.video_name || 'cadastro')}`, sub: r.cards != null ? plural(r.cards, 'carta', 'cartas') : '' }));
  } else {
    rows = (S.myLists?.lists || []).map(l => ({ id: l.id, title: esc(l.name), sub: `${listKind(l)} · ${l.have} de ${l.total}` }));
  }
  $('#dlgbody').innerHTML = `<div class="editcard"><button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
    <h2>${from === 'run' ? 'Guardar as cartas de um vídeo' : 'Guardar as cartas de uma lista'}</h2>
    <p class="kvnote">${from === 'run' ? 'Cada exemplar vai para a página e o bolso em que o vídeo do fichário mostrou. Um exemplar fica num lugar só: o que estava guardado em outro lugar vem para cá.'
      : 'Os exemplares que completam a lista vêm para cá. Um exemplar fica num lugar só.'}</p>
    ${rows.length ? `<ul class="slist listrows pickrows">${rows.map(x => `<li><button type="button" class="pickrow" data-store-from="${x.id}"><b>${x.title}</b><small>${x.sub}</small></button></li>`).join('')}</ul>`
      : `<p class="empty">${from === 'run' ? 'Nenhuma pipeline de cadastro pronta neste jogo.' : 'Nenhuma lista neste jogo.'}</p>`}
    <p class="error" id="store-error" hidden></p></div>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  $('#dlgbody').onclick = async ev => {
    const b = ev.target.closest('[data-store-from]');
    if (!b) return;
    b.disabled = true;
    try {
      await api(`/api/storages/${st.id}/copies`, json(from === 'run' ? { run: +b.dataset.storeFrom } : { from_list: +b.dataset.storeFrom }));
      $('#dlg').close();
      await Promise.all([loadStorage(st.id), loadStorages()]);
    } catch (e) { $('#store-error').textContent = e.message; $('#store-error').hidden = false; b.disabled = false; }
  };
}
// o formulário do lugar: o nome, o tipo, a cor (as sugestões, a escolhida à mão ou a da foto) e a foto, com o objeto em 3D
// mudando junto. `opts.run`: já guarda as cartas daquela pipeline do fichário (o "Guardar este fichário" da pipeline)
function storageForm(st, opts = {}) {
  const v = { name: st?.name || opts.name || '', container: st?.container || 'fichario', color: st?.color || STORE_COLORS[0], photo: st?.photo || null, file: null };
  const draw = () => {
    $('#store-preview').innerHTML = storageObj({ container: v.container, color: v.color, photo: v.photo }, 'big');
    document.querySelectorAll('[data-store-kind]').forEach(b => b.setAttribute('aria-pressed', b.dataset.storeKind === v.container));
    document.querySelectorAll('[data-store-color]').forEach(b => b.setAttribute('aria-pressed', b.dataset.storeColor === v.color));
    $('#store-color').value = v.color;
    $('#store-photo-drop').hidden = !v.photo;
  };
  $('#dlgbody').innerHTML = `<form class="editcard" id="store-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      ${opts.fromList ? '<button type="button" class="linkbtn" id="store-back">‹ Lista</button>' : ''}
      <h2>${st ? 'Editar o lugar' : 'Novo lugar'}</h2>
      <div class="storepreview" id="store-preview"></div>
      <div class="kv formrows">
        ${setRow('<label for="store-name">Nome</label>', `<input id="store-name" class="grow" maxlength="60" required value="${esc(v.name)}" placeholder="Ex.: Fichário preto">`)}
        ${setRow('Tipo', `<span class="seg" role="group" aria-label="Tipo">${Object.entries(STORE_KINDS).map(([k, t]) => `<button type="button" data-store-kind="${k}">${t}</button>`).join('')}</span>`, 'segrow')}
        ${setRow('<label for="store-color">Cor</label>', `<span class="swatches">${STORE_COLORS.map(c => `<button type="button" class="swatch" data-store-color="${c}" style="--sw:${c}" aria-label="Cor ${c}"></button>`).join('')}
          <input type="color" id="store-color" aria-label="Outra cor"></span>`, 'segrow')}
        ${setRow('Foto', `<span class="storephoto"><label class="btn ghost small" for="store-file">${v.photo ? 'Trocar a foto' : 'Escolher a foto'}</label>
          <input type="file" id="store-file" accept="image/*" hidden><button type="button" class="linkbtn" id="store-photo-drop">Tirar</button></span>`)}
      </div>
      <p class="kvnote">A foto e a cor ajudam a reconhecer o lugar: a capa do fichário, a frente da caixa. Com a foto, a cor sugerida sai dela.</p>
      <div class="actions"><button class="btn" id="store-save">${st ? 'Salvar' : 'Criar o lugar'}</button></div>
      ${st ? '<p class="formdel"><button type="button" class="linkbtn danger" id="store-del">Excluir o lugar</button></p>' : ''}
      <p class="error" id="store-error" hidden></p></form>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  draw();
  if (opts.fromList) $('#store-back').onclick = () => listForm(null);
  $('#dlgbody').onclick = ev => {
    const k = ev.target.closest('[data-store-kind]'), c = ev.target.closest('[data-store-color]');
    if (k) { v.container = k.dataset.storeKind; draw(); }
    if (c) { v.color = c.dataset.storeColor; draw(); }
    if (ev.target.id === 'store-photo-drop') { v.photo = null; v.file = null; v.dropPhoto = true; draw(); }
  };
  $('#store-color').oninput = e => { v.color = e.target.value; draw(); };
  $('#store-file').onchange = async e => {
    const f = e.target.files[0];
    if (!f) return;
    v.file = f; v.dropPhoto = false;
    v.photo = URL.createObjectURL(f);
    v.color = await photoColor(v.photo) || v.color;  // a cor do objeto sai da foto (a pessoa ainda pode trocar)
    draw();
  };
  if (st) $('#store-del').onclick = async () => {
    if (!await ask(`Excluir “${st.name}”?`, { ok: 'Excluir', danger: true, text: 'As cartas continuam na coleção, só sem lugar.' })) return;
    try { await api(`/api/storages/${st.id}`, { method: 'DELETE' }); $('#dlg').close(); location.hash = `#/colecao/listas?jogo=${S.game}`; loadStorages(); }
    catch (e) { $('#store-error').textContent = e.message; $('#store-error').hidden = false; }
  };
  $('#store-form').onsubmit = async ev => {
    ev.preventDefault();
    $('#store-save').disabled = true;
    const body = { name: $('#store-name').value, container: v.container, color: v.color };
    try {
      let id = st?.id;
      if (st) await api(`/api/storages/${id}`, json(body, 'PATCH'));
      else id = (await api('/api/storages', json({ ...body, game: S.game, ...(opts.run ? { run: opts.run } : {}) }))).id;
      if (v.file) {
        $('#store-save').textContent = 'Enviando a foto…';
        const up = await uploadVideo(v.file, () => {});
        await api(`/api/storages/${id}/photo`, json({ upload: up }, 'PUT'));
      } else if (v.dropPhoto) await api(`/api/storages/${id}/photo`, json({ upload: null }, 'PUT'));
      $('#dlg').close();
      await loadStorages();
      if (opts.run) { refresh(); notice(`“${body.name}” guardado`, 'As páginas e os bolsos do vídeo foram junto. Ele fica na aba Listas, em Armazenamento.'); return; }
      location.hash = storageUrl({ id });
      if (S.storageId === id) loadStorage(id);
    } catch (e) { $('#store-error').textContent = e.message; $('#store-error').hidden = false; $('#store-save').disabled = false; $('#store-save').textContent = st ? 'Salvar' : 'Criar o lugar'; }
  };
  $('#store-name').focus();
}
// a cor que mais aparece na foto (o fichário, a caixa): a média dos pixels do meio, sem os muito claros e os muito escuros
async function photoColor(src) {
  try {
    const im = new Image();
    im.src = src;
    await im.decode();
    const c = document.createElement('canvas'), n = 48;
    c.width = c.height = n;
    const g = c.getContext('2d');
    g.drawImage(im, im.width * .2, im.height * .2, im.width * .6, im.height * .6, 0, 0, n, n);
    const d = g.getImageData(0, 0, n, n).data;
    let r = 0, gg = 0, b = 0, k = 0;
    for (let i = 0; i < d.length; i += 4) {
      const lum = (d[i] + d[i + 1] + d[i + 2]) / 3;
      if (lum < 18 || lum > 240) continue;
      r += d[i]; gg += d[i + 1]; b += d[i + 2]; k++;
    }
    if (!k) return null;
    return '#' + [r, gg, b].map(x => Math.round(x / k).toString(16).padStart(2, '0')).join('');
  } catch { return null; }
}
$('#col-listas').addEventListener('click', ev => {
  const card = ev.target.closest('[data-store-card]'), edit = ev.target.closest('[data-store-edit]');
  if (edit && S.storage) { storageForm(S.storage); return; }
  if (card && S.storage) {
    const x = S.storage.items[+card.dataset.storeCard];
    if (x) openStoreCard(x);
  }
});
// a carta do lugar abre o mesmo detalhe da coleção, no exemplar
function openStoreCard(x) {
  const entry = entries.find(e => e.card === x.card && !!e.foil === x.foil && (e.lang || null) === (x.lang || null));
  if (entry) openCard(entry, x.copy);
  else location.hash = `#/colecao?jogo=${S.game}&carta=${encodeURIComponent(x.card)}${x.foil ? '&foil=1' : ''}`;
}
// a ordem das listas: arrastar pelo ⠿ (no teclado, as setas). Entre as exclusivas, a de cima pega as cópias primeiro
async function saveListOrder(ul, focus) {
  const ids = [...ul.children].map(li => +li.dataset.lid);
  if (ids.join() === S.lists.lists.map(l => l.id).join()) return;
  S.lists.lists.sort((a, b) => ids.indexOf(a.id) - ids.indexOf(b.id));  // na hora, sem esperar o servidor
  try { await api('/api/lists/order', json({ ids }, 'PUT')); } catch (e) { notice(e.message); }
  $('#col-listas')._html = null;
  await loadLists();
  if (focus) document.querySelector(`#col-listas [data-lid="${focus}"] [data-drag]`)?.focus();
}
// arrastar pelo ⠿ para mudar a ordem de uma lista de linhas (as listas da coleção, a fila do Admin); no teclado, as setas.
// A linha segue o dedo e troca de lugar ao passar a metade da vizinha; `box._dragging` segura o redesenho no meio do arraste
function sortable(box, save) {
  box.addEventListener('pointerdown', ev => {
    const h = ev.target.closest('[data-drag]');
    if (!h || ev.button > 0) return;
    ev.preventDefault();
    const li = h.closest('li'), ul = li.parentElement;
    const start = { y: ev.clientY, top: li.offsetTop };
    box._dragging = true;
    li.classList.add('dragging');
    const move = e => {  // a linha vai para antes da primeira cuja metade fica abaixo do dedo
      const next = [...ul.children].find(x => x !== li && e.clientY < x.getBoundingClientRect().top + x.offsetHeight / 2);
      if (next ? li.nextElementSibling !== next : ul.lastElementChild !== li) ul.insertBefore(li, next || null);
      li.style.transform = `translateY(${e.clientY - start.y - (li.offsetTop - start.top)}px)`;
    };
    // os eventos vêm da janela: trocar a linha de lugar no DOM tira a captura do ponteiro (o arraste parava na primeira troca)
    const end = () => {
      removeEventListener('pointermove', move); removeEventListener('pointerup', end); removeEventListener('pointercancel', end);
      li.style.transform = ''; li.classList.remove('dragging'); box._dragging = false;
      save(ul);
    };
    addEventListener('pointermove', move); addEventListener('pointerup', end); addEventListener('pointercancel', end);
  });
  box.addEventListener('keydown', ev => {
    const h = ev.target.closest('[data-drag]');
    if (!h || !['ArrowUp', 'ArrowDown'].includes(ev.key)) return;
    ev.preventDefault();
    const li = h.closest('li'), ul = li.parentElement;
    if (ev.key === 'ArrowUp' && li.previousElementSibling) ul.insertBefore(li, li.previousElementSibling);
    else if (ev.key === 'ArrowDown' && li.nextElementSibling) ul.insertBefore(li.nextElementSibling, li);
    else return;
    save(ul, li.dataset.lid);
  });
}
sortable($('#col-listas'), saveListOrder);
function offersHtml(l) {  // quem tem o que falta (na sua lista) ou o que você tem (na lista de outra pessoa)
  if (RO() && !S.me?.user) return `<p class="kvnote">Entre com a sua conta para oferecer a ${'@' + esc(S.viewAs.handle)} as cartas que faltam.</p>`;
  const o = S.offers?.id === l.id ? S.offers.data : null;
  if (!o) return l.have < l.total ? '<p class="kvnote">Procurando quem tem as cartas que faltam…</p>' : '';
  if (!o.people.length) return l.have < l.total ? `<p class="kvnote">${RO() ? 'Você não tem nenhuma carta que falta nesta lista (fora das suas listas).'
    : 'Ninguém que você vê tem as cartas que faltam livres para troca. Os perfis públicos e quem compartilha com você entram aqui.'}</p>` : '';
  return o.people.map(p => `<section><h3 class="grouphead">${RO() ? 'Você tem' : `<a href="/@${esc(p.user.handle)}#/colecao?jogo=${S.game}">@${esc(p.user.handle)}</a> tem`}
      ${p.n} ${p.n === 1 ? 'carta que falta' : 'cartas que faltam'} · ${money(p.usd)}</h3>
    <ul class="panel slist runlist">${p.items.map(x => { const c = o.cards[x.card]; return `<li><div class="runrow offerrow">
      <span class="runfan n1">${img(c, false, x.lang)}</span>
      <span class="rinfo"><span class="rtitle"><b>${esc(cardName(c, x.lang))}</b>${x.lang === 'pt' ? LANG_PT : ''}${x.foil ? ` <span class="foilpill">${foilTag()}</span>` : ''}</span>
        <small>${c.version ? `<span>${esc(c.version)}</span> · ` : ''}<span>${esc(shortCode(c.set))}/${esc(c.number)}</span>${x.n > 1 ? ` · <span>${x.n} cópias</span>` : ''} · <span class="num">${money(x.price)}</span></small></span>
      <button class="btn ghost small" data-offer='${esc(JSON.stringify({ user: p.user.id, handle: p.user.handle, card: x.card, foil: x.foil, lang: x.lang }))}'>${RO() ? 'Oferecer' : 'Pedir'}</button>
    </div></li>`; }).join('')}</ul></section>`).join('');
}
async function loadOffers(l) {
  if (RO() && !S.me?.user) return;
  try { S.offers = { id: l.id, data: await api(`/api/lists/${l.id}/offers`) }; } catch (e) { S.offers = { id: l.id, data: { people: [], cards: {} } }; console.warn(e); }
  if (S.listId === l.id) renderList();
}
// a página da lista é um carrinho: as cartas da lista (coloridas as que você tem, apagadas as que faltam) e, em
// "Adicionar cartas", o catálogo dos sets com os filtros da coleção (coloridas as que você tem, ✓ nas que já estão na
// lista). Tocar numa carta abre o detalhe, com a quantidade dela nesta lista ("Na lista"); "Adicionar todas" e "Remover todas" valem para o
// que o filtro mostra. Os filtros nascem uma vez por página, para não perder o que se digita
let LV = null;  // o estado da página da lista aberta: os filtros e as cartas que vieram
// "5 em Moxfield · faltam 2" no cartão de número: o que o dono tem preso noutra lista não conta como falta
function listSub(total, left, busy, l, done, empty = 'vazio') {
  if (!total) return empty;
  if (!left) return done;
  const miss = left - busy;
  return [busy ? `${busy} ${busyWhereOf(l)}` : '', miss > 0 ? (miss === 1 ? 'falta 1 carta' : `faltam ${miss} cartas`) : ''].filter(Boolean).join(' · ');
}
// os avisos da lista, no padrão dos cards de informação (ícone, título em negrito, texto), na cor de aviso e sem o ✕ (são o
// estado de agora, não uma dica que se dispensa). docs/design.md, "Avisos da lista"
const listAlert = (title, ...lines) => `<aside class="tipcard alert" role="note"><span class="tipicon">${ALERT}</span>
  <div><b class="tiptitle">${title}</b>${lines.filter(Boolean).map(x => `<p>${x}</p>`).join('')}</div></aside>`;
function listAlerts(l) {
  const out = [], n = l.busy + (l.has_side ? l.side.busy : 0);
  if (n) {  // quando duas listas exclusivas pedem a mesma carta, a de cima na ordem fica com a cópia
    const names = (l.busy_in || []).map(b => `“${esc(b.name)}”`).join(', ');
    out.push(listAlert(`${n === 1 ? '1 carta está' : `${n} cartas estão`} com outra lista`,
      `Você tem ${n === 1 ? 'a cópia' : 'as cópias'}, mas ${n === 1 ? 'ela é' : 'elas são'} de ${names}. Entre duas listas <b>exclusivas</b>, a de cima na ordem fica com a cópia.`,
      RO() ? '' : `<a href="#/colecao/listas?jogo=${S.game}">Mudar a ordem das listas</a>`));
  }
  const w = l.warnings || [];  // a regra do deck ("O deck tem 9 cartas: o mínimo é 60."): o começo vira o título
  if (w.length === 1 && w[0].includes(': ')) { const [head, ...rest] = w[0].split(': '); out.push(listAlert(esc(head), esc(rest.join(': ')))); }
  else if (w.length) out.push(listAlert(w.length === 1 ? esc(w[0]) : `${w.length} avisos do deck`, w.length === 1 ? '' : `<span class="alertlist">${w.map(esc).join('<br>')}</span>`));
  return out.length > 1 ? `<div class="tipgroup">${out.join('')}</div>` : out.join('');
}
function renderList() {
  const box = $('#col-listas'), l = S.lists.lists.find(x => x.id === S.listId);
  if (!l) { box.dataset.list = ''; LV = null; patch(box, `<div class="runtitle">${crumbs([[`#/colecao/listas?jogo=${S.game}`, 'Listas']], 'Não encontrada')}</div><p class="empty">Lista não encontrada: ela pode ser de outro jogo.</p>`); return; }
  const add = S.listAdd && !RO(), page = `${l.id}${add ? '+' : ''}`;
  if (box.dataset.list !== page || !LV) {
    box.innerHTML = '<div id="list-head"></div><div id="list-filters"></div><div id="list-body"></div>';
    box._html = null; box.dataset.list = page;
    listFilters(l, add);
  }
  if (add) {
    patch($('#list-head'), `<div class="runtitle">${crumbs([[`#/colecao/listas?jogo=${S.game}`, 'Listas'], [listUrl(l), esc(l.name)]], 'Adicionar')}<span class="spacer"></span>
        <a class="btn ghost small" href="${listUrl(l)}">Ver a lista (${nint(l.cards.length + (l.has_side ? l.side.cards.length : 0))})</a></div>
      <p class="runsub">Procure no catálogo dos sets. As que você tem aparecem coloridas, e as que já estão na lista têm o ✓.
        Toque numa carta para ver o detalhe e pôr na lista.</p>`);
    drawList(l);
    return;
  }
  if (S.offers?.id !== l.id) { S.offers = { id: l.id, data: null }; loadOffers(l); }
  const left = l.total - l.have, sideLeft = l.has_side ? l.side.total - l.side.have : 0;
  const sub = l.kind === 'deck' ? 'Vale o nome da carta, em qualquer impressão (a reimpressão e a encantada contam).'
    : `Uma de cada carta${l.foil_only ? `, só cópias ${esc(G().foil_label.toLowerCase())}` : ''}.`;
  patch($('#list-head'), `<div class="runtitle">${crumbs([[`#/colecao/listas?jogo=${S.game}`, 'Listas']], esc(l.name))}<span class="kindchip ${l.kind}">${listKind(l)}</span>${l.format && l.format !== 'normal' ? `<span class="kindchip">${esc(G(l.game).deck_formats?.find(f => f.key === l.format)?.name || l.format)}</span>` : ''}${l.exclusive ? '<span class="kindchip">Exclusiva</span>' : ''}</div>
    <p class="runsub">${sub}${l.exclusive ? ' As cópias que a completam são só dela.' : ''}${l.kind === 'deck' && l.total ? ' <button class="linkbtn" data-list-copy>Copiar o texto</button>' : ''}</p>
    ${listAlerts(l)}
    <div class="stats">${l.has_side
      ? `${statCard('Deck', `${l.have} de ${l.total}`, listSub(l.total, left, l.busy, l, 'completo'))}
      ${statCard('Side', `${l.side.have} de ${l.side.total}`, listSub(l.side.total, sideLeft, l.side.busy, l, 'completo'))}`
      : statCard('Tenho', `${l.have} de ${l.total}`, listSub(l.total, left, l.busy, l, 'completa', 'lista vazia'))}
      ${statCard('Para completar', money(l.missing_usd), 'pelo preço de hoje')}</div>
    ${RO() ? (S.me?.user ? `<div class="listcta"><button type="button" class="btn ghost" data-list-dup title="Cria uma lista sua com as mesmas cartas">Copiar para as minhas listas</button></div>` : '')
      : `<div class="listcta"><a class="btn" href="${listUrl(l, true)}">+ Adicionar ${addLabel(l)}</a>
      <button type="button" class="btn ghost" data-list-edit>Editar a lista</button>
      ${l.total ? `<button type="button" class="btn ghost" data-menu="list-export" aria-haspopup="menu" aria-expanded="false">Exportar ${MENU_CHEVRON}</button>` : ''}</div>`}
    <p class="error" id="list-dup-error" hidden></p>`);
  drawList(l);
}
function listFilters(l, add) {
  const deck = l.kind === 'deck', g = G(l.game);
  const opts = (items, all) => `<option value="">${all}</option>` + items.map(([k, label]) => `<option value="${esc(k)}">${esc(label)}</option>`).join('');
  LV = { id: l.id, add, both: !!(add && l.has_side), side: !add && !!(l.has_side && S.listBoard), q: '', sort: 'value', show: add ? 'all' : 'in', set: '', rarity: '', have: 'all', inks: [], text: '',
         qty: g.deck_copies || 4, collapsed: new Set(), limit: 240, open: false, got: null, seq: 0, wait: null, note: '', err: '' };
  const boards = !add && l.has_side ? `<div class="seg boardseg" role="group" aria-label="Lista">${[['main', `Deck (${nint(l.total)})`], ['side', `Side (${nint(l.side.total)})`]].map(([k, label]) =>
    `<button type="button" data-lboard="${k}" aria-pressed="${(k === 'side') === LV.side}">${label}</button>`).join('')}</div>` : '';
  $('#list-filters').innerHTML = `${boards}<div class="filters listfilters">
      <input type="search" id="lf-q" placeholder="${add ? 'Buscar no catálogo: nome, subtítulo ou texto' : 'Buscar na lista'}" aria-label="Buscar">
      <select id="lf-sort" aria-label="Ordenar"><option value="value">Maior valor</option><option value="name">Nome</option><option value="number">Set e número</option></select>
      <div class="seg" role="group" aria-label="Visualização">${[['grid', 'Grade'], ['list', 'Lista']].map(([k, label]) =>
        `<button type="button" data-lview="${k}" aria-pressed="${F.view === k}">${label}</button>`).join('')}</div>
      <button type="button" class="filtertoggle" id="lf-toggle" aria-expanded="false" aria-controls="lf-more" title="Mostrar os filtros">${FUNNEL}
        <span class="sr">Filtros</span><span class="fcount" id="lf-count" hidden></span></button>
      <div class="morefilters" id="lf-more" hidden>
        <select id="lf-set" aria-label="Set">${opts(S.meta.sets.filter(x => x.game === l.game).slice().reverse().map(s => [s.code, `${shortCode(s.code)} · ${setTitle(s.code)}`]), 'Todos os sets')}</select>
        <select id="lf-rarity" aria-label="Raridade">${opts(g.rarities.map(([k, label]) => [k, label]), 'Todas as raridades')}</select>
        <select id="lf-have" aria-label="Tenho ou falta"><option value="all">Tenho e falta</option><option value="have">Só as que tenho</option><option value="missing">Só as que faltam</option></select>
        ${deck && add ? `<select id="lf-qty" aria-label="Cópias ao pôr">${[1, 2, 3, 4].map(n => `<option value="${n}" ${n === LV.qty ? 'selected' : ''}>${n} ${n === 1 ? 'cópia' : 'cópias'} ao pôr</option>`).join('')}</select>` : ''}
        <div class="inkchips" id="lf-inks" role="group" aria-label="${esc(g.color_label)}">${g.colors.map(([k, label, color]) =>
          `<button type="button" class="inkchip" data-lfink="${esc(k)}" aria-pressed="false" aria-label="${esc(label)}" title="${esc(label)}">${inkIcon(k, color, label)}</button>`).join('')}</div>
        ${add ? `<textarea id="lf-text" rows="3" aria-label="Lista colada" placeholder="Ou cole uma lista, uma carta por linha, como os sites de deck exportam:&#10;${l.has_side ? '1 Sol Ring&#10;&#10;SIDEBOARD:&#10;1 Path to Exile&#10;(o que vem depois de SIDEBOARD: vai para o side)' : '4 Jafar - Wicked Sorcerer'}"></textarea>` : ''}
      </div>
    </div>`;
  const again = () => { LV.limit = 240; LV.note = ''; loadBrowse(); };
  const later = () => { LV.note = ''; clearTimeout(LV.wait); LV.wait = setTimeout(again, 300); };
  $('#lf-q').oninput = e => { LV.q = e.target.value; later(); };
  if ($('#lf-text')) $('#lf-text').oninput = e => { LV.text = e.target.value; later(); };
  for (const [id, k] of [['#lf-sort', 'sort'], ['#lf-set', 'set'], ['#lf-rarity', 'rarity'], ['#lf-have', 'have'], ['#lf-qty', 'qty']])
    if ($(id)) $(id).onchange = e => { LV[k] = k === 'qty' ? +e.target.value : e.target.value; again(); };
  $('#lf-toggle').onclick = () => { LV.open = !LV.open; drawList(l); };
  loadBrowse();
}
const listFilter = () => ({ q: LV.q.trim(), sets: LV.set ? [LV.set] : [], rarities: LV.rarity ? [LV.rarity] : [], inks: [...LV.inks] });
const listFiltering = () => [LV.set, LV.rarity, LV.have !== 'all', LV.inks.length, LV.text.trim()].filter(Boolean).length;
async function loadBrowse() {
  const mine = ++LV.seq, id = LV.id, f = listFilter();
  const p = new URLSearchParams({ show: LV.show, have: LV.have, sort: LV.sort, limit: LV.limit, qty: LV.qty });
  if (LV.both) p.set('both', 'true');
  else if (LV.side) p.set('side', 'true');
  for (const [k, v] of [['q', f.q], ['sets', f.sets.join()], ['rarities', f.rarities.join()], ['inks', f.inks.join()], ['text', LV.text.trim()]]) if (v) p.set(k, k === 'text' ? LV.text : v);
  let r;
  try { r = await api(`/api/lists/${id}/browse?${p}`); } catch (e) { if (LV?.id === id && mine === LV.seq) { LV.err = e.message; drawList(S.lists.lists.find(x => x.id === id)); } return; }
  if (!LV || LV.id !== id || mine !== LV.seq) return;  // chegou a resposta de um filtro mais antigo
  LV.got = r; LV.err = '';
  const l = S.lists.lists.find(x => x.id === id);
  if (l) drawList(l);
}
// a carta na página: colorida quando você tem (na lista, quando a cópia conta para ela), o ✓ quando está na lista
// (em "Adicionar cartas") e o que você tem dela no deck ("2/4") ou quando a cópia está reservada noutra lista
function listState(l, x) {
  if (LV.both) {  // o deck de Magic em "Adicionar cartas": a situação no deck e no side, e de onde a lista colada trouxe a carta
    const inl = !!x.member || !!x.smember;
    const ok = inl ? (!x.member || x.have >= x.qty) && (!x.smember || x.shave >= x.sqty) : x.own > 0;
    const pills = [x.member && `deck ${x.have}/${x.qty}`, x.busy && busyPill(x.busy_in, x.busy), x.smember && `side ${x.shave}/${x.sqty}`,
      x.sbusy && busyPill(x.sbusy_in, x.sbusy),
      x.board && !(x.board === 'side' ? x.smember : x.member) && `para o ${x.board === 'side' ? 'side' : 'deck'}`].filter(Boolean);
    return { inl, ok, busy: !ok && (x.busy > 0 || x.sbusy > 0), mark: inl, pills };
  }
  const inl = !!x.member, many = l.kind === 'deck' || x.qty > 1;
  const ok = inl ? x.have >= x.qty : x.own > 0;  // o mesmo critério do filtro "Só as que tenho"
  const busy = inl ? x.busy || 0 : 0;  // tem a carta, mas uma lista exclusiva de cima na ordem ficou com a cópia
  const pill = inl && many ? `${x.have}/${x.qty}` : inl && !x.have && x.own && !busy ? 'em outra lista' : '';
  return { inl, ok, busy: !ok && busy > 0, mark: LV.add && inl, pills: [pill, busy ? busyPill(x.busy_in, busy) : ''].filter(Boolean) };
}
const busyPill = (ids, n) => `${LOCK}<span class="busyname">${esc(busyWhere(ids, n))}</span>`;  // a pílula "🔒 em Moxfield"
const pillHtml = (p, ok) => `<span class="lpill${p.includes('lockico') ? ' busy' : ok ? ' have' : ''}">${p}</span>`;
const listWhat = st => st.ok ? 'você tem' : st.busy ? 'você tem, mas a cópia está em outra lista' : 'falta';
function browseTile(l, x, c) {
  const st = listState(l, x);
  const what = [listWhat(st), ...(LV.add && st.inl ? ['na lista'] : [])].join(', ');
  return `<button type="button" class="tile${st.ok ? '' : st.busy ? ' busy' : ' missing'}${l.foil_only ? ' foil' : ''}" data-lt="${esc(x.card)}" title="${esc(c.name)}: ${what}">
    <div class="art">${img(c)}</div>
    ${st.mark || st.pills.length ? `<span class="lbadges">${st.mark ? '<span class="lmark on" aria-hidden="true">✓</span>' : ''}${st.pills.map(p => pillHtml(p, st.ok)).join('')}</span>` : ''}
    <span class="sr">${what}.</span>
    <div class="meta"><div class="name">${esc(c.name)}</div>${c.version ? `<div class="ver">${esc(c.version)}</div>` : ''}
      <div class="row"><span class="rar" style="--c:${rar(c.rarity, l.game).color}"><i></i>${esc(rar(c.rarity, l.game).label)}</span>
      <span class="price num">${money(listPrice(l, c))}</span></div></div></button>`;
}
// a lista: a tabela da coleção (no celular, linhas), apagada a linha da carta que falta; em "Adicionar cartas", o ✓
// das que já estão na lista
// os grupos da lista, como os sites de deck separam (docs/design.md, "Grupos da lista"): o deck pelo tipo da carta, na
// ordem de cada jogo, e a coleção pela raridade, da mais rara para a mais comum
const MTG_GROUPS = [['Criaturas', /Creature/], ['Terrenos', /Land/], ['Planeswalkers', /Planeswalker/], ['Batalhas', /Battle/],
  ['Mágicas instantâneas', /Instant/], ['Feitiços', /Sorcery/], ['Artefatos', /Artifact/], ['Encantamentos', /Enchantment/]];
const MTG_ORDER = ['Criaturas', 'Planeswalkers', 'Batalhas', 'Mágicas instantâneas', 'Feitiços', 'Artefatos', 'Encantamentos', 'Terrenos', 'Outras'];
const GROUP_ORDER = { lorcana: ['Personagens', 'Ações', 'Itens', 'Locais', 'Outras'], pokemon: ['Pokémon', 'Treinadores', 'Energias', 'Outras'], magic: MTG_ORDER };
function listGroupOf(l, c) {  // [posição, rótulo] do grupo da carta
  if (l.kind !== 'deck') { const r = rar(c.rarity, l.game); return [-r.rank, r.label]; }
  const t = c.type || '';
  const label = l.game === 'magic' ? (MTG_GROUPS.find(([, re]) => re.test(t))?.[0] || 'Outras')
    : l.game === 'lorcana' ? ({ Character: 'Personagens', Action: 'Ações', Item: 'Itens', Location: 'Locais' }[t.split(' · ')[0]] || 'Outras')
    : ({ Pokemon: 'Pokémon', Trainer: 'Treinadores', Energy: 'Energias' }[t.split(' · ')[0]] || 'Outras');
  return [GROUP_ORDER[l.game].indexOf(label), label];
}
function listGroups(l, g) {  // os cartões da lista em grupos; com a lista só pela metade (Mostrar mais), sem a contagem
  const map = new Map(), whole = g.count === g.items.length;
  for (const x of g.items) {
    const [order, label] = listGroupOf(l, g.cards[x.card]);
    if (!map.has(label)) map.set(label, { label, order, items: [], n: 0, usd: 0 });
    const gr = map.get(label), copies = l.kind === 'deck' && x.member ? x.qty : 1;
    gr.items.push(x); gr.n += copies; gr.usd += copies * (listPrice(l, g.cards[x.card]) || 0);
  }
  return [...map.values()].sort((a, b) => a.order - b.order).map(gr => ({ ...gr, n: whole ? gr.n : null, usd: whole ? gr.usd : null }));
}
function browseTable(l, g, fixed = false) {  // fixed: as colunas na mesma largura em todos os blocos de grupo
  const cols = fixed ? `<colgroup>${['64px', '', '110px', '110px', '100px', '180px', '110px'].map(w => `<col${w ? ` style="width:${w}"` : ''}>`).join('')}</colgroup>` : '';
  return `<div class="tablewrap"><table class="list cardlist listcards${fixed ? ' fixedcols' : ''}">${cols}<thead><tr>${LV.add ? '<th><span class="sr">Na lista</span></th>' : ''}<th colspan="2">Carta</th><th>Set/Nº</th><th>Raridade</th>
    <th>${esc(G(l.game).color_label)}</th><th class="r"><span class="sr">Tenho</span></th><th class="r">Preço</th></tr></thead><tbody>${g.items.map(x => {
    const c = g.cards[x.card], st = listState(l, x), r = rar(c.rarity, l.game), code = `${esc(shortCode(c.set))}/${esc(c.number)}`;
    return `<tr class="${st.ok ? '' : st.busy ? 'busy' : 'off'}" data-lt="${esc(x.card)}" title="${esc(c.name)}: ${listWhat(st)}">
      ${LV.add ? `<td class="cmark">${st.mark ? '<span class="lmark on" aria-hidden="true">✓</span><span class="sr">Na lista</span>' : ''}</td>` : ''}
      <td class="cthumb">${img(c)}</td>
      <td class="cmain"><b>${esc(c.name)}</b>${c.version ? `<span class="cver">${esc(c.version)}</span>` : ''}
        <span class="csub"><span class="num">${code}</span> · <span class="rar" style="--c:${r.color}"><i></i>${esc(r.label)}</span></span></td>
      <td class="num cset">${code}</td><td class="crar"><span class="rar" style="--c:${r.color}"><i></i>${esc(r.label)}</span></td>
      <td class="cink">${esc(inkLabel(c.ink))}</td>
      <td class="r chave">${st.pills.map(p => pillHtml(p, st.ok)).join(' ')}</td>
      <td class="r price cprice">${money(listPrice(l, c))}</td></tr>`;
  }).join('')}</tbody></table></div>`;
}
function drawList(l) {
  if (!LV || LV.id !== l.id) return;
  const n = listFiltering();
  document.querySelectorAll('[data-lfink]').forEach(b => b.setAttribute('aria-pressed', LV.inks.includes(b.dataset.lfink)));
  document.querySelectorAll('[data-lview]').forEach(b => b.setAttribute('aria-pressed', b.dataset.lview === F.view));
  $('#lf-more').hidden = !LV.open;
  $('#lf-toggle').setAttribute('aria-expanded', LV.open);
  $('#lf-toggle').title = `${LV.open ? 'Esconder' : 'Mostrar'} os filtros${n ? ` (${n} valendo)` : ''}`;
  $('#lf-count').hidden = !n; $('#lf-count').textContent = n;
  const g = LV.got, filtering = n || LV.q.trim();
  const clear = filtering ? `${g?.count ? ' · ' : ''}<button type="button" class="linkbtn" data-lclear>Limpar filtros</button>` : '';
  const acts = RO() || !g?.count ? '' : LV.add
    ? (LV.both
      ? `<button type="button" class="btn small" data-lbulk="add" ${g.add ? '' : 'disabled'}>Adicionar todas ao deck (${nint(g.add)})</button>
         <button type="button" class="btn ghost small" data-lbulk="add-side" ${g.add_side ? '' : 'disabled'}>Adicionar todas ao side (${nint(g.add_side)})</button>`
      : `<button type="button" class="btn small" data-lbulk="add" ${g.add ? '' : 'disabled'}>Adicionar todas (${nint(g.add)})</button>`)
    : g.remove ? `<button type="button" class="btn ghost small" data-lbulk="remove">Remover todas (${nint(g.remove)})</button>` : '';
  const sum = !g ? (LV.err ? '' : 'Carregando as cartas…') : g.count
    ? `<b>${nint(g.count)}</b> ${g.count === 1 ? 'carta' : 'cartas'}${LV.add ? ` · <b>${nint(g.in_list ?? g.remove)}</b> na lista` : ''} · <b class="num">${money(g.usd)}</b>` : '';
  const empty = !g ? '' : g.items.length ? '' : `<p class="empty">${g.need_filter
    ? 'Busque uma carta ou escolha um filtro para ver o catálogo: o set, a raridade, a cor, “Só as que tenho” ou uma lista colada.'
    : filtering ? 'Nenhuma carta com esses filtros.' : LV.add ? 'Nenhuma carta no catálogo.'
    : RO() ? 'A lista está vazia.' : 'A lista está vazia. Toque em <b>Adicionar cartas</b> para procurar no catálogo dos sets.'}</p>`;
  const more = g && g.count > g.items.length ? `<p class="center"><button type="button" class="btn ghost" data-lmore>Mostrar mais ${nint(Math.min(240, g.count - g.items.length))}</button></p>` : '';
  patch($('#list-body'), `<div class="resultbar"><span id="lf-sum">${sum}${clear}</span>${acts ? `<span class="resultactions">${acts}</span>` : ''}</div>
    ${LV.note ? `<p class="muted small listnote" role="status">${esc(LV.note)}</p>` : ''}
    ${LV.err ? `<p class="error">${esc(LV.err)}</p>` : ''}
    ${g?.unknown.length ? `<p class="warnbox"><b>Não reconheci ${g.unknown.length === 1 ? 'esta linha' : 'estas linhas'}:</b> ${g.unknown.map(esc).join(' · ')}.
      Confira o nome (em inglês, com o subtítulo depois de " - ").</p>` : ''}
    ${g?.ignored?.length ? `<p class="muted small listnote">Deixei de fora ${g.ignored.length === 1 ? 'a carta do sideboard' : `as ${g.ignored.length} cartas do sideboard`} (só o deck de Magic tem sideboard): ${g.ignored.map(esc).join(' · ')}.</p>` : ''}
    ${!g?.items.length ? empty : (() => {
      const groups = LV.add ? null : listGroups(l, g);  // na lista, em grupos; em "Adicionar cartas", o catálogo inteiro, sem
      const body = items => F.view === 'list' ? browseTable(l, { items, cards: g.cards }, true)
        : `<div class="grid">${items.map(x => browseTile(l, x, g.cards[x.card])).join('')}</div>`;
      // cada grupo é um bloco, como as duas metades da negociação: o título e a contagem em cima, as cartas embaixo
      return groups ? `<div class="listgroups">${groups.map(gr => {
        const key = `${LV.side ? 's' : 'm'}:${gr.label}`, closed = LV.collapsed.has(key);  // o triângulo de revelar: ▸ fechado, ▾ aberto
        return `<section class="panel listgroup${closed ? ' closed' : ''}"><div class="blockhead" data-lgroup="${esc(key)}"><button type="button" class="disclose" aria-expanded="${!closed}"
          aria-label="${closed ? 'Expandir' : 'Recolher'} ${esc(gr.label)}">${CHEVRON}</button><h3>${esc(gr.label)}</h3>${gr.n != null ? `<span class="kindchip">${nint(gr.n)}</span><span class="sum num">${money(gr.usd)}</span>` : ''}</div>${closed ? '' : body(gr.items)}</section>`;
      }).join('')}</div>` : body(g.items);
    })()}${more}
    ${LV.add ? '' : `<div class="listoffers">${offersHtml(l)}</div>`}`);
}
async function listBulk(l, action, btn) {  // "Adicionar todas" (ao deck ou ao side) ou "Remover todas": o que o filtro mostra
  const side = action === 'add-side' || (!LV.both && LV.side);
  if (action === 'add-side') action = 'add';
  const g = LV.got, n = action === 'add' ? (side && LV.both ? g.add_side : g.add) : g.remove, deck = l.kind === 'deck';
  if (action === 'remove' && !await ask(`Tirar ${n} ${n === 1 ? 'carta' : 'cartas'} da lista “${l.name}”?`,
    { text: n === 1 ? 'Ela continua na coleção.' : 'Elas continuam na coleção.', ok: 'Tirar' })) return;
  btn.disabled = true;
  try {
    const r = await api(`/api/lists/${l.id}/bulk`, json({ action, filter: listFilter(), text: LV.text.trim() ? LV.text : null, show: LV.show, have: LV.have, qty: LV.qty, side }));
    const what = deck && action === 'add' ? (r.n === 1 ? 'cópia' : 'cópias') : r.n === 1 ? 'carta' : 'cartas';
    const where = LV.both ? (side ? 'no side' : 'no deck') : 'na lista';
    LV.note = action === 'add' ? `${r.n} ${what} ${r.n === 1 ? 'entrou' : 'entraram'} ${where}.` : `${r.n} ${what} ${r.n === 1 ? 'saiu' : 'saíram'} da lista.`;
    S.offers = null;
    await loadLists();
    loadBrowse();
  } catch (e) { LV.err = e.message; btn.disabled = false; drawList(l); }
}
function openListCard(l, cardId, c) {  // o detalhe da carta da lista: a cópia que você tem, ou a carta do catálogo
  openFrom = RO() ? null : { list: l.id, side: !!LV?.side };  // o detalhe ganha o grupo "Na lista": a quantidade desta carta nela
  const e = entries.find(y => y.card === cardId && (!l.foil_only || y.foil)) || entries.find(y => y.card === cardId)
    || (l.kind === 'deck' && entries.find(y => sameName(y.c, c)));
  openCard(e || { card: cardId, c: { ...c, game: l.game }, foil: !!l.foil_only, lang: null, qty: 0, copies: [], price: listPrice(l, c), value: 0 });
}
async function deleteList(l) {  // as cartas ficam na coleção; só a lista e a reserva delas saem
  if (!await ask(`Excluir a lista “${l.name}”?`, { ok: 'Excluir', danger: true,
    text: 'As cartas continuam na coleção; só a lista e a reserva delas saem.' })) return false;
  await api(`/api/lists/${l.id}`, { method: 'DELETE' });
  if (S.listId === l.id) location.hash = `#/colecao/listas?jogo=${S.game}`;
  await loadLists();
  return true;
}
// a lista nova (sem l) ou a edição: o nome, o tipo e se as cópias são só dela. Quem vê a lista é quem vê a coleção
const LIST_SHARE = { compartilhada: 'A mesma cópia completa esta lista e as outras compartilhadas.',
  exclusiva: 'A cópia que completa esta lista não conta em nenhuma outra. Entre as exclusivas, a de cima na aba Listas pega primeiro.' };
function listForm(l, kind) {
  // o formulário em linhas, como o do "Adicionar carta": o rótulo à esquerda, o controle à direita, e o que cada
  // escolha faz no rodapé do grupo (como os grupos do Ajustes do iPhone)
  const seg = (name, label, items, on) => setRow(label, `<span class="seg" role="group" aria-label="${label}">${items.map(([k, t]) =>
    `<button type="button" data-lopt="${name}" data-v="${k}" aria-pressed="${k === on}">${t}</button>`).join('')}</span>`);
  const st = { kind: l?.kind || kind || 'colecao', share: (l ? l.exclusive : false) ? 'exclusiva' : 'compartilhada', shareSet: !!l,
    format: l?.format || 'normal' };
  // o formato do deck (o Coconut, no Lorcana): só no deck que já existe, porque a carta especial é uma das dele
  const formats = l?.kind === 'deck' ? G(l.game).deck_formats || [] : [];
  const special = formats.find(f => f.featured);
  const deckIds = l?.kind === 'deck' ? l.cards.map(x => x.card).filter(id => S.lists.cards[id]) : [];
  $('#dlgbody').innerHTML = `<form class="editcard" id="list-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>${l ? 'Editar lista' : 'Nova lista'}</h2>
      <div><div class="kv formrows">
        ${setRow('<label for="list-name">Nome</label>', `<input id="list-name" class="grow" maxlength="60" required value="${esc(l?.name || '')}" placeholder="Ex.: Deck do Jafar">`)}
        ${l ? '' : seg('kind', 'Tipo', [['colecao', 'Coleção'], ['deck', 'Deck'], ['lugar', 'Armazenamento']], st.kind)}
        ${seg('share', 'Cópias', [['compartilhada', 'Compartilhadas'], ['exclusiva', 'Exclusivas']], st.share)}
        ${formSwitch('list-tradable', 'Cartas livres para troca', l?.tradable, false, 'Desligado, as cópias que completam a lista ficam reservadas e fora das negociações. Ligado, elas contam na lista mas seguem livres para troca.')}
        ${formSwitch('list-foil', `Só cópias ${esc(G().foil_label.toLowerCase())} completam`, l?.foil_only).replace('<div>', '<div id="list-foil-row">')}
        ${formats.length ? seg('format', 'Formato', [['normal', 'Normal'], ...formats.map(f => [f.key, esc(f.name)])], st.format) : ''}
        ${special ? setRow(`<label for="list-featured">Carta do ${esc(special.name)}</label>`, `<select id="list-featured" class="grow"><option value="">Escolher a carta</option>${deckIds
          .map(id => [id, S.lists.cards[id]]).sort(([, a], [, b]) => cardName(a).localeCompare(cardName(b)))
          .map(([id, c]) => `<option value="${esc(id)}" ${id === l.featured ? 'selected' : ''}>${esc(cardName(c))}${c.version ? ` · ${esc(c.version)}` : ''}</option>`).join('')}</select>`).replace('<div>', '<div id="list-featured-row">') : ''}
      </div>
      <p class="kvnote" id="list-note"></p></div>
      <p class="kvnote">Quem vê a sua coleção vê também as listas e o que falta nelas.</p>
      <div class="actions"><button class="btn" id="list-save">${l ? 'Salvar' : 'Criar a lista'}</button></div>
      ${l ? '<p class="formdel"><button type="button" class="linkbtn danger" id="list-del">Excluir a lista</button></p>' : ''}
      <p class="error" id="list-error" hidden></p>
    </form>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  const sync = () => {  // o deck nasce exclusivo e vale qualquer acabamento
    if (!st.shareSet) st.share = st.kind === 'deck' ? 'exclusiva' : 'compartilhada';
    document.querySelectorAll('[data-lopt]').forEach(b => b.setAttribute('aria-pressed', st[b.dataset.lopt] === b.dataset.v));
    $('#list-foil-row').hidden = st.kind === 'deck';
    if ($('#list-featured-row')) $('#list-featured-row').hidden = st.format !== special?.key;
    $('#list-note').textContent = (l ? '' : st.kind === 'deck'
      ? 'Deck: vale o nome da carta, em qualquer impressão (a reimpressão e a encantada contam), com as cópias de cada. '
      : 'Coleção: uma de cada carta, a exata (o set e o número). ') + LIST_SHARE[st.share]
      + (special && st.format === special.key ? ` ${esc(special.name)}: uma cópia de cada carta, até 3 cores, e a carta do ${esc(special.name)} com até 4 cópias.` : '');
  };
  sync();
  if (l) $('#list-del').onclick = async () => {
    try { if (await deleteList(l)) $('#dlg').close(); } catch (e) { $('#list-error').textContent = e.message; $('#list-error').hidden = false; }
  };
  $('#dlgbody').onclick = ev => {
    const b = ev.target.closest('[data-lopt]');
    if (!b) return;
    if (b.dataset.lopt === 'kind' && b.dataset.v === 'lugar') { storageForm(null, { fromList: true, name: $('#list-name').value }); return; }  // onde as cartas ficam: outro formulário
    st[b.dataset.lopt] = b.dataset.v;
    if (b.dataset.lopt === 'share') st.shareSet = true;
    sync();
  };
  $('#list-form').onsubmit = async ev => {
    ev.preventDefault();
    $('#list-save').disabled = true;
    const body = { name: $('#list-name').value, exclusive: st.share === 'exclusiva', tradable: $('#list-tradable').checked, ...(st.kind === 'colecao' ? { foil_only: $('#list-foil').checked } : {}),
      ...(formats.length ? { format: st.format } : {}), ...(special && st.format === special.key ? { featured: $('#list-featured').value } : {}) };
    try {
      if (l) { await api(`/api/lists/${l.id}`, json(body, 'PATCH')); $('#dlg').close(); S.offers = null; await loadLists(); if (LV?.id === l.id) loadBrowse(); return; }
      const made = await api('/api/lists', json({ ...body, game: S.game, kind: st.kind }));
      $('#dlg').close();
      location.hash = listUrl(made, true);  // a lista nova abre já em "Adicionar cartas"
    } catch (e) { $('#list-error').textContent = e.message; $('#list-error').hidden = false; $('#list-save').disabled = false; }
  };
  $('#list-name').focus();
}
$('#col-listas').addEventListener('click', async ev => {
  const l = S.lists?.lists.find(x => x.id === S.listId);
  const b = ev.target.closest('[data-list-new], [data-list-del], [data-list-dup], [data-list-edit], [data-list-copy], [data-lt], [data-lview], [data-lboard], [data-lgroup], [data-lfink], [data-lbulk], [data-lmore], [data-lclear], [data-offer]');
  if (!b) return;
  if (b.dataset.listNew !== undefined) { ev.preventDefault(); listForm(); return; }
  if (b.dataset.listDel) {  // a lixeira da visão geral
    const x = S.lists.lists.find(y => y.id === +b.dataset.listDel);
    try { if (x) await deleteList(x); } catch (e) { notice(e.message); }
    return;
  }
  if (!l) return;
  if (b.dataset.listDup !== undefined) {  // a lista de outra pessoa vira uma lista sua, e a página vai para ela
    b.disabled = true;
    try {
      const made = await api(`/api/lists/${l.id}/copy`, { method: 'POST' });
      location.href = `/@${encodeURIComponent(S.me.user.handle)}#/colecao/listas/${made.id}?jogo=${l.game}`;
    } catch (e) { $('#list-dup-error').textContent = e.message; $('#list-dup-error').hidden = false; b.disabled = false; }
    return;
  }
  if (b.dataset.lt) {  // a carta abre o detalhe: lá ficam a quantidade nesta lista e os exemplares
    const x = LV?.got?.items.find(y => y.card === b.dataset.lt);
    if (x) openListCard(l, x.card, LV.got.cards[x.card]);
    return;
  }
  if (b.dataset.lview) { F.view = b.dataset.lview; store.set('filters', F); drawList(l); return; }  // a mesma escolha da coleção
  if (b.dataset.lgroup) {  // recolher ou expandir o grupo (o triângulo ou o título)
    const k = b.dataset.lgroup;
    if (!LV.collapsed.delete(k)) LV.collapsed.add(k);
    drawList(l);
    if (!ev.detail) document.querySelector(`[data-lgroup="${CSS.escape(k)}"] .disclose`)?.focus();  // pelo teclado, o foco fica no triângulo
    return;
  }
  if (b.dataset.lboard) {  // Deck ou Side, na página do deck de Magic
    LV.side = b.dataset.lboard === 'side'; S.listBoard = LV.side; LV.limit = 240; LV.note = '';
    document.querySelectorAll('[data-lboard]').forEach(x => x.setAttribute('aria-pressed', (x.dataset.lboard === 'side') === LV.side));
    LV.got = null; drawList(l); loadBrowse();
    return;
  }
  if (b.dataset.lfink) { const k = b.dataset.lfink; LV.inks = LV.inks.includes(k) ? LV.inks.filter(x => x !== k) : [...LV.inks, k]; LV.limit = 240; LV.note = ''; drawList(l); loadBrowse(); return; }
  if (b.dataset.lbulk) { listBulk(l, b.dataset.lbulk, b); return; }
  if (b.dataset.lmore !== undefined) { LV.limit += 240; loadBrowse(); return; }
  if (b.dataset.lclear !== undefined) {  // a ordem e a visualização não são filtros: ficam
    Object.assign(LV, { q: '', set: '', rarity: '', have: 'all', inks: [], text: '', limit: 240, note: '' });
    for (const id of ['#lf-q', '#lf-set', '#lf-rarity', '#lf-text']) if ($(id)) $(id).value = '';
    $('#lf-have').value = 'all';
    drawList(l); loadBrowse();
    return;
  }
  if (b.dataset.listEdit !== undefined) { listForm(l); return; }
  if (b.dataset.listCopy !== undefined) {  // "4 Jafar - Wicked Sorcerer", como os sites de deck leem
    const line = x => { const c = S.lists.cards[x.card]; return `${x.qty} ${c.name}${c.version ? ` - ${c.version}` : ''}`; };
    await copyText([l.cards.map(line).join('\n'), ...(l.has_side && l.side.cards.length ? ['SIDEBOARD:\n' + l.side.cards.map(line).join('\n')] : [])].join('\n\n'));
    b.textContent = 'Copiada ✓';
    return;
  }
  if (b.dataset.offer) {  // pedir a carta de quem tem, ou oferecer a sua para quem procura
    const o = JSON.parse(b.dataset.offer);
    const body = RO() ? { owner: S.me.user.id, card: o.card, foil: o.foil, lang: o.lang, partner: S.viewAs.id }
      : { owner: o.user, card: o.card, foil: o.foil, lang: o.lang };
    b.disabled = true;
    try {
      if (!await tradeAdd(body, RO() ? S.viewAs.handle : o.handle)) { b.disabled = false; return; }
      b.textContent = RO() ? '✓ Oferecida' : '✓ Pedida';
      refresh(true);
    } catch (e) { notice(e.message); b.disabled = false; }
  }
});
// uma carta numa lista, o mesmo componente em dois lugares (docs/design.md, "Carta em listas"): na linha da pipeline (só
// ver) e no editar da carta (a chave marca a lista). Cada
// linha: o nome da lista (e "deck" ou "side" no Magic), o estado (tem 2 de 4, ou tem/falta na coleção) e, se pedido, a chave
function cardListRow(l, m, side, o = {}) {
  const tag = (l.has_side ? ` <span class="muted">· ${side ? 'side' : 'deck'}</span>` : '') + (o.sub ? ` <span class="muted">· ${o.sub}</span>` : '');
  const name = (o.link === false ? esc(l.name) : `<a href="#/colecao/listas/${l.id}?jogo=${S.game}" data-close>${esc(l.name)}</a>`) + tag;
  const state = o.state !== undefined ? o.state : !m ? '' : l.kind === 'deck' ? `<span class="num">${m.have} de ${m.qty}</span>`
    : `<span class="muted">${m.have ? 'tem' : 'falta'}</span>`;
  const sw = o.switchAttrs ? `<input type="checkbox" role="switch" class="switch" ${o.switchAttrs} ${o.checked ? 'checked' : ''} aria-label="${esc(o.switchLabel || `${side ? 'No side de' : 'Na lista'} ${l.name}`)}">` : '';
  return kv(name, state + sw);
}
const cardListsDl = rows => `<dl class="kv listkv">${rows.join('')}</dl>`;

// ---- negociação: cartas entre duas contas, até os dois aceitarem (as regras ficam em trades.py) ----
const myHome = () => S.me?.user ? `/@${S.me.user.handle}` : '/';
const tradeHref = id => RO() ? `${myHome()}#/negociacoes/${id}` : `#/negociacoes/${id}`;
function tradeLink(id) {  // "negociação com @fulana", com link (no perfil de outra pessoa, leva para o seu endereço)
  const t = S.trades.find(x => x.id === id);
  return `<a href="${tradeHref(id)}" onclick="document.getElementById('dlg').close()">negociação${t ? ` com @${esc(t.other.handle)}` : ` #${id}`}</a>`;
}
const openTradeWith = id => S.trades.find(t => t.status === 'open' && t.other.id === id);
const inTrade = e => e.copies.filter(x => x.trade).length;  // cópias desta carta na sua negociação com o dono do perfil
async function tradeAdd(body, handle) {  // põe a carta na negociação; com o perfil privado, pede antes para compartilhar
  try { await api('/api/trades/items', json(body)); return true; }
  catch (err) {
    if (!err.detail?.share) throw err;
    if (!await ask(`Compartilhar a sua conta com @${handle}?`, { ok: 'Compartilhar', text: [
      `Para negociar, @${handle} precisa ver a sua coleção e poder pedir cartas suas em troca.`,
      'A conta fica compartilhada só para ver: a coleção, os selados, as pipelines e as estatísticas. Para parar de compartilhar, use o menu da sua foto.'] })) return false;
    await api('/api/trades/items', json({ ...body, share: true }));
    try { S.me.my_shares = (await api('/api/shares')).mine; } catch {}  // o menu da foto já mostra o compartilhamento
    return true;
  }
}
// põe uma cópia na negociação com o dono do perfil (com `copyId`, aquele exemplar); sem entrar, leva para a entrada
async function addInterest(e, copyId = null) {
  if (!S.me?.user) { store.set('return', `/@${PROFILE}${location.hash}`); location.href = '/'; return false; }  // entra e volta para o perfil
  if (!await tradeAdd({ owner: S.viewAs.id, card: e.card, foil: e.foil, lang: e.lang, ...(copyId ? { copy_id: copyId } : {}) }, S.viewAs.handle)) return false;
  await refresh(true);
  return true;
}
const freeOf = e => e.copies.filter(x => !x.locked && !x.trade);  // os exemplares que o dono não reservou e que não estão na sua negociação
// o botão do card na listagem do perfil de outra pessoa: com um exemplar livre, põe ele na negociação; com mais de um, a
// pessoa escolhe qual no detalhe (o estado e as fotos mudam de um para outro)
function tileInterest(e, size = '') {
  const n = inTrade(e), t = S.viewAs && openTradeWith(S.viewAs.id), free = freeOf(e);
  if (!n && !free.length) return `<span class="tileint locked ${size}" title="O dono guarda esta carta numa lista">${LOCK} Reservada</span>`;
  if (n && t) return `<a class="btn ghost ${size} tileint on" href="${tradeHref(t.id)}" title="Ver a negociação">✓ Na negociação${e.qty > 1 ? ` (${n}/${e.qty})` : ''}</a>`;
  if (free.length > 1) return `<button class="btn ghost ${size} tileint" data-choose-entry="${entries.indexOf(e)}" title="${free.length} exemplares: escolha qual">Escolher exemplar</button>`;
  return `<button class="btn ghost ${size} tileint" data-interest-entry="${entries.indexOf(e)}">Tenho interesse</button>`;
}
// na referência, no perfil de outra pessoa: o interesse é por exemplar, então a referência só leva a eles
function refInterest(xs) {
  if (!xs.length) return '';
  const free = xs.filter(x => !x.locked && !x.trade), t = S.viewAs && openTradeWith(S.viewAs.id), who = esc(S.viewAs.handle);
  if (!free.length) return xs.some(x => x.trade) && t
    ? `<p class="muted small tradehint">${xs.length === 1 ? 'O exemplar está' : 'Os exemplares livres estão'} na sua <a href="${tradeHref(t.id)}" onclick="document.getElementById('dlg').close()">negociação com @${who}</a>.</p>`
    : `<p class="muted small tradehint">@${who} guarda ${xs.length === 1 ? 'o exemplar' : 'os exemplares'} desta carta em listas: não entram em negociação.</p>`;
  return `<p class="muted small tradehint">Para negociar, escolha o exemplar: cada um tem o estado e as fotos dele.
    <button type="button" class="linkbtn" data-copy-go="${xs.indexOf(free[0]) + 1}">${free.length === 1 ? 'Ver o exemplar livre' : `Ver os ${free.length} livres`}</button></p>`;
}
const TRADE_STATUS = { open: ['running', 'Aberta'], done: ['done', 'Concluída'], refused: ['failed', 'Encerrada'] };
const tradeChip = t => `<span class="status ${TRADE_STATUS[t.status][0]}">${TRADE_STATUS[t.status][1]}</span>`;
function tradeState(t) {  // de quem é a vez, ou como terminou
  const who = `@${esc(t.other.handle)}`;
  if (t.status === 'done') return `Troca feita em ${dt(t.closed_at)}: as cartas já estão na coleção de cada um.`;
  if (t.status === 'refused') return `Encerrada por ${t.closed_by_me ? 'você' : who} em ${dt(t.closed_at)}, sem troca.`;
  if (t.status === 'open' && !t.cover.length) return 'Ainda sem cartas: use + Pedir e + Oferecer para pôr o que cada um quer trocar.';
  if (t.waiting === 'me') return t.agreed.other ? `${who} já aceitou: falta o seu aceite.` : 'Esperando o seu aceite.';
  return `Você aceitou. Esperando ${who} aceitar.`;
}
const waitingMe = () => S.trades.filter(t => t.status === 'open' && t.waiting === 'me').length;
function renderTradeBadge() {
  const n = waitingMe();
  $('#trade-badge').hidden = !n;
  $('#trade-badge').textContent = n || '';
  $('#dock-trade-badge').hidden = !n;
  const box = $('#viewbanner .vbtrade');
  if (!box) return;
  const t = S.viewAs && openTradeWith(S.viewAs.id);
  patch(box, t ? `<a class="linkbtn" href="${tradeHref(t.id)}">Negociação aberta: ${t.receive.n} ${t.receive.n === 1 ? 'item' : 'itens'} →</a>` : '');
}
function tradeLine(t) {  // a situação numa linha curta (o detalhe tem a frase inteira)
  const who = `@${esc(t.other.handle)}`;
  if (t.status === 'done') return 'Troca feita';
  if (t.status === 'refused') return `Encerrada por ${t.closed_by_me ? 'você' : who}, sem troca`;
  if (t.status === 'open' && !t.cover.length) return 'Sem cartas ainda';
  if (t.waiting === 'me') return t.agreed.other ? `${who} já aceitou: falta o seu aceite` : 'Falta o seu aceite';
  return `Você aceitou: esperando ${who}`;
}
function tradeFan(t) {  // os três itens que mais valem, dos dois lados, em leque (como as pipelines)
  const imgs = (t.cover || []).map(x => x.card ? (t.card_info?.[x.card] ? img(t.card_info[x.card], false, x.lang) : '')
    : x.image ? sealedImg(x.image, false, 'pack') : '').filter(Boolean);
  return imgs.length ? `<span class="runfan n${imgs.length}">${imgs.reverse().join('')}</span>` : '<span class="runfan blank"></span>';
}
function tradeRow(t) {
  return `<li><a class="runrow traderow" href="#/negociacoes/${t.id}">
    ${avatar(t.other, 'row')}
    <span class="rinfo">
      <span class="rtitle"><b>${esc(t.other.name || '@' + t.other.handle)}</b></span>
      <small><span>@${esc(t.other.handle)}</span> · <span>${dtShort(t.closed_at || t.updated_at)}</span></small>
      <small><span>recebe ${t.receive.n} (${money(t.receive.usd)})</span> · <span>entrega ${t.give.n} (${money(t.give.usd)})</span></small>
      <small class="tline">${tradeLine(t)}</small>
    </span>
    ${tradeFan(t)}
  </a></li>`;
}
let tradeTab = store.get('tradetab', 'abertas');  // Abertas | Encerradas
function renderTrades() {
  const list = S.trades;
  // os cards de explicação da tela (docs/design.md, "Card de explicação"): o que ela guarda e como começar uma negociação
  const tips = tipGroup(
    tipCard('negociacoes', 'Como funciona', 'Aqui ficam as trocas entre você e outros colecionadores.',
      'Quando ambos aceitam a troca, ela se encerra e as cartas passam a fazer parte das coleções dos novos donos.'),
    tipCard('negociacoes-como', 'Como começar',
      'Use <a href="#" data-trade-new>Nova&nbsp;negociação</a>, no botão logo abaixo, para abrir uma negociação pelo @ da pessoa, ainda sem cartas.',
      'Ou abra o perfil de outro colecionador (cardline.com.br/@nome) e toque em “Tenho interesse” numa carta: as cartas que um pede ao outro caem na mesma negociação.'));
  const bar = '<div class="toolbar addbar"><button class="btn ghost" id="trade-new">+ Nova negociação</button></div>';
  // as abertas e as encerradas, como os tipos em Pipelines; dentro de cada uma, grupos pela situação, como as caixas do
  // Mail: nas abertas, o que pede você primeiro, depois o que espera a outra pessoa; nas encerradas, as trocas feitas e as sem troca
  const opens = list.filter(t => t.status === 'open'), closed = list.filter(t => t.status !== 'open');
  const groups = (tradeTab === 'abertas'
    ? [['Sua vez', opens.filter(t => t.waiting === 'me')], ['Esperando', opens.filter(t => t.waiting !== 'me')]]
    : [['Trocas feitas', closed.filter(t => t.status === 'done')], ['Sem troca', closed.filter(t => t.status !== 'done')]]).filter(([, xs]) => xs.length);
  const tabs = [['abertas', 'Abertas', opens.length], ['encerradas', 'Encerradas', closed.length]];
  const head = `<div class="toolbar"><h2>Negociações</h2>
    <div class="seg" role="group" aria-label="Situação das negociações">${tabs.map(([k, label, n]) =>
      `<button data-tradetab="${k}" aria-pressed="${tradeTab === k}">${label}${n ? ` (${n})` : ''}</button>`).join('')}</div></div>`;
  patch($('#view-trades'), `${head}${tips}${bar}
    ${groups.length ? `<div class="listgroups">${groups.map(([title, xs]) => `<section class="panel tradegroup"><div class="blockhead"><h3>${title}</h3><span class="kindchip">${xs.length}</span></div>
        <ul class="slist runlist">${xs.map(tradeRow).join('')}</ul></section>`).join('')}</div>`
      : `<p class="empty">Nenhuma negociação ${tradeTab === 'abertas' ? 'aberta' : 'encerrada'} ainda.</p>`}`);
}
// a busca de @ da nova negociação: sugestões enquanto digita (a partir de duas letras), cada uma com a foto, o nome, o
// endereço e quanto a pessoa tem; cada resultado chama onPick(pessoa). Só vêm perfis abertos ou compartilhados com você
function personSearch(box, onPick) {
  box.innerHTML = `<input type="search" class="personq" placeholder="@ da pessoa (ex.: @ana)" aria-label="Buscar pelo @" autocomplete="off" autocapitalize="off" spellcheck="false">
    <ul class="pickcards pickpeople" aria-live="polite"></ul>`;
  const input = box.querySelector('input'), list = box.querySelector('ul');
  let found = [], seq = 0, wait = null;
  const search = async () => {
    const q = input.value.trim().replace(/^@/, ''), mine = ++seq;
    if (q.length < 2) { found = []; list.innerHTML = ''; return; }
    try { found = await api(`/api/people?q=${encodeURIComponent(q)}`); } catch (e) { list.innerHTML = `<li class="muted">${esc(e.message)}</li>`; return; }
    if (mine !== seq) return;  // chegou a resposta de uma busca mais antiga
    list.innerHTML = found.length ? found.map((p, i) => `<li><button type="button" data-pick="${i}">${avatar(p, 'row')}
      <span class="pickinfo"><b>${esc(p.name || '@' + p.handle)}</b><span class="muted small">@${esc(p.handle)} · ${nint(p.cards)} ${p.cards === 1 ? 'carta' : 'cartas'} · ${nint(p.sealed)} ${p.sealed === 1 ? 'selado' : 'selados'}</span></span></button></li>`).join('')
      : '<li class="muted">Ninguém encontrado. Só aparecem perfis abertos ou compartilhados com você.</li>';
  };
  input.oninput = () => { clearTimeout(wait); wait = setTimeout(search, 250); };
  input.onkeydown = ev => { if (ev.key === 'Enter') { ev.preventDefault(); clearTimeout(wait); search().then(() => { if (found.length) onPick(found[0]); }); } };
  list.onclick = ev => { const b = ev.target.closest('[data-pick]'); if (b) onPick(found[+b.dataset.pick]); };
  input.focus();
}
// o diálogo "Nova negociação": escolhe a pessoa pelo @ e abre a negociação, ainda sem cartas
function tradeNew() {
  $('#dlgbody').innerHTML = `<form class="editcard" id="trade-form">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>Nova negociação</h2>
      <div id="trade-search"></div>
      <div id="trade-chosen" class="pickedperson" hidden></div>
      <p class="muted small" id="trade-note">Digite o @ da pessoa. Só aparecem perfis abertos ou compartilhados com você. A negociação começa sem cartas: depois, cada um pede e oferece o que quiser.</p>
      <p class="error" id="trade-open-error" hidden></p>
      <div class="actions"><button class="btn" id="trade-open" disabled>Abrir negociação</button></div>
    </form>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  let chosen = null;
  const pick = p => {
    chosen = p;
    $('#trade-search').hidden = $('#trade-note').hidden = true;
    $('#trade-chosen').hidden = false;
    $('#trade-chosen').innerHTML = `${avatar(p, 'row')}<span class="pickinfo"><b>${esc(p.name || '@' + p.handle)}</b><span class="muted small">@${esc(p.handle)}</span></span>
      <button class="linkbtn" type="button" id="trade-other">Escolher outra</button>`;
    $('#trade-open').disabled = false;
    $('#trade-other').onclick = () => {
      chosen = null; $('#trade-open').disabled = true; $('#trade-open-error').hidden = true;
      $('#trade-search').hidden = $('#trade-note').hidden = false; $('#trade-chosen').hidden = true; $('#trade-search input').focus();
    };
  };
  personSearch($('#trade-search'), pick);
  $('#trade-form').onsubmit = async ev => {
    ev.preventDefault();
    if (!chosen) return;
    $('#trade-open').disabled = true;
    try {
      const r = await api('/api/trades', json({ handle: chosen.handle }));
      $('#dlg').close();
      location.hash = `#/negociacoes/${r.trade}`;
    } catch (e) { $('#trade-open-error').textContent = e.message; $('#trade-open-error').hidden = false; $('#trade-open').disabled = false; }
  };
}
$('#view-trades').addEventListener('click', ev => {  // o botão e o link do card abrem o mesmo diálogo
  if (ev.target.closest('#trade-new, [data-trade-new]')) { ev.preventDefault(); tradeNew(); return; }
  const b = ev.target.closest('[data-tradetab]');
  if (!b) return;
  tradeTab = b.dataset.tradetab;
  store.set('tradetab', tradeTab);
  renderTrades();
  syncUrl();
});
function tradeItem(t, i) {
  const c = i.card && t.card_info[i.card], mine = i.owner !== t.other.id, who = `@${esc(t.other.handle)}`;
  const origin = i.added_by === i.owner ? (mine ? 'oferta sua' : `oferta de ${who}`) : (mine ? `interesse de ${who}` : 'interesse seu');
  const state = !i.available && t.status === 'open' ? `<span class="warn">${i.name ? `Sem unidade fechada ${mine ? 'na sua coleção' : `na coleção de ${who}`}` : mine ? 'Saiu da sua coleção' : `Saiu da coleção de ${who}`}</span>`
    : i.refused ? `<span class="warn">${mine ? 'Você não negocia esta' : `${who} não negocia esta`}</span>` : '';
  const open = t.status === 'open';
  const acts = open ? [
    i.added_by !== t.other.id ? `<button class="linkbtn" data-trade-del="${i.id}">Tirar</button>` : '',
    mine && i.available ? `<button class="linkbtn${i.refused ? '' : ' danger'}" data-trade-refuse="${i.id}" data-refused="${!i.refused}">${i.refused ? 'Negociar de novo' : 'Não negocio'}</button>` : '',
  ].join('') : '';
  if (i.name) return `<li class="tradeitem${i.refused || (!i.available && open) ? ' out' : ''}">
    ${sealedImg(i.image, false, 'sealedthumb')}
    <div class="info"><div><b>${esc(i.name)}</b> <span class="chip">selado</span></div>
      <div class="muted small">${esc(setTitle(i.set))}</div>
      <div class="line"><span class="origin">${origin}</span>${state}</div>
      ${acts ? `<div class="copyactions">${acts}</div>` : ''}</div>
    <span class="price num">${money(i.price)}</span></li>`;
  const cov = copyCover(i), n = copyShots(i).length;
  const photo = cov ? `<button type="button" class="copythumb tradephoto" data-trade-open="${i.id}" aria-label="Ver ${mine ? 'a sua cópia' : `a cópia de ${who}`}${n > 1 ? `, com ${n} fotos e clipes` : ''}"><img src="${esc(cov.poster || cov.url)}" alt="" loading="lazy" draggable="false">${n > 1 ? `<span class="mediabadge">${n}</span>` : cov.kind === 'clip' ? `<span class="mediabadge">${PLAY}</span>` : ''}</button>` : '';
  return `<li class="tradeitem${cov ? ' hasphoto' : ''}${i.refused || (!i.available && open) ? ' out' : ''}"${c ? ` data-trade-open="${i.id}" data-front="1"` : ''}>
    ${c ? `<button type="button" class="tradeart" data-trade-open="${i.id}" data-front="0" aria-label="Ver ${esc(cardName(c, i.lang))}: a carta e o exemplar">${img(c, false, i.lang)}</button>` : ''}${photo}
    <div class="info"><div><b>${esc(c ? cardName(c, i.lang) : i.card)}</b>${i.lang === 'pt' ? ` ${LANG_PT}` : ''}${i.foil ? ` <span class="foilpill">${foilTag(c?.game)}</span>` : ''}${i.condition ? ` ${condPill(i.condition)}` : ''}</div>
      <div class="muted small">${c ? `${esc(c.version ? c.version + ' · ' : '')}${esc(shortCode(c.set))}/${esc(c.number)}` : ''}</div>
      <div class="line"><span class="origin">${origin}</span>${state}</div>
      ${acts ? `<div class="copyactions">${acts}</div>` : ''}</div>
    <span class="price num">${money(i.price)}</span></li>`;
}
function tradeProfile(t, who) {  // o link da coleção da outra pessoa, para consultar as cartas antes de pedir
  const link = t.other.visible
    ? `<a class="btn ghost small" href="/@${esc(t.other.handle)}#/colecao">Ver a coleção de ${who} ↗</a>`
    : `<span class="muted small">${who} não compartilhou a coleção com você: dá para negociar o que já está aqui.</span>`;
  const mine = t.other.sees_me || t.status !== 'open' ? ''
    : `<span class="muted small">${who} não vê mais a sua coleção. A próxima carta que você puser pede para compartilhar de novo.</span>`;
  return `<div class="tradeprofile">${link}${mine}</div>`;
}
function renderTrade() {
  const t = S.trade;
  if (!t || t.id !== S.tradeId) { patch($('#view-trade'), '<p class="empty">Carregando…</p>'); return; }
  const who = `@${esc(t.other.handle)}`, open = t.status === 'open';
  const give = t.items.filter(i => i.owner !== t.other.id), get = t.items.filter(i => i.owner === t.other.id);
  const diff = t.receive.usd - t.give.usd;
  const step = (cls, label, msg) => `<li class="${cls}"><span class="ico">${STEP_ICON[cls] || ''}</span><div><div class="label">${label}</div>${msg ? `<div class="msg">${msg}</div>` : ''}</div></li>`;
  const steps = [
    step(t.items.length ? 'done' : 'pending', 'Itens na negociação', `${get.length} de ${who} · ${give.length} suas`),
    step(t.agreed.me || t.status === 'done' ? 'done' : open ? 'running' : 'pending', 'O seu aceite', ''),
    step(t.agreed.other || t.status === 'done' ? 'done' : open ? 'running' : 'pending', `O aceite de ${who}`, ''),
    step(t.status === 'done' ? 'done' : t.status === 'refused' ? 'failed' : 'pending', t.status === 'refused' ? 'Encerrada sem troca' : 'As cartas mudam de coleção', ''),
  ];
  const section = (title, sub, list, usd, add) => `<section class="panel tradeside"><div class="blockhead"><h3>${title}</h3><span class="kindchip">${list.length}</span><span class="muted small">${sub}</span><span class="sum num">${money(usd)}</span>${add}</div>
    ${list.length ? `<ul class="tradeitems">${list.map(i => tradeItem(t, i)).join('')}</ul>` : '<p class="muted small">Nada ainda.</p>'}</section>`;
  patch($('#view-trade'), `
    <div class="runtitle">${crumbs([['#/negociacoes', 'Negociações']], esc(t.other.name || who))}</div>
    <div class="tradewho">${avatar(t.other, 'small')}<span>${who}</span>${tradeChip(t)}</div>
    ${tradeProfile(t, who)}
    <div class="stats tradestats">
      ${statCard('Você recebe', money(t.receive.usd), `${t.receive.n} ${t.receive.n === 1 ? 'item' : 'itens'}`)}
      ${statCard('Você entrega', money(t.give.usd), `${t.give.n} ${t.give.n === 1 ? 'item' : 'itens'}`)}
      ${statCard('Diferença', `<span class="${cls(diff)}">${money(diff, true)}</span>`, 'o que recebe − o que entrega')}
    </div>
    <div class="tradecols">
      ${section('Você recebe', `da coleção de ${who}`, get, t.receive.usd, open ? `<button class="btn ghost small" data-trade-pick="other">+ Pedir</button>` : '')}
      ${section('Você entrega', 'da sua coleção', give, t.give.usd, open ? `<button class="btn ghost small" data-trade-pick="mine">+ Oferecer</button>` : '')}
    </div>
    <section class="panel tradeagree">
      <ol class="steps">${steps.join('')}</ol>
      <p class="tradestate">${tradeState(t)}</p>
      ${open ? `<div class="actions"><button class="btn danger" data-trade-end>Encerrar negociação</button>
        <button class="btn" data-trade-agree ${t.agreed.me ? 'disabled' : ''}>${t.agreed.me ? 'Você aceitou' : 'Aceitar a troca'}</button></div>
      <p class="muted small">Os valores são o preço de mercado de hoje. A troca só sai quando os dois aceitam, e qualquer mudança nas cartas pede o aceite de novo. Com os dois aceites,
        as cartas mudam de coleção no cardline; a entrega das cartas é entre vocês.</p>` : ''}
      <p class="error" id="trade-error" hidden></p>
    </section>`);
}
$('#view-trade').addEventListener('click', async ev => {
  const b = ev.target.closest('[data-trade-del], [data-trade-refuse], [data-trade-agree], [data-trade-end], [data-trade-pick]');
  const t = S.trade;
  // tocar na carta abre o detalhe: a imagem oficial na referência; a foto e o resto da linha, no exemplar
  const card = !b && !ev.target.closest('a') && ev.target.closest('[data-trade-open]');
  if (card && t) {
    const i = t.items.find(x => String(x.id) === card.dataset.tradeOpen);
    if (i) openTradeCard(t, i, +(card.dataset.front ?? 1));
    return;
  }
  if (!b || !t) return;
  if (b.dataset.tradePick) { pickTradeCards(t, b.dataset.tradePick === 'mine'); return; }
  try {
    if (b.dataset.tradeDel) await api(`/api/trades/${t.id}/items/${b.dataset.tradeDel}`, { method: 'DELETE' });
    if (b.dataset.tradeRefuse) await api(`/api/trades/${t.id}/items/${b.dataset.tradeRefuse}`, json({ refused: b.dataset.refused === 'true' }, 'PATCH'));
    if (b.dataset.tradeAgree !== undefined) await api(`/api/trades/${t.id}/agree`, json({ version: t.version }));
    if (b.dataset.tradeEnd !== undefined) {
      if (!await ask(`Encerrar a negociação com @${t.other.handle}?`, { ok: 'Encerrar', danger: true,
        text: 'Nenhuma carta muda de coleção, e um novo interesse abre outra negociação.' })) return;
      await api(`/api/trades/${t.id}/refuse`, { method: 'POST' });
    }
    await refresh(true);
  } catch (e) {
    await refresh();
    $('#trade-error').textContent = e.message; $('#trade-error').hidden = false;
  }
});
async function pickTradeCards(t, mine) {  // escolher cartas e selados de uma coleção (a sua ou a do outro) para a negociação
  const owner = mine ? S.me.user.id : t.other.id, who = `@${esc(t.other.handle)}`;
  $('#dlgbody').innerHTML = `<div class="editcard">
      <button class="iconbtn close" type="button" data-close aria-label="Fechar">✕</button>
      <h2>${mine ? 'Oferecer da sua coleção' : `Pedir da coleção de ${who}`}</h2>
      <input type="search" class="cardq" id="pick-q" placeholder="Buscar nome ou número" aria-label="Buscar na coleção">
      <ul class="pickcards" id="pick-list"><li class="muted">Carregando a coleção…</li></ul>
      <p class="error" id="pick-error" hidden></p>
    </div>`;
  $('#dlg').className = 'dlg narrow';
  if (!$('#dlg').open) $('#dlg').showModal();
  let col, lots;
  const opened = new Set();  // as cartas com mais de um exemplar livre, abertas para escolher qual
  // os exemplares que ainda podem entrar: fora das listas do dono e fora desta negociação
  const freeIn = o => o.copies.filter(x => !(x.lists?.length || x.locked) && x.trade !== t.id);
  const load = async () => {
    const opts = mine ? {} : { headers: { 'X-Cardline-Owner': String(owner) } };
    [col, lots] = await Promise.all([api('/api/collection', opts), api('/api/sealed', opts).then(d => d.items).catch(() => [])]);
  };
  const draw = () => {
    const q = norm($('#pick-q').value.trim());
    const sealedRows = lots.map((x, i) => ({ x, i, here: x.trade === t.id ? x.in_trade : 0 }))
      .filter(r => !q || norm(`${r.x.name} ${setTitle(r.x.set_code)}`).includes(q));
    const sealedHtml = sealedRows.length ? `<li class="pickhead">Selados</li>${sealedRows.map(({ x, i, here }) => `<li><button type="button" data-add-sealed="${i}" ${here >= x.qty ? 'disabled' : ''}>
      ${sealedImg(x.image, false, 'sealedthumb')}
      <span class="pickinfo"><b>${esc(x.name)}</b><span class="muted small">${esc(setTitle(x.set_code))} · ${money(x.usd)} · ${here ? `${here} de ${x.qty} na negociação` : `${x.qty} ${x.qty === 1 ? 'fechado' : 'fechados'}`}</span></span></button></li>`).join('')}
      <li class="pickhead">Cartas</li>` : '';
    const rows = col.owned.map((o, i) => ({ o, i, c: col.cards[o.card], here: o.copies.filter(x => x.trade === t.id).length,
      locked: o.copies.filter(x => (x.lists?.length || x.locked) && x.trade !== t.id).length }))
      .filter(r => !q || norm(`${r.c.name} ${r.c.name_pt || ''} ${r.c.version || ''} ${shortCode(r.c.set)}/${r.c.number}`).includes(q))
      .sort((a, b) => (b.o.price ?? -1) - (a.o.price ?? -1)).slice(0, 80);
    // com mais de um exemplar livre, a linha abre os exemplares (o estado e as fotos de cada um) para escolher qual
    const sub = (o, i) => freeIn(o).map(x => { const cov = copyCover(x), run = copyRun(x);
      return `<li class="picksub"><button type="button" data-add-copy="${i}:${x.id}">
        <span class="copythumb${cov ? '' : ' nomedia'}">${cov ? `<img src="${esc(cov.poster || cov.url)}" alt="" loading="lazy">` : CAMERA}</span>
        <span class="pickinfo"><b>${x.condition ? `${condPill(x.condition)} ${esc(condOf(x.condition)?.label || '')}` : 'Estado não informado'}</b>
          <span class="muted small">${x.run ? `${run?.kind === 'cadastro' ? 'Cadastro' : 'Abertura'} #${x.run}` : x.received ? 'Recebido numa troca' : 'Posto à mão'}
            · ${copyShots(x).length ? `${copyShots(x).length} ${copyShots(x).length === 1 ? 'foto' : 'fotos e clipes'}` : 'sem mídia'} · ${money(o.price == null ? null : o.price * condFactor(x.condition))}</span></span></button></li>`; }).join('');
    $('#pick-list').innerHTML = sealedHtml + (rows.length ? rows.map(({ o, i, c, here, locked }) => { const many = freeIn(o).length > 1;
      return `<li><button type="button" data-add="${i}" ${here >= o.qty - locked ? 'disabled' : ''}${many ? ` aria-expanded="${opened.has(i)}"` : ''}>${img(c, false, o.lang)}
      <span class="pickinfo"><b>${esc(cardName(c, o.lang))}${o.foil ? ` <span class="foilpill">${foilTag(c.game)}</span>` : ''}</b>
        <span class="muted small">${esc(G(c.game).short)} · ${esc(shortCode(c.set))}/${esc(c.number)} · ${money(o.price)} · ${here ? `${here} de ${o.qty} na negociação` : `${o.qty} na coleção`}${locked ? ` · ${locked === o.qty ? (o.qty === 1 ? 'reservada' : 'reservadas') : `${locked} ${locked === 1 ? 'reservada' : 'reservadas'}`} numa lista` : ''}${many ? ` · ${opened.has(i) ? 'escolha o exemplar' : `${freeIn(o).length} exemplares: toque para escolher`}` : ''}</span></span></button></li>${many && opened.has(i) ? sub(o, i) : ''}`; }).join('')
      : `<li class="muted">${col.owned.length ? 'Nenhuma carta com essa busca.' : 'A coleção está vazia.'}</li>`);
  };
  try { await load(); draw(); }
  catch (e) {
    $('#pick-list').innerHTML = `<li class="muted">${esc(e.message)} Enquanto isso, ${who} pode oferecer cartas nesta negociação.</li>`;
    return;
  }
  $('#pick-q').oninput = draw;
  $('#pick-list').onclick = async ev => {
    const b = ev.target.closest('[data-add], [data-add-sealed], [data-add-copy]');
    if (!b) return;
    if (b.dataset.add !== undefined && freeIn(col.owned[+b.dataset.add]).length > 1) {  // abre (ou fecha) os exemplares
      const i = +b.dataset.add;
      if (!opened.delete(i)) opened.add(i);
      draw();
      return;
    }
    const [ci, copyId] = b.dataset.addCopy ? b.dataset.addCopy.split(':').map(Number) : [+b.dataset.add, freeIn(col.owned[+b.dataset.add] || { copies: [] })[0]?.id];
    const o = (b.dataset.add !== undefined || b.dataset.addCopy) && col.owned[ci];
    const body = o ? { owner, card: o.card, foil: o.foil, lang: o.lang, partner: t.other.id, ...(copyId ? { copy_id: copyId } : {}) }
      : { owner, sealed: lots[+b.dataset.addSealed].id, partner: t.other.id };
    b.disabled = true;
    try {
      if (!await tradeAdd(body, t.other.handle)) { b.disabled = false; return; }
      await load(); draw();
      refresh(true);
    } catch (e) { $('#pick-error').textContent = e.message; $('#pick-error').hidden = false; b.disabled = false; }
  };
  $('#pick-q').focus();
}

// ---- rotas, carga e polling ----
// O endereço acompanha a navegação, para mandar o link de onde você está: a tela no caminho e o resto em parâmetros
// (cardline.com.br/@nome#/colecao/lacrados?jogo=pokemon). Com parâmetros, o endereço manda: abrir o link mostra a
// mesma coisa para qualquer pessoa. Sem eles (as abas, os links internos), a tela abre como você deixou.
const GAME_VIEWS = ['colecao', 'resumo', 'pipelines', 'nova', 'sets'];  // as telas que seguem o jogo escolhido
const SORTS = new Set(['value', 'value-asc', 'name', 'number', 'recent', 'qty']);
let openEntry = null, openCopy = null, wantCard = null, redrawPane = null, openFrom = null;
const listsWait = { copy: null, changes: new Map(), timer: null, busy: false };  // as trocas de lista do exemplar esperando o envio
let flushListsNow = null;  // a carta aberta no detalhe, o exemplar da frente; a que o endereço pede para abrir
function hashQuery() { const i = location.hash.indexOf('?'); return i < 0 ? null : new URLSearchParams(location.hash.slice(i + 1)); }
function applyUrl() {
  const view = currentView(), path = (location.hash || '').split('?')[0], p = hashQuery();
  if (view === 'colecao' && path === '#/colecao/lacrados') colTab = 'lacrados';
  if (view === 'colecao' && path.startsWith('#/colecao/listas')) colTab = 'listas';
  if (view === 'resumo') {  // #/inicio sozinho (o link da aba) fica na aba de antes; os outros dizem qual
    if (path === '#/inicio/rankings') homeTab = 'rankings';
    if (['#/inicio/numeros', '#/estatisticas', '#/resumo'].includes(path)) homeTab = 'numeros';
    if (path === '#/inicio/feed') homeTab = 'feed';
    if (path === '#/inicio/bichinho') { homeTab = 'bichinho'; PET.wantFight = +p?.get('luta') || null; }  // o aviso de uma luta abre a reprise
  }
  if (!p) return;
  const game = p.get('jogo');
  if (game && GAMES[game] && game !== S.game) setGame(game, true);
  if (view === 'colecao') {
    if (path === '#/colecao') colTab = 'cartas';
    if (!path.startsWith('#/colecao/listas')) F = { ...defaults, view: F.view, q: p.get('busca') || '', set: p.get('set') || '', rarity: p.get('raridade') || '',
          foil: ['foil', 'normal'].includes(p.get('acabamento')) ? p.get('acabamento') : 'all', lang: ['en', 'pt'].includes(p.get('lingua')) ? p.get('lingua') : '', min: p.get('min') || '',
          sort: SORTS.has(p.get('ordem')) ? p.get('ordem') : defaults.sort, inks: (p.get('cores') || '').split(',').filter(Boolean),
          lists: (p.get('lista') || '').split(',').filter(x => /^\d+$/.test(x)).map(Number) };
    const card = p.get('carta');
    wantCard = card ? { card, foil: p.get('foil') === '1', lang: p.get('idioma') || null, copy: +p.get('exemplar') || null } : null;
    if (!card && openEntry && $('#dlg').open) $('#dlg').close();
  }
  if (view === 'pipelines') runKind = ['abertura', 'cadastro', 'lacrados', 'deck', 'atualizacao'].includes(p.get('tipo')) ? p.get('tipo') : 'todas';
  if (view === 'trades') tradeTab = p.get('situacao') === 'encerradas' ? 'encerradas' : 'abertas';
  if (view === 'resumo') statTab = STAT_TABS.includes(p.get('tipo')) ? p.get('tipo') : 'colecao';
  if (view === 'nova') {  // "+ Adicionar carta" manda para a nova pipeline já no cadastro
    newKindValue = ['cadastro', 'lacrados', 'deck'].includes(p.get('tipo')) ? p.get('tipo') : 'abertura';
    if (newKindValue === 'deck') {  // o Exportar da lista: já com ela e o formato marcados
      if (/^\d+$/.test(p.get('lista') || '')) EXP.list = +p.get('lista');
      if (EXP_OUT[p.get('formato')]) EXP.output = p.get('formato');
    }
    markNewKind();
  }
}
function syncUrl() {  // escreve no endereço o que está na tela, sem criar um passo a mais no "voltar"
  if (!S.meta || S.loggedOut) return;
  const view = currentView(), p = new URLSearchParams();
  let path = (location.hash || '#/colecao').split('?')[0];
  if (view === 'colecao') path = colTab === 'lacrados' ? '#/colecao/lacrados' : colTab === 'listas' ? `#/colecao/listas${S.storageId ? `/lugar/${S.storageId}` : S.listId ? `/${S.listId}${S.listAdd ? '/adicionar' : ''}` : ''}` : '#/colecao';
  if (view === 'resumo') path = homeTab === 'feed' ? '#/inicio' : `#/inicio/${homeTab}`;
  if (GAME_VIEWS.includes(view)) p.set('jogo', S.game);
  if (view === 'colecao' && colTab === 'cartas') {
    if (F.q) p.set('busca', F.q);
    if (F.set) p.set('set', F.set);
    if (F.rarity) p.set('raridade', F.rarity);
    if (F.foil !== 'all') p.set('acabamento', F.foil);
    if (F.lang) p.set('lingua', F.lang);
    if (F.min !== '') p.set('min', F.min);
    if (F.sort !== defaults.sort) p.set('ordem', F.sort);
    if (F.inks.length) p.set('cores', F.inks.join(','));
    if (F.lists.length) p.set('lista', F.lists.join(','));
  }
  if (view === 'colecao' && openEntry) {
    p.set('carta', openEntry.card);
    if (openEntry.foil) p.set('foil', '1');
    if (openEntry.lang) p.set('idioma', openEntry.lang);
    if (openCopy) p.set('exemplar', openCopy.id);
  }
  if (view === 'pipelines' && runKind !== 'todas') p.set('tipo', runKind);
  if (view === 'trades' && tradeTab === 'encerradas') p.set('situacao', 'encerradas');
  if (view === 'resumo' && homeTab === 'numeros' && statTab !== 'colecao') p.set('tipo', statTab);
  if (view === 'nova' && newKind() !== 'abertura') p.set('tipo', newKind());
  if (view === 'nova' && newKind() === 'deck') { if (EXP.list) p.set('lista', EXP.list); if (EXP.output !== 'image') p.set('formato', EXP.output); }
  const q = p.toString(), hash = path + (q ? `?${q}` : '');
  if (hash !== location.hash) history.replaceState(null, '', location.pathname + location.search + hash);
}
function openWantedCard() {  // o link de uma carta: abre o detalhe dela quando a coleção chega
  if (!wantCard || currentView() !== 'colecao' || !S.col) return;
  const e = entries.find(x => x.card === wantCard.card && x.foil === wantCard.foil && (x.lang || null) === wantCard.lang)
    || entries.find(x => x.card === wantCard.card);
  const copy = wantCard.copy;
  wantCard = null;
  if (e && !(openEntry === e && $('#dlg').open)) openCard(e, copy);
}
$('#dlg').addEventListener('close', () => {
  openFrom = null;
  // um link do detalhe (a pipeline, o instante no vídeo) já trocou o endereço: arrumá-lo aqui tiraria o `?t=` dele
  if (openEntry) { openEntry = openCopy = null; if (currentView() === 'colecao') syncUrl(); }
  if (listsWait.changes.size) flushListsNow?.();  // fechar não perde as trocas que esperavam o envio
});
function currentView() {
  const h = location.hash || '#/inicio';  // a página abre no Início
  if (h.startsWith('#/inicio') || h.startsWith('#/estatisticas') || h.startsWith('#/resumo')) return 'resumo';  // os links de antes: os números
  if (/^#\/pipelines\/\d+/.test(h)) return 'run';
  if (/^#\/atualizacoes\/\d+/.test(h)) return 'job';
  if (h.startsWith('#/pipelines')) return 'pipelines';
  if (h.startsWith('#/nova')) return 'nova';
  if (h.startsWith('#/colecao')) return 'colecao';
  if (h.startsWith('#/admin/sets') || h.startsWith('#/sets')) return 'sets';  // os sets ficam no painel do administrador
  if (h.startsWith('#/admin/fila')) return 'fila';
  if (h.startsWith('#/admin')) return 'admin';
  if (/^#\/negociacoes\/\d+/.test(h)) return 'trade';
  if (h.startsWith('#/negociacoes')) return 'trades';
  return 'colecao';
}
async function route() {
  if (S.meta) applyUrl();
  const view = currentView();
  if (view === 'nova' && RO()) { location.hash = '#/pipelines'; return; }
  if (['sets', 'fila'].includes(view) && (!S.me?.admin || RO())) { location.hash = '#/colecao'; return; }  // só o administrador cuida dos sets e da fila
  if (location.hash.startsWith('#/sets')) { location.hash = '#/admin/sets'; return; }
  if (['trades', 'trade'].includes(view) && RO()) {  // as negociações ficam no seu endereço
    location.href = S.me?.user ? `/@${S.me.user.handle}${location.hash}` : '/';
    return;
  }
  for (const v of ['resumo', 'colecao', 'pipelines', 'run', 'job', 'nova', 'sets', 'admin', 'fila', 'trades', 'trade']) $('#view-' + v).hidden = v !== view;
  $('#admin-tabs').hidden = !['admin', 'fila', 'sets'].includes(view);
  $('#admin-tabs').querySelectorAll('[data-subtab]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.subtab === ({ sets: '#/admin/sets', fila: '#/admin/fila' }[view] || '#/admin'))));
  if (view === 'sets') loadSets();
  if (view === 'admin') loadAdmin();
  loadQueue();  // só busca com a fila aberta (e para de atualizar ao sair dela)
  if (['resumo', 'nova', 'run', 'pipelines'].includes(view)) loadQuota();
  if (!RO()) ytSync();
  if (view === 'resumo') loadHome();
  if (view === 'resumo' || view === 'colecao') loadSealed();
  document.querySelectorAll('nav.tabs a, .docktabs a').forEach(a => {
    const on = a.dataset.tab === view || (a.dataset.tab === 'pipelines' && ['run', 'job', 'nova'].includes(view))
      || (a.dataset.tab === 'admin' && ['sets', 'fila'].includes(view))
      || (a.dataset.tab === 'negociacoes' && ['trades', 'trade'].includes(view));
    if (on) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    const nav = a.parentElement, r = a.getBoundingClientRect(), box = nav.getBoundingClientRect();
    if (nav.classList.contains('docktabs')) return;
    if (on && (r.left < box.left || r.right > box.right)) nav.scrollLeft += r.left - box.left - 16;  // no celular as abas rolam de lado: a ativa fica à vista
  });
  const m = location.hash.match(/^#\/pipelines\/(\d+)/);
  const runId = m ? +m[1] : null;
  const at = m && hashQuery()?.get('t');
  runSeek = at && isFinite(+at) ? { run: runId, t: +at, uid: hashQuery().get('carta') } : null;
  if (runId !== S.runId) { S.runId = runId; S.run = null; editingPaid = false; if (runId) runSkeleton(); }
  const lm = location.hash.match(/^#\/colecao\/listas\/(\d+)(\/adicionar)?/);
  S.listId = lm ? +lm[1] : null; S.listAdd = !!lm?.[2];
  const sm = location.hash.match(/^#\/colecao\/listas\/lugar\/(\d+)/);
  S.storageId = sm ? +sm[1] : null;
  if (S.storageId && view === 'colecao') loadStorage(S.storageId);
  if (view === 'colecao' || view === 'run') loadLists();  // o contador da aba, a reserva no detalhe da carta e as listas da pipeline
  const tm = location.hash.match(/^#\/negociacoes\/(\d+)/);
  if ((tm ? +tm[1] : null) !== S.tradeId) { S.tradeId = tm ? +tm[1] : null; S.trade = null; }
  if (S.tradeId) {
    try { S.trade = await api(`/api/trades/${S.tradeId}`); } catch (e) { patch($('#view-trade'), `<p class="empty">${esc(e.message)}</p>`); return; }
  }
  if (view === 'trades' && S.me?.user) { try { S.trades = await api('/api/trades'); } catch {} }
  const jm = location.hash.match(/^#\/atualizacoes\/(\d+)/);
  S.jobId = jm ? +jm[1] : null;
  if (S.jobId) { try { S.job = await api(`/api/jobs/${S.jobId}`); } catch (e) { patch($('#view-job'), `<p class="empty">${esc(e.message)}</p>`); return; } }
  if (view === 'nova') prepareNew();
  if (runId) { try { S.run = withPending(await api(`/api/runs/${runId}`)); } catch (e) { patch($('#view-run'), `<p class="empty">${esc(e.message)}</p>`); return; } }
  if (S.run && S.run.id === runId && (S.run.game || 'lorcana') !== S.game) setGame(S.run.game, true);
  renderAll();
}
window.addEventListener('hashchange', route);
$('#admin-tabs').onclick = ev => { const b = ev.target.closest('[data-subtab]'); if (b) location.hash = b.dataset.subtab; };

// ---- o jogo escolhido: vale para a Coleção, as Estatísticas, as Pipelines, os Sets e a nova pipeline ----
function renderGameSwitch() {
  $('#brand-sub').textContent = G().name;
  $('#game-pick').setAttribute('aria-label', `Jogo: ${G().name}. Trocar de jogo`);
  renderBrand();
}
// o menu dos jogos: o mesmo menu dos seletores, com o ícone de cada jogo e quantas cartas a coleção tem dele
MENUS.game = () => {
  const qty = {}, theme = shownTheme();
  for (const o of S.col?.owned || []) { const g = S.col.cards[o.card].game || 'lorcana'; qty[g] = (qty[g] || 0) + o.qty; }
  return S.meta.games.map(g => ({ title: g.name, on: g.key === S.game, icon: `<img src="/brand/${g.key}-${theme}-icon.png" alt="">`,
    text: qty[g.key] ? `${qty[g.key].toLocaleString('pt-BR')} ${qty[g.key] === 1 ? 'carta' : 'cartas'}` : 'nenhuma carta ainda',
    run: () => setGame(g.key) }));
};
function setGame(key, quiet = false) {
  if (!GAMES[key] || key === S.game) return;
  S.game = key;
  if (!RO()) store.set('game', key);  // visitando o perfil de outra pessoa, o jogo escolhido lá não muda o da sua coleção
  F = { ...F, set: '', rarity: '', inks: [], list: '' };  // os filtros de um jogo não valem no outro
  S.runs = S.runsAll.filter(ofGame);
  S.history = null; S.sealed = null; S.sets = null; S.lists = null; S.myLists = null; S.storages = null; S.storage = null; S.offers = null; S.ranks = null; S.youRank = null;
  buildEntries(); setupFilters(); renderGameSwitch();
  if (quiet) return;
  if (['run', 'job'].includes(currentView())) { location.hash = '#/pipelines'; return; }
  syncUrl();  // antes de rotear: o endereço já diz o jogo novo
  route();
}

function renderAll() {
  buildEntries();
  renderCurrency(); renderStats(); renderStatTabs(); renderHome(); renderChart(); renderValueChart(); renderHomeValue(); renderSetChart(); renderSocialChart(); renderViewsChart();
  renderSealed(); renderSealedResumo(); renderColTabs();
  const view = currentView();
  if (view === 'colecao') { renderCollection(); renderLists(); }
  if (view === 'pipelines') renderRuns();
  if (view === 'run') renderRun();
  if (view === 'job') renderJob();
  if (view === 'sets') renderSets();
  if (view === 'admin') renderAdmin();
  if (view === 'fila') renderQueue();
  if (view === 'trades') renderTrades();
  if (view === 'trade') renderTrade();
  renderTradeBadge();
  syncUrl();
  openWantedCard();
}

let timer = null, prevActive = new Set();
async function refresh(collectionToo = false) {
  clearTimeout(timer);
  const gen = ++refreshGen;
  if (foreignCard) {  // o detalhe aberto com a coleção de outra pessoa: só ela (o "Tenho interesse" muda o exemplar), sem redesenhar a página
    try {
      if (collectionToo) { S.col = await api('/api/collection'); buildEntries(); }
      if (S.me?.user) S.trades = await api('/api/trades');
    } catch (e) { console.warn(e); }
    timer = setTimeout(refresh, 8000);
    return;
  }
  try {
    S.runsAll = await api('/api/runs');
    S.runs = S.runsAll.filter(ofGame);  // as pipelines do jogo escolhido
    S.jobs = RO() ? [] : await api('/api/jobs');
    if (S.jobId) S.job = await api(`/api/jobs/${S.jobId}`);
    const now = new Set(S.runsAll.filter(active).map(r => r.id));
    const finished = [...prevActive].some(id => !now.has(id));
    prevActive = now;
    if (collectionToo || finished) {
      S.col = await api('/api/collection');
      buildEntries(); setupFilters();
      if (S.lists) {  // o que você tem mudou: o progresso e a reserva também
        S.lists = await api(`/api/lists?game=${S.game}`);
        if (!RO()) S.myLists = S.lists;
      }
    }
    if (S.runId) S.run = withPending(await api(`/api/runs/${S.runId}`), gen);
    if (S.me?.user) { S.trades = await api('/api/trades'); await loadNotes(); }
    if (S.tradeId) S.trade = await api(`/api/trades/${S.tradeId}`);
    if (currentView() === 'resumo') S.history = await api(`/api/history?game=${S.game}`);
    if (currentView() === 'resumo' && homeTab === 'feed' && Date.now() - S.feedAt > 60e3 && !feedPlaying()) loadFeed();  // o feed, a cada minuto
    if (currentView() === 'resumo' && homeTab === 'bichinho' && Date.now() - PET.at > 30e3 && !PET.busy && !document.hidden) loadPet(true);  // a fome e o sono andam
    if (['resumo', 'colecao'].includes(currentView())) S.sealed = await api(`/api/sealed?game=${S.game}`);
    renderAll();
  } catch (e) { console.warn(e); }
  if (S.loggedOut) return;
  timer = setTimeout(refresh, prevActive.size || S.jobs.some(active) ? 1500 : 8000);
}

(async () => {
  if (new URLSearchParams(location.search).has('conta_excluida')) {  // acabou de excluir a conta (menu da foto)
    history.replaceState(null, '', '/');
    showNotice(`<h2 class="noticetitle">Conta excluída</h2>
      <p>A sua conta e tudo o que era dela saíram do cardline. Obrigado por ter usado.</p>
      <a class="btn" href="/">Voltar ao início</a>`);
    return;
  }
  const problem = new URLSearchParams(location.search).get('login_erro');  // a volta do Google com erro
  if (problem) { login.error = problem; history.replaceState(null, '', location.pathname + location.hash); }
  let who;
  try { who = await api('/api/auth/me'); } catch (e) { login.error = e.message; showLogin(); return; }
  if (who.user) {
    const back = store.get('return', null);  // entrou vindo do perfil de outra pessoa: volta para ele
    if (back) {
      store.set('return', null);
      if (back.split('#')[0] !== location.pathname) { location.replace(back); return; }
      history.replaceState(null, '', back);  // o mesmo perfil: só o resto do endereço (a tela, o jogo, a carta)
    }
    // a página de quem entrou é o endereço dele (cardline.com.br/@nome); a raiz leva para lá, com o resto junto
    if (!PROFILE && who.user.handle) { location.replace(`/@${who.user.handle}${location.hash}`); return; }
  }
  if (!PROFILE) { showLogin(who); return; }
  let prof;  // cardline.com.br/@handle: o seu perfil ou o de outra pessoa (aí só para ver)
  try { prof = await api(`/api/profiles/${encodeURIComponent(PROFILE)}`); }
  catch (e) { showNotice(`<h2 class="noticetitle">Perfil não encontrado</h2><p>${esc(e.message)}</p><a class="btn" href="/">Ir para o cardline</a>`); return; }
  S.prof = prof;  // quem segue, os selos do ranking e (no de outra pessoa) o seu Seguir
  if (prof.own) S.me = who;  // o seu: a página com todas as ações
  else {
    if (!prof.can_view) { showPrivate(prof, who); return; }
    S.me = who.user ? who : null;
    S.viewAs = { id: prof.id, name: prof.name, picture: prof.picture, handle: prof.handle };
    if (!/^#\/inicio\/(numeros|bichinho)/.test(location.hash)) homeTab = 'feed';  // o perfil de outra pessoa abre na atividade dela
  }
  applyAccount();
  $('#app').hidden = false;
  pushInit();
  if (S.me?.user && 'serviceWorker' in navigator && window.isSecureContext) {
    navigator.serviceWorker.register('/sw.js').catch(() => {});  // também recebe o "Compartilhar" do sistema, sem os avisos ligados
  }
  S.meta = await api('/api/meta');
  GAMES = Object.fromEntries(S.meta.games.map(g => [g.key, { ...g,
    rar: Object.fromEntries(g.rarities.map(([k, label, color], rank) => [k, { label, color, rank }])),
    ink: Object.fromEntries(g.colors.map(([k, label, color]) => [k, { label, color }])) }]));
  S.game = store.get('game', 'lorcana');
  if (!GAMES[S.game]) S.game = 'lorcana';
  renderGameSwitch();
  S.cur = store.get('currency', S.meta.currency);
  if (!(S.cur in S.meta.rates)) S.cur = 'USD';
  S.col = await api('/api/collection');
  const urlGame = hashQuery()?.get('jogo');
  if (RO() && !GAMES[urlGame]) {  // o perfil de outra pessoa abre no jogo em que ela tem mais cartas (não no último que você usou)
    const n = {};
    for (const o of S.col.owned) { const g = S.col.cards[o.card]?.game || 'lorcana'; n[g] = (n[g] || 0) + o.qty; }
    const main = Object.keys(n).sort((a, b) => n[b] - n[a])[0];
    if (main && GAMES[main]) { S.game = main; renderGameSwitch(); }
  }
  buildEntries(); setupFilters();
  const share = new URLSearchParams(location.search).get('compartilhado');
  if (share) history.replaceState(null, '', location.pathname + location.hash);
  if (share === 'erro') {  // o vídeo compartilhado não chegou (o service worker ainda não estava ativo)
    history.replaceState(null, '', location.pathname + '#/nova');
    await route();
    newError('Não deu para receber o vídeo compartilhado. Escolha o arquivo aqui.');
  } else if (!(await takeSharedVideo())) await route();
  await refresh();
  if (RO() && !GAMES[urlGame] && !S.runs.length && !entries.length && S.runsAll.length) {  // perfil alheio: abre no jogo que o dono mais usa
    const count = {};
    for (const r of S.runsAll) count[r.game || 'lorcana'] = (count[r.game || 'lorcana'] || 0) + 1;
    setGame(Object.keys(count).sort((a, b) => count[b] - count[a])[0]);
  }
  if (currentView() === 'resumo') refreshSocialStats(1800);  // a lista de pipelines só chega agora
})();
