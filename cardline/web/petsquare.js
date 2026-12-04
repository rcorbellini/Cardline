// A Praça usa a pintura aprovada de 1024 × 1536. O enquadramento corta 32 px de cada lado,
// como na referência. As unidades da luta continuam sendo as da cena de 300 de altura.
const petSquare = (() => {
  const directory = '/praca/largo/', left = 32, width = 960, height = 1536, sy = 300 / height;
  // O vento da peça inteira: [pivô, inclinação, período, fase]. A sombra da copa e o empurrão de quem passa usam este;
  // o balanço de verdade é o dos blocos (`parts` no manifesto), cada um com o seu pivô e o seu tempo.
  const wind = {
    'arvore-fonte': [351, .05, 8, 3], 'arvore-media': [337, .05, 9, 6],
    cerejeira: [493, .045, 9, 12], 'arvore-frente': [1342, .05, 10, 16],
    'flores-fonte': [593, 0, 8, 3], hortensias: [529, 0, 9, 7], 'canteiro-dir': [1283, 0, 8, 18],
  };
  let atlas, terrain, records, fruit, fruitPositions, pending, retryAt = 0;
  const masks = new Map(), shadows = [], under = new Map(), stages = new Map();
  // Cada voo tem uma flor alcançável. A mesma trajetória serve ao olhar do bichinho e ao desenho.
  const insects = [
    { id: 'borboleta-fonte', x: 215, y: 602, phase: 0, color: '#f8bf68', perch: [238, 577], next: [182, 558] },
    { id: 'borboleta-santuario', x: 845, y: 658, phase: 31, color: '#8ddde4', perch: [817, 682], next: [775, 661] },
    { id: 'borboleta-sul', x: 773, y: 1136, phase: 62, color: '#fac2ac', perch: [815, 1188], next: [866, 1198] },
  ];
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
  // Por baixo dos blocos fica a própria peça, escurecida onde eles estão: quando um cacho se mexe, o vão mostra a sombra
  // de dentro da copa, e nunca o chão. Feito uma vez, fora da animação.
  function shade(p) {
    const [u, v, w, h] = p.rect, cv = document.createElement('canvas'), c = cv.getContext('2d');
    cv.width = w; cv.height = h; c.drawImage(atlas, u, v, w, h, 0, 0, w, h);
    const ink = document.createElement('canvas'), k = ink.getContext('2d');
    ink.width = w; ink.height = h;
    for (const part of p.parts) {
      const [pu, pv, pw, ph] = part.rect;
      k.drawImage(atlas, pu, pv, pw, ph, part.x - p.x, part.y - p.y, pw, ph);
    }
    // Multiplicar mantém o tom: a folha de trás fica verde-escura, e a flor da cerejeira, rosa-escura.
    k.globalCompositeOperation = 'source-in'; k.fillStyle = '#ab9c99'; k.fillRect(0, 0, w, h);
    c.globalCompositeOperation = 'multiply'; c.drawImage(ink, 0, 0);
    return cv;
  }
  async function image(name) {
    const el = new Image(); el.src = directory + name; await el.decode(); return el;
  }
  function stamp(c, p) {
    const [u, v, w, h] = p.rect;
    c.drawImage(atlas, u, v, w, h, p.x, p.y, w, h);
  }
  async function load() {
    const response = await fetch(directory + 'cena-d65e1b9fa.json');
    if (!response.ok) throw Error(response.status);
    const plan = await response.json();
    const [background, sheet] = await Promise.all([image(plan.ground), image(plan.atlas)]);
    atlas = sheet; records = plan.records; fruitPositions = plan.fruits; fruit = records.find(p => p.id === 'laranja');
    const cv = document.createElement('canvas'); cv.width = background.width; cv.height = background.height;
    const c = cv.getContext('2d'); c.drawImage(background, 0, 0);
    for (const p of records) if (p.foot === 0 && p !== fruit) stamp(c, p);
    for (const p of records) if (p.kind === 'tree' || p.kind === 'fruittree') shadows.push(canopyShadow(p));
    for (const p of records) if (p.parts) {
      under.set(p, shade(p));
      // A folga do palco: o quanto o bloco pode andar no vento mais forte, com o empurrão de quem passa.
      const pivot = wind[p.id]?.[0] ?? p.foot, bend = p.kind === 'flower' ? .065 : p.kind === 'fruittree' ? .045 : 0;
      p.reach = 2 + Math.ceil(Math.max(...p.parts.flatMap(part => [part.y, part.y + part.rect[3]].map(y =>
        part.sway.reduce((sum, [at, amount]) => sum + Math.abs(amount * (y - at)), bend * Math.abs(y - pivot))))));
    }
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
  function branchLean(tree, t) {
    const age = t - (tree.pickedAt ?? -100);
    return age >= 0 && age < 10 ? .045 * Math.sin(age * 1.35) * (1 - age / 10) : 0;
  }
  // Quanto o bloco anda na altura y: a soma das inclinações, cada uma em volta do seu pivô.
  function partShift(part, y, t) {
    let dx = 0;
    for (const [pivot, amount, period, phase] of part.sway) dx += amount * breeze(t, period, phase) * (y - pivot);
    return dx;
  }
  function fruitX(tree, f, t, moving) {
    if (!moving) return f.x;
    const part = tree.square.parts?.[f.part];
    return f.x + (part ? partShift(part, f.y, t) : 0) + (f.y - wind[tree.square.id][0]) * branchLean(tree, t);
  }
  function fruitVisible(f, t) {
    if (!f.visible && t >= f.returnsAt) f.visible = true;
    return f.visible;
  }
  function insectAt(b, t, moving) {
    if (!moving) return { x: b.perch[0], y: b.perch[1], folded: 1 };
    const k = t + b.phase, x = b.x + 46 * Math.sin(k / 13) + 14 * Math.sin(k / 5);
    const y = b.y + 27 * Math.sin(k / 9) + 8 * Math.cos(k / 3);
    const flight = b.flight;
    if (!flight || t < flight.start || t >= flight.leave + 10) return { x, y, folded: 0 };
    if (t < flight.leave) {
      const a = Math.min(1, (t - flight.start) / 4);
      return { x: flight.x + (flight.fromX - flight.x) * a,
        y: flight.y + (flight.fromY - flight.y) * a - 8 * Math.sin(Math.PI * a), folded: a };
    }
    const a = (t - flight.leave) / 10;
    return { x: flight.fromX + (x - flight.fromX) * a, y: flight.fromY + (y - flight.fromY) * a - 17 * Math.sin(Math.PI * a), folded: 1 - a };
  }
  function targets(props, W, t, moving = true) {
    const list = [], tree = props.find(o => o.kind === 'fruittree'), water = props.find(o => o.square?.id === 'agua-fonte');
    // O focinho chega pela direita, onde o braço da bacia fica livre da coluna e dos jatos.
    if (water) list.push({ kind: 'agua', id: 'bacia', prop: water, x: sceneX(356, W), y: 445 * sy, face: true });
    if (tree) for (const f of tree.fruits) if (fruitVisible(f, t)) {
      list.push({ kind: 'laranja', id: f.id, prop: tree, x: sceneX(fruitX(tree, f, t, moving), W), y: f.y * sy, face: true });
    }
    for (const b of insects) {
      const at = insectAt(b, t, moving);
      list.push({ kind: 'borboleta', id: b.id, prop: b, x: sceneX(at.x, W), y: at.y * sy,
        perch: [sceneX(b.perch[0], W), b.perch[1] * sy], nextPerch: [sceneX(b.next[0], W), b.next[1] * sy] });
    }
    return list;
  }
  function tug(target, t) {
    target.prop.pickedAt = t;
  }
  function touch(target, t, second = false) {
    if (!target?.prop) return false;
    const o = target.prop;
    if (target.kind === 'agua') { o.sippedAt = t; return true; }
    if (target.kind === 'laranja') {
      const f = o.fruits.find(f => f.id === target.id);
      if (!f || !fruitVisible(f, t)) return false;
      f.visible = false; f.returnsAt = t + 96; o.pickedAt = t; return true;
    }
    if (target.kind !== 'borboleta' || (!second && o.flight && t >= o.flight.start && t < o.flight.leave)) return false;
    const at = insectAt(o, t, true);
    const [fromX, fromY] = second ? o.next : o.perch;
    o.flight = { start: t, leave: t + 18, x: at.x, y: at.y, fromX, fromY };
    return true;
  }
  function release(target, t, immediate = false) {
    if (!target?.prop) return;
    const o = target.prop;
    if (target.kind === 'borboleta' && o.flight && t < o.flight.leave) {
      const at = insectAt(o, t, true);
      Object.assign(o.flight, { leave: t, fromX: at.x, fromY: at.y });
    } else if (immediate && target.kind === 'laranja') {
      const f = o.fruits.find(f => f.id === target.id);
      if (f) f.visible = true;
    }
  }
  function drawFruit(c, W, x, y) {
    if (!fruit) return;
    const [u, v, w, h] = fruit.rect;
    c.drawImage(atlas, u, v, w, h, x - 8 * W / width, y - 7 * sy, 16 * W / width, 15 * sy);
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
  // A peça que mexe é montada num palco dela: a base escurecida e os blocos, cada um inclinado no seu tempo. O palco
  // entra de uma vez, então a peça translúcida não mostra um bloco através do outro.
  function sway(c, p, t, bend) {
    const [, , w, h] = p.rect, m = p.reach, pivot = wind[p.id]?.[0] ?? p.foot;
    let stage = stages.get(p);
    if (!stage) {
      stage = document.createElement('canvas'); stage.width = w + 2 * m; stage.height = h + 2 * m; stages.set(p, stage);
    }
    const k = stage.getContext('2d');
    k.setTransform(1, 0, 0, 1, 0, 0); k.clearRect(0, 0, stage.width, stage.height);
    k.drawImage(under.get(p), m, m);
    for (const part of p.parts) {
      let lean = bend, shift = -bend * pivot;
      for (const [at, amount, period, phase] of part.sway) {
        const l = amount * breeze(t, period, phase); lean += l; shift -= l * at;
      }
      const [u, v, pw, ph] = part.rect;
      k.setTransform(1, 0, lean, 1, shift + lean * (p.y - m), 0);
      k.drawImage(atlas, u, v, pw, ph, part.x - p.x + m, part.y - p.y + m, pw, ph);
    }
    c.drawImage(stage, p.x - m, p.y - m);
  }
  function draw(c, o, W, t, moving) {
    const p = o.square;
    c.save(); c.imageSmoothingEnabled = true; c.scale(W / width, sy); c.translate(-left, 0);
    if (p.foot) {
      if (moving && p.parts) {
        const bend = p.kind === 'flower' ? .065 * petPracaPush(o.x, o.y, 7) : p.kind === 'fruittree' ? branchLean(o, t) : 0;
        sway(c, p, t, bend);
      } else stamp(c, p);
      if (p.kind === 'fruittree') {
        const [u, v, w, h] = fruit.rect;
        for (const f of o.fruits) if (fruitVisible(f, t)) c.drawImage(atlas, u, v, w, h, fruitX(o, f, t, moving) - 8, f.y - 7, 16, 15);
      }
      if (p.id === 'agua-fonte') {
        if (moving) drops(c, t);
        const age = t - (o.sippedAt ?? -100);
        if (age >= 0 && age < 12) {
          // As duas ondas ficam dentro da beira direita da bacia; o pingo se levanta no contato.
          const a = moving ? age / 12 : .25;
          c.strokeStyle = 'rgba(231,255,247,' + (1 - a * .72) + ')'; c.lineWidth = 3;
          for (const r of [4 + 12 * a, 2 + 6 * a]) {
            c.beginPath(); c.ellipse(356, 445, r, r * .32, 0, 0, Math.PI * 2); c.stroke();
          }
          c.fillStyle = '#e5fff5'; c.fillRect(356 + a * 4, 442 - 11 * Math.sin(Math.PI * a), 4, 5);
        }
      }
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
  function leafAt(t, i) {
    const [ox, oy, direction, shade, light] = foliage[i % foliage.length];
    const age = ((t + i * 23) % 110) / 110, curl = age * 14 + i * 1.7;
    const px = ox + (i * 29 % 113) + direction * (age * 187 + 22 * Math.sin(curl));
    const py = oy + (i * 37 % 143) + age * (304 + i % 4 * 51) + 11 * Math.sin(curl * 1.4);
    return {px, py, age, curl, shade, light};
  }
  function nearLeaf(W, t, x, y) {
    for (let i = 0; i < 16; i++) {
      const leaf = leafAt(t, i), lx = sceneX(leaf.px, W), ly = leaf.py * sy;
      if (leaf.age > .1 && leaf.age < .8 && Math.hypot(x - lx, y - 12 - ly) < 28)
        return {kind: 'folha', id: i, x: lx, y: ly};
    }
    return null;
  }
  function air(c, W, t, night, moving = true) {
    c.save(); c.scale(W / width, sy); c.translate(-left, 0);
    for (let i = 0; moving && i < 16; i++) {
      const {px, py, age, curl, shade, light} = leafAt(t, i);
      c.save(); c.translate(Math.round(px), Math.round(py)); c.rotate(.55 + .78 * Math.sin(curl));
      const w = 7 + 3 * Math.cos(curl * 1.7);
      c.globalAlpha *= Math.min(1, age * 12, (1 - age) * 10);
      c.fillStyle = shade; c.fillRect(-w, -2, w * 1.7, 4); c.fillRect(-w * .6, -4, w, 7);
      c.fillStyle = light; c.fillRect(-w * .7, -3, w, 2.5); c.restore();
    }
    // Voos curtos entre canteiros deixam a rosa e a linha de combate livres.
    for (const b of insects) {
      const k = moving ? t + b.phase : b.phase, { x: px, y: py, folded } = insectAt(b, t, moving);
      const wing = (1 - folded) * (5.5 + 4.5 * Math.cos(k * 1.55)) + 2.5 * folded;
      c.save(); c.translate(px, py); c.rotate((1 - folded) * .35 * Math.cos(k / 9));
      c.fillStyle = '#554446'; c.fillRect(-wing - 2, -7, wing + 1, 9); c.fillRect(1, -7, wing + 1, 9);
      c.fillStyle = night ? '#f3ddbe' : b.color;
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
  return { ready, ground, layout, draw, covers, air, lights, post, targets, nearLeaf, tug, touch, release, drawFruit, bossFoot: 155 };
})();
