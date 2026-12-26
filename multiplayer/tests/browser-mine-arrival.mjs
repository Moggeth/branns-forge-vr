// Vite source fixture only. No room, save, WebXR or service.
import assert from 'node:assert/strict';
import {launch,BASE,shot} from './browser-acceptance-lib.mjs';
if(!['localhost','127.0.0.1'].includes(new URL(BASE).hostname)) throw Error('Use a loopback Vite server');
for(const reducedMotion of ['no-preference','reduce']){
  const {page,browser}=await launch({viewport:{width:800,height:480}});
  try{
    page.setDefaultTimeout(150000);
    await page.emulateMedia({reducedMotion});
    await page.goto(BASE+'/tests/underway-game.html?manual&seed=41');
    await page.waitForFunction(()=>document.title==='ready');
    assert.equal(await page.evaluate(()=>lab.game.diagnostics().startup.error),null);
    assert.equal(await page.evaluate(()=>matchMedia('(prefers-reduced-motion: reduce)').matches),reducedMotion==='reduce');
    await page.evaluate(async()=>{
      const {ARENA_UNDERWAYS:[site]}=await import('/shared/underways/sites.js');
      const sim=lab.sim();
      sim.addPlayer({id:'helper',name:'Helper',role:'god'});
      const result=sim.command('helper',{type:'action',seq:1,action:'forgeSummon'});
      if(!result.ok)throw Error(result.code);
      lab.surface(site.x+2,site.z+8,site.x,site.z);
      lab.advance(2);
    });
    const workerVisible=visible=>page.waitForFunction(expected=>{
      const id=lab.S().settlement.workers[0]?.id;
      return id && lab.scene().getObjectByName('Settlement '+id)?.visible===expected;
    },visible);
    await workerVisible(true);
    console.log(reducedMotion,'approach');
    if(reducedMotion==='no-preference')await shot(page,'mine-approach');
    const arrival=await page.evaluate(()=>{
      const {run,name}=lab.enter();
      return {style:run?.style,name,back:run?.back};
    });
    assert.equal(arrival.style,'mine');
    await page.waitForFunction(()=>lab.info().inside && lab.info().triangles>0);
    await workerVisible(false);
    console.log(reducedMotion,'inside',arrival.name);
    if(reducedMotion==='reduce')await shot(page,'mine-arrival');
    const distance=await page.evaluate(async back=>{
      const {slotOrigin}=await import('/shared/underways/space.js');
      const [x,z]=slotOrigin(lab.run().slot),entry=lab.dungeon().entry;
      lab.me().position=[x+entry.x,lab.me().position[1],z+entry.z];
      lab.advance(3);
      const p=lab.me().position;
      return Math.hypot(p[0]-back[0],p[2]-back[2]);
    },arrival.back);
    assert.ok(distance<.5,'return to the portal');
    await page.waitForFunction(()=>!lab.info().inside);
    await workerVisible(true);
    assert.deepEqual(page.errors,[]);
    console.log(reducedMotion,'returned, worker visible, error in metres',distance);
  }finally{await browser.close();}
}
