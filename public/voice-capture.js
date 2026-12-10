class Capture extends AudioWorkletProcessor {
  constructor(){super();this.sum=0;this.count=0;this.phase=0;this.batch=[]}
  process(inputs){
    const x=inputs[0]?.[0];if(!x)return true;
    for(const v of x){this.sum+=v;this.count++;this.phase+=16000;
      if(this.phase>=sampleRate){this.phase-=sampleRate;this.batch.push(Math.max(-32768,Math.min(32767,Math.round(this.sum/this.count*32768))));this.sum=0;this.count=0;
        if(this.batch.length===3200){const a=Int16Array.from(this.batch);this.port.postMessage(a.buffer,[a.buffer]);this.batch=[]}
      }
    }return true
  }
}
registerProcessor('voice-capture',Capture)
