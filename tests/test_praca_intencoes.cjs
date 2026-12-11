// Executa o planejador do canvas com o relógio da rodada; os alvos usam as coordenadas dos pés.
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = require('node:fs').readFileSync(process.argv[2], 'utf8');

function scene(kind = 'agua', intention = {agua:'beber', laranja:'comer', borboleta:'borboleta'}[kind], pair = false) {
  const ctx = { touches:[], releases:[], dice:0, saved:new Map(), targets:[], leaf:null, completed:[] };
  const actor = (id, x, y) => ({id,x,y,flip:false,sprite:{},habits:{traits:{},acts:{},rhythm:{pace:1}}});
  const me = actor('me', 110, 91), friend = actor(9, 40, 112);
  const actors = new Map([['me',me]]);
  const data = {place:'praca',since:100,round:100,replay_pace:1,trophy:[],team:[{mine:true,pet:11,slot:0,awake:true}],
    replay:{time:15,tracks:[{end:15}]}};
  if (pair) { actors.set(9,friend); data.team.push({mine:false,pet:9,slot:1,awake:true}); }
  data.intent_offer = {round:data.since,kind:intention,actor:11,partner:intention === 'oferecer' ? 9 : null};
  const frame = {complete:r=>ctx.completed.push(r),enabled:true,W:188,actors,props:[],data,account:21,now:15.5,tick:124};
  const t = {kind,id:'alvo',x:62,y:90,prop:{},face:true};
  if (kind === 'borboleta') Object.assign(t,{perch:[62,90],nextPerch:[70,86]});
  ctx.targets.push(t);
  const square = {targets:()=>ctx.targets, nearLeaf:()=>ctx.leaf, tug:()=>{ctx.tugged=true;}, post:(_,f)=>f.slot?[40,112]:[110,91],
    touch:(target,tick,second)=>{ctx.touches.push([target.id,tick,second]);return !ctx.busy;},
    release:(target,tick,fast)=>ctx.releases.push(fast)};
  const mod = vm.runInNewContext(source+'\npetIntent;',{
    petSquare:square,petIntentContact:()=>[-6,-5],store:{get:k=>ctx.saved.get(k),set:(k,v)=>ctx.saved.set(k,v)},
    petHash:s=>s,petRng:()=>()=>{ctx.dice++;return 0;}
  });
  const step = () => mod.step(frame);
  const trace = (limit=99) => {
    const phases=[], poses=[], roles=[]; let started=false;
    while (frame.now < limit) {
      const active=step(), m=active.get('me');
      if (m) {started=true;phases.push(m.intent.phase);poses.push(m.pose);roles.push([m.intent,active.get(9)?.intent]);}
      if (!active.size && started) break;
      frame.now+=.125;frame.tick++;
    }
    return {phases,poses,roles};
  };
  return {ctx,me,friend,data,frame,mod,step,trace};
}

