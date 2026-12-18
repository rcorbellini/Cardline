import assert from 'node:assert/strict';
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join } from 'node:path';
import { sampleActor, petManifest } from './actor.mjs';

const read = file => readFileSync(join(process.argv[2], file));
const plan = JSON.parse(read('manifest.json'));
assert.equal(plan.kind, 'actor');
assert.equal(plan.version, 1);
for (const {file} of Object.values(plan.parts)) {
  assert.match(file, /^part-[a-z][a-z0-9_-]*\.png$/);
  assert.equal(createHash('sha256').update(read(file)).digest('hex'), plan.hashes[file]);
}
for (const clip of ['idle','walk','attack','cast','hit','fall']) {
  for (const pose of plan.clips[clip]) {
    const at = pose.start * 1000 / plan.fps;
    const right = sampleActor(plan, clip, at);
    const left = sampleActor(plan, clip, at, -1);
    assert.equal(right.cue, pose.cue);
    for (const [k,[x,y]] of Object.entries(right.anchors)) assert.deepEqual(left.anchors[k], [-x,y]);
  }
}
for (const clip of ['attack','cast']) assert.equal(sampleActor(plan, clip, 2500, 1, 2500).cue, 'impact');
console.log('Peças, poses, espelhamento e impactos conferidos.');

const model = petManifest(plan);
const power = model.animations.power;
const launch = model.frames[power.frames[power.releaseFrame]].anchors.projectile;
assert.ok(launch, 'O poder precisa de uma âncora launch ou projectile.');
if (process.argv[3]) {
  const dest = process.argv[3];
  mkdirSync(dest);
  for (const {file} of Object.values(plan.parts)) writeFileSync(join(dest, file), read(file));
  writeFileSync(join(dest, 'manifest.json'), JSON.stringify(model));
  console.log('Modelo de teste pronto para petLayers em', dest);
}
