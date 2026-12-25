// Big Beryl. Each rigid moving assembly is one vertex-coloured draw.
import * as T from 'three';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {RAM_ID} from '../shared/living-siege.js';

const brass=0xe59939,trim=0xffdf84,bronze=0xac5420,wood=0x713624,umber=0x452325,
  iron=0x242638,steel=0x595469,ivory=0xfff1cd,red=0xc22c30;
function kit(material) {
  let parts=[];
  function piece(g,c,x,y,z,rx=0,ry=0,rz=0){
    if(g.index)g=g.toNonIndexed();
    g.deleteAttribute('uv');
    g.rotateX(rx);g.rotateZ(rz);g.rotateY(ry);g.translate(x,y,z);
    const count=g.attributes.position.count,colors=new Float32Array(count*3),col=new T.Color(c);
    for(let i=0;i<count;i++)col.toArray(colors,i*3);
    g.setAttribute('color',new T.BufferAttribute(colors,3));parts.push(g);
  }
  function block(c,w,h,d,...at){piece(new T.BoxGeometry(w,h,d),c,...at);}
  function drum(c,r,base,h,...at){piece(new T.CylinderGeometry(r,base,h,16),c,...at);}
  function gem(c,w,h,d,...at){piece(new T.OctahedronGeometry(1).scale(w,h,d),c,...at);}
  function orb(c,w,h,d,...at){piece(new T.SphereGeometry(1,12,8).scale(w,h,d),c,...at);}
  function mesh(name,mat=material){
    const m=new T.Mesh(mergeGeometries(parts),mat);m.name=name;
    for(const p of parts)p.dispose();parts=[];return m;
  }
  return {block,drum,gem,orb,piece,mesh};
}
const half=Math.PI/2;
export function buildBeryl() {
  const mat=new T.MeshStandardMaterial({vertexColors:true,metalness:.32,roughness:.5,side:T.DoubleSide});
  const {block,drum,gem,orb,piece,mesh}=kit(mat);
  const root=new T.Group();root.name='Big Beryl';root.userData.targetId=RAM_ID;
  for(const i of [-1,1]){
    block(wood,.32,.28,3.18,i*.82,.83,0);
    block(umber,2.25,.26,.27,0,.88,1.24*i);
    block(brass,2.32,.055,.29,0,.94,1.24*i);
    block(iron,.27,2.5,.32,1.09*i,2.01,0);
    block(wood,.29,2.42,.18,1.09*i,2,.08);
    for(const k of [-1,1]){
      block(wood,.21,2.44,.23,1.02*i,1.98,k*.58,-k*.48);
      block(iron,.34,.31,.38,i*.82,.83,1.49*k);
      gem(trim,.12,.12,.12,i*.82,.83,1.69*k);
      drum(bronze,.12,.14,.36,i*1.12,.66,k*.97,0,0,half);
    }
    for(const y of [1.34,2.8,3.2])block(brass,.34,.13,.43,1.09*i,y,0);
    drum(iron,.23,.23,.38,i*1.16,3.18,0,0,0,half);
    drum(brass,.16,.19,.15,i*1.39,3.18,0,0,0,half);
    gem(trim,.13,.44,.13,i*1.1,3.61,0);
    // Hand-hammered wing ornament on both ends of the ram.
    for(const d of [-1,1])for(let j=0;j<3;j++)
      gem(j===1?trim:brass,.33-j*.04,.12,.075,d*(.56-j*.045),1.03+j*.14,i*1.41,0,0,d*(.25+j*.17));
    block(iron,.62,.62,.14,0,1.05,i*1.4,0,0,Math.PI/4);
    gem(trim,.33,.33,.12,0,1.05,i*1.5);
  }
  block(umber,2.66,.25,.32,0,3.18,0);
  block(brass,2.42,.055,.35,0,3.27,0);
  root.add(mesh('Oak and iron carriage'));
  const wheels=[];
  for(const i of [-1,1])for(const k of [-1,1]){
    for(let j=0;j<5;j++)block(wood,.16,.095,1.16,0,0,0,j*Math.PI/5);
    for(const [r,w,c] of [[.57,.092,iron],[.47,.056,brass],[.615,.018,steel]])
      piece(new T.TorusGeometry(r,w,6,20),c,0,0,0,0,half);
    drum(iron,.22,.22,.24,0,0,0,0,0,half);
    drum(brass,.13,.18,.18,i*.16,0,0,0,0,-i*half);
    for(let j=0;j<10;j++)gem(trim,.04,.034,.034,i*.085,.565*Math.cos(j*.6283),.565*Math.sin(j*.6283));
    const m=mesh('Spoked wheel');m.position.set(i*1.17,.66,k*.97);root.add(m);wheels.push(m);
  }
  const profile=[[.001,-.15],[.29,-.15],[.47,-.23],[.54,-.35],[.58,-.68],[.7,-1.13],[.9,-1.38],[.94,-1.49],[.79,-1.49],[.59,-1.18],[.46,-.6],[.001,-.53]];
  piece(new T.LatheGeometry(profile.map(([r,y])=>new T.Vector2(r,y)).reverse(),32),brass,0,0,0);
  for(const [y,r,c] of [[-.27,.49,trim],[-.44,.552,bronze],[-.52,.568,trim],[-1.13,.705,bronze],[-1.21,.77,trim],[-1.46,.92,trim]])
    piece(new T.TorusGeometry(r,.034,6,32),c,0,y,0,half);
  for(let j=0;j<12;j++){
    const a=j*Math.PI/6;
    gem(umber,.113,.23,.067,Math.sin(a)*.63,-.83,Math.cos(a)*.63,-.25,a);
    gem(trim,.061,.14,.054,Math.sin(a)*.67,-.83,Math.cos(a)*.67,-.25,a);
  }
  drum(iron,.065,.065,1.48,0,-.88,0);
  orb(bronze,.17,.19,.17,0,-1.65,0);
  const bell=mesh('Beryl • tuned to a low G');bell.position.y=3.15;root.add(bell);
  // The absurdly small admiral rides the yoke. A gilded beak and a feather
  // twice as tall as his helmet read even when viewed from the gate.
  orb(ivory,.34,.34,.36,0,.32,0);
  orb(iron,.34,.22,.36,0,.52,0);
  drum(brass,.37,.39,.065,0,.51,0);
  for(const d of [-1,1]){
    orb(iron,.038,.06,.04,d*.135,.378,.326);
    orb(trim,.115,.145,.21,d*.31,.25,0,-.36);
    orb(brass,.09,.045,.132,d*.13,.018,.15);
  }
  drum(0xff731c,.01,.117,.21,0,.29,.41,half);
  gem(red,.115,.29,.115,0,.869,-.088,-.49);
  gem(red,.094,.18,.16,0,.985,-.28,-1.03);
  const admiral=mesh('Admiral Pip');admiral.position.y=3.33;root.add(admiral);
  for(const d of [-1,1]){
    gem(0xffffff,.205,.205,.105,0,1.05,d*1.58);
    block(0xffffff,.39,.88,.07,d*.72,2.75,-.18);
    gem(0xffffff,.2,.26,.05,d*.72,2.32,-.18);
  }
  const colours=mesh('Company colours',new T.MeshBasicMaterial({color:0xff5537}));root.add(colours);
  // Red plume and gold ring above the captain.
  piece(new T.TorusGeometry(.32,.048,6,16),trim,0,0,0,half);
  for(let j=-1;j<=1;j++)gem(j?red:brass,.09,.29,.075,j*.13,.25,0,0,0,-j*.47);
  const crest=mesh('Marshal Rattle');
  for(let i=0;i<4;i++)gem(i%2?0xffb51f:0xfff2a3,.11,i===0?.78:.54,.12,0,0,0,0,0,i*Math.PI/4);
  gem(0xffefb0,.27,.33,.27,0,0,0);
  piece(new T.TorusGeometry(.63,.018,5,30),0xffad26,0,0,0,.38);
  const star=mesh('Fallen star',new T.MeshBasicMaterial({vertexColors:true}));
  const beam=new T.Mesh(new T.CylinderGeometry(.04,.21,13,8),new T.MeshBasicMaterial({color:0xffcf61,transparent:true,opacity:.32,depthWrite:false,blending:T.AdditiveBlending}));
  const ring=new T.Mesh(new T.RingGeometry(.915,1,48),new T.MeshBasicMaterial({side:T.DoubleSide,transparent:true,depthWrite:false}));
  ring.rotation.x=-half;
  return {root,bell,wheels,admiral,colours,crest,star,beam,ring};
}
