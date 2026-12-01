// As texturas e os quadros compostos pertencem à apresentação. Nenhum tamanho daqui entra na simulação.
const petLayers = (() => {
  const textures = new Map(), manifests = new Map(), composites = new Map(), looks = new WeakMap();
  const textureBudget = 80 * 1024 * 1024;
  const shown = new WeakMap(), repaints = new Map();
  let cleanup, wake = 0;
  function wakePainters() {
    if (wake || !repaints.size) return;
    wake = requestAnimationFrame(() => {
      wake = 0;
      const pending = [...repaints];
      repaints.clear();
      for (const [cv, repaint] of pending) if (cv.isConnected) repaint();
    });
  }
  function trimTextures() {
    const ready = [...textures.entries()].filter(([, e]) => e.value);
    let bytes = ready.reduce((sum, [, e]) => sum + 4 * e.value.width * e.value.height, 0);
    if (bytes <= textureBudget) return;
    ready.sort((a, b) => a[1].used - b[1].used);
    for (const [key, e] of ready) {
      textures.delete(key);
      bytes -= 4 * e.value.width * e.value.height;
      if (bytes <= textureBudget) break;
    }
  }
  function sweep() {
    const cutoff = performance.now() - 20000;
    for (const cache of [textures, manifests, composites]) {
      for (const [key, entry] of cache) if (entry.used < cutoff && !entry.pending) cache.delete(key);
    }
    cleanup = textures.size || manifests.size || composites.size ? setTimeout(sweep, 20000) : null;
  }
  function resource(cache, key, load) {
    const now = performance.now();
    let entry = cache.get(key);
    if (!entry || (entry.failed && now > entry.retry)) {
      entry = { used: now, pending: true };
      cache.set(key, entry);
      Promise.resolve().then(load).then(value => {
        entry.value = value;
        if (cache === textures) trimTextures();
        wakePainters();
        if (calmMotion() && document.querySelector('#pet-scene')) requestAnimationFrame(petDraw);
      }).catch(() => { entry.failed = true; entry.retry = performance.now() + 5000; })
        .finally(() => { entry.pending = false; });
    }
    entry.used = now;
    if (!cleanup) cleanup = setTimeout(sweep, 20000);
    return entry.value;
  }
  function canvas(w, h) {
    const cv = document.createElement('canvas');
    cv.width = w; cv.height = h;
    return cv;
  }
  function tint(image, colors, mask) {
    const cv = canvas(image.width, image.height), ctx = cv.getContext('2d');
    ctx.drawImage(image, 0, 0);
    const pixels = ctx.getImageData(0, 0, cv.width, cv.height), data = pixels.data;
    const lut = new Map(Object.entries(colors).map(([a, b]) => [parseInt(a.slice(1), 16), parseInt(b.slice(1), 16)]));
    let coverage;
    if (mask) {
      const stencil = canvas(mask.width, mask.height).getContext('2d');
      stencil.drawImage(mask, 0, 0);
      coverage = stencil.getImageData(0, 0, mask.width, mask.height).data;
    }
    for (let i = 0; i < data.length; i += 4) {
      if (coverage && !coverage[i + 3]) continue;
      const color = lut.get(data[i] * 65536 + data[i + 1] * 256 + data[i + 2]);
      if (color !== undefined && data[i + 3]) {
        data[i] = color >> 16; data[i + 1] = (color >> 8) & 255; data[i + 2] = color & 255;
      }
    }
    ctx.putImageData(pixels, 0, 0);
    return cv;
  }
  function texture(url, colors, maskUrl) {
    const source = resource(textures, url, async () => {
      const image = new Image();
      image.src = url;
      await image.decode();
      return image;
    });
    if (!source || !colors || !Object.keys(colors).length) return source;
    const mask = maskUrl && texture(maskUrl);
    if (maskUrl && !mask) return null;
    return resource(textures, url + JSON.stringify(colors), () => tint(source, colors, mask));
  }
  function matches(when, look, effects, pose) {
    if (!when) return true;
    const item = look.gear[when.slot];
    const grade = {epico: 'epic', lendario: 'legendary'}[item?.rarity] || 'simple';
    return (!when.element2 || when.element2 === look.element2)
      && (!when.slot || (item && (!when.grade || when.grade === grade)))
      && (when.veteran == null || when.veteran === look.veteran) && (when.card == null || when.card === look.card)
      && (!when.hat || when.hat === look.hat) && (!when.rare || when.rare === look.rare)
      && (!when.effects || effects) && (!when.animation || when.animation === pose);
  }
  function stamp(ctx, image, layer, manifest, index, x, y) {
    if (!layer.atlas) { ctx.drawImage(image, x, y); return; }
    const w = layer.frameWidth || manifest.frameSize, h = layer.frameHeight || manifest.frameSize;
    const columns = layer.atlasColumns || manifest.atlasColumns || manifest.frameCount;
    ctx.drawImage(image, index % columns * w, Math.floor(index / columns) * h, w, h, x, y, w, h);
  }
  // Os tiros vêm ordenados pelo motor. O quadro de extensão do golpe coincide com a saída do projétil.
  const tracks = new WeakMap();
  function action(kind) { return kind === 2 ? 'power' : kind === 1 ? 'critical' : 'attack'; }
  function timing(look, kind) {
    const m = manifests.get('/pets/' + look.model + '/')?.value;
    const seq = m?.animations[action(kind)];
    if (!seq) return null;
    const ms = seq.frameDurationMs || m.frameDurationMs;
    return { m, seq, duration: ms * seq.frames.length, release: ms * (seq.releaseFrame ?? Math.floor(seq.frames.length / 2)) };
  }
  function cue(sprite, shots, slot, time) {
    if (slot < 0) return null;
    let bySlot = tracks.get(shots);
    if (!bySlot) {
      bySlot = new Map();
      for (const shot of shots) {
        if (![0, 1, 2, 3, 8, 10].includes(shot[4]) || shot[1] < 0) continue;
        if (!bySlot.has(shot[1])) bySlot.set(shot[1], []);
        bySlot.get(shot[1]).push(shot);
      }
      tracks.set(shots, bySlot);
    }
    const events = bySlot.get(slot);
    if (!events) return null;
    let lo = 0, hi = events.length;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (events[mid][0] < time) lo = mid + 1; else hi = mid;
    }
    let best;
    for (const shot of [events[lo - 1], events[lo]]) {
      if (!shot) continue;
      const kind = shot[4] === 10 ? shot[5] : shot[4];
      const clip = (sprite?.modular && timing(sprite.modular, kind)) || { release: 180, duration: 480 };
      const delta = (time - shot[0]) * 1000, elapsed = delta + clip.release;
      if (elapsed >= 0 && elapsed < clip.duration && (!best || Math.abs(delta) < best.distance)) {
        best = { pose: action(kind), elapsed, distance: Math.abs(delta), shot };
      }
    }
    return best;
  }
  function projectile(sprite, kind, footX, footY, flip) {
    if (!sprite?.modular) return null;
    const clip = timing(sprite.modular, kind);
    if (!clip) return null;
    const { m, seq } = clip, i = seq.frames[seq.releaseFrame ?? Math.floor(seq.frames.length / 2)];
    const frame = (seq.frameData || m.frames)[i];
    const a = frame.anchorOverrides?.[sprite.modular.element2]?.projectile || frame.anchors.projectile;
    if (!a || a.visible === false) return null;
    const k = PET_S * (m.sceneScale || 1) / m.frameSize;
    return [footX + (flip ? -1 : 1) * ((a.x ?? a[0]) - m.origin[0]) * k, footY + ((a.y ?? a[1]) - m.origin[1]) * k];
  }
  function resolve(look, pose, elapsed, effects, trophyColor) {
    const dir = '/pets/' + look.model + '/';
    const manifest = resource(manifests, dir, async () => {
      const res = await fetch(dir + 'manifest.json');
      if (!res.ok) throw Error(res.status);
      const m = await res.json();
      m.layers.sort((a, b) => a.z - b.z);
      return m;
    });
    const sequence = manifest?.animations[pose] || manifest?.animations.idle;
    if (!sequence) return null;
    const step = Math.max(0, Math.floor(elapsed / (sequence.frameDurationMs || manifest.frameDurationMs)));
    const index = sequence.frames[sequence.loop ? step % sequence.frames.length : Math.min(step, sequence.frames.length - 1)];
    const frame = sequence.frameData?.[index] || manifest.frames[index];
    const anatomyIndex = sequence.indices?.[index] ?? index;
    let key = looks.get(look);
    if (!key) { key = JSON.stringify(look); looks.set(look, key); }
    const cacheKey = key + '/' + pose + '/' + index + '/' + effects + '/' + (trophyColor || '');
    const hit = composites.get(cacheKey);
    if (hit) { hit.used = performance.now(); return hit.value; }
    const layers = manifest.layers.filter(layer =>
      (manifest.showEquipment !== false || !layer.when?.slot) && matches(layer.when, look, effects, pose)).map(original => {
      const override = sequence.overrides?.[original.id];
      return override ? { ...original, atlasColumns: sequence.atlasColumns || manifest.atlasColumns, ...override, index } : { ...original, index: anatomyIndex };
    }).sort((a, b) => a.z - b.z);
    const assets = layers.map(layer => {
      const item = look.gear[layer.when?.slot];
      let colors = layer.rarityPalettes?.[item?.rarity] || layer.colors, mask;
      if (layer.op === 'RECOLOR' && layer.region === 'skin' && look.skin?.length) {
        colors = Object.fromEntries(manifest.skinColors.flatMap((group, i) => group.map(color => [color, look.skin[i]])));
        const region = sequence.skinMask || manifest.skinMask;
        mask = region && dir + region;
      }
      return [texture(dir + layer.src, colors, mask), layer.mask && texture(dir + layer.mask)];
    });
    if (assets.some(([img, mask], i) => !img || (layers[i].mask && !mask))) return null;
    const size = manifest.frameSize, pad = manifest.padding || 48;
    const cv = canvas(size + 2 * pad, size + 2 * pad), ctx = cv.getContext('2d');
    ctx.imageSmoothingEnabled = false;
    ctx.translate(pad, pad);
    // A máscara do troféu guarda somente a anatomia e o visual preso ao corpo.
    const shade = trophyColor ? canvas(Math.ceil(cv.width / 8), Math.ceil(cv.height / 8)) : null;
    const gold = shade?.getContext('2d');
    if (gold) {
      gold.imageSmoothingEnabled = false;
      gold.scale(shade.width / cv.width, shade.height / cv.height);
      gold.translate(pad, pad);
    }
    // As marcas já conquistadas usam a unidade de autoria antiga de 48 px.
    const details = () => {
      ctx.save();
      ctx.globalCompositeOperation = 'source-atop';
      const unit = size / 48;
      for (const [region, pixels] of Object.entries(look.details || {})) {
        const point = frame.anchors[region];
        if (!point) continue;
        for (const [dx, dy, color] of pixels) {
          ctx.fillStyle = color;
          ctx.fillRect(point[0] + dx * unit, point[1] + dy * unit, unit, unit);
        }
      }
      ctx.restore();
    };
    let marked = false;
    for (const [i, layer] of layers.entries()) {
      if (!marked && layer.z >= 50) { details(); marked = true; }
      const a = frame.anchorOverrides?.[look.element2]?.[layer.anchor] || frame.anchors[layer.anchor] || [0, 0];
      if (a.visible === false) continue;
      const paintLayer = target => {
        target.save();
        target.translate(a.x ?? a[0], a.y ?? a[1]);
        if (a.rotation) target.rotate(a.rotation * Math.PI / 180);
        if (layer.op === 'REPLACE') {
          target.globalCompositeOperation = 'destination-out';
          stamp(target, assets[i][1], layer, manifest, layer.index, layer.x || 0, layer.y || 0);
          target.globalCompositeOperation = 'source-over';
        }
        stamp(target, assets[i][0], layer, manifest, layer.index, layer.x || 0, layer.y || 0);
        target.restore();
      };
      paintLayer(ctx);
      if (gold && !layer.when?.card && !layer.when?.effects) paintLayer(gold);
    }
    if (!marked) details();
    if (gold) {
      gold.resetTransform();
      gold.globalCompositeOperation = 'source-in';
      gold.fillStyle = trophyColor;
      gold.fillRect(0, 0, shade.width, shade.height);
    }
    const value = { cv, shade, anchors: frame.anchors, origin: manifest.origin, size, pad, sceneScale: manifest.sceneScale || 1,
      portraitPad: Math.min(pad, manifest.portraitPad || 0) };
    // Cada quadro custa cerca de 0,9 MiB. O teto vale para todas as aparências juntas.
    if (composites.size >= 48) {
      let oldest;
      for (const pair of composites) if (!oldest || pair[1].used < oldest[1].used) oldest = pair;
      composites.delete(oldest[0]);
    }
    composites.set(cacheKey, { value, used: performance.now() });
    return value;
  }
  function draw(ctx, sprite, pose, elapsed, x, y, flip, rows, effects, { trophy, repaint } = {}) {
    const look = sprite.modular;
    if (!look) return false;
    const current = resolve(look, pose, elapsed, effects, trophy?.color);
    if (!current && repaint) repaints.set(ctx.canvas, repaint);
    const result = current || shown.get(look) || resolve(look, 'idle', 0, false, trophy?.color);
    if (!result) return false;
    shown.set(look, result);
    const { cv, shade, origin, size, pad, sceneScale } = result, scale = PET_S * sceneScale / size;
    const left = -(origin[0] + pad) * scale, top = -(origin[1] + pad) * scale;
    const h = rows ? Math.max(0, Math.min(cv.height, (rows - PET_S - top) / scale)) : cv.height;
    ctx.save(); ctx.imageSmoothingEnabled = false;
    ctx.translate(Math.round(x) + PET_S / 2, Math.round(y) + PET_S);
    if (flip) ctx.scale(-1, 1);
    if (h) {
      if (trophy && shade) {
        ctx.save();
        ctx.globalAlpha *= trophy.alpha;
        for (const [dx, dy] of [[-1, 0], [1, 0], [0, -1], [0, 1]]) {
          ctx.drawImage(shade, 0, 0, shade.width, h / cv.height * shade.height,
            left + dx, top + dy, cv.width * scale, h * scale);
        }
        ctx.restore();
      }
      ctx.drawImage(cv, 0, 0, cv.width, h, left, top, cv.width * scale, h * scale);
    }
    ctx.restore();
    return !!current;
  }
  function point(sprite, anchor, x, y, flip) {
    const frame = shown.get(sprite?.modular);
    const p = frame?.anchors[anchor];
    if (!p) return null;
    const scale = PET_S * frame.sceneScale / frame.size;
    return [Math.round(x + PET_S / 2 + ((p.x ?? p[0]) - frame.origin[0]) * scale * (flip ? -1 : 1)),
      Math.round(y + PET_S + ((p.y ?? p[1]) - frame.origin[1]) * scale)];
  }
  // A ficha usa o mestre na sua própria escala. As miniaturas só pedem a textura ao entrar na tela.
  const visible = new IntersectionObserver(entries => {
    for (const entry of entries) entry.target.show(entry.isIntersecting);
  });
  class PetPortrait extends HTMLElement {
    connectedCallback() { visible.observe(this); }
    disconnectedCallback() { visible.unobserve(this); this.show(false); }
    show(on) {
      clearTimeout(this.timer);
      if (!on) return;
      const look = JSON.parse(this.dataset.look);
      const paint = () => {
        if (!this.isConnected) return;
        const animated = this.hasAttribute('animated') && !calmMotion() && !document.hidden;
        const picture = resolve(look, 'idle', animated ? performance.now() : 0, false);
        if (picture) {
          const { cv, pad, size, portraitPad } = picture;
          if (!this.art) {
            const side = this.hasAttribute('animated') ? size : 48;
            this.art = canvas(side, side);
            this.art.setAttribute('aria-hidden', 'true');
            this.replaceChildren(this.art);
          }
          const ctx = this.art.getContext('2d');
          ctx.imageSmoothingEnabled = false;
          const side = this.art.width;
          ctx.clearRect(0, 0, side, side);
          const edge = pad - portraitPad, span = size + 2 * portraitPad;
          ctx.drawImage(cv, edge, edge, span, span, 0, 0, side, side);
        }
        if (animated || !picture) this.timer = setTimeout(paint, picture ? 145 : 150);
      };
      paint();
    }
  }
  customElements.define('pet-portrait', PetPortrait);
  const clocks = new WeakMap();
  function age(actor, pose, time) {
    let clock = clocks.get(actor);
    if (!clock || clock.pose !== pose || time < clock.start) {
      clock = { pose, start: time };
      clocks.set(actor, clock);
    }
    return time - clock.start;
  }
  return { draw, cue, projectile, point, age };
})();
