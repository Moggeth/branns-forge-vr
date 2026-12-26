import test from 'node:test';
import assert from 'node:assert/strict';
import {createSimulation, loadSimulation} from '../shared/simulation.js';
import {settlementView, stepSettlement} from '../shared/resources.js';
import {MATERIAL_KEYS} from '../shared/material-catalog.js';

function fixture() {
  const sim = createSimulation();
  sim.addPlayer({id:'solo', role:'god'});
  return sim;
}

test('completed encounter preserves non-reward materials and survives a JSON checkpoint exactly once', () => {
  const saved = fixture().checkpoint();
  // The last command has already recorded both removals. No combat input is needed.
  saved.settlement.encounter = {wave:1, elapsed:120, foes:[], killed:2};
  saved.settlement.stock.copper = 4;
  saved.inventions.stockpiles.party.copper = 997;
  const sim = loadSimulation(saved);
  sim.step();
  const paid = sim.checkpoint();
  for (const k of MATERIAL_KEYS) assert.ok(Number.isSafeInteger(paid.settlement.stock[k]), k);
  assert.equal(paid.settlement.stock.copper, 2);
  assert.equal(paid.inventions.stockpiles.party.copper, 999);
  const restored = loadSimulation(JSON.parse(JSON.stringify(paid)));
  restored.step();
  const next = restored.snapshot();
  assert.equal(next.settlement.completed, 1);
  for (const [k,v] of Object.entries({wood:4, stone:3, gems:1})) {
    assert.equal(next.inventions.stockpiles.party[k], saved.inventions.stockpiles.party[k] + v);
  }
});

test('stationary worker follows rising and falling terrain without losing stored cargo', () => {
  const sim = fixture();
  assert.ok(sim.command('solo',{type:'action',seq:1,action:'forgeSummon'}).ok);
  const state = sim.checkpoint(), w = state.settlement.workers[0];
  w.position = [0,0,6.5]; w.cargo = 2;
  state.settlement.stock.wood = 999;
  for (const y of [1.2,-.6]) {
    stepSettlement(state,{ground:()=>y},[]);
    assert.equal(w.phase,'store_full');
    assert.deepEqual(w.position,[0,y,6.5]);
    assert.equal(w.cargo,2);
  }
});

test('delivery transfer and reload preserve worker progress and spendable supplies', () => {
  const sim = fixture();
  for (const seq of [1,2]) assert.ok(sim.command('solo',{type:'action',seq,action:'forgeSummon'}).ok);
  for (let i=0; i<5400; i++) sim.step();
  const before = sim.snapshot();
  const stock = settlementView(before,'solo').stock;
  assert.ok(stock.wood>=10 && stock.stone>=7);
  assert.equal(before.settlement.stock.wood,0);
  assert.equal(before.inventions.stockpiles.party.wood,stock.wood);
  assert.ok(before.harvestedTrees.some(t=>t.cuts===3) && before.deposits.some(d=>d.depleted));
  const live = loadSimulation(sim.checkpoint());
  for (const game of [sim,live]) {
    assert.ok(game.command('solo',{type:'action',seq:3,action:'forgeDefend'}).ok);
    assert.ok(game.command('solo',{type:'action',seq:4,action:'forgeUpgrade'}).ok);
    const remaining = settlementView(game.snapshot(),'solo').stock;
    assert.equal(remaining.wood,stock.wood-10);
    assert.equal(remaining.stone,stock.stone-7);
    for (let i=0; i<300; i++) game.step();
  }
  assert.deepEqual(live.snapshot().settlement,sim.snapshot().settlement);
  assert.deepEqual(live.snapshot().inventions.stockpiles,sim.snapshot().inventions.stockpiles);
});

test('expedition charges pending and stored supplies once without touching rivals', () => {
  const saved=fixture().checkpoint();
  saved.settlement.stock.wood=1;
  Object.assign(saved.inventions.stockpiles.party,{wood:20,stone:20});
  saved.inventions.stockpiles.rivals.wood=99;
  const sim=loadSimulation(saved);
  assert.ok(sim.command('solo',{type:'adventure',seq:1,action:'start'}).ok);
  const before=settlementView(sim.snapshot(),'solo');
  assert.ok(before.actions.find(a=>a.action==='forgeContribute').enabled);
  const action={type:'action',seq:2,action:'forgeContribute'};
  assert.ok(sim.command('solo',action).ok);
  const after=sim.snapshot();
  for(const k of ['wood','stone']){
    assert.equal(after.adventure.stock[k],after.adventure.need[k]);
    assert.equal(settlementView(after,'solo').stock[k],before.stock[k]-after.adventure.need[k]);
  }
  assert.equal(after.settlement.stock.wood,0);
  assert.equal(after.inventions.stockpiles.rivals.wood,99);
  assert.equal(sim.command('solo',action).code,'duplicate_sequence');
  assert.equal(sim.command('solo',{...action,seq:3}).code,'not_needed');
  assert.deepEqual(settlementView(sim.snapshot(),'solo').stock,settlementView(after,'solo').stock);
});
