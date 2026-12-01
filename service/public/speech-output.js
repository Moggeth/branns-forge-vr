'use strict';
// The audio element retains the existing playback controls. Its silent stream
// keeps those controls live; Brann is heard exactly once through the DSP graph.
class BrannSpeechOutput {
  constructor(audio, track, remote, aligned, publish, onError) {
    this.audio=audio; this.track=track; this.onError=onError;
    this.silent=false;
    this.publish=(level,active,track)=>{
      if(!active && this.silent) return;
      this.silent=!active;
      publish(level,active,track);
    };
    this.aligned=aligned; this.lexicon=new Map(); this.timeline=new BrannLips.Timeline(this.lexicon); this.sources=new Set();
    this.context=new (globalThis.AudioContext || globalThis.webkitAudioContext)();
    try {
      const c=this.context;
      this.gain=c.createGain(); this.gain.connect(c.destination);
      this.controls=c.createMediaStreamDestination(); audio.srcObject=this.controls.stream;
      this.audible=()=>!this.closed && c.state==='running' && !audio.paused && !audio.muted && audio.volume!==0 && track.readyState!=='ended';
      this.volume=()=>{
        this.gain.gain.value=this.audible()?audio.volume:0;
        if(!this.audible()) this.publish(0,false);
      };
      this.play=()=>{c.resume().then(this.volume).catch(()=>this.volume());};
      this.ended=()=>this.close();
      for(const event of ['pause','volumechange','ended']) audio.addEventListener(event,this.volume);
      audio.addEventListener('playing',this.play); track.addEventListener('ended',this.ended);
      if(!aligned) {
        this.input=c.createMediaStreamSource(remote);
        this.analyser=c.createAnalyser(); this.analyser.fftSize=1024; this.analyser.smoothingTimeConstant=.15;
        this.delay=c.createDelay(.3); this.delay.delayTime.value=.125;
        this.input.connect(this.analyser); this.analyser.connect(this.delay); this.delay.connect(this.gain);
        this.samples=new Float32Array(this.analyser.fftSize);
        this.bins=new Float32Array(this.analyser.frequencyBinCount);
      }
      this.timer=setInterval(()=>this.tick(),20);
      this.volume(); this.play();
    } catch(error) { this.close(); throw error; }
  }
  audibleTime() {
    const c=this.context, stamp=c.getOutputTimestamp?.();
    if(stamp && stamp.performanceTime>0) return stamp.contextTime+(performance.now()-stamp.performanceTime)/1000;
    return c.currentTime-(c.outputLatency || c.baseLatency || 0);
  }
  tick() {
    if(!this.audible()) {this.publish(0,false);return;}
    const c=this.context;
    if(this.analyser) {
      this.analyser.getFloatTimeDomainData(this.samples);
      this.analyser.getFloatFrequencyData(this.bins);
      let power=0;for(const s of this.samples) power+=s*s;
      const rms=Math.sqrt(power/this.samples.length);
      this.peak=Math.max(rms,(this.peak||0)*.88);
      const frame=BrannLips.features(this.bins,c.sampleRate/this.analyser.fftSize,rms,this.peak);
      const at=c.currentTime+.125-this.samples.length/(2*c.sampleRate);
      const from=Math.max(at-.05,this.previousFrame??at-.02);
      this.timeline.audio(from,at-from,frame.pose,frame.level); this.previousFrame=at;
    }
    const now=this.audibleTime();
    this.timeline.trim(now);
    const poses=this.timeline.window(now,20);
    const level=Math.max(...poses.map(p=>Math.max(p[0],p[2]*.65,p[3]*.5,p[4]*.55)));
    if(level<.009) this.publish(0,false);
    else this.publish(level,true,{startMs:Date.now(),frames:poses});
  }
  chunk(data) {
    if(data.reset) {this.clear(); return;}
    if(!data.audio || this.closed) return;
    const bytes=Uint8Array.from(atob(data.audio),c=>c.charCodeAt(0));
    if(!bytes.length || bytes.length%2) throw Error('Invalid aligned speech audio.');
    const rate=24000, c=this.context;
    const buffer=c.createBuffer(1,bytes.length/2,rate), samples=buffer.getChannelData(0);
    const view=new DataView(bytes.buffer);
    for(let i=0;i<samples.length;i++) samples[i]=view.getInt16(i*2,true)/32768;
    const begin=this.nextStart>=c.currentTime+.005?this.nextStart:c.currentTime+.125;
    this.nextStart=begin+buffer.duration;
    for(const [word,parts] of Object.entries(data.words||{})) this.lexicon.set(word,parts);
    this.timeline.add(data.alignment,begin,data.language,buffer.duration);
    const chars=data.alignment?.chars || data.alignment?.characters;
    BrannLips.analysePcm(samples,rate,this.timeline,begin,!chars?.length || chars.some(ch=>/\d/.test(ch)));
    const source=c.createBufferSource(); source.buffer=buffer; source.connect(this.gain);
    this.sources.add(source); source.onended=()=>{source.disconnect();this.sources.delete(source);};
    source.start(begin);
  }
  async receive(id, token) {
    this.abort=new AbortController();
    try {
      const r=await fetch('/api/forge/session/'+encodeURIComponent(id)+'/aligned-speech',{headers:{'x-forge-token':token},signal:this.abort.signal});
      if(!r.ok) throw Error((await r.json()).error);
      if(!r.body) throw Error();
      const reader=r.body.getReader(), decoder=new TextDecoder();
      let pending='';
      while(!this.closed) {
        const {done,value}=await reader.read();
        if(done) break;
        pending+=decoder.decode(value,{stream:true});
        let split;
        while((split=pending.indexOf('\n'))>=0) {
          const data=JSON.parse(pending.slice(0,split)); pending=pending.slice(split+1);
          if(data.error) throw Error(data.error);
          this.chunk(data);
        }
      }
      if(!this.closed) throw Error();
    } catch(error) { if(!this.closed) this.onError(error.message); }
  }
  clear() {
    for(const src of this.sources) {src.onended=null;try{src.stop();src.disconnect();}catch{}}
    this.sources.clear(); this.nextStart=0;
    this.timeline=new BrannLips.Timeline(this.lexicon); this.publish(0,false);
  }
  close() {
    if(this.closed) return;
    this.closed=true; clearInterval(this.timer); this.abort?.abort(); this.clear();
    if(this.volume) {
      for(const event of ['pause','volumechange','ended']) this.audio.removeEventListener(event,this.volume);
      this.audio.removeEventListener('playing',this.play); this.track.removeEventListener('ended',this.ended);
    }
    for(const node of [this.input,this.analyser,this.delay,this.gain,this.controls]) node?.disconnect();
    this.controls?.stream?.getTracks().forEach(t=>t.stop());
    this.context.close().catch(()=>{});
  }
}
if(typeof module!=='undefined') module.exports=BrannSpeechOutput;
