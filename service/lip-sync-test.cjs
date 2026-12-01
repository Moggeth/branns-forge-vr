'use strict';
const {test}=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),{EventEmitter}=require('node:events');
const {Timeline,units,analysePcm}=require('./public/lip-sync');
const {AlignedVoice,defaultVoice,voices}=require('./aligned-voice');
test('stock accounts select George or Eldrin without replaying any audible line',t=>{
  const original=process.env.BRANN_ELEVENLABS_VOICE_ID;
  delete process.env.BRANN_ELEVENLABS_VOICE_ID;
  t.after(()=>{if(original===undefined) delete process.env.BRANN_ELEVENLABS_VOICE_ID;else process.env.BRANN_ELEVENLABS_VOICE_ID=original;});
  const sockets=[];
  class Socket extends EventEmitter {
    constructor(url){super();sockets.push(this);this.voice=new URL(url).pathname.split('/')[3];this.readyState=0;this.sent=[];}
    open(){this.readyState=1;this.emit('open');}
    send(msg){this.sent.push(JSON.parse(msg));}
    terminate(){this.readyState=3;this.emit('close');}
    receive(data){this.emit('message',JSON.stringify(data));}
  }
  const play=()=>{
    const v=new AlignedVoice(Socket,()=>{});
    v.event({type:'session.output_transcript.delta',delta:'Strike the ',start_ms:100,end_ms:200});
    const s=sockets.at(-1);s.open();return [v,s];
  };
  const missing={error:'voice_id_does_not_exist'};
  let [v,s]=play();
  assert.equal(s.voice,'JBFqnCBsd6RMkjVDRZzb');
  // A valid George account never opens another provider connection.
  s.receive({audio:'AAA='});assert.equal(sockets.length,1);v.close();
  [v,s]=play();
  v.event({type:'session.output_transcript.delta',delta:'i',start_ms:200,end_ms:230});
  s.receive(missing);
  const alternate=sockets.at(-1);assert.equal(alternate.voice,'6WwXjDDEMyNmFG95zycZ');
  v.event({type:'session.output_transcript.delta',delta:'ron.',start_ms:230,end_ms:320});
  v.sendWords(true);alternate.open();
  assert.deepEqual(alternate.sent.map(p=>p.text),[' ','Strike the iron.']);
  assert.equal(alternate.sent.at(-1).flush,true);
  s.receive({audio:'AAA='});assert.equal(v.queue.length,0,'late audio from the refused socket cannot play');
  alternate.receive({audio:'AAA='});assert.equal(v.queue.length,1);v.close();
  for(const scenario of ['partial audio','unrelated provider error','explicit missing voice']){
    if(scenario.startsWith('explicit')) process.env.BRANN_ELEVENLABS_VOICE_ID='selected-test-id';
    [v,s]=play();const count=sockets.length;
    if(scenario==='partial audio') s.receive({audio:'AAA='});
    if(scenario.startsWith('explicit')) assert.equal(s.voice,'selected-test-id');
    s.receive(scenario==='unrelated provider error'?{error:'quota_exceeded'}:missing);
    assert.ok(v.closed);assert.equal(sockets.length,count);
    if(scenario!=='unrelated provider error') assert.equal(v.failureReason,'voice unavailable');
  }
});
function alignment(text,start,step=80) {
  return {chars:Array.from(text),charStartTimesMs:Array.from(text,(_,i)=>start+i*step),charDurationsMs:Array.from(text,()=>step)};
}
test('Tomás Spanish spelling distinguishes silent letters, closures, sibilants and tongue; Brann speaks English',()=>{
  const vis=(t,l)=>units(Array.from(t),l).map(e=>e[2]).join(' ');
  assert.equal(vis('hoy que guitarra pingüino','es'),'O I K E K I L A L A MBP I L K U I L O');
  assert.equal(vis('ch ll rr ce za yo y','es'),'CH Y L S E S A Y O I');
  assert.equal(vis('v','en'),'FV');assert.equal(vis('v','es'),'MBP');
  assert.equal(vis('phone','en'),'FV O L');assert.equal(vis('steel','en'),'S L I L');
});
test('English dictionary anchors irregular phones and diphthongs to measured characters',()=>{
  const {pronunciations}=require('./english-visemes'),seen=new Set();
  const words=pronunciations("forge ore iron one rough knight through welcome anvil Brannxyz",seen);
  assert.equal(words.brannxyz,undefined);
  assert.deepEqual(words.rough.at(-1),[3,5,'FV']);
  assert.ok(words.knight.every(p=>p[2]!=='K'));
  assert.equal(words.through.at(-1)[2],'U');
  assert.deepEqual(words.one[0],[0,.5,'U']);assert.deepEqual(words.iron.slice(0,2).map(p=>p[2]),['A','I']);
  assert.deepEqual(pronunciations('one',seen),{});
  const timeline=new Timeline(new Map(Object.entries(words)));
  timeline.add(alignment('rough',0,100),4,'en');
  assert.deepEqual(timeline.labels.at(-1),{v:'FV',a:4.3,b:4.5});
  assert.ok(timeline.window(4.35,1)[0][2]>.95);
});
test('200 Hz track holds closures, leads audio, closes through pauses and scales stressed vowels',()=>{
  const t=new Timeline();
  t.add({characters:['a','m','o','a'],character_start_times_seconds:[.1,.35,.37,.85],character_end_times_seconds:[.25,.365,.49,1.1]},0,'es',1.2);
  t.audio(.1,.15,[0,0,0,0,0],.05);t.audio(.85,.25,[0,0,0,0,0],.95);
  const a=t.window(0,240);
  assert.ok(a[63][4]>.97 && a[63][0]<.01,'a short m must press firmly before its acoustic onset');
  assert.ok(a.filter(p=>p[4]>.5).length>=12,'visible closure across at least 60 ms after smoothing');
  assert.ok(a[31][0]<a[185][0]-.2,'stress widens jaw');
  assert.ok(a[79][1]<-.25,'O puckers');
  assert.deepEqual(a[134],[0,0,0,0,0]);
  assert.ok(a[55][4]>.8,'short gap blends adjacent shapes');
});
test('Flash chunks maintain their scheduled offset and split digraphs are joined across chunk boundaries',()=>{
  const t=new Timeline();
  t.add(alignment('c',0),2,'es',.08);
  t.add({characters:['h','o'],char_start_times_ms:[0,80],char_durations_ms:[80,80]},2.08,'es',.16);
  assert.equal(t.labels[0].v,'CH');assert.ok(Math.abs(t.labels[0].b-2.16)<1e-8);
  assert.ok(t.window(2.02,1)[0][2]>.85);
  assert.deepEqual(t.window(1.5,1)[0],[0,0,0,0,0]);
});
test('FFT fallback recovers distinct front/back vowel energy, teeth on hiss and rests',()=>{
  const rate=24000;
  const capture=(partials,amp)=>{
    const t=new Timeline(),data=new Float32Array(rate/2);
    for(let i=0;i<data.length;i++) data[i]=partials.reduce((a,h)=>a+Math.sin(2*Math.PI*i*h/rate),0)*amp;
    analysePcm(data,rate,t,0);
    return t.window(.2,1)[0];
  };
  const front=capture([450,2300],.14), back=capture([450,1150],.14), hiss=capture([4800,5100],.14);
  assert.ok(front[1]>.45 && back[1]<-.45);assert.ok(hiss[2]>.9);assert.deepEqual(capture([450],0),[0,0,0,0,0]);
});
test('local session streams only assistant text through Flash; closes stale audio on interruption and enforces stream ownership',async t=>{
  const {mountForge}=require('./forge'),express=require('express');
  const env=['OPENAI_API_KEY','ELEVENLABS_API_KEY','BRANN_SPEECH_PROVIDER'].map(key=>[key,process.env[key]]);
  process.env.OPENAI_API_KEY='test';process.env.ELEVENLABS_API_KEY='fixture';delete process.env.BRANN_SPEECH_PROVIDER;
  t.after(()=>{for(const [k,v] of env) {if(v===undefined) delete process.env[k];else process.env[k]=v;}});
  assert.equal(defaultVoice(),'elevenlabs');assert.ok(voices().includes('vesper'));
  process.env.BRANN_SPEECH_PROVIDER='live';assert.equal(defaultVoice(),'vesper');
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'brann-mouth-'));
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
  const sockets=[];
  class Socket extends EventEmitter {
    constructor(url){super();this.url=url;this.sent=[];this.readyState=0;sockets.push(this);setImmediate(()=>{if(this.readyState!==3){this.readyState=1;this.emit('open');}});}
    send(raw){this.sent.push(JSON.parse(raw));}
    close(){this.readyState=3;this.emit('close');}
    terminate(){this.close();}
  }
  const app=express();
  const forge=mountForge(app,{directory:dir,log:()=>{},express,WebSocketImpl:Socket,fetchImpl:async()=>({ok:true,json:async()=>({session:{id:'test'},transport:{sdp:'v=0'}})})});
  const server=app.listen(0,'127.0.0.1');await new Promise(r=>server.once('listening',r));
  t.after(()=>{for(const s of sockets)s.close();server.closeAllConnections();server.close();});
  const origin='http://127.0.0.1:'+server.address().port,headers={'Content-Type':'application/json','x-forge-token':forge.token};
  const open=await fetch(origin+'/api/forge/session',{method:'POST',headers,body:JSON.stringify({sdp:'v=0',voice:'elevenlabs'})});
  assert.equal(open.status,201);assert.equal((await open.json()).session.aligned,true);
  const url=origin+'/api/forge/session/test/aligned-speech';
  assert.equal((await fetch(url,{headers:{'x-forge-token':forge.issuePlayerToken()}})).status,403);
  const stream=await fetch(url,{headers}),reader=stream.body.getReader();
  assert.equal(stream.status,200);
  const live=sockets[0];
  const assistant={type:'session.output_transcript.delta',delta:'At the forge ',event_id:'abcd',start_ms:100,end_ms:500};
  live.emit('message',JSON.stringify(assistant));live.emit('message',JSON.stringify(assistant));
  await new Promise(setImmediate);
  const voice=sockets[1];assert.match(voice.url,/eleven_flash_v2_5/);assert.match(voice.url,/pcm_24000/);
  assert.deepEqual(voice.sent.map(x=>x.text),[' ','At the forge ']);
  voice.emit('message',JSON.stringify({audio:'AAAAAA==',normalizedAlignment:alignment('a',0)}));
  const packet=JSON.parse(new TextDecoder().decode((await reader.read()).value));assert.equal(packet.audio,'AAAAAA==');assert.equal(packet.words.forge[0][2],'FV');
  live.emit('message',JSON.stringify({type:'session.input_transcript.delta',delta:'stop',start_ms:550,end_ms:700}));
  assert.equal(voice.readyState,3);assert.deepEqual(JSON.parse(new TextDecoder().decode((await reader.read()).value)),{reset:true});
  live.emit('message',JSON.stringify({...assistant,event_id:'late'}));
  assert.equal(sockets.length,2,'late assistant data before a barge-in stays cancelled');
  await reader.cancel();
});
