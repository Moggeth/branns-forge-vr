import assert from 'node:assert/strict';
import {createSimulation,loadSimulation,terrainHeight} from '../shared/simulation.js';
import {stepSiege,bellPose,starPoint,CAPTURE,ROAD_LENGTH,RAM_ID,WINDUP} from '../shared/living-siege.js';
import {bellPostAt,repairHome,shieldUp} from '../shared/home-bases.js';

const sim=createSimulation({seed:9});sim.addPlayer({id:'host'});
function run(game,n) {
  const events=[];for(let i=0;i<n;i++)events.push(...game.step());
  return events;
}
const initial=sim.checkpoint();
{
  // Match the renderer's initial gaze. Straight forward used to run directly
  // into the centre of the Heartstone after just over four metres.
  const game=loadSimulation(initial),p=game.adventureWorld().players[0];
  const [x,,z]=p.position,yaw=Math.atan2(x,z);
  for(let tick=0;tick<210;tick++){
    if(tick%12===0)assert.ok(game.command('host',{type:'input',seq:tick+1,yaw,move:{x:-Math.sin(yaw),z:-Math.cos(yaw)}}).ok);
    game.step();
  }
  assert.ok(Math.hypot(p.position[0]-x,p.position[2]-z)>17);
}
const before=run(sim,1200);
assert.equal(before.find(e=>e.kind==='battle_wave').count,6);
assert.equal(before.find(e=>e.kind==='siege_march').shots,2);
const save=sim.checkpoint();
function rig(){
  const game=loadSimulation(save),w=game.adventureWorld();
  return {game,w,s:w.battle.siege,p:w.players[0],home:w.battle.bases[0]};
}
function put(w,p,x,z) { p.position=[x,terrainHeight(w,x,z),z]; }
function hit({game,w,s},golden=false,miss=0){
  const {x,z,yaw}=bellPose(s),at=[x+1.23*Math.cos(yaw)+miss,terrainHeight(w,x,z)+.65,z-1.23*Math.sin(yaw)];
  w.projectiles.push({id:'shot',ownerId:'host',side:'party',position:at,previousPosition:[at[0],at[1],at[2]-1],kind:'bolt',golden});
  return game.projectileContact({targetId:RAM_ID,projectileId:'shot',point:at,localPoint:[0,0,0],normal:[0,0,1],localQuaternion:[0,0,0,1]});
}
{
  const {game,w,s,p}=rig();
  put(w,p,...starPoint(s));
  assert.ok(game.step().some(e=>e.kind==='siege_salvaged'));
  assert.equal(w.inventions.stockpiles.party.starOre,2);
  assert.equal(s.phase,'salvaged');
  const next=loadSimulation(game.checkpoint());
  assert.equal(next.snapshot().battle.siege.wait,3300);
  const old=starPoint(s);s.wait=1;game.step();
  assert.notDeepEqual(starPoint(s),old);
  assert.equal(s.shots,4);
  assert.equal(w.enemies.find(e=>e.id===s.captain).kind,'golem');
}
{
  const r=rig();assert.equal(hit(r,false,10).ok,false);
  assert.equal(r.s.wheel,0);
}
{
  const r=rig();
  for(let i=0;i<3;i++)assert.ok(hit(r).ok);
  assert.equal(r.s.brake,900);
  const twin=loadSimulation(r.game.checkpoint());
  run(twin,60);run(r.game,60);
  assert.deepEqual(twin.snapshot().battle,r.game.snapshot().battle);
  assert.equal(r.s.distance,ROAD_LENGTH);
  assert.ok(hit(r,true).events.some(e=>e.kind==='siege_turn'&&e.how==='gold'));
  assert.equal(r.s.owner,'party');assert.equal(r.s.shots,3);
  assert.equal(r.w.projectiles.length,0);
}
{
  const {game,w,s,p}=rig();
  s.distance=24;const {x,z}=bellPose(s);
  put(w,p,x,z+2.3);s.brake=180;
  run(game,CAPTURE-1);assert.equal(s.capture,CAPTURE-1);
  put(w,p,-29,-29);game.step();assert.equal(s.capture,0);
  put(w,p,x,z+2.3);s.brake=180;
  assert.ok(run(game,CAPTURE).some(e=>e.kind==='siege_turn'));
  assert.equal(s.owner,'party');assert.equal(s.shots,3);
}
{
  const {game,w,s,p}=rig();
  const [x,z]=bellPostAt('party');put(w,p,x+1,z);
  const r=game.command('host',{type:'action',seq:1,action:'homeBell'});
  assert.ok(r.events.some(e=>e.kind==='siege_rally'));
  assert.equal(s.brake,720);
}
{
  const {game,w,s,home}=rig();
  s.distance=0;s.shots=6;s.captain=null;
  for(let i=0;i<3;i++){s.charge=WINDUP-1;assert.ok(game.step().some(e=>e.kind==='siege_toll'));}
  assert.ok(!shieldUp(w,home));
  assert.ok(repairHome(w,home.parts.find(p=>p.kind==='pylon').id,'party',[]));
  s.charge=WINDUP-1;game.step();assert.equal(home.hp,600);
  s.charge=WINDUP-1;game.step();assert.equal(home.hp,400);
}
{
  const {game,w,s}=rig();
  w.adventure.stage='camp';const at=s.distance;run(game,30);assert.equal(s.distance,at);
  const old=structuredClone(initial);delete old.battle.siege;
  assert.equal(loadSimulation(old).snapshot().battle.siege.phase,'muster');
  for(const patch of [{distance:NaN},{phase:'cheat'},{shots:7},{owner:'ghost'},{captain:'host'},{charge:1.2}]){
    const copy=structuredClone(save);Object.assign(copy.battle.siege,patch);
    assert.throws(()=>loadSimulation(copy),/Invalid living siege/);
  }
}
{
  // Wall height/expiry is covered by the terrain tests. Exercise its live
  // capsule across the lane directly, including movement away after capture.
  const {w,s}=rig();s.distance=6;
  const {x,z}=bellPose(s);
  const wall={kind:'pick_wall',wall:{a:[x-2,z],b:[x,z-2],expireTick:w.tick+60}};
  w.edits.push(wall);
  const events=[];
  stepSiege(w,{terrainHeight},events);
  assert.equal(s.blocked,true);assert.equal(s.distance,6);
  assert.ok(events.some(e=>e.kind==='siege_wall'));
  s.owner='party';s.turns=1;s.captain=null;
  stepSiege(w,{terrainHeight},events);
  assert.equal(s.blocked,false);assert.ok(s.distance>6);
}
{
  const {w,s,p}=rig();s.phase='muster';s.wait=1;
  p.side='rivals';s.round=0;
  stepSiege(w,{terrainHeight},[]);
  assert.equal(s.invader,'party');
  const at=s.distance;w.run={};
  stepSiege(w,{terrainHeight},[]);assert.equal(s.distance,at);
}
console.log('Living Siege: walls, side changes, rescue, marshal, wheel, golden bolt, capture, rally, shields, old saves and handoff passed');
