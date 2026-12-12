import asyncio
from contextlib import asynccontextmanager
from collections import Counter
import logging
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from detector_engine_v2 import Detector, Session

@asynccontextmanager
async def lifespan(app):
    app.state.detector=await asyncio.to_thread(Detector)
    app.state.lock=asyncio.Lock()
    await asyncio.to_thread(app.state.detector.score,np.random.default_rng(42).normal(0,.01,64000).astype(np.float32))
    yield

app=FastAPI(lifespan=lifespan)

@app.get("/")
async def health():
    return dict(model_loaded=True,model="cnn_v2",sample_rate=16000,window_seconds=4,interval_seconds=1,score_is_probability=False)

@app.websocket("/live")
async def live(ws:WebSocket):
    await ws.accept()
    session=Session(app.state.detector)
    buffer=np.empty(0,dtype=np.float32)
    counts=Counter()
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
                    result=await asyncio.to_thread(session.analyze,w)
                counts[result["status"]]+=1
                result["session_counts"]=dict(counts)
                await ws.send_json(result)
    except WebSocketDisconnect:
        pass
    except Exception:
        logging.exception("Live inference failed")
        try:
            await ws.close(code=1011)
        except Exception:
            pass
