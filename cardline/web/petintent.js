// A vida entre levas pertence à cena. A rodada e os postos continuam sendo os da defesa.
const petIntent = (() => {
  const margin = 2, empty = new Map();
  let active = null, lastRound = null, previousKind = null;
  const ends = new WeakMap();
  function wavesEnd(replay) {
    if (!ends.has(replay)) {
      let end = replay.time + .5;
      for (const m of replay.tracks) {
        if (m.event) { end = Infinity; break; }
        const fade = m.fate === 'caiu' ? (m.boss ? 1.2 : .6) : 0;
        if (Number.isFinite(m.end)) end = Math.max(end, m.end + fade);
      }
      ends.set(replay, end);
    }
    return ends.get(replay);
  }

  // Em volta da fonte o pé passa pela margem de baixo. A rua segue livre para o combate.
  function path(from, to, W) {
    const left = W * .16, right = W * .395;
    const crosses = Math.min(from[0], to[0]) < right && Math.max(from[0], to[0]) > left
      && Math.min(from[1], to[1]) < 109 && Math.max(from[1], to[1]) > 72;
    const points = [from];
    if (crosses && (from[1] < 110 || to[1] < 110)) {
      if (from[1] < 109) points.push([from[0], 111]);
      points.push([to[0], 111]);
    }
    points.push(to);
    return points;
  }
  const feet = a => [a.x + 12, a.y + 24];
  const distance = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);
  function walk(points, speed, phase) {
    const lengths = points.slice(1).map((p, i) => distance(points[i], p));
    return { phase, points, lengths, seconds: lengths.reduce((a, b) => a + b, 0) / speed };
  }
  function walkAt(a, segment, q) {
    let n = segment.lengths.reduce((sum, d) => sum + d, 0) * q;
    for (let i = 0; i < segment.lengths.length; i++) {
      const len = segment.lengths[i];
      if (n > len && i + 1 < segment.lengths.length) { n -= len; continue; }
      const [x, y] = segment.points[i], [tx, ty] = segment.points[i + 1];
      const t = Math.min(1, n / (len || 1));
      a.x = x + (tx - x) * t - 12; a.y = y + (ty - y) * t - 24;
      if (Math.abs(tx - x) > .5) a.flip = tx < x;
      break;
    }
  }
  function available(a) { return a && !a.asleep && !a.busy && !a.plan; }
  const actorId = f => f.mine ? 'me' : f.pet;
  function actions(a, t, mate) {
    const acts = a.habits?.acts || {}, traits = a.habits?.traits || {};
    if (t.kind === 'agua') return [['beber', .4 + (acts.agua || 0)]];
    if (t.kind === 'borboleta') return [['borboleta', .15 + (acts.brincar || 0) + .6 * (traits.curioso || 0)]];
    if (t.kind !== 'laranja') return [];
    return [['comer', .2 + (acts.forragear || 0) + (traits.guloso || 0)],
      ['examinar', .2 + (acts.explorar || 0) + .5 * (traits.curioso || 0)],
      ['oferecer', mate ? .12 + (traits.carinhoso || 0) + .4 * (acts.social || 0) : 0]];
  }
  function tendency(a, kind) {
    const t = a.habits?.traits || {};
    const keys = kind === 'beber' ? ['sereno', 'sensivel', 'curioso'] : kind === 'borboleta' ? ['curioso', 'sereno', 'arisco', 'mimado'] : ['teimoso'];
    return keys.filter(k => t[k] >= .3).sort((x, y) => t[y] - t[x])[0] || 'comum';
  }
  function plan(a, f, target, kind, mate, W) {
    const origin = feet(a), home = petSquare.post(W, f, false), fruit = target.kind === 'laranja';
    const style = tendency(a, kind);
    const flip = target.face ?? (target.x < origin[0]);
    const [dx, dy] = petIntentContact(a.sprite, fruit ? 'pick' : 'drink', flip);
    const [x, y] = target.perch || [target.x, target.y];
    const gap = style === 'arisco' ? 20 : 8;
    const dest = target.kind === 'borboleta' ? [x + (flip ? gap : -gap), y + 13] : [x - dx, y - dy];
    if (dest[0] < 8 || dest[0] > W - 8 || dest[1] < 24 || dest[1] > 283) return null;
    const speed = 19 * Math.max(.65, Math.min(1.5, a.habits?.rhythm?.pace || 1));
    const parts = [walk(path(origin, dest, W), speed, 'approach')];
    if (fruit && style === 'teimoso') parts.push({phase:'reach', seconds:1, tug:true}, {phase:'pause', seconds:.4, pose:'watch'});
    parts.push({phase:'reach', seconds:1, hit:1});
    let from = dest;
    if (kind === 'beber' && style === 'sereno') {
      parts.push({phase:'pause', seconds:.65, pose:'watch'}, {phase:'reach', seconds:1, hit:2});
    } else if (kind === 'beber' && style === 'curioso') {
      parts.push({phase:'pause', seconds:1.2, pose:'watch'});
    } else if (kind === 'beber' && style === 'sensivel') {
      from = [dest[0] + (flip ? 4 : -4), dest[1] + 3];
      parts.push(walk([dest, from], speed, 'recoil'));
    } else if (kind === 'borboleta' && style === 'curioso' && target.nextPerch) {
      const [nx, ny] = target.nextPerch;
      from = [nx + (flip ? 8 : -8), ny + 13];
      parts.push({phase:'pause', seconds:1, pose:'watch'}, {...walk([dest, from], speed, 'follow'), hit:2});
    }
    if (kind === 'oferecer') {
      const [mx, my] = feet(mate), side = mx - 17 < 8 ? 1 : mx + 17 > W - 8 ? -1 : dest[0] < mx ? -1 : 1;
      from = [mx + side * 17, my];
      parts.push(walk(path(dest, from, W), speed, 'carry'), {phase:'share', seconds:.85});
    }
    parts.push({phase:'enjoy', seconds:kind === 'examinar' ? 2 : 1.5},
      walk(path(from, [home[0] + 12, home[1] + 24], W), speed, 'back'));
    return { id:a.id, partner:kind === 'oferecer' ? mate.id : null, glance:style === 'mimado' ? mate?.id : null, target, kind, style, flip, parts,
      seconds:parts.reduce((sum, p) => sum + p.seconds, 0), hits:0 };
  }
  function choose(frame, rng, left) {
    const {actors, props, W, tick, data} = frame, choices = [];
    const targets = petSquare.targets(props, W, tick, true);
    const team = data.team.map(f => [actors.get(actorId(f)), f]).filter(([a,f]) => f.awake && available(a));
    for (const [a, f] of team) {
      const mate = team.map(([b]) => b).filter(b => b !== a).sort((b,c) => distance(feet(a), feet(b)) - distance(feet(a), feet(c)))[0];
      // Seis laranjas num galho dão seis contatos possíveis, sem multiplicar a vontade de comer.
      const variants = new Map();
      for (const t of targets) for (const [kind, weight] of actions(a, t, mate)) {
        if (!weight) continue;
        const option = plan(a, f, t, kind, mate, W);
        if (!option || option.seconds + margin > left) continue;
        if (!variants.has(kind)) variants.set(kind, {weight, options:[]});
        variants.get(kind).options.push(option);
      }
      for (const [kind, v] of variants) choices.push({weight:v.weight * (kind === previousKind ? .35 : 1), options:v.options});
    }
    let roll = rng() * choices.reduce((sum,v) => sum + v.weight, 0);
    for (const {weight, options} of choices) {
      roll -= weight;
      if (roll <= 0) return options[Math.floor(rng() * options.length)];
    }
    if (left >= 1.25 + margin) {
      for (const [a, f] of team) {
        const home = petSquare.post(W, f, false), origin = feet(a);
        if (distance(origin, [home[0] + 12, home[1] + 24]) > 2) continue;
        const target = petSquare.nearLeaf?.(W, tick, ...origin);
        if (target) return {id:a.id, partner:null, target, kind:'folha', style:'comum', flip:target.x < origin[0],
          parts:[{phase:'watch', seconds:1.25, pose:'watch'}], hits:0};
      }
    }
    return null;
  }
  function finish(tick, immediate) {
    if (!active) return;
    if (active.hits) petSquare.release(active.target, tick ?? active.tick, immediate);
    active = null;
  }
  function step(frame) {
    const {data:d, now, account, enabled, actors, props, W, tick} = frame;
    if (!enabled || !d || d.place !== 'praca' || !Array.isArray(d.trophy) || d.trophy.length ||
        d.siege || d.reunion?.now || (d.boss && !d.boss.down && d.boss.place === 'praca') || !d.replay?.tracks?.length ||
        !d.team?.length || d.team.some(f => f.trophy) || !d.since || !Number.isFinite(now) ||
        !(now >= wavesEnd(d.replay) && now < d.round * d.replay_pace)) {
      finish(tick, true); return empty;
    }
    const owner = account ?? d.team.find(f => f.mine)?.pet;
    if (owner == null) { finish(tick, true); return empty; }
    const round = owner + ':' + d.since;
    if (active && (active.round !== round || active.props !== props || active.W !== W ||
        now < active.last || now - active.last > 2 || !d.team.some(f => f.awake && actorId(f) === active.id) ||
        !available(actors.get(active.id)) ||
        (active.partner != null && (!available(actors.get(active.partner)) || !d.team.some(f => f.awake && actorId(f) === active.partner))))) finish(tick, true);
    if (round !== lastRound) {
      lastRound = round;
      const key = 'praca-intencao-' + owner, saved = store.get(key, null);
      if (saved === round) return empty;
      store.set(key, round);
      const rng = petRng(petHash('praca:' + round));
      if (rng() >= 1 / 3) return empty;
      const next = choose(frame, rng, d.round - now / d.replay_pace);
      if (next) {
        active = {...next, start:now, last:now, round, props, W, tick};
        previousKind = next.kind;
      }
    }
    if (!active) return empty;
    const p = active, a = actors.get(p.id), b = actors.get(p.partner);
    p.tick = tick; p.last = now;
    let elapsed = (now - p.start) / d.replay_pace;
    for (const segment of p.parts) {
      const touchAt = segment.phase === 'follow' ? 0 : .5;
      if (segment.phase === 'reach' && p.target.kind === 'laranja' && !p.hits) {
        const live = petSquare.targets(props, W, tick, true).find(t => t.id === p.target.id);
        if (!live) { finish(tick, true); return empty; }
        p.target = live;
      }
      if (segment.tug && !p.tugged && elapsed >= touchAt) {
        petSquare.tug(p.target, tick);
        p.tugged = true;
      }
      if (segment.hit && p.hits < segment.hit && elapsed >= touchAt) {
        if (!petSquare.touch(p.target, tick, segment.hit === 2 && p.kind === 'borboleta')) { finish(tick, true); return empty; }
        p.hits = segment.hit;
      }
      const {phase, seconds} = segment;
      if (elapsed >= seconds) { elapsed -= seconds; continue; }
      const progress = elapsed / seconds, q = elapsed * 1000;
      if (segment.points) walkAt(a, segment, progress);
      else {
        // O último quadro do deslocamento pode cair entre dois ticks da página.
        const i = p.parts.indexOf(segment), prev = p.parts[i-1];
        if (prev?.points) walkAt(a, prev, 1);
        if (phase === 'reach' && p.target.kind === 'laranja') {
          const [dx, dy] = petIntentContact(a.sprite, 'pick', p.flip);
          a.x = p.target.x - dx - 12; a.y = p.target.y - dy - 24;
        }
        if (phase === 'reach' || !b) a.flip = p.flip;
        const neighbor = phase === 'enjoy' && progress > .45 && actors.get(p.glance);
        if (neighbor) a.flip = neighbor.x < a.x;
        if (b && (phase === 'share' || phase === 'enjoy')) { a.flip = b.x < a.x; b.flip = !a.flip; }
      }
      a.moving = !!segment.points;
      if (b) b.moving = false;
      const fruit = p.target.kind === 'laranja';
      let pose = segment.pose || 'watch';
      if (segment.points) pose = 'walk';
      else if (phase === 'reach' && fruit) pose = 'pick';
      else if (phase === 'reach' && p.kind === 'beber') pose = 'drink';
      else if (phase === 'enjoy' && fruit) pose = b ? 'happy' : p.kind === 'examinar' && progress < .5 ? 'watch' : 'eat';
      const meta = {kind:p.kind, style:p.style, phase, progress, elapsed:q, target:p.target, other:b || null, role:'giver',
        holding:fruit && p.hits > 0 && (phase === 'reach' || phase === 'carry' || (phase === 'enjoy' && !b && progress < .8)),
        transfer:phase === 'share' ? {from:a,to:b,progress} : null};
      const mods = new Map([[a.id, {pose,intent:meta}]]);
      if (b) mods.set(b.id, {pose:phase === 'enjoy' ? 'eat' : 'watch',intent:{...meta,role:'receiver',other:a,
        holding:phase === 'enjoy' && progress < .8, transfer:null}});
      return mods;
    }
    const last = p.parts.at(-1);
    if (last.points) walkAt(a, last, 1);
    a.moving = false;
    finish(tick, false); return empty;
  }
  return {step, cancel: () => finish(undefined, true)};
})();
