"""Experimental live ensemble; existing server remains unchanged."""
import asyncio
from contextlib import asynccontextmanager
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from detector_engine_v2 import Detector, Session
from benchmark_modern import Modern

@asynccontextmanager
async def lifespan(app):
    app.state.old=await asyncio.to_thread(Detector)
    app.state.new=await asyncio.to_thread(Modern)
    labels={int(k):str(v).lower() for k,v in app.state.new.net.config.id2label.items()}
    if labels!={0:"real",1:"fake"}:
        raise RuntimeError(f"Unexpected model labels: {labels}")
    app.state.lock=asyncio.Lock()
    yield

app=FastAPI(lifespan=lifespan)

@app.get("/")
async def health():
    return dict(model_loaded=True,model="experimental_modern_ensemble",sample_rate=16000,window_seconds=4,interval_seconds=1,score_is_probability=False)

def analyze(session,new,w):
    import time
    t=time.perf_counter()
    out=session.analyze(w)
    out["model"]="experimental_modern_ensemble"
    if out["raw_score"] is not None:
        s=new.score(w)
        if not np.isfinite(s):
            raise ValueError("Nonfinite modern score")
        old=out["status"]
        modern="likely synthetic" if s>=1 else "likely human" if s<=-1 else "uncertain"
        out.update(cnn_status=old,modern_status=modern,modern_score=s)
        # Never assert human when the models disagree.
        out["status"]=old if old==modern else "uncertain"
        # Display the modern raw score with its own provisional thresholds.
        out.update(fusion_score=s,raw_score=s,low=-1.,high=1.)
    else:
        out.update(low=-1.,high=1.)
    out["inference_ms"]=(time.perf_counter()-t)*1000
    return out

@app.websocket("/live")
async def live(ws:WebSocket):
    await ws.accept()
    session=Session(app.state.old)
    buffer=np.empty(0,dtype=np.float32)
    counts={}
    try:
        while True:
            raw=await ws.receive_bytes()
            if not raw or len(raw)%2 or len(raw)>32000:
                await ws.close(code=1003)
                return
            buffer=np.concatenate((buffer,np.frombuffer(raw,dtype="<i2").astype(np.float32)/32768))
            while len(buffer)>=64000:
                w=buffer[:64000].copy()
                buffer=buffer[16000:]
                async with app.state.lock:
                    result=await asyncio.to_thread(analyze,session,app.state.new,w)
                status=result["status"]
                counts[status]=counts.get(status,0)+1
                result["session_counts"]=dict(counts)
                await ws.send_json(result)
    except WebSocketDisconnect:
        pass
    except Exception:
        import logging
        logging.exception("Modern inference failed")
        await ws.close(code=1011)
