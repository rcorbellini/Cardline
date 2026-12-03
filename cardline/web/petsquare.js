// A Praça usa a pintura aprovada de 1024 × 1536. O enquadramento corta 32 px de cada lado,
// como na referência. As unidades da luta continuam sendo as da cena de 300 de altura.
const petSquare = (() => {
  const directory = '/praca/largo/', left = 32, width = 960, height = 1536, sy = 300 / height;
  // Altura até a qual a copa pode inclinar. Abaixo da junção, o tronco fica plantado.
  const wind = {
    'arvore-fonte': [351, .085, 8, 3], 'arvore-media': [337, .105, 9, 6],
    cerejeira: [493, .084, 9, 12], 'arvore-frente': [1342, .073, 10, 16],
    'folhas-frente': [1370, .071, 10, 20], 'flores-fonte': [593, .085, 8, 3],
    hortensias: [529, .095, 9, 7], 'canteiro-dir': [1283, .078, 8, 18],
    estandarte: [1323, -.13, 8, 18],
  };
  let atlas, terrain, records, fruit, fruitPositions, pending, retryAt = 0;
  const masks = new Map(), shadows = [];
  const breeze = (t, period, phase) => .68 * Math.sin((t + phase) / 11) + .32 * Math.sin((t + phase) / period * 1.7);

  function canopyShadow(p) {
    const [u, v, w] = p.rect, h = wind[p.id][0] - p.y;
    const sheet = document.createElement('canvas');
    sheet.width = Math.ceil(w / 2); sheet.height = Math.ceil(h / 2);
    const c = sheet.getContext('2d');
    c.drawImage(atlas, u, v, w, h, 0, 0, sheet.width, sheet.height);
    // A folhagem clara deixa a luz vazar. O recorte é feito uma vez, fora da animação.
    const pixels = c.getImageData(0, 0, sheet.width, sheet.height), data = pixels.data;
    for (let i = 0; i < data.length; i += 4) {
      const luma = data[i] * .30 + data[i + 1] * .59 + data[i + 2] * .11;
      data[i + 3] *= Math.max(.05, Math.min(1, (183 - luma) / 82));
      data[i] = 42; data[i + 1] = 49; data[i + 2] = 57;
    }
    c.putImageData(pixels, 0, 0);
    return { p, sheet, w, h };
  }
  async function image(name) {
    const el = new Image(); el.src = directory + name; await el.decode(); return el;
  }
  function stamp(c, p) {
    const [u, v, w, h] = p.rect;
    c.drawImage(atlas, u, v, w, h, p.x, p.y, w, h);
  }
  async function load() {
    const response = await fetch(directory + 'cena-c310accdc.json');
    if (!response.ok) throw Error(response.status);
    const plan = await response.json();
    const [background, sheet] = await Promise.all([image(plan.ground), image(plan.atlas)]);
    atlas = sheet; records = plan.records; fruitPositions = plan.fruits; fruit = records.find(p => p.id === 'laranja');
    const cv = document.createElement('canvas'); cv.width = background.width; cv.height = background.height;
    const c = cv.getContext('2d'); c.drawImage(background, 0, 0);
    for (const p of records) if (p.foot === 0 && p !== fruit) stamp(c, p);
    for (const p of records) if (p.kind === 'tree' || p.kind === 'fruittree') shadows.push(canopyShadow(p));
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
  function ground(c, W, t = 0, moving = false) {
    c.save(); c.imageSmoothingEnabled = true;
    c.drawImage(terrain, left, 0, width, height, 0, 0, W, 300);
    c.scale(W / width, sy); c.translate(-left, 0);
    for (const { p, sheet, w, h } of shadows) {
      const [, amount, period, phase] = wind[p.id], shift = moving ? breeze(t, period, phase) * amount : 0;
      // A projeção se prende à raiz. A ponta da sombra acompanha a mesma inclinação da copa.
      c.save(); c.translate(p.x + w * .17, p.foot + 4);
      c.transform(.90, .025, -.54 + 1.3 * shift, -.52, 0, 0); c.globalAlpha = .40;
      c.drawImage(sheet, 0, -h, w, h); c.restore();
    }
    c.restore();
  }
  function drops(c, t) {
    for (const [x, top, base] of [[246, 367, 435], [265, 370, 440], [319, 370, 440], [339, 366, 434]]) {
      const fall = base - top, phase = (t * 6 + x) % fall;
      c.fillStyle = '#78c3ce'; c.fillRect(x - 2, top + phase, 5, Math.min(18, fall - phase));
      c.fillStyle = '#e3fcf1'; c.fillRect(x - 1, top + phase, 3, Math.min(11, fall - phase));
      const lap = (t + x) % 14 / 14;
      c.beginPath(); c.ellipse(x, base + 1, 4 + lap * 15, 1.5 + lap * 4, 0, 0, Math.PI * 1.85);
      c.strokeStyle = 'rgba(217,255,246,' + (1 - lap * .75) + ')'; c.lineWidth = 3; c.stroke();
      c.fillStyle = '#f2fff0'; c.fillRect(x + 4 - 13 * lap, base - 8 * Math.sin(Math.PI * lap), 3.5, 3);
    }
  }
  function stream(c, t) {
    // As curvas seguem o leito. Cada espuma percorre um trecho de água e se desfaz antes das pedras.
    for (const [x, y, dx, dy, span] of [[146, 516, -14, 17, 6], [126, 535, -62, 34, 13],
      [59, 575, -7, 23, 12], [72, 624, -7, 52, 22], [67, 685, -16, 38, 15],
      [50, 725, -15, 38, 17], [34, 774, 2, 32, 19], [48, 847, -18, 34, 15], [26, 884, -30, 56, 19]]) {
      for (let i = 0; i < 2; i++) {
        const a = ((t + x) / 20 + i * .5) % 1, px = x + dx * a, py = y + dy * a;
        const r = span * (.32 + .23 * Math.sin(Math.PI * a));
        c.beginPath(); c.moveTo(px - r, py - 1); c.lineTo(px - r * .4, py + 2);
        c.lineTo(px + r * .4, py + 2); c.lineTo(px + r, py - 1);
        c.strokeStyle = 'rgba(220,253,240,' + (.22 + .72 * Math.sin(Math.PI * a)) + ')'; c.lineWidth = 3.5; c.stroke();
      }
    }
  }
  function sway(c, p, t, bend) {
    const [pivot, amount, period, phase] = wind[p.id], [u, v, w, h] = p.rect;
    const lean = amount * breeze(t, period, phase) + bend;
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
  // A copa de origem, a direção da rajada e o tom de cada folha.
  const foliage = [
    [154, 232, 1, '#74913b', '#d5bd58'], [777, 328, -1, '#a94e68', '#ffd3c1'],
    [71, 1105, 1, '#79793c', '#e3c562'], [733, 284, -1, '#698944', '#d5c864'],
  ];
  function air(c, W, t, night) {
    c.save(); c.scale(W / width, sy); c.translate(-left, 0);
    for (let i = 0; i < 16; i++) {
      const [ox, oy, direction, shade, light] = foliage[i % foliage.length];
      const age = ((t + i * 23) % 110) / 110, curl = age * 14 + i * 1.7;
      const px = ox + (i * 29 % 113) + direction * (age * 187 + 22 * Math.sin(curl));
      const py = oy + (i * 37 % 143) + age * (304 + i % 4 * 51) + 11 * Math.sin(curl * 1.4);
      c.save(); c.translate(Math.round(px), Math.round(py)); c.rotate(.55 + .78 * Math.sin(curl));
      const w = 7 + 3 * Math.cos(curl * 1.7);
      c.globalAlpha *= Math.min(1, age * 12, (1 - age) * 10);
      c.fillStyle = shade; c.fillRect(-w, -2, w * 1.7, 4); c.fillRect(-w * .6, -4, w, 7);
      c.fillStyle = light; c.fillRect(-w * .7, -3, w, 2.5); c.restore();
    }
    // Voos curtos entre canteiros deixam a rosa e a linha de combate livres.
    for (const [x, y, phase, wingColor] of [[215, 602, 0, '#f8bf68'], [845, 658, 31, '#8ddde4'], [773, 1136, 62, '#fac2ac']]) {
      const k = t + phase, px = x + 46 * Math.sin(k / 13) + 14 * Math.sin(k / 5);
      const py = y + 27 * Math.sin(k / 9) + 8 * Math.cos(k / 3), wing = 5.5 + 4.5 * Math.cos(k * 1.55);
      c.save(); c.translate(px, py); c.rotate(.35 * Math.cos(k / 9));
      c.fillStyle = '#554446'; c.fillRect(-wing - 2, -7, wing + 1, 9); c.fillRect(1, -7, wing + 1, 9);
      c.fillStyle = night ? '#f3ddbe' : wingColor;
      for (const side of [-1, 1]) {
        c.save(); c.scale(side, 1); c.fillRect(1, -6, wing, 6); c.fillRect(1, 1, wing * .62, 4);
        c.fillStyle = '#fff3ca'; c.fillRect(wing * .60, -5, 2, 2); c.restore();
      }
      c.fillStyle = '#554446'; c.fillRect(-1.5, -3, 3, 8); c.restore();
      if (night) {
        c.fillStyle = '#ffe898'; c.globalAlpha = .48 + .45 * Math.sin(k / 8);
        c.fillRect(px + 33, py + 18 + 4 * Math.sin(k / 5), 5, 4); c.globalAlpha = 1;
      }
    }
    c.restore();
  }
  function lights(W) {
    return [[145, 739, '#ffe6a8', 10, 2], [958, 746, '#ffe6a8', 10, 5], [291, 433, '#bceae5', 8, 1]]
      .map(([x, y, color, r, seed]) => [sceneX(x, W), y * sy, color, r, seed]);
  }
  // Pontos abertos ao lado do caminho. As levas continuam pelo eixo entre as duas alas. O primeiro fica na boca do
  // portão de entrada, à esquerda, no gramado embaixo do muro e fora da copa da árvore (mais à esquerda ela o corta),
  // e o último ao lado dos pilares da saída (03/12/2026, pedido do dono).
  const wavePosts = [[.41, 44], [.31, 146], [.68, 176], [.69, 242]];
  // Os oito primeiros cercam o chefão em duas fileiras, deixando a rosa dos ventos livre.
  const bossPosts = [[.32, 182], [.68, 182], [.22, 197], [.78, 197],
    [.36, 211], [.64, 211], [.24, 225], [.76, 225]];
  function post(W, f, siege) {
    const places = siege ? bossPosts : wavePosts;
    const [x, y] = places[f.slot % places.length];
    const row = siege ? f.row || 0 : 0;
    return [Math.round(W * x) - PET_S / 2, Math.min(PET_FLOOR.bottom, y - PET_S + row * 9), W / 2];
  }
  return { ready, ground, layout, draw, covers, air, lights, post, bossFoot: 155 };
})();
