// Five simulated minutes, same Valley seed and no contact injection. Only the
// hero's movement changes. Run with node tests/living-siege-outcomes.mjs.
import assert from 'node:assert/strict';
import {createSimulation,loadSimulation} from '../shared/simulation.js';
import {starPoint} from '../shared/living-siege.js';

function play(route) {
  const sim=createSimulation({seed:9});
  sim.addPlayer({id:'host'});
  const w=sim.adventureWorld(),hero=w.players[0],s=w.battle.siege;
  const minimumPylons=[3,3],actions=[];
  const start=performance.now();
  let gate=false;
  for(let tick=1;tick<=18000;tick++){
    if(route!=='idle'&&tick%10===1){
      let goal;
      if(!gate)goal=[-18.24,-20.1];
      else if(route==='star'&&s.phase==='march'&&s.owner==='rivals')goal=starPoint(s);
      else if(route==='gate')goal=[-18.24,-20.1];
      const [x,,z]=hero.position,dx=goal?goal[0]-x:0,dz=goal?goal[1]-z:0;
      const d=Math.hypot(dx,dz),ratio=d>1?1/d:0;
      if(!gate&&d<=1)gate=true;
      assert.ok(sim.command('host',{type:'input',seq:tick,yaw:Math.atan2(-dx,-dz),move:{x:dx*ratio,z:dz*ratio}}).ok);
    }
    const events=sim.step();
    for(const e of events)if(['siege_turn','siege_salvaged','home_shield_down','home_siege_won'].includes(e.kind))
      actions.push([+(tick/60).toFixed(1),e.kind,e.winner||e.side]);
    if(tick%2400===0)loadSimulation(sim.checkpoint());
    w.battle.bases.forEach((b,j)=>{
      const standing=b.parts.filter(p=>p.kind==='pylon'&&p.hp>0).length;
      minimumPylons[j]=Math.min(minimumPylons[j],standing);
    });
  }
  const result={route,minimumPylons,hp:w.battle.bases.map(b=>b.hp),winner:w.battle.winner,ore:w.inventions.stockpiles.party.starOre,actions};
  console.log(JSON.stringify({...result,ms:Math.round(performance.now()-start)}));
  return result;
}
const idle=play('idle'),gate=play('gate'),star=play('star');
assert.equal(idle.winner,'rivals');
assert.ok(gate.actions.some(([,kind,side])=>kind==='siege_turn'&&side==='party'));
assert.equal(gate.minimumPylons[1],0);
assert.ok(star.ore>=4);
assert.equal(star.minimumPylons[0],3);
assert.equal(star.minimumPylons[1],3);