for (const invalid of [
  s=>{s.data.intent_offer=null;}, s=>{s.data.intent_offer.round++;}, s=>{s.data.intent_offer.actor=327;},
  s=>{s.frame.now=14;}, s=>{s.frame.now=100;}, s=>{s.frame.enabled=false;}, s=>{s.data.trophy=['Outra conta'];},
  s=>{s.data.team[0].trophy=true;}, s=>{s.data.siege=true;}, s=>{s.data.reunion={now:true};},
  s=>{s.data.boss={place:'praca',down:false};}, s=>{s.data.replay.tracks=[];}, s=>{s.data.since=null;},
  s=>{s.data.replay.tracks[0].event=true;}, s=>{s.data.replay.tracks[0].end=24;},
  s=>{s.data.replay.tracks=[{end:15,boss:true,fate:'caiu'}];},
]) {
  const s=scene();invalid(s);assert.equal(s.step().size,0);assert.equal(s.ctx.dice,0);
}
{
  const s=scene();s.data.intent_offer=null;assert.equal(s.step().size,0);
  s.data.intent_offer={round:100,kind:'beber',actor:11,partner:null};assert.equal(s.step().size,1);
}
{
  const s=scene();s.ctx.saved.set('praca-intencao-21','21:100');assert.equal(s.step().size,0);assert.equal(s.ctx.dice,0);
}
for (const [kind,trait,phase,hits] of [['agua','sereno','pause',2],['agua','sensivel','recoil',1],
                                       ['borboleta','curioso','follow',2],['borboleta','sereno','enjoy',1]]) {
  const s=scene(kind); s.me.habits.traits[trait]=1;
  const {phases,roles,poses}=s.trace();
  assert.ok(phases.includes(phase));assert.ok(phases.includes('back'));
  assert.ok(roles.some(([r])=>r.style===trait));
  if (kind==='agua') assert.ok(poses.includes('drink'));
  assert.equal(s.ctx.touches.length,hits);assert.deepEqual(s.ctx.releases,[false]);
  assert.deepEqual(s.ctx.completed,[100]); s.step(); assert.deepEqual(s.ctx.completed,[100]);
  assert.equal(s.me.x,110);assert.equal(s.me.y,91);
}
for (const kind of ['comer','examinar']) {
  const s=scene('laranja',kind);
  const {roles,poses}=s.trace(); assert.ok(roles.some(([r])=>r.kind===kind && r.holding)); assert.ok(poses.includes('eat'));
  assert.equal(s.ctx.touches.length,1);
}
{
  const s=scene('laranja','oferecer',true);
  s.me.habits.traits.carinhoso=1;s.me.habits.acts.social=4;
  const {roles}=s.trace();
  assert.ok(roles.some(([a])=>a.kind==='oferecer'&&a.phase==='carry'&&a.holding));
  assert.ok(roles.some(([a,b])=>a.phase==='share'&&a.transfer.to===s.friend && b.role==='receiver'));
  assert.ok(roles.some(([,b])=>b?.holding));assert.equal(s.ctx.touches.length,1);
}
{
  const s=scene('laranja');
  while (!s.ctx.touches.length) {s.step();s.frame.now+=.125;s.frame.tick++;}
  s.frame.actors.set('me',{...s.me});assert.ok(s.step().size);
  s.data.team[0].trophy=true;assert.equal(s.step().size,0);assert.deepEqual(s.ctx.releases,[true]);
  s.data.team[0].trophy=false;assert.equal(s.step().size,0);assert.deepEqual(s.ctx.completed,[]);
}
{
  const s=scene('laranja','folha');s.frame.now=96.4;s.ctx.leaf={id:'folha',kind:'folha',x:110,y:112};
  const {roles}=s.trace();assert.ok(roles.some(([r])=>r.kind==='folha'));assert.equal(s.ctx.touches.length,0);
}
{
  const s=scene();s.frame.now=98;assert.equal(s.step().size,0);assert.equal(s.ctx.touches.length,0);
}

{
  const s=scene('laranja');s.me.habits.traits.teimoso=1;
  const result=s.trace();
  assert.ok(s.ctx.tugged);assert.ok(result.phases.includes('pause'));assert.equal(s.ctx.touches.length,1);
}

{
  const s=scene('laranja','oferecer',true);
  s.data.intent_offer.actor=9;s.data.intent_offer.partner=11;
  assert.equal(s.step().get('me').intent.role,'receiver');
  s.data.team.pop();assert.equal(s.step().size,0);assert.deepEqual(s.ctx.completed,[]);
}
{
  const s=scene('agua','beber',true);s.data.intent_offer.actor=9;
  assert.deepEqual([...s.step().keys()],[9]);
}

{
  const s=scene();s.frame.still=true;
  for (;s.frame.now<96;s.frame.now+=.25) assert.equal(s.step().size,0);
  assert.equal(s.me.x,110);assert.deepEqual(s.ctx.touches,[]);assert.deepEqual(s.ctx.completed,[100]);
}

{
  // Com movimento reduzido, o relógio da praça precisa continuar mesmo depois do primeiro quadro.
  const app = require('node:fs').readFileSync(require('node:path').join(require('node:path').dirname(process.argv[2]),'app.js'),'utf8');
  const animate = app.slice(app.indexOf('function petAnimate()'), app.indexOf('\n}', app.indexOf('function petAnimate()')) + 2);
  const d = {place:'praca',data:{round:100,replay_pace:1}}, seen=[];
  let poll, draws=0;
  vm.runInNewContext(animate+'\npetAnimate();',{
    S:{pet:{mine:true,pet:{scene:{place:'praca'}}}},PET:{def:d,layout:{square:true}},
    petDraw:()=>draws++,petFrame:()=>draws++,calmMotion:()=>true,setInterval:fn=>{poll=fn;return 1;},currentView:()=>'resumo',homeTab:'bichinho',
    $:()=>({parentElement:{clientWidth:320}}),document:{hidden:false},petTripOn:()=>false,petDefTime:()=>45,
    petSquareIntentions:(...args)=>seen.push(args)
  });
  poll(); assert.equal(draws,1); assert.deepEqual(seen[0].slice(0,4),[d,45,360,true]);
}
