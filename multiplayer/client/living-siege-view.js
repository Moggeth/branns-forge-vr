import {Vector3,Mesh,MeshBasicMaterial,OctahedronGeometry,AdditiveBlending} from 'three';
import {buildBeryl} from './beryl.js';
import {bellPose,starPoint,siegeLive,CAPTURE,WINDUP,ROAD_LENGTH} from '../shared/living-siege.js';
import {expeditionRunning} from '../shared/adventure.js';
import {HOME_NAMES} from '../shared/home-bases.js';

const enemyOf=side=>side==='party'?'rivals':'party';
const seconds=n=>Math.ceil(n/60)+'s';
// Guest snapshots round to 1 mm. Keep exact route arithmetic on the host.
export const atGate=s=>Math.abs(s.distance-(s.owner==='party'?ROAD_LENGTH:0))<=.0005;
export function siegeObjective(s,side,god=false) {
  if(!s||s.phase==='fallen')return null;
  if(s.phase==='muster')return {title:'The Living Siege',nextStep:'Big Beryl rolls in '+seconds(s.wait)+'. Follow the main road.',notice:'Reach the star to end the raid or steal the bell and strike back.'};
  if(!siegeLive(s))return {title:s.phase==='salvaged'?'Star recovered':'The bell falls silent',
    nextStep:'Next siege in '+seconds(s.wait)+'. Mend broken pylons with your hammer.',
    notice:'Broken pylons leave the heart exposed. Every repair buys a toll.'};
  const mine=s.owner===side;
  const notice=(mine?'Guard':'Outnumber')+' the escort within 4 m. Three shots to the wheels buy 15s. A golden bolt turns Beryl.';
  return {title:'Big Beryl · '+s.shots+(s.shots===1?' toll':' tolls'),
    nextStep:mine?'Escort Beryl to '+HOME_NAMES[enemyOf(side)]+'. Keep defenders away.':
      (god?'Send Forgelings':'Stand')+' beside the bell for 2s to steal it.'+(!s.turns?' Reach the star instead to scrap it.':''),
    notice};
}
function announcement(e,side) {
  const ours=e.side===side;
  switch(e.kind) {
    case 'siege_march':return e.round===1?'Brann denies inventing the wheels.':e.round===2?'They sent a stone marshal. Mind the hat.':'Six tolls could flatten a keep.';
    case 'siege_routed':return 'Marshal down! Eight seconds to board.';
    case 'siege_wall':return 'The wall holds. The admiral objects.';
    case 'siege_rally':return 'Counterchime! Beryl stalls for 12s.';
    case 'siege_turn':return e.how==='gold'?'One golden bolt. A change of command.':ours?'Beryl is ours! Back down the road.':'They stole Beryl! Take her back.';
    case 'siege_toll':return e.heart?'The heart cracks. 200 damage.':'A pylon falls at '+HOME_NAMES[enemyOf(e.side)]+'.';
    case 'siege_gate':return 'At the gate! Seven seconds to the first toll.';
    case 'siege_salvaged':return ours?'They took the star. Beryl is scrap.':'Beryl is scrap. Two Star Ore banked!';
    case 'siege_wheel':return e.hits===3?'Axle broken! Fifteen seconds to board.':'Wheel struck · '+e.hits+'/3';
    case 'siege_clang':return 'Aim low. Hit the wheels or use gold.';
    case 'home_siege_won':return e.winner===side?'Victory! The spoils are in the Forge.':HOME_NAMES[side]+' has fallen. We rebuild.';
    case 'home_rebuilt':return HOME_NAMES[e.side]+' rises again · Level '+e.level;
  }
}
const set=(el,text)=>{if(el.textContent!==text)el.textContent=text;};
function guide() {
  const bar=document.createElement('div');
  bar.className='siege-guide';bar.hidden=true;
  bar.innerHTML='<div><span><i>↑</i><b></b></span><span><i>↑</i><b></b></span></div><strong></strong><em></em><small role="status"></small>';
  document.getElementById('hud')?.append(bar);
  const [ram,star]=bar.querySelectorAll('span'),line=bar.querySelector('strong'),fill=bar.querySelector('em'),aside=bar.querySelector('small');
  const direction=new Vector3(),eye=new Vector3();
  function point(node,x,z,label) {
    const dx=x-eye.x,dz=z-eye.z;
    const angle=Math.atan2(direction.x*dz-direction.z*dx,direction.x*dx+direction.z*dz);
    node.firstChild.style.transform='rotate('+Math.round(angle*180/Math.PI)+'deg)';
    set(node.lastChild,label+' '+Math.round(Math.hypot(dx,dz))+'m');
  }
  function update(s,side,camera,pos,goal,message,god) {
    bar.hidden=false;
    const live=siegeLive(s),mine=side===s.owner;
    bar.dataset.friendly=String(mine);
    ram.hidden=!live;star.hidden=!live||mine||!!s.turns;
    let text='',progress=0;
    if(live){
      camera.getWorldDirection(direction);camera.getWorldPosition(eye);
      point(ram,pos.x,pos.z,mine?'Escort':'Bell');
      if(!star.hidden)point(star,...goal,'Star');
      const near=Math.hypot(pos.x-eye.x,pos.z-eye.z)<=4.2;
      if(s.capture){text=(mine?'Losing Beryl':'Boarding')+' · '+Math.floor(100*s.capture/CAPTURE)+'%';progress=s.capture/CAPTURE;}
      else if(s.blocked)text='Wall holding · '+(mine?'Clear the road':'Board now');
      else if(s.brake)text='Stalled '+seconds(s.brake)+(mine?' · Guard Beryl':near?' · Outnumber guards':' · Get close to board');
      else if(atGate(s)){text='Toll in '+seconds(WINDUP-s.charge)+' · '+s.shots+' left';progress=s.charge/WINDUP;}
      else if(mine)text='Guard Beryl · '+s.shots+' tolls';
      else if(near&&!god)text='Outnumber the guards to board';
      else text=god?'Send Forgelings to the bell':s.turns?'Stay close for 2s to steal':'Steal the bell · Star ends raid';
    }else if(s.phase==='muster')text=s.wait>720?'Defend your keep · '+seconds(s.wait):'Big Beryl marches in '+seconds(s.wait);
    else if(s.phase==='fallen')text='Keep rebuilding · '+seconds(s.wait);
    else text='Mend pylons · next raid in '+seconds(s.wait);
    set(line,text);fill.hidden=!progress;fill.style.transform='scaleX('+progress.toFixed(3)+')';
    aside.hidden=!message;if(message)set(aside,message);
  }
  return {update,hide(){bar.hidden=true;},dispose(){bar.remove();}};
}

