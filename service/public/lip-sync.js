/* Brann's shared five-channel mouth track, sampled on the audio timeline. */
'use strict';
const BrannLips = (() => {
  const RATE = 200, LEAD = 0.035, REST = [0, 0, 0, 0, 0];
  // Jaw, signed stretch (negative = pucker), teeth, tongue tip, lip press.
  const shapes = {
    rest: REST, A: [.95,.15,.35,.15,0], E: [.58,.55,.6,.25,0],
    I: [.32,.85,.75,.2,0], O: [.70,-.6,.15,.1,0], U: [.34,-.95,.05,0,0],
    MBP: [0,.05,0,0,1], FV: [.12,.25,1,0,0], L: [.36,.2,.5,.9,0],
    S: [.15,.5,1,.1,0], Y: [.24,.65,.8,.25,0], CH: [.22,-.35,.9,.1,0],
    K: [.40,.1,.3,.1,0]
  };
  const clamp = (n, low=0, high=1) => Math.max(low, Math.min(high,n));
  const letter = c => !!c && /\p{L}/u.test(c);
  const strip = c => (c || '').toLowerCase().normalize('NFD').replace(/\p{M}/gu,'');
  function units(chars, language='en') {
    const text = chars.map(strip);
    const result = [];
    for (let i = 0; i < text.length; i++) {
      const c=text[i], prev=text[i-1]||'', next=text[i+1]||'', pair=c+next;
      const start=i;
      let v;
      if (!letter(c)) { if (/\d/.test(c)) result.push([i,i,'audio']); continue; }
      if (language === 'es') {
        if (['ch','ll','rr'].includes(pair)) { v={ch:'CH',ll:'Y',rr:'L'}[pair]; i++; }
        else if (c==='h' || (c==='u' && /[qg]/.test(prev) && /^[ei]$/.test(next) && chars[i].toLowerCase()!=='ü')) continue;
        else if (c==='y') v=/^[aeiou]$/.test(next)?'Y':'I';
        else if (c==='c') v=/^[ei]$/.test(next)?'S':'K';
        else if ('mbpv'.includes(c)) v='MBP';
      } else {
        // English graphemes have different closures (v/f), silent letters and vowel teams.
        if (['sh','ch','th','ph','ng','ck','qu','ee','ea','oo','ou','ow','oa','ai','ay','oi','oy','aw','au'].includes(pair)) {
          v={sh:'CH',ch:'CH',th:'L',ph:'FV',ng:'K',ck:'K',qu:'U',ee:'I',ea:'I',oo:'U',ou:'O',ow:'O',oa:'O',ai:'E',ay:'E',oi:'O',oy:'O',aw:'O',au:'O'}[pair]; i++;
        } else if ((c==='e' && !letter(next) && letter(prev) && letter(text[i-2]) && !'aeiou'.includes(prev) && !['h','l'].includes(prev)) ||
                   (!letter(text[i-1]) && ['kn','wr','gn'].includes(pair))) continue;
        else if (c==='y') v=letter(next)?'Y':'I';
        else if (c==='c') v=/^[eiy]$/.test(next)?'S':'K';
        else if (c==='v') v='FV';
        else if (c==='j' || (c==='g' && /^[eiy]$/.test(next))) v='CH';
        else if (c==='h') v='audio';
        else if (c==='r') v='U';
      }
      if (!v) {
        if ('aeiou'.includes(c)) v=c.toUpperCase();
        else if ('mbp'.includes(c)) v='MBP';
        else if (c==='f') v='FV';
        else if ('lntdr'.includes(c)) v='L';
        else if ('sz'.includes(c)) v='S';
        else if (c==='w') v='U';
        else v='K';
      }
      result.push([start,i,v]);
    }
    return result;
  }
  function coefficients(sigma) {
    const radius=Math.ceil(sigma*RATE*3);
    const weights=Array.from({length:2*radius+1},(_,i)=>Math.exp(-.5*((i-radius)/(sigma*RATE))**2));
    const sum=weights.reduce((a,b)=>a+b);
    return weights.map(n=>n/sum);
  }
  const jawKernel=coefficients(.022), pressKernel=coefficients(.012);
  function timedCharacters(alignment, offset) {
    const chars=alignment?.chars || alignment?.characters;
    const ms=alignment?.charStartTimesMs || alignment?.char_start_times_ms;
    const lengths=alignment?.charDurationsMs || alignment?.char_durations_ms;
    const seconds=alignment?.character_start_times_seconds, ends=alignment?.character_end_times_seconds;
    if (!Array.isArray(chars) || !chars.every(c=>typeof c==='string') ||
        !(ms?.length===chars.length && lengths?.length===chars.length || seconds?.length===chars.length && ends?.length===chars.length)) return [];
    // Some normalized tokens cover more than one code point.
    const entries=[];
    for(let i=0;i<chars.length;i++) {
      const a=ms?ms[i]/1000:seconds[i], b=ms?a+lengths[i]/1000:ends[i];
      if (!Number.isFinite(a)||!Number.isFinite(b)||a<0||b<a) return [];
      const token=Array.from(chars[i]);
      token.forEach((c,j)=>{entries.push({c,a:offset+a+(b-a)*j/token.length,b:offset+a+(b-a)*(j+1)/token.length});});
    }
    return entries;
  }
  function labelsFor(entries, language, lexicon) {
    const chars=entries.map(e=>e.c), labels=[];
    const spelling=(start,end)=>{
      for(const [i,j,v] of units(chars.slice(start,end),language))
        labels.push({v,a:entries[start+i].a,b:entries[start+j].b});
    };
    if(language==='es') {spelling(0,chars.length);return labels;}
    const letters=/[a-z]/i;
    for(let i=0;i<chars.length;) {
      if(!letters.test(chars[i])) {spelling(i,i+1);i++;continue;}
      let end=i+1;
      while(end<chars.length && (letters.test(chars[end]) || (/['\u2019]/.test(chars[end]) && letters.test(chars[end+1]||'')))) end++;
      const word=chars.slice(i,end).join('').toLowerCase().replace(/\u2019/g,"'");
      const pronunciation=lexicon.get(word);
      if(!pronunciation) spelling(i,end);
      else {
        // A phone boundary can fall inside a written letter (e.g. 'one').
        // Interpolate only inside that letter's measured acoustic duration.
        for(const [from,to,v] of pronunciation) {
          const first=Math.floor(from),last=Math.ceil(to)-1;
          const a=entries[i+first],b=entries[i+last];
          labels.push({v,a:a.a+(from-first)*(a.b-a.a),b:b.a+(to-last)*(b.b-b.a)});
        }
      }
      i=end;
    }
    return labels.filter(s=>s.b>s.a);
  }
  function features(db, binHz, rms, previousPeak) {
    const loud=clamp((rms-.004)*8);
    if (!loud) return {pose:REST,level:0};
    let total=0,hiss=0,low=0,weight1=0,f1=0,weight2=0,f2=0;
    for(let i=1;i<db.length;i++) {
      const hz=i*binHz;
      if (hz<80 || hz>8000 || !Number.isFinite(db[i])) continue;
      const power=10**(db[i]/10); total+=power;
      if (hz>3500) hiss+=power;
      if (hz<450) low+=power;
      if (hz>=250&&hz<1000) {weight1+=power;f1+=power*hz;}
      if (hz>=900&&hz<2800) {weight2+=power;f2+=power*hz;}
    }
    const open=weight1?clamp((f1/weight1-275)/600):.5;
    const wide=weight2?clamp((f2/weight2-1650)/730,-1,1):0;
    const fric=clamp((hiss/(total||1)-.16)/.50);
    const dip=20*Math.log10(Math.max(rms,previousPeak)/Math.max(.001,rms));
    const press=total && low/total>.75?clamp((dip-3)/9):clamp((dip-9)/12)*(1-fric);
    return {level:loud,pose:[clamp(loud*(.34+.7*open)*(1-.65*fric)),wide*clamp(loud*2),clamp((fric+.42*Math.max(0,wide))*loud*2),.20*loud,press]};
  }
  // For PCM that lacks alignment (e.g. numbers), use the same F1/F2 and
  // sibilance estimator as the live Web Audio analyser. A Hann-windowed
  // radix-2 FFT every 10 ms keeps this independent from display frame rate.
  function analysePcm(samples, sampleRate, timeline, begin, needsSpectrum=true) {
    const size=512, hop=Math.max(1,Math.round(sampleRate/100));
    const re=new Float64Array(size), im=new Float64Array(size), db=new Float32Array(size/2);
    let peak=0;
    for(let c=0;c<samples.length;c+=hop) {
      const end=Math.min(c+hop,samples.length);
      let power=0;
      for(let i=c;i<end;i++) power+=samples[i]*samples[i];
      const rms=Math.sqrt(power/(end-c)), level=clamp(8*rms);
      let pose=[0,0,0,0,0];
      if(needsSpectrum && level>.005) {
        im.fill(0);
        for(let i=0;i<size;i++) re[i]=(samples[c+i-size/2]||0)*(.5-.5*Math.cos(2*Math.PI*i/(size-1)));
        for(let i=1,j=0;i<size;i++) {
          let bit=size>>1; while(j & bit){j^=bit;bit>>=1;} j^=bit;
          if(i<j) [re[i],re[j]]=[re[j],re[i]];
        }
        for(let span=2;span<=size;span*=2) {
          const step=-2*Math.PI/span, cr=Math.cos(step), ci=Math.sin(step);
          for(let i=0;i<size;i+=span) {
            let wr=1,wi=0;
            for(let j=i;j<i+span/2;j++){
              const k=j+span/2, r=wr*re[k]-wi*im[k], h=wr*im[k]+wi*re[k];
              re[k]=re[j]-r;im[k]=im[j]-h;re[j]+=r;im[j]+=h;
              const nr=wr*cr-wi*ci;wi=wr*ci+wi*cr;wr=nr;
            }
          }
        }
        for(let k=0;k<db.length;k++) db[k]=10*Math.log10(re[k]**2+im[k]**2+1e-12);
        peak=Math.max(rms,peak*.94);
        pose=features(db,sampleRate/size,rms,peak).pose;
      }
      timeline.audio(begin+c/sampleRate,(end-c)/sampleRate,pose,level);
    }
  }
  class Timeline {
    constructor(lexicon=new Map()) { this.lexicon=lexicon; this.labels=[]; this.characters=[]; this.ranges=[]; this.signal=new Map(); }
    trim(t) {
      this.labels=this.labels.filter(s=>s.b>t-.4);
      let expired=0;
      while(expired<this.characters.length && this.characters[expired].b<=t-.4) expired++;
      if(expired<this.characters.length)
        while(expired>0 && letter(this.characters[expired-1].c)) expired--;
      if(expired) this.characters.splice(0,expired);
      this.ranges=this.ranges.filter(s=>s.b>t-.4);
      for(const frame of this.signal.keys()) if(frame<(t-.4)*RATE) this.signal.delete(frame);
    }
    // Store independent analysis frames and their acoustic levels in the same clock as the labels.
    audio(t, duration, pose, level) {
      for (let i=Math.round(t*RATE), end=Math.round((t+duration)*RATE);i<end;i++) this.signal.set(i,{pose,level});
    }
    add(alignment, offset, language, duration=0) {
      const entries=timedCharacters(alignment,offset);
      if(!entries.length) return;
      const last=this.characters.at(-1);
      if(last && entries[0].a-last.b>=.14) this.characters.push({c:' ',a:last.b,b:entries[0].a});
      this.characters.push(...entries);
      this.ranges.push({a:offset,b:Math.max(offset+duration,entries.at(-1).b)});
      this.labels=labelsFor(this.characters,language,this.lexicon);
    }
    window(start, count) {
      const first=Math.round((start+LEAD)*RATE), radius=(jawKernel.length-1)/2;
      const raw=[], relevant=this.labels.filter(s=>s.b>=start-.2 && s.a<=start+count/RATE+.25);
      let cursor=0;
      const contacts=relevant.filter(s=>s.v==='MBP'||s.v==='FV').map(s=>{
        const half=(s.v==='MBP'?.065:.060)/2, mid=(s.a+s.b)/2;
        return {...s,a:Math.min(s.a,mid-half),b:Math.max(s.b,mid+half)};
      });
      let contact=0;
      for(let i=first-radius;i<first+count+radius;i++) {
        const t=i/RATE, signal=this.signal.get(i);
        while(cursor<relevant.length && relevant[cursor].b<=t) cursor++;
        while(contact<contacts.length && contacts[contact].b<=t) contact++;
        const next=relevant[cursor], prev=relevant[cursor-1], closure=contacts[contact];
        let v;
        if (closure && closure.a<=t) v=closure.v;
        else if(next && next.a<=t) v=next.v;
        else if(prev && next && next.a-prev.b<.14) v=t<(prev.b+next.a)/2?prev.v:next.v;
        // Inside a known pause leave the lips at rest. Unaligned audio uses its own FFT pose.
        else if((prev && next) || this.ranges.some(range=>range.a<=t && range.b>t)) v='rest';
        const p=(shapes[v]||signal?.pose||REST).slice();
        if(v && /^[AEIOU]$/.test(v)) p[0]=clamp(p[0]*(.72+.4*(signal?.level||0)));
        raw.push(p);
      }
      return Array.from({length:count},(_,k)=>{
        const p=REST.slice();
        for(let c=0;c<5;c++) {
          const kernel=c===4?pressKernel:jawKernel, a=k+radius-(kernel.length-1)/2;
          for(let j=0;j<kernel.length;j++) p[c]+=raw[a+j][c]*kernel[j];
        }
        p[0]*=1-.95*p[4];
        return p.map(v=>Math.round(v*1000)/1000);
      });
    }
  }
  return {RATE,REST,shapes,features,units,Timeline,analysePcm};
})();
if(typeof module!=='undefined') module.exports=BrannLips;
