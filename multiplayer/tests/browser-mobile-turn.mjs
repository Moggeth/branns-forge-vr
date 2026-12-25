// Built game only. Run one copy at a time on an idle machine. This measures
// desktop Chrome at a phone viewport, not the speed of a physical handset.
import assert from 'node:assert/strict';
import {BASE, launch, chooseTouchWeapon, stubUnavailableRooms, enterSoloFromPlay,
  record, save, shot, sleep} from './browser-acceptance-lib.mjs';

const slowdown = Number(process.env.TURN_CPU || 2);
assert.ok(Number.isFinite(slowdown) && slowdown >= 1);
const {browser,page} = await launch({viewport:{width:915,height:412},touch:true,deviceScaleFactor:3});
try {
  await stubUnavailableRooms(page);
  await page.route('**/api/play-performance',route=>route.abort());
  await page.goto(BASE+'/?acceptanceProbe',{waitUntil:'domcontentloaded'});
  await page.waitForFunction(()=>window.brannHarness?.state().rendererReady,null,{timeout:90000});
  const close=page.locator('.pn-close');
  if(await close.isVisible()) await close.click();
  const sharing=page.locator('#sharePerformance');
  if(await sharing.isVisible() && await sharing.isChecked()) await sharing.uncheck();
  await enterSoloFromPlay(page);
  await page.waitForFunction(()=>brannHarness.state().solo && brannHarness.state().controlsActive);
  await sleep(1100);
  await chooseTouchWeapon(page,'crossbow');
  await page.waitForFunction(()=>brannHarness.controls().weapon.tool==='crossbow');
  await page.waitForFunction(()=>{
    const d=document.querySelector('#world').brannDiagnostics().world.decorations;
    return d.groups===10 && d.fading===0;
  });
  await sleep(1400);
  const cdp=await page.context().newCDPSession(page);
  await cdp.send('Emulation.setCPUThrottlingRate',{rate:slowdown});
  const results=await page.evaluate(async()=>{
    const diag=()=>document.querySelector('#world').brannDiagnostics();
    const {renderer}=window.__brannDebug;
    const me=brannHarness.snapshot().players.find(p=>p.id===brannHarness.state().playerId);
    const [x,y,z]=me.position;
    const frame=()=>new Promise(resolve=>requestAnimationFrame(resolve));
    async function pass(n,heading,step=0){
      const gaps=[];
      let prev=await frame(),calls=0,triangles=0;
      for(let i=0;i<n;i++){
        window.__brannShotCam=[x,y+1.65,z,heading+i*step,-.075];
        const t=await frame(),render=renderer.info.render;
        gaps.push(t-prev);
        prev=t;
        calls+=render.calls;
        triangles+=render.triangles;
      }
      const sorted=[...gaps].sort((a,b)=>a-b);
      return {calls:calls/n,triangles:triangles/n,fps:1000*n/gaps.reduce((a,b)=>a+b),
        within9:gaps.filter(ms=>ms<=9).length,frames:n,p95:sorted[Math.floor(.95*n)],max:sorted.at(-1),over33:gaps.filter(ms=>ms>33.5).length};
    }
    await pass(72,0,Math.PI*2/72);
    const turn=await pass(240,0,Math.PI*4/240);
    const yard=await pass(80,0);
    const town=await pass(90,3.8);
    const {startup,graphics}=diag();
    return {turn,yard,town,graphics,ready:startup.ready,error:startup.error};
  });
  await cdp.send('Emulation.setCPUThrottlingRate',{rate:1});
  assert.equal(results.ready,true);
  assert.equal(results.error,null);
  assert.ok(results.graphics.mobile && results.turn.triangles>0 && results.town.calls>0);
  assert.deepEqual(page.errors,[]);
  await shot(page,'mobile-turn');
  record('mobile-turn','pass',{slowdown,...results});
  save('mobile-turn');
} finally {
  await browser.close();
}
