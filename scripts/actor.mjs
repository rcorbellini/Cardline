// Relógio de prévia para os desenhistas. Os tempos de combate vêm do jogo.
export function sampleActor(plan, clip, ms, facing = 1, impactMs = null) {
  const poses = plan.clips[clip];
  const hit = poses.find(p => p.cue === 'impact');
  const end = poses.at(-1).start + poses.at(-1).ticks;
  const elapsed = impactMs != null && hit ? (ms - impactMs) * plan.fps / 1000 + hit.start : ms * plan.fps / 1000;
  const tick = Math.max(0, Math.floor(elapsed));
  const t = ['idle', 'walk'].includes(clip) ? tick % end : Math.min(tick, end - 1);
  const pose = poses.find(p => t >= p.start && t < p.start + p.ticks);
  const relative = ([x,y]) => [(x - plan.feet[0]) * facing, y - plan.feet[1]];
  const anchors = Object.fromEntries(Object.entries(pose.anchors).map(([k,v]) => [k, relative(v)]));
  const parts = Object.entries(pose.at).map(([id,v]) => ({...plan.parts[id], at: relative(v), facing}));
  return {cue: pose.cue, anchors, parts};
}

// Traduz as peças para o compositor existente, mantendo as texturas independentes.
export function petManifest(plan) {
  const frames = [], animations = {};
  const planes = ['far', 'floor', 'ground', 'body', 'air'];
  const layers = Object.entries(plan.parts).map(([id, part], i) => ({
    id, src: part.file, anchor: 'piece_' + id, plane: part.plane,
    z: planes.indexOf(part.plane) * 10 + i / (1 + Object.keys(plan.parts).length),
    ...(part.plane === 'body' ? {} : {when: {effects: true}}),
  }));
  for (const [clip, poses] of Object.entries(plan.clips)) {
    const seq = {frames: [], loop: ['idle', 'walk'].includes(clip)};
    for (const pose of poses) {
      const anchors = {...pose.anchors};
      if (anchors.launch) anchors.projectile = anchors.launch;
      for (const layer of layers) anchors[layer.anchor] = pose.at[layer.id] || {visible: false};
      if (pose.cue) seq[pose.cue + 'Frame'] = seq.frames.length;
      if (!Number.isInteger(pose.ticks) || pose.ticks < 1 || pose.ticks > 4096) throw Error('Confira a duração.');
      const index = frames.push({anchors}) - 1;
      for (let i = 0; i < pose.ticks; i++) seq.frames.push(index);
    }
    if (clip === 'attack') seq.releaseFrame ??= seq.impactFrame;
    animations[clip] = seq;
  }
  animations.power ??= animations.cast;
  animations.critical ??= animations.attack;
  animations.hurt ??= animations.hit;
  return {frameSize: Math.max(...plan.size), origin: plan.feet, frameCount: frames.length,
    frameDurationMs: 1000 / plan.fps, frames, layers, animations};
}
