// Big Beryl rides the actual Valley road. The host owns all movement and
// decisions. Store distance along it so saves never carry an arbitrary spawn.
import {MAIN_ROAD} from './keep-sites.js';
import {baseFallen, damageHome} from './home-bases.js';
import {expeditionRunning} from './adventure.js';

const road=MAIN_ROAD.points, distances=[0];
for(let i=1;i<road.length;i++) distances.push(distances[i-1]+Math.hypot(road[i][0]-road[i-1][0],road[i][1]-road[i-1][1]));
export const ROAD_LENGTH=distances.at(-1);
export const CAPTURE=120, WINDUP=7*60, WHEEL_HITS=3;
const other=side=>side==='party'?'rivals':'party';
const sign=side=>side==='party'?1:-1;
const sideOf=p=>p.side||'party';
const close=(p,x,z,r)=>Math.hypot(p.position[0]-x,p.position[2]-z)<=r;
const endpoint=side=>side==='party'?0:ROAD_LENGTH;
const EVENTS=['muster','march','salvaged','spent','fallen'];
export function bellPose(s) {
  let i=1;
  while(i<road.length-1&&s.distance>distances[i])i++;
  const [x,z]=road[i-1],dx=road[i][0]-x,dz=road[i][1]-z;
  const u=(s.distance-distances[i-1])/(distances[i]-distances[i-1]);
  return {x:x+dx*u,z:z+dz*u,yaw:Math.atan2(dx*sign(s.owner),dz*sign(s.owner))};
}
// Off the main lane, so following the engine never spends the star by accident.
export function starPoint(s) {
  const sites=[[-7,-18],[18,7],[5,-18]];
  return sites[(s.round+(s.invader==='party'?0:2))%sites.length];
}
// The marshal keeps pace with the cart instead of pursuing every decoy.
export function guardBell(s,e) {
  if(!siegeLive(s)||s.captain!==e.id)return null;
  const {x,z,yaw}=bellPose(s);
  return [x+2.25*Math.sin(yaw),z+2.25*Math.cos(yaw)];
}
// Resolve on both sides of the wooden chassis, including when stopped.
export function clearBell(state,p,height) {
  const s=state.battle?.siege;
  if(!siegeLive(s)||state.run||expeditionRunning(state.adventure))return;
  const {x,z,yaw}=bellPose(s),dx=p[0]-x,dz=p[2]-z;
  if(dx*dx+dz*dz>8||Math.abs(p[1]-height(state,x,z))>3.7)return;
  const a=Math.sin(yaw),b=Math.cos(yaw),t=Math.max(-.52,Math.min(.52,a*dx+b*dz));
  const u=dx-t*a,v=dz-t*b,d=Math.hypot(u,v);
  if(d<1.55){p[0]=x+t*a+1.55*(d?u/d:b);p[2]=z+t*b+1.55*(d?v/d:-a);}
}
export const siegeLive=s=>s?.phase==='march';
export function newSiege(wait=1200) {
  return {phase:'muster',round:0,owner:'rivals',invader:'rivals',distance:ROAD_LENGTH,
    wait,shots:0,charge:0,capture:0,brake:0,wheel:0,blocked:false,captain:null,turns:0};
}
export function restoreSiege(saved) {
  const s=saved.battle.siege;
  if(s===undefined)return newSiege();
  const bad=()=>{throw Error('Invalid living siege');};
  if(!s||!EVENTS.includes(s.phase)||!['party','rivals'].includes(s.owner)||!['party','rivals'].includes(s.invader)||
    !Number.isFinite(s.distance)||s.distance<0||s.distance>ROAD_LENGTH||typeof s.blocked!=='boolean')bad();
  for(const [k,max] of Object.entries({round:1e9,wait:10800,shots:6,charge:WINDUP,capture:CAPTURE-1,brake:900,wheel:WHEEL_HITS,turns:1e9}))
    if(!Number.isSafeInteger(s[k])||s[k]<0||s[k]>max)bad();
  if(s.captain!==null&&(typeof s.captain!=='string'||!/^battle\d+_(?:b)?\d+_(party|rivals)_\d+$/.test(s.captain)||s.captain.length>64))bad();
  if(siegeLive(s)&&(!s.shots||!s.round||s.wait))bad();
  return Object.fromEntries(Object.keys(newSiege()).map(k=>[k,s[k]]));
}
const tell=(events,s,action,extra={})=>events.push({kind:'siege_'+action,side:s.owner,round:s.round,...extra});
function halt(s,n) { s.brake=Math.max(s.brake,n);s.charge=0; }
function turn(s,events,how) {
  s.owner=other(s.owner);s.captain=null;s.capture=0;s.charge=0;s.brake=0;s.blocked=false;
  // One bonus toll on the first hijack only. No farming by trading sides.
  if(!s.turns)s.shots=Math.min(6,s.shots+1);
  s.turns=Math.min(1e9,s.turns+1);
  tell(events,s,'turn',{how});
}
export function rallyBell(state,side,events) {
  const s=state.battle?.siege;
  if(!siegeLive(s)||side===s.owner)return;
  halt(s,12*60);
  tell(events,s,'rally');
}
export const RAM_ID='siege-beryl';
export function strikeBell(state,shot,point,height,events) {
  const s=state.battle?.siege;
  if(!siegeLive(s)||!['bolt','arrow'].includes(shot.kind))return false;
  const {x,z,yaw}=bellPose(s),[px,py,pz]=point;
  const y=py-height(state,x,z),dx=px-x,dz=pz-z;
  if(Math.hypot(dx,dz)>2.65||y<-.55||y>4.25)return false;
  const side=shot.side||state.players.find(p=>p.id===shot.ownerId)?.side;
  if(!side||side===s.owner)return false;
  const lateral=Math.abs(dx*Math.cos(yaw)-dz*Math.sin(yaw));
  if(shot.golden)turn(s,events,'gold');
  else if(y<=1.4&&lateral>.76&&s.wheel<WHEEL_HITS){
    s.wheel++;
    if(s.wheel===WHEEL_HITS)halt(s,15*60);
    tell(events,s,'wheel',{hits:s.wheel});
  }else tell(events,s,'clang');
  return true;
}

