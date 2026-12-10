from pathlib import Path
import asyncio
import numpy as np
import joblib
from fastapi import FastAPI,WebSocket,WebSocketDisconnect
from features import features,N
app=FastAPI()
model_path=Path(__file__).with_name('model.joblib')
model=joblib.load(model_path) if model_path.exists() else None
@app.websocket('/live')
async def live(ws:WebSocket):
    await ws.accept()
    if model is None:
        await ws.send_json({'status':'model unavailable'});await ws.close();return
    buf=np.empty(0,dtype=np.float32);pending=0
    try:
        while True:
            raw=await ws.receive_bytes()
            if len(raw)%2 or len(raw)>32000:
                await ws.close(code=1003);return
            x=np.frombuffer(raw,dtype='<i2').astype(np.float32)/32768
            buf=np.concatenate([buf,x])[-N:];pending+=len(x)
            if len(buf)<N or pending<16000:continue
            pending=0
            if np.sqrt(np.mean(buf**2))<.003:
                await ws.send_json({'status':'waiting for speech'});continue
            p=await asyncio.to_thread(lambda:float(model.predict_proba(features(buf)[None,:])[0,1]))
            await ws.send_json({'status':'likely synthetic' if p>=.7 else 'likely human' if p<=.3 else 'uncertain','synthetic_score':p})
    except WebSocketDisconnect: pass
