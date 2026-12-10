import React,{useState,useRef,useEffect} from 'react'
import './live.css'
const endpoint=import.meta.env.VITE_LIVE_WS || 'ws://127.0.0.1:8000/live'
export default function App(){
 const [status,setStatus]=useState('Ready'),[score,setScore]=useState(null),[active,setActive]=useState(false),[elapsed,setElapsed]=useState(0),[history,setHistory]=useState([]),[level,setLevel]=useState(0)
 const session=useRef(null)
 function stop(message='Stopped'){
  const s=session.current;session.current=null
  if(s){clearInterval(s.timer);s.node?.disconnect();s.source?.disconnect();s.stream?.getTracks().forEach(t=>t.stop());s.ctx?.close().catch(()=>{});s.ws?.close()}
  setActive(false);setLevel(0);setStatus(message)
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
   s.ws.onopen=()=>{if(session.current!==s)return;setStatus('Waiting for speech');s.source=s.ctx.createMediaStreamSource(s.stream);s.node=new AudioWorkletNode(s.ctx,'voice-capture');s.node.port.onmessage=e=>{if(session.current!==s)return;const a=new Int16Array(e.data);let sum=0;for(const x of a)sum+=x*x;setLevel(Math.min(1,Math.sqrt(sum/a.length)/32768*5));if(s.ws.readyState===1){if(s.ws.bufferedAmount>128000){stop('Connection too slow');return}s.ws.send(e.data)}};s.source.connect(s.node);const mute=s.ctx.createGain();mute.gain.value=0;s.node.connect(mute).connect(s.ctx.destination);s.timer=setInterval(()=>setElapsed(t=>t+1),1000)}
  }catch(e){if(session.current===s)stop(e.message||'Microphone unavailable')}
 }
 const tone=score===null?'neutral':score>=.7?'synthetic':score<=.3?'human':'uncertain'
 return <div className="voice-app"><header><div className="brand"><span className="brand-mark">≋</span>AetherVoice</div><span className="tag">Voice authenticity</span></header><main><div className="intro"><div className="eyebrow">ACOUSTIC DEEPFAKE DETECTION</div><h1>Listen. Analyse. Verify.</h1><p>Analyse live speech for signs of AI generation or voice cloning.</p></div><div className="voice-grid"><section className="voice-card"><div className="card-head"><h2>Live microphone</h2><span className={'pill '+(active?'human':'neutral')}>{active?'Session active':'Idle'}</span></div><div className="meter" role="meter" aria-label="Microphone level" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(level*100)}>{Array.from({length:40},(_,i)=><span key={i} style={{height:12+Math.sin(i*.37)**2*40,opacity:i/40<level?1:.15}}/>)}</div><div className="session-time">{Math.floor(elapsed/60).toString().padStart(2,'0')}:{(elapsed%60).toString().padStart(2,'0')}</div><button className="primary" onClick={active?()=>stop():start}>{active?'Stop detection':'Start live detection'}</button><p className="small">Microphone permission required. First result needs at least four seconds of audio.</p></section><section className="voice-card"><h2>Detection result</h2><div className={'verdict '+tone} aria-live="polite">{status}</div><div className="score-row"><span>Synthetic score</span><strong>{score===null?'—':Math.round(score*100)+'%'}</strong></div><div className="track"><div style={{width:(score??0)*100+'%'}}/></div><div className="score-row"><span>Human score</span><strong>{score===null?'—':Math.round((1-score)*100)+'%'}</strong></div><div className="track human-track"><div style={{width:score===null?'0%':(1-score)*100+'%'}}/></div><p className="small">Model scores are estimates, not proof of identity or fraud.</p></section></div><section className="voice-card timeline"><h2>Detection timeline</h2>{history.length===0?<p className="small">Predictions will appear here during a live session.</p>:<table><thead><tr><th>Time</th><th>Result</th><th>Synthetic score</th></tr></thead><tbody>{history.map((h,i)=><tr key={i}><td>{h.time}</td><td>{h.status}</td><td>{Math.round(h.p*100)}%</td></tr>)}</tbody></table>}</section><footer>Live acoustic analysis · No fraud classification</footer></main></div>
}
