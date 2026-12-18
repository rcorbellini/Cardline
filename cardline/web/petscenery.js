// Asset Factory. O atlas usa dois pixels por unidade do campo de 188 × 300.
// Só a vida à toa consulta o piso. Na luta os pés vêm da simulação do servidor.
const petScenery = (() => {
  const cache = new Map();
  function get(key) {
    if (!Object.hasOwn(PET_BUNDLES, key)) return null;
    const old = cache.get(key);
    if (old) return old.scene;
    const entry = { scene: null };
    cache.set(key, entry);
    const dir = '/scenes/' + key + '/';
    fetch(dir + PET_BUNDLES[key]).then(r => {
      if (!r.ok) throw Error('Não carregou o manifesto de ' + key);
      return r.json();
    }).then(async plan => {
      const atlas = new Image();
      atlas.src = dir + plan.atlas;
      await atlas.decode();
      entry.scene = compile(plan, atlas);
      if (S.pet?.pet?.scene.place === key) petFrame(); // também no modo parado
    }).catch(error => {
      console.warn('Mantendo o desenho anterior do lugar.', error);
      setTimeout(() => cache.delete(key), 30000);
    });
    return null;
  }

  function compile(plan, atlas) {
    const { rects, assets, layers, stream } = plan;
    const buffer = (w, h) => {
      const cv = document.createElement('canvas');
      cv.width = w; cv.height = h;
      const ctx = cv.getContext('2d');
      ctx.imageSmoothingEnabled = false;
      return ctx;
    };
    function put(c, id, x, y) {
      const [sx, sy, w, h] = rects[id];
      c.drawImage(atlas, sx, sy, w, h, x, y, w, h);
    }
    // A base do gomo fica presa. A ponta se desloca em passos inteiros.
    function part(c, p, t, phase) {
      const [x, y] = p.at, [sx, sy, w, h] = rects[p.file];
      if (!p.amplitude || t == null) { put(c, p.file, x, y); return; }
      const bend = Math.sin((t + p.phase + phase) * 2 * Math.PI / p.period) * p.amplitude;
      const pivot = Math.max(1, p.pivot[1]);
      let start = 0, dx = Math.round(bend);
      for (let j = 1; j <= h; j++) {
        const shift = Math.round(bend * Math.max(0, 1 - j / pivot));
        if (shift === dx && j < h) continue;
        c.drawImage(atlas, sx, sy + start, w, j - start, x + dx, y + start, w, j - start);
        start = j; dx = shift;
      }
    }
    const floor = buffer(...plan.size), mobile = layers.filter(p => p.amplitude);
    for (const p of layers) if (!p.amplitude) part(floor, p, null, 0);
    const props = plan.instances.map(([id, x, y], i) => {
      const obj = assets[id], [ax, ay] = obj.anchor, [rx, ry] = obj.radius;
      for (const [radius, alpha] of [[1.8, .18], [1, .32]]) {
        floor.fillStyle = 'rgba(16,26,30,' + alpha + ')';
        floor.beginPath(); floor.ellipse(x, y, rx * radius, ry * radius, 0, 0, Math.PI * 2); floor.fill();
      }
      // Máscara em unidades lógicas, com a mesma origem inteira de petMaskCovers.
      const left = Math.floor((x - ax) / 2), top = Math.floor((y - ay) / 2);
      const extent = n => Math.max(...obj.parts.map(p => p.at[n] + rects[p.file][2 + n]));
      const mask = buffer(Math.ceil(extent(0) / 2) + 1, Math.ceil(extent(1) / 2) + 1);
      mask.scale(.5, .5); mask.translate(x - ax - left * 2, y - ay - top * 2);
      for (const p of obj.parts) part(mask, p, null, 0);
      return { kind: obj.role, x: x / 2, y: y / 2, r: i * 7, obj, left, top, mask: mask.canvas };
    });
    for (const {role, point: [x, y]} of plan.contacts) props.push({kind: role, x: x / 2, y: y / 2, contact: [x / 2, y / 2]});

    function ground(c, t, moving) {
      c.save(); c.scale(.5, .5);
      c.drawImage(floor.canvas, 0, 0);
      if (stream) put(c, stream.frames[moving ? Math.floor(t * stream.fps / 8) % stream.frames.length : 0], ...stream.at);
      for (const p of mobile) part(c, p, moving ? t : null, 0);
      c.restore();
    }
    function draw(c, o, t, moving) {
      const [ax, ay] = o.obj.anchor;
      c.save(); c.scale(.5, .5); c.translate(o.x * 2 - ax, o.y * 2 - ay);
      for (const p of o.obj.parts) {
        if (p.role === 'fruit' && o.pickedUntil > t) continue;
        part(c, p, moving ? t : null, o.r);
      }
      c.restore();
    }
    // Caminhos em células de dois pixels lógicos. Escolhe o ponto acessível mais próximo
    // do alvo (por exemplo, a beira do poço). Não altera postos nem trajetórias de defesa.
    const grid = buffer(94, 150);
    grid.scale(.25, .25); put(grid, plan.collision, 0, 0);
    grid.fillStyle = '#000';
    for (const o of props) if (o.obj) {
      const [rx, ry] = o.obj.radius;
      grid.beginPath(); grid.ellipse(o.x * 2, o.y * 2, rx + 3, ry + 2, 0, 0, Math.PI * 2); grid.fill();
    }
    const pixels = grid.getImageData(0, 0, 94, 150).data;
    function open(k) {
      return k % 94 >= 6 && k % 94 <= 87 && k >= 94 * 22 && k < 94 * 139 && pixels[4*k] > 128;
    }
    function path(a, target) {
      const cell = (x, y) => Math.max(0, Math.min(149, Math.round((y + 23) / 2))) * 94 + Math.max(0, Math.min(93, Math.round((x + 11) / 2)));
      const origin = cell(a.x, a.y), goal = cell(target.x, target.y);
      let start = origin;
      if (!open(start)) { // Pode ter chegado da borda ou de um posto no mato.
        let nearest = Infinity;
        for (let k = 0; k < 94 * 150; k++) if (open(k)) {
          const d = (k % 94 - origin % 94) ** 2 + (Math.floor(k / 94) - Math.floor(origin / 94)) ** 2;
          if (d < nearest) { start = k; nearest = d; }
        }
      }
      const prev = new Int16Array(94 * 150).fill(-1), queue = [start];
      let best = start, score = Infinity;
      prev[start] = start;
      for (let n = 0; n < queue.length; n++) {
        const v = queue[n], x = v % 94, y = Math.floor(v / 94);
        const dist = (x - goal % 94) ** 2 + (y - Math.floor(goal / 94)) ** 2;
        if (dist < score) { best = v; score = dist; }
        if (!dist) break;
        for (const k of [v-1, v+1, v-94, v+94, v-95, v-93, v+93, v+95]) {
          if (prev[k] !== -1 || !open(k)) continue;
          prev[k] = v; queue.push(k);
        }
      }
      const steps = [];
      for (let v = best; v !== start; v = prev[v]) {
        if (v === best || v - prev[v] !== prev[v] - prev[prev[v]]) steps.push([v % 94 * 2 - 11, Math.floor(v / 94) * 2 - 23]);
      }
      if (origin !== start) steps.push([start % 94 * 2 - 11, Math.floor(start / 94) * 2 - 23]);
      return steps;
    }
    return {props, ground, draw, path};
  }
  return {get};
})();
