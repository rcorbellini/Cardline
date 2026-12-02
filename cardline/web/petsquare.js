// A Praça usa a pintura aprovada de 1024 × 1536. O enquadramento corta 32 px de cada lado,
// como na referência. As unidades da luta continuam sendo as da cena de 300 de altura.
const petSquare = (() => {
  const directory = '/praca/largo/', left = 32, width = 960, height = 1536, sy = 300 / height;
  // Altura até a qual a copa pode inclinar. Abaixo da junção, o tronco fica plantado.
  const wind = {
    'arvore-fonte': [351, .017, 15, 3], 'arvore-media': [337, .022, 20, 29],
    cerejeira: [493, .021, 18, 47], 'arvore-frente': [1342, .018, 22, 62],
    'folhas-frente': [1370, .014, 17, 9], 'flores-fonte': [593, .046, 13, 32],
    hortensias: [529, .04, 14, 71], 'canteiro-dir': [1283, .029, 18, 57],
    estandarte: [1323, -.045, 11, 16],
  };
  let atlas, terrain, records, fruit, fruitPositions, pending, retryAt = 0;
  const masks = new Map();
  async function image(name) {
    const el = new Image(); el.src = directory + name; await el.decode(); return el;
  }
  function stamp(c, p) {
    const [u, v, w, h] = p.rect;
    c.drawImage(atlas, u, v, w, h, p.x, p.y, w, h);
  }
  async function load() {
    const response = await fetch(directory + 'cena-899d8b40d.json');
    if (!response.ok) throw Error(response.status);
    const plan = await response.json();
    const [background, sheet] = await Promise.all([image(plan.ground), image(plan.atlas)]);
    atlas = sheet; records = plan.records; fruitPositions = plan.fruits; fruit = records.find(p => p.id === 'laranja');
    const cv = document.createElement('canvas'); cv.width = background.width; cv.height = background.height;
    const c = cv.getContext('2d'); c.drawImage(background, 0, 0);
    for (const p of records) if (p.foot === 0 && p !== fruit) stamp(c, p);
    terrain = cv;
  }
  function ready() {
    if (!terrain && !pending && Date.now() >= retryAt) {
      pending = load().catch(() => { retryAt = Date.now() + 5000; }).finally(() => { pending = null; });
    }
    return !!terrain;
  }
  const sceneX = (px, W) => (px - left) * W / width;
  function layout(W) {
    // O pé ordena o desenho; o ponto de aproximação é independente. A margem da água também é um destino.
    return records.filter(p => p !== fruit && (p.foot || p.kind === 'pond')).map(p => ({
      square: p, kind: p.kind, x: sceneX(p.at[0], W), y: (p.foot || p.at[1]) * sy,
      fruits: p.kind === 'fruittree' ? fruitPositions.map(f => ({ ...f, visible: true })) : [],
      contact: [sceneX(p.at[0], W), p.at[1] * sy],
    }));
  }
  function ground(c, W) {
    c.save(); c.imageSmoothingEnabled = true;
    c.drawImage(terrain, left, 0, width, height, 0, 0, W, 300); c.restore();
  }
  function drops(c, t) {
    for (const [x, top, base] of [[246, 366, 436], [264, 372, 437], [321, 369, 439], [339, 364, 434]]) {
      const phase = ((t * 3.8 + x) % (base - top));
      c.fillStyle = 'rgba(222,252,245,.85)'; c.fillRect(x, top + phase, 2.1, Math.min(7, base - top - phase));
      c.beginPath(); c.ellipse(x, base, 3 + phase / 10, 1 + phase / 35, 0, 0, Math.PI * 2);
      c.strokeStyle = 'rgba(218,255,244,.65)'; c.lineWidth = 1.5; c.stroke();
    }
  }
  function stream(c, t) {
    for (const [x, y, drop] of [[149, 502, 24], [77, 578, 27], [60, 646, 20], [43, 749, 19], [25, 835, 21]]) {
      for (let i = 0; i < 3; i++) {
        const k = (t * 2.4 + i * 7 + x) % drop;
        c.fillStyle = 'rgba(211,248,238,.65)'; c.fillRect(x - i * 2 - k * .13, y + k, 1.9, 5);
      }
    }
  }
  function sway(c, p, t, bend) {
    const [pivot, amount, period, phase] = wind[p.id], [u, v, w, h] = p.rect;
    const lean = amount * (.7 * Math.sin((t + phase) / period) + .3 * Math.sin((t + phase) / 6.7)) + bend;
    const split = Math.max(0, Math.min(h, pivot - p.y)), flag = p.id === 'estandarte';
    const fixed = flag ? 0 : split, fixedH = flag ? split : h - split;
    const moving = flag ? split : 0, movingH = flag ? h - split : split;
    if (fixedH) c.drawImage(atlas, u, v + fixed, w, fixedH, p.x, p.y + fixed, w, fixedH);
    c.transform(1, 0, lean, 1, -lean * pivot, 0);
    if (movingH) c.drawImage(atlas, u, v + moving, w, movingH, p.x, p.y + moving, w, movingH);
  }
  function draw(c, o, W, t, moving) {
    const p = o.square;
    c.save(); c.imageSmoothingEnabled = true; c.scale(W / width, sy); c.translate(-left, 0);
    if (p.foot) {
      if (moving && wind[p.id]) {
        const bend = p.kind === 'flower' ? .065 * petPracaPush(o.x, o.y, 7) : 0;
        sway(c, p, t, bend);
      } else stamp(c, p);
      if (p.kind === 'fruittree') {
        const [u, v, w, h] = fruit.rect;
        for (const { x, y, visible } of o.fruits) if (visible) c.drawImage(atlas, u, v, w, h, x - 8, y - 7, 16, 15);
      }
      if (p.id === 'agua-fonte' && moving) drops(c, t);
    } else if (p.kind === 'pond' && moving) stream(c, t);
    c.restore();
  }
  function covers(o, W, hero) {
    const p = o.square, [u, v, w, h] = p.rect, x = sceneX(p.x, W), y = p.y * sy;
    const sw = Math.ceil(w * W / width), sh = Math.ceil(h * sy);
    if (!p.foot || hero.x + PET_S < x || hero.x > x + sw || hero.y + PET_S < y || hero.y > y + sh) return 0;
    const id = p.id + ':' + W;
    if (!masks.has(id)) {
      const cv = document.createElement('canvas'); cv.width = sw; cv.height = sh;
      cv.getContext('2d').drawImage(atlas, u, v, w, h, 0, 0, sw, sh); masks.set(id, cv);
    }
    return petMaskCovers(masks.get(id), Math.round(x), Math.round(y), hero);
  }
  function air(c, W, t, night) {
    c.save(); c.scale(W / width, sy); c.translate(-left, 0);
    for (let i = 0; i < 8; i++) {
      const age = (t + i * 29) % 119, x = 785 + (i * 49 % 215) - age * .57 + 12 * Math.sin(age / 12 + i);
      const y = 282 + i * 21 + age * 2;
      c.globalAlpha = Math.sin(Math.PI * age / 119) * (night ? .38 : .85);
      c.fillStyle = i % 2 ? '#f8c1bf' : '#df91a1'; c.fillRect(x, y, 3 + 2 * Math.sin(age / 6), 2.4);
    }
    for (const [x, y, phase] of [[188, 554, 0], [833, 665, 36]]) {
      const k = t + phase, px = x + 35 * Math.sin(k / 15), py = y + 13 * Math.sin(k / 8.5);
      if (night) {
        c.fillStyle = '#ffed9e'; c.globalAlpha = .25 + .55 * (.5 + .5 * Math.sin(k / 9));
        c.fillRect(px, py, 3, 3);
      } else {
        const wing = 2.7 + 2 * Math.sin(k * 1.1);
        c.globalAlpha = .94; c.fillStyle = '#fff0b9';
        c.fillRect(px - wing, py - 2, wing, 3); c.fillRect(px + 1, py - 4, wing, 4);
        c.fillStyle = '#79542d'; c.fillRect(px, py - 1, 1.5, 4);
      }
    }
    c.restore();
  }
  function lights(W) {
    return [[145, 739, '#ffe6a8', 10, 2], [958, 746, '#ffe6a8', 10, 5], [291, 433, '#bceae5', 8, 1]]
      .map(([x, y, color, r, seed]) => [sceneX(x, W), y * sy, color, r, seed]);
  }
  return { ready, ground, layout, draw, covers, air, lights };
})();
