'use strict';
const fs=require('node:fs'),path=require('node:path'),zlib=require('node:zlib');
// The dictionary supplies pronunciation. Spelling only locates those sounds
// inside ElevenLabs' measured character spans. A diphthong gets two poses.
const forms={
  AA:'a o ah',AE:'a ai',AH:'a e i o u ou io',AO:'o a au aw ough oa',AW:'ou ow',AY:'i y ie igh ei uy',
  EH:'e ea a ai',ER:'er ir ur ear or ar ro',EY:'a ai ay ei eigh ey ea',IH:'i y e ui',IY:'i e ee ea ie ei ey y',
  OW:'o oa ow oe ough eau',OY:'oy oi',UH:'u oo ou',UW:'u oo ue ew ou ough o',
  B:'b bb',CH:'ch tch t',D:'d dd ed',DH:'th',F:'f ff ph gh',G:'g gg gh gu',
  HH:'h wh',JH:'j g ge dge',K:'k c ck ch qu q',L:'l ll le',M:'m mm mb mn',
  N:'n nn kn gn',NG:'ng n',P:'p pp',R:'r rr wr rh',S:'s ss c ce sc',SH:'sh ti ci ssi',
  T:'t tt ed',TH:'th',V:'v ve f',W:'w wh u',Y:'y i',Z:'z zz s se',ZH:'s si ge',
  'W AH':'o', 'K S':'x', 'G Z':'x', 'K W':'qu', 'Y UW':'u ew eu', 'AH L':'le', 'AH M':'m',
};
const vis={
  AA:'A',AE:'A',AH:'A',AO:'O',AW:'A U',AY:'A I',EH:'E',ER:'U',EY:'E I',IH:'I',IY:'I',OW:'O U',OY:'O I',UH:'U',UW:'U',
  B:'MBP',CH:'CH',D:'L',DH:'L',F:'FV',G:'K',HH:'audio',JH:'CH',K:'K',L:'L',M:'MBP',N:'L',NG:'K',P:'MBP',R:'U',
  S:'S',SH:'CH',T:'L',TH:'L',V:'FV',W:'U',Y:'Y',Z:'S',ZH:'CH'
};
for(const code in forms) forms[code]=new Set(forms[code].split(' '));
let dictionary;
function loadDictionary() {
  const raw=zlib.brotliDecompressSync(fs.readFileSync(path.join(__dirname,'data-assets/cmudict/cmudict.dict.br')));
  const map=new Map();
  for(const line of raw.toString('utf8').split('\n')) {
    const space=line.indexOf(' ');
    if(space<1) continue;
    const word=line.slice(0,space);
    if(!/^[a-z]+(?:'[a-z]+)*$/.test(word)) continue; // use the primary reading
    map.set(word,line.slice(space+1).split('#')[0].trim());
  }
  dictionary=map;
}
// Shortest-path alignment with cheap common graphemes, explicit silent
// letters, and a bounded fallback for names with unusual spelling.
function align(word, phones) {
  const n=word.length, m=phones.length;
  const grid=Array.from({length:m+1},()=>Array(n+1));
  grid[0][0]={cost:0};
  for(let p=0;p<=m;p++) for(let i=0;i<n;i++) {
    const from=grid[p][i];
    if(!from) continue;
    function take(next,end,cost) {
      if(!grid[next][end] || grid[next][end].cost>from.cost+cost)
        grid[next][end]={cost:from.cost+cost,p,i};
    }
    const silent=word[i]==="'" || (i===n-1 && word[i]==='e') || (i && word[i]===word[i-1]);
    take(p,i+1,silent?.16:2.3);
    for(let k=1;k<=Math.min(2,m-p);k++) {
      const code=phones.slice(p,p+k).join(' ');
      for(let end=i+1;end<=Math.min(n,i+5);end++) {
        const letters=word.slice(i,end);
        const cost=forms[code]?.has(letters) ? .05 : 3.4+(end-i-1)*.56+(k-1)*3;
        take(p+k,end,cost);
      }
    }
  }
  if(!grid[m][n]) return [];
  const groups=[];
  for(let p=m,i=n;i>0;) {
    const prev=grid[p][i];
    if(prev.p<p) {
      const shapes=phones.slice(prev.p,p).flatMap(phone=>vis[phone].split(' '));
      const length=(i-prev.i)/shapes.length;
      groups.push(shapes.map((v,j)=>[prev.i+j*length,prev.i+(j+1)*length,v]));
    }
    p=prev.p;i=prev.i;
  }
  return groups.reverse().flat();
}
function pronunciations(text, known, log=()=>{}) {
  if(!dictionary) {
    try {loadDictionary();}
    catch {dictionary=new Map();log('BRANN pronunciation dictionary unavailable; using spelling rules');}
  }
  const terms={};
  for(const [raw] of text.toLowerCase().matchAll(/[a-z]+(?:['’][a-z]+)*/g)) {
    const word=raw.replace(/’/g,"'");
    if(known.has(word) || !dictionary.has(word)) continue;
    const phones=dictionary.get(word).replace(/[012]/g,'').split(/\s+/);
    if(!phones.every(p=>Object.hasOwn(vis,p))) continue;
    const parts=align(word,phones);
    if(parts.length) {known.add(word);terms[word]=parts;}
  }
  return terms;
}
module.exports={pronunciations};
