import React,{useState,useRef,useEffect} from 'react'
import './live.css'
const endpoint=import.meta.env.VITE_LIVE_WS || 'ws://127.0.0.1:8000/live'
export default function App(){
 const [status,setStatus]=useState('Ready'),[score,setScore]=useState(null),[active,setActive]=useState(false),[elapsed,setElapsed]=useState(0),[history,setHistory]=useState([]),[level,setLevel]=useState(0),[wave,setWave]=useState([])
 const session=useRef(null)
 function stop(message='Stopped'){
  const s=session.current;session.current=null
  if(s){clearInterval(s.timer);s.node?.disconnect();s.source?.disconnect();s.stream?.getTracks().forEach(t=>t.stop());s.ctx?.close().catch(()=>{});s.ws?.close()}
  setActive(false);setLevel(0);setWave([]);setScore(null);setStatus(message)
 }
 useEffect(()=>()=>{const s=session.current;if(s){clearInterval(s.timer);s.stream?.getTracks().forEach(t=>t.stop());s.ctx?.close().catch(()=>{});s.ws?.close();session.current=null}},[])
 async function start(){
  if(session.current)return
  const s={};session.current=s;setActive(true);setScore(null);setHistory([]);setElapsed(0);setStatus('Connecting…')
  try{
   s.stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:false,noiseSuppression:false,autoGainControl:false}})
   if(session.current!==s){s.stream.getTracks().forEach(t=>t.stop());return}
   s.ctx=new AudioContext();await s.ctx.resume();await s.ctx.audioWorklet.addModule('/voice-capture.js')
   if(session.current!==s)return
   s.ws=new WebSocket(endpoint)
   s.ws.onmessage=e=>{if(session.current!==s)return;try{const d=JSON.parse(e.data);setStatus(d.status);const p=typeof d.synthetic_score==='number'?d.synthetic_score:null;setScore(p);if(p!==null)setHistory(h=>[{time:new Date().toLocaleTimeString(),status:d.status,p},...h].slice(0,12));if(d.status==='model unavailable')stop('Model unavailable — train the backend first')}catch{stop('Invalid server response')}}
   s.ws.onerror=()=>{if(session.current===s)stop('Cannot connect to detector')}
   s.ws.onclose=()=>{if(session.current===s)stop('Detector disconnected')}
   s.ws.onopen=()=>{if(session.current!==s)return;setStatus('Waiting for speech');s.source=s.ctx.createMediaStreamSource(s.stream);s.node=new AudioWorkletNode(s.ctx,'voice-capture');s.node.port.onmessage=e=>{if(session.current!==s)return;const a=new Int16Array(e.data);let sum=0;for(const x of a)sum+=x*x;setLevel(Math.min(1,Math.sqrt(sum/a.length)/32768*5));setWave(Array.from({length:96},(_,i)=>a[Math.floor(i*a.length/96)]/32768));if(s.ws.readyState===1){if(s.ws.bufferedAmount>128000){stop('Connection too slow');return}s.ws.send(e.data)}};s.source.connect(s.node);const mute=s.ctx.createGain();mute.gain.value=0;s.node.connect(mute).connect(s.ctx.destination);s.timer=setInterval(()=>setElapsed(t=>t+1),1000)}
  }catch(e){if(session.current===s)stop(e.message||'Microphone unavailable')}
 }
 const tone=score===null?'neutral':score>=.7?'synthetic':score<=.3?'human':'uncertain'
 const clock=Math.floor(elapsed/60).toString().padStart(2,'0')+':'+(elapsed%60).toString().padStart(2,'0')
 const points=wave.length?wave.map((v,i)=>i*600/95+','+(80-v*76)).join(' '):'0,80 600,80'
 return <div className="voice-app">
 <header className="nav"><a className="brand" href="#top"><span className="brand-mark">≋</span>AETHER<span>VOICE</span></a><nav><a href="#studio">Live studio</a><a href="#method">Technology</a></nav><span className="tag"><i/> Research prototype</span></header>
 <main id="top"><section className="hero"><div className="hero-copy"><div className="eyebrow"><span>01</span> / THE AUTHENTICITY LAB</div><h1>Sound is real.<br/> <em>Is the voice?</em></h1><p>Listen beyond the words. Explore the acoustic signatures of human speech and synthetic voices in real time.</p><a className="hero-link" href="#studio">Enter live studio <span>↘</span></a></div><div className="hero-art" aria-hidden="true"><div className="orbit o1"/><div className="orbit o2"/><div className="orbit o3"/><div className="orb"/><div className="art-label">ACOUSTIC FIELD <span> / 001</span></div><div className="art-cross">+</div></div></section>
 <section id="studio" className="studio"><div className="section-head"><div><div className="eyebrow">02 / LIVE ANALYSIS</div><h2>The listening room.</h2></div><span className={'pill '+(active?'human':'neutral')}><i/>{active?'Session active':'Standby'}</span></div>
 <div className="voice-grid"><section className="voice-card capture"><div className="card-head"><span>01 / INPUT SIGNAL</span><span>16 kHz · MONO</span></div><div className="wave"><svg viewBox="0 0 600 160" preserveAspectRatio="none" role="img" aria-label="Live microphone waveform"><path d="M0 80 H600" stroke="currentColor" opacity=".2"/><polyline points={points} fill="none" stroke="currentColor" strokeWidth="1.5" vectorEffect="non-scaling-stroke"/></svg></div><div className="capture-bottom"><div><div className="session-time">{clock}</div><span className="small">SESSION DURATION</span></div><button className="primary" onClick={active?()=>stop():start}><span>{active?'■':'●'}</span> {active?'Stop listening':'Start listening'}</button></div><div className="input-level"><span>INPUT LEVEL</span><div className="track" role="meter" aria-label="Microphone level" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(level*100)}><div style={{width:level*100+'%'}}/></div></div><p className="small">Allow microphone access. First prediction requires at least four seconds of audio.</p></section>
 <section className={'voice-card result '+tone}><div className="card-head"><span>02 / MODEL OUTPUT</span><span>LIVE</span></div><div className="score-orbit" style={{'--amount':(score??0)*100+'%'}}><div><strong>{score===null?'—':Math.round(score*100)+'%'}</strong><span>SYNTHETIC SCORE</span></div></div><div className="verdict" aria-live="polite">{status}</div><div className="score-row"><span>Human score</span><strong>{score===null?'—':Math.round((1-score)*100)+'%'}</strong></div><div className="track human-track"><div style={{width:score===null?'0%':(1-score)*100+'%'}}/></div><p className="small">Uncalibrated model estimates, not proof of identity or fraud.</p></section></div>
 <section className="voice-card timeline"><div className="card-head"><span>03 / SESSION TRACE</span><span>{history.length} RECENT WINDOWS</span></div><h3>Detection timeline</h3>{history.length===0?<div className="empty">No predictions yet. Start a live session to populate this trace.</div>:<div className="table-wrap"><table><thead><tr><th>Time</th><th>Result</th><th>Synthetic score</th></tr></thead><tbody>{history.map((h,i)=><tr key={i}><td>{h.time}</td><td>{h.status}</td><td>{Math.round(h.p*100)}%</td></tr>)}</tbody></table></div>}</section></section>
 <section id="method" className="method"><div className="eyebrow">03 / UNDER THE SIGNAL</div><h2>From sound to evidence.</h2><div className="method-grid">{[['01','Capture','Microphone audio streamed as mono PCM.'],['02','Analyse','Four-second acoustic windows processed by the current detector.'],['03','Interpret','Human, synthetic or uncertain model output.']].map(([n,t,d])=><article key={n}><span>{n}</span><h3>{t}</h3><p>{d}</p></article>)}</div></section><footer><strong>AETHERVOICE</strong><span>Acoustic research prototype · No fraud classification</span><a href="#top">Back to top ↑</a></footer></main></div>
}
