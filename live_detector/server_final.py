import asyncio
import os
from contextlib import asynccontextmanager
from collections import Counter
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from detector_engine import Detector, Session

@asynccontextmanager
async def lifespan(app):
    app.state.detector=await asyncio.to_thread(Detector)
    rng=np.random.default_rng(42)
    await asyncio.to_thread(app.state.detector.score,rng.normal(0,.01,64000).astype(np.float32))
    app.state.lock=asyncio.Lock()
    yield

app=FastAPI(lifespan=lifespan)

@app.get('/')
def health():
    return dict(model_loaded=True,model='acoustic_cnn_fusion',sample_rate=16000,window_seconds=4,interval_seconds=1,score_is_probability=False)

@app.websocket('/live')
async def live(ws: WebSocket):
    await ws.accept()
    session=Session(app.state.detector,smoothing=max(1,min(5,int(os.getenv('DETECTOR_SMOOTHING','1')))))
    buffer=np.empty(0,dtype=np.float32)
    pending=0
    counts=Counter()
    try:
        await ws.send_json(dict(status='collecting audio',fusion_score=None))
        while True:
            packet=await ws.receive_bytes()
            if not packet or len(packet)>32000 or len(packet)%2:
                await ws.close(code=1003)
                return
            samples=np.frombuffer(packet,dtype='<i2').astype(np.float32)/32768
            # Consume exact sample boundaries regardless of packet sizes.
            offset=0
            while offset<len(samples):
                needed=64000-len(buffer) if len(buffer)<64000 else 16000-pending
                take=min(needed,len(samples)-offset)
                full=len(buffer)==64000
                buffer=np.concatenate((buffer,samples[offset:offset+take]))[-64000:]
                offset+=take
                if full: pending+=take
                if len(buffer)<64000 or (full and pending<16000):
                    continue
                pending=0
                async with app.state.lock:
                    result=await asyncio.to_thread(session.analyze,buffer.copy())
                counts[result['status']]+=1
                result['session_counts']=dict(counts)
                result['score_is_probability']=False
                await ws.send_json(result)
    except WebSocketDisconnect:
        pass
    except Exception:
        import logging
        logging.exception('Live detector session failed')
        try:
            await ws.close(code=1011)
        except Exception:
            pass
