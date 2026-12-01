'use strict';
const {pronunciations}=require('./english-visemes');
const LIVE_VOICES = ['vesper','ripple','stone','meridian','cinder','marin','willow','quartz'];
const ALIGNED = 'elevenlabs';
const configured = () => !!process.env.ELEVENLABS_API_KEY;
const voices = () => configured() ? [ALIGNED,...LIVE_VOICES] : [...LIVE_VOICES];
const defaultVoice = () => configured() && process.env.BRANN_SPEECH_PROVIDER !== 'live' ? ALIGNED : 'vesper';

// One stream for the selected, authenticated game session. Only assistant
// output fragments from its trusted sideband can become synthesis requests.
class AlignedVoice {
  constructor(Socket, log) {
    this.Socket=Socket; this.log=log;
    this.pending=''; this.queue=[]; this.queuedBytes=0;
    this.language=process.env.BRANN_SPEECH_LANGUAGE === 'es' ? 'es' : 'en';
    this.cutoff=-1; this.lastOutput=-1; this.seen=new Set();
    this.knownWords=new Set(); this.words={};
  }
  attach(res) {
    if(this.response) return res.sendStatus(409);
    res.set({'Content-Type':'application/x-ndjson','Cache-Control':'no-store'}); res.flushHeaders();
    this.response=res;
    for(const line of this.queue) res.write(line);
    this.queue=[]; this.queuedBytes=0;
    res.on('close',()=>{if(this.response===res) this.close();});
  }
  emit(data) {
    const line=JSON.stringify(data)+'\n';
    if(this.response) {
      if(this.response.writableLength>2*1024*1024) return this.fail();
      this.response.write(line);
    } else if(this.queuedBytes+line.length<2*1024*1024) {
      this.queue.push(line); this.queuedBytes+=line.length;
    } else this.fail();
  }
  event(e) {
    if(this.closed) return;
    if(e.client_event_id && e.start_ms===e.end_ms) return; // Reflected application context is not a spoken utterance.
    if(!['session.input_transcript.delta','session.output_transcript.delta'].includes(e.type)) return;
    if(e.event_id) {
      if(this.seen.has(e.event_id)) return;
      this.seen.add(e.event_id);
    }
    if(e.type==='session.input_transcript.delta' && e.delta?.trim()) {
      if(Number.isFinite(e.end_ms) && e.end_ms<=this.lastOutput) return;
      this.cutoff=Math.max(this.cutoff,e.end_ms||0);
      this.reset();
      return;
    }
    if(e.type!=='session.output_transcript.delta' || typeof e.delta!=='string' ||
       !e.delta || (Number.isFinite(e.end_ms) && e.end_ms<=this.cutoff)) return;
    this.lastOutput=Math.max(this.lastOutput,e.start_ms||0);
    this.pending+=e.delta;
    if(this.pending.length>12000) return this.fail();
    if(!this.socket) this.connect();
    this.sendWords(false);
    clearTimeout(this.flush);
    // A delta can stop in the middle of a word. A punctuation boundary is
    // immediately safe to flush. Allow uneven fragment delivery extra time
    // before flushing an unfinished tail, and preserve its exact spelling.
    const boundary=/[.!?;:\s]$/.test(e.delta);
    this.flush=setTimeout(()=>this.sendWords(true),boundary?260:900);
  }
  connect() {
    const id=process.env.BRANN_ELEVENLABS_VOICE_ID || '6WwXjDDEMyNmFG95zycZ';
    const url=new URL('https://api.elevenlabs.io');
    url.protocol='wss:'; url.pathname='/v1/text-to-speech/'+encodeURIComponent(id)+'/stream-input';
    url.search=new URLSearchParams({model_id:'eleven_flash_v2_5',output_format:'pcm_24000',sync_alignment:'true',inactivity_timeout:'180',language_code:this.language}).toString();
    const socket=this.socket=new this.Socket(url.toString(),{headers:{'xi-api-key':process.env.ELEVENLABS_API_KEY},handshakeTimeout:8000,maxPayload:2*1024*1024});
    socket.on('open',()=>{
      if(socket!==this.socket) return;
      socket.send(JSON.stringify({text:' ',generation_config:{chunk_length_schedule:[50,80,120,160]}}));
      this.sendWords(this.flushRequested);
    });
    socket.on('message',raw=>{
      if(socket!==this.socket) return;
      try {
        const data=JSON.parse(raw);
        if(data.error || data.message || data.detail) return this.fail();
        if(typeof data.audio==='string' && data.audio) {
          const alignment=data.normalizedAlignment || data.normalized_alignment || data.alignment;
          this.emit({audio:data.audio,alignment,language:this.language,words:this.words});
          this.words={};
        }
      } catch {this.fail();}
    });
    socket.on('error',()=>{if(socket===this.socket) this.fail();});
    socket.on('close',()=>{if(socket===this.socket) this.fail();});
  }
  sendWords(flush) {
    const s=this.socket;
    if(!s || s.readyState!==1) { if(flush) this.flushRequested=true; return; }
    this.flushRequested=false;
    const split=flush?this.pending.length:(this.pending.match(/^([\s\S]*\s)/)?.[0].length||0);
    const part=this.pending.slice(0,split);
    this.pending=this.pending.slice(split);
    if(this.language==='en' && part) Object.assign(this.words,pronunciations(part,this.knownWords,this.log));
    if(part || flush) s.send(JSON.stringify({text:part || ' ',...(flush?{flush:true}:{})}));
  }
  reset() {
    clearTimeout(this.flush);
    const prior=this.socket;
    this.socket=null; this.pending=''; this.flushRequested=false;
    prior?.terminate();
    this.knownWords.clear(); this.words={};
    this.queue=[]; this.queuedBytes=0;
    if(!this.closed) this.emit({reset:true});
  }
  fail() {
    if(this.closed) return;
    this.log('BRANN aligned speech unavailable');
    const response=this.response;
    this.close();
    if(!response) {this.queue=[JSON.stringify({error:'synthesis'})+'\n'];this.queuedBytes=24;}
  }
  close() {
    if(this.closed) return;
    this.closed=true; this.reset();
    this.response?.end(); this.response=null;
  }
}
module.exports={AlignedVoice,ALIGNED,LIVE_VOICES,voices,defaultVoice,configured};
