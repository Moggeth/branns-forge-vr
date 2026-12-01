'use strict';
// Oversample the production DSP path while the diagnostic window is muted.
async function checkSpeechPlayback() {
  const audio=document.createElement('audio');
  document.body.append(audio);
  const donor=new AudioContext();
  await donor.resume();
  const remote=donor.createMediaStreamDestination(), tone=donor.createOscillator(), level=donor.createGain();
  tone.frequency.value=480; level.gain.value=.12;
  tone.connect(level); level.connect(remote); tone.start();
  const track=remote.stream.getAudioTracks()[0];
  const result={fftPlayback:false,alignedPlayback:false,interruptedPlayback:false};
  let meter;
  async function sample(aligned) {
    const frames=[];
    meter=new BrannSpeechOutput(audio,track,remote.stream,aligned,(value,active,window)=>{
      if(active && window) frames.push(...window.frames);
    },()=>{});
    await audio.play(); await meter.context.resume();
    const analyser=meter.context.createAnalyser(), amplitudes=new Float32Array(analyser.fftSize);
    meter.gain.connect(analyser);
    if(aligned) {
      const bytes=new Uint8Array(24000), view=new DataView(bytes.buffer);
      for(let i=0;i<12000;i++) view.setInt16(i*2,5000*Math.sin(2*Math.PI*520*i/24000),true);
      const encoded=btoa(String.fromCharCode(...bytes));
      const start=meter.context.currentTime;
      meter.chunk({audio:encoded,alignment:{chars:['m','a'],charStartTimesMs:[0,140],charDurationsMs:[100,350]},language:'en'});
      const delay=meter.nextStart-start-.5;
      if(delay<.12 || delay>.15) throw Error('Incorrect playback pre-roll.');
    }
    let peak=0;
    for(let i=0;i<25;i++){
      await new Promise(r=>setTimeout(r,20));
      analyser.getFloatTimeDomainData(amplitudes);
      for(const s of amplitudes) peak=Math.max(peak,Math.abs(s));
    }
    analyser.disconnect();
    const jaw=frames.some(p=>p[0]>.10);
    if(aligned) {
      result.alignedPlayback=peak>.07 && jaw && frames.some(p=>p[4]>.92&&p[0]<.05);
      meter.chunk({reset:true});
      result.interruptedPlayback=meter.sources.size===0 && meter.nextStart===0 && meter.timeline.labels.length===0;
    } else result.fftPlayback=peak>.07 && jaw;
    meter.close(); audio.pause();
  }
  try {await sample(false); await sample(true);}
  finally {meter?.close();track.stop();tone.stop();await donor.close();audio.remove();}
  return result;
}