// March from the currently unrepresented keep in solo. When both teams
// have players, last round's defenders get the engine next.
function launch(state,s,ctx,events) {
  const b=state.battle, party=state.players.some(p=>sideOf(p)==='party'),rivals=state.players.some(p=>sideOf(p)==='rivals');
  const side=party&&rivals?(s.round%2?'party':'rivals'):party?'rivals':'party';
  const round=Math.min(1e9,s.round+1);
  Object.assign(s,newSiege(0),{phase:'march',owner:side,invader:side,round,
    distance:endpoint(side),shots:Math.min(6,2*round)});
  const {x,z}=bellPose(s);
  // Give an existing soldier the marshal's plumed helmet when possible.
  // Later sorties bring a stone marshal if there is squad capacity.
  const troops=state.enemies.filter(e=>e.battleRun===b.run&&e.side===side);
  let captain=troops.find(e=>close(e,x,z,17));
  if(round>1&&troops.length<16&&state.enemies.length<64){
    captain=ctx.createEnemy(ctx.nextId(state,`battle${b.run}_b${state.tick}_${side}_`),[x,ctx.terrainHeight(state,x,z),z],'golem');
    Object.assign(captain,{side,battleRun:b.run,battleWaypoint:side==='party'?1:road.length});
    state.enemies.push(captain);
  }
  s.captain=captain?.id??null;
  tell(events,s,'march',{shots:s.shots});
}
function finish(s,events,phase) {
  s.phase=phase;s.wait=phase==='salvaged'?60*55:60*32;s.captain=null;
  s.charge=s.capture=s.brake=0;s.blocked=false;
  tell(events,s,phase);
}
function actorsNear(state,s,x,z,ctx) {
  let attackers=0,defenders=0;
  for(const p of state.players){
    if(p.hp<=0||p.role!=='hero'||!close(p,x,z,4)||Math.abs(p.position[1]-ctx.terrainHeight(state,x,z))>3.5)continue;
    if(sideOf(p)===s.owner)attackers++;else defenders++;
  }
  // Commands issued to a God's Forgelings matter too. Lane soldiers cannot
  // steal the bell by themselves. The marshal can hold a boarding party off.
  for(const e of state.enemies){
    if(e.hp<=0||!close(e,x,z,4))continue;
    if(e.id===s.captain)attackers++;
    else if(e.warband){if(e.side===s.owner)attackers++;else defenders++;}
  }
  return defenders-attackers;
}
function acrossPath(e,x,z,tick,yaw) {
  if(!e.wall||e.wall.expireTick<=tick||e.kind==='sunder')return false;
  const {a,b}=e.wall,dx=b[0]-a[0],dz=b[1]-a[1];
  const t=Math.min(1,Math.max(0,((x-a[0])*dx+(z-a[1])*dz)/(dx*dx+dz*dz||1)));
  const u=a[0]+t*dx-x,v=a[1]+t*dz-z;
  return Math.hypot(u,v)<2.1&&u*Math.sin(yaw)+v*Math.cos(yaw)>-.1;
}
export function stepSiege(state,ctx,events) {
  const b=state.battle,s=b.siege;
  if(!s||state.run||state.world||!state.players.length||expeditionRunning(state.adventure))return;
  const fallen=b.bases.find(base=>baseFallen(state,base));
  if(fallen){
    if(s.phase!=='fallen'){
      finish(s,events,'fallen');s.round=0;
    }
    s.wait=fallen.fallenUntil-state.tick;
    return;
  }
  if(s.phase==='fallen'){Object.assign(s,newSiege());return;}
  if(!siegeLive(s)){
    if(s.wait>0)s.wait--;
    if(s.wait===0)launch(state,s,ctx,events);
    return;
  }
  const {x,z,yaw}=bellPose(s);
  if(s.captain&&!state.enemies.some(e=>e.id===s.captain&&e.hp>0)){
    s.captain=null;halt(s,8*60);tell(events,s,'routed');
  }
  if(!s.turns){
    const [sx,sz]=starPoint(s);
    const rescuer=p=>p.hp>0&&sideOf(p)!==s.owner&&close(p,sx,sz,2.3)&&Math.abs(p.position[1]-ctx.terrainHeight(state,sx,sz))<3;
    if(state.players.some(p=>p.role==='hero'&&rescuer(p))||state.enemies.some(e=>e.warband&&rescuer(e))){
      const stock=state.inventions.stockpiles[other(s.owner)];
      stock.starOre=Math.min(999,(stock.starOre||0)+2);
      finish(s,events,'salvaged');return;
    }
  }
  const balance=actorsNear(state,s,x,z,ctx);
  s.capture=balance>0?s.capture+1:0;
  if(s.capture===CAPTURE){turn(s,events,'board');return;}
  const stopped=state.edits.some(e=>acrossPath(e,x,z,state.tick,yaw));
  if(stopped&&!s.blocked)tell(events,s,'wall');
  s.blocked=stopped;
  if(s.brake>0){s.brake--;return;}
  if(stopped)return;
  const target=b.bases.find(base=>base.side!==s.owner),end=endpoint(target.side);
  if(s.distance!==end){
    const speed=(s.turns?2.1:1.25+.1*Math.min(s.round-1,3))*(balance<0?1.18:balance>0?.4:1);
    s.distance=Math.max(0,Math.min(ROAD_LENGTH,s.distance+sign(s.owner)*speed/60));
    if(s.distance===end)tell(events,s,'gate');
    return;
  }
  if(++s.charge<WINDUP)return;
  s.charge=0;
  // A toll cracks one live pylon. Existing repair, shields, payout, rubble
  // and rebuilding all flow through the same keep damage path as weapons.
  const part=target.parts.find(p=>p.kind==='pylon'&&p.hp>0);
  damageHome(state,(part||target).id,part?part.maxHp:200,s.owner,events);
  s.shots--;
  tell(events,s,'toll',{position:[...(part||target).position],heart:!part,shots:s.shots});
  if(target.hp<=0){finish(s,events,'fallen');s.round=0;s.wait=target.fallenUntil-state.tick;}
  else if(!s.shots)finish(s,events,'spent');
}