export function createSiegeView({scene,height,sound,reduced}) {
  const kit=buildBeryl(),{root,bell,wheels,admiral,colours,crest,star,beam,ring}=kit;
  const bolt=new Mesh(new OctahedronGeometry(1),new MeshBasicMaterial({color:0xffc150,blending:AdditiveBlending,transparent:true,depthWrite:false}));
  const from=new Vector3(),to=new Vector3(),axis=new Vector3(0,1,0),ray=new Vector3();
  const objects=[root,crest,star,beam,ring,bolt],hud=guide();
  let flare=0,bail=0,lastCount=0;
  function volley(origin,destination) {
    from.copy(origin);to.copy(destination);ray.subVectors(to,from);
    if(ray.lengthSq()<.01)return;
    bolt.quaternion.setFromUnitVectors(axis,ray.normalize());
    flare=1;
  }
  for(const node of objects){node.visible=false;scene.add(node);}
  let message='',ttl=0,redraw=0,roll=0,previous=null,round=-1,impact=0,team='party';
  const pulse=colour=>{
    ring.material.color.setHex(colour);ring.position.copy(root.position);ring.position.y+=.64;impact=1;
  };
  function event(e) {
    if(!e.kind?.startsWith('siege_')&&e.kind!=='home_siege_won'&&e.kind!=='home_rebuilt')return;
    const note=announcement(e,team);
    if(note){message=note;ttl=3.7;redraw=0;}
    switch(e.kind){
      case 'siege_march':sound.horn(null,.068,[-17,-10,-5]);sound.pip();break;
      case 'siege_gate':sound.horn(null,.072,[-17,-18]);break;
      case 'siege_toll':
        sound.chord(null,[-19,-12,-5],.19,86,5);sound.roar(e.position,.09,.75);pulse(0xff632d);
        volley(root.position.clone().add(new Vector3(0,2,0)),new Vector3(...e.position).add(new Vector3(0,1.7,0)));
        break;
      case 'siege_turn':sound.chord(null,[0,7,12,24,19],.11,100,2.1);if(e.how!=='gold')sound.pip();pulse(0x66ffed);break;
      case 'siege_clang':case 'siege_wheel':sound.bell(root.position.toArray(),e.hits?2:-5,.095,1);break;
      case 'siege_routed':sound.chord(null,[5,4,-7],.075,170,1.1);break;
      case 'siege_salvaged':
        sound.shatter(null,.085);sound.chord(null,[12,7,19,24],.075,120,2);
        volley(star.position,root.position.clone().add(new Vector3(0,2.25,0)));
        pulse(0xffdf73);sound.pip(true);bail=1;break;
      case 'siege_spent':case 'siege_fallen':
        if(root.visible){sound.pip(true);bail=1;}break;
      case 'siege_wall':case 'siege_rally':sound.chord(null,[-12,-5,-12],.1,124,2);break;
    }
  }
  function update(snapshot,me,camera,dt,time,showHud) {
    const s=snapshot.battle?.siege;
    if(!s||!me||snapshot.run||snapshot.world||expeditionRunning(snapshot.adventure)){
      for(const o of objects)o.visible=false;hud.hide();previous=null;ttl=impact=flare=bail=lastCount=0;return;
    }
    team=me.side||'party';ttl-=dt;redraw-=dt;impact=Math.max(0,impact-dt*1.4);
    const live=siegeLive(s);
    // A departing bell folds away beneath its airborne admiral. Its hit
    // geometry stops participating as soon as the host resolves the raid.
    if(live&&s.round!==round)bail=0;
    if(!live)bail=Math.max(0,bail-dt*.83);
    root.visible=live||bail>0;
    root.userData.ignoreContact=!live;crest.visible=false;
    if(!live&&bail){
      const t=1-bail;
      root.scale.setScalar(Math.max(.001,1-t*t));
      admiral.position.y=3.33+(reduced?0:12*t*(1-t));
      admiral.rotation.y=t*(reduced?0:Math.PI*2);
    }
    flare=Math.max(0,flare-dt*1.8);bolt.visible=flare>0;
    if(flare){
      const mid=reduced ? .5:1-flare;
      bolt.position.lerpVectors(from,to,mid);
      bolt.position.y+=reduced?0:Math.sin(mid*Math.PI)*1.7;
      bolt.scale.set(.16,Math.min(4,from.distanceTo(to)*.32),.16);
      bolt.material.opacity=Math.min(1,flare*3);
    }
    star.visible=beam.visible=live&&!s.turns;
    ring.visible=impact>0;
    if(impact){ring.scale.setScalar(.5+(1-impact)*(reduced?2:7));ring.material.opacity=impact*.8;}
    let pos,goal;
    if(live){
      root.scale.setScalar(1);
      pos=bellPose(s);goal=starPoint(s);
      const reset=round!==s.round||previous===null||Math.abs(previous-s.distance)>3;
      const blend=reset?1:1-Math.exp(-dt*29);
      if(!reset)roll+=Math.abs(s.distance-previous)/.66;
      previous=s.distance;round=s.round;
      root.position.x+=(pos.x-root.position.x)*blend;root.position.z+=(pos.z-root.position.z)*blend;
      root.position.y+=(height(pos.x,pos.z)-root.position.y)*blend;
      const da=pos.yaw-root.rotation.y;
      root.rotation.y+=Math.atan2(Math.sin(da),Math.cos(da))*blend;
      const charge=s.charge/WINDUP;
      const count=s.charge&&!s.blocked?Math.ceil((WINDUP-s.charge)/60):0;
      if(count&&count<=3&&count!==lastCount)sound.bell(null,-5-count*2,.058,.74);
      lastCount=count;
      bell.rotation.x=reduced?0:Math.sin(time*4.3)*(.085+charge*.68+impact*.45);
      admiral.rotation.y=reduced?0:Math.sin(time*2)*.43;
      admiral.position.y=3.33+(reduced?0:.055*Math.abs(Math.sin(time*5))+impact*.31);
      for(const wheel of wheels){wheel.rotation.x=roll;wheel.rotation.z=s.wheel===3&&s.brake ? .23 : 0;}
      colours.material.color.setHex(s.owner==='party'?0x47ddff:0xff4222);
      const marshal=s.captain&&snapshot.enemies.find(e=>e.id===s.captain);
      if(marshal){
        crest.visible=true;crest.position.fromArray(marshal.position);
        crest.position.y+=marshal.kind==='golem'?3.12:2.16;crest.rotation.y=marshal.yaw;
      }
      if(star.visible){
        const [x,z]=goal,y=height(x,z);
        star.position.set(x,y+1.32+(reduced?0:.15*Math.sin(time*2)),z);
        star.rotation.y=reduced ? .42 : time*1.35;
        beam.position.set(x,y+6.6,z);
      }
    }else previous=null;
    if(!showHud)hud.hide();
    else if(redraw<=0){redraw=.065;hud.update(s,team,camera,pos,goal,ttl>0?message:'',me.role==='god');}
  }
  function dispose(){
    const materials=new Set();
    for(const o of objects){
      o.removeFromParent();o.traverse(m=>{if(m.isMesh){m.geometry.dispose();materials.add(m.material);}});
    }
    for(const mat of materials)mat.dispose();
    hud.dispose();
  }
  return {root,event,update,dispose};
}
