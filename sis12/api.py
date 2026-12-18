import asyncio, hashlib, hmac, json, os, time, uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Depends, Header, HTTPException, WebSocket, WebSocketDisconnect, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from .agents import AGENTS, BY_ID
from .schemas import TaskRequest
from .db import Store
from .engine import Engine, SPECIALISTS
from .providers import config_for
from .evaluation import evaluate

store=Store(); engine=Engine(store,concurrency=max(1,min(int(os.getenv('MAX_CONCURRENCY','4')),32)))
rate=defaultdict(deque); submit_lock=asyncio.Lock()
@asynccontextmanager
async def lifespan(app):
    store.recover()
    yield
    for job in list(engine.jobs.values()): job.cancel()
    if engine.jobs: await asyncio.gather(*list(engine.jobs.values()),return_exceptions=True)
app=FastAPI(title='SIS-12 API',version='0.1.0',lifespan=lifespan)

def auth(x_api_key: str | None=Header(default=None)):
    expected=os.getenv('SIS_API_KEY','')
    if not expected: raise HTTPException(503,'API authentication is not configured')
    if not x_api_key or not hmac.compare_digest(x_api_key,expected): raise HTTPException(401,'Invalid API key')
    # Per-process limit for a single configured principal; not a distributed limiter.
    now=time.monotonic(); q=rate['principal']
    while q and q[0]<now-60: q.popleft()
    if len(q)>=120: raise HTTPException(429,'Rate limit exceeded')
    q.append(now)

@app.get('/')
async def dashboard(): return FileResponse(Path(__file__).parent.parent/'web'/'index.html')

@app.post('/api/v1/tasks',dependencies=[Depends(auth)],status_code=202)
async def create_task(req:TaskRequest):
    if req.specialists is not None and (not req.specialists or len(set(req.specialists))!=len(req.specialists) or not set(req.specialists)<=SPECIALISTS): raise HTTPException(422,'Invalid specialist selection')
    fingerprint=hashlib.sha256(req.model_dump_json(exclude={'idempotency_key'}).encode()).hexdigest()
    task_id=hashlib.sha256(('default:'+req.idempotency_key).encode()).hexdigest() if req.idempotency_key else str(uuid.uuid4())
    async with submit_lock:
        old=store.get(task_id)
        if old:
            if old['fingerprint']!=fingerprint: raise HTTPException(409,'Idempotency key already used for a different task')
            return old
        task={'id':task_id,'status':'queued','objective':req.objective,'fingerprint':fingerprint,'created_at':time.time()}
        store.put(task_id,'task',task,task_id)
        job=asyncio.create_task(engine.execute(task_id,req)); engine.jobs[task_id]=job
        job.add_done_callback(lambda _: engine.jobs.pop(task_id,None))
    return task

@app.get('/api/v1/tasks/{task_id}',dependencies=[Depends(auth)])
async def get_task(task_id:str):
    task=store.get(task_id)
    if not task: raise HTTPException(404,'Task not found')
    return {**task,'outputs':store.list('output',task_id),'messages':store.list('message',task_id),'events':store.list('event',task_id)}

@app.post('/api/v1/tasks/{task_id}/cancel',dependencies=[Depends(auth)])
async def cancel_task(task_id:str):
    job=engine.jobs.get(task_id)
    if not job or job.done(): raise HTTPException(409,'Task is not running in this process')
    job.cancel()
    # A job cancelled before its coroutine starts cannot run its own cleanup.
    task=store.get(task_id)
    if task and task.get('status')=='queued':
        task.update(status='cancelled',error='Task cancelled before execution')
        store.put(task_id,'task',task,task_id)
    return {'status':'cancellation_requested'}

@app.get('/api/v1/agents',dependencies=[Depends(auth)])
async def agents(): return [{'id':a.id,'name':a.name,'provider':config_for(i+1).provider,'model':config_for(i+1).model or None} for i,a in enumerate(AGENTS)]
@app.get('/api/v1/agents/{agent_id}',dependencies=[Depends(auth)])
async def agent(agent_id:str):
    if agent_id not in BY_ID: raise HTTPException(404,'Agent not found')
    a=BY_ID[agent_id]; return {'id':a.id,'name':a.name,'instruction':a.instruction}
@app.post('/api/v1/agents/{agent_id}/run',dependencies=[Depends(auth)])
async def run_agent(agent_id:str,req:TaskRequest):
    if agent_id not in BY_ID: raise HTTPException(404,'Agent not found')
    task_id=str(uuid.uuid4())
    try:
        async with asyncio.timeout(req.deadline_seconds): return await engine.run_agent(agent_id,task_id,req.objective,[e.model_dump() for e in req.evidence])
    except TimeoutError: raise HTTPException(504,'Agent timed out')
@app.get('/api/v1/providers',dependencies=[Depends(auth)])
async def providers():
    return [{'agent_id':a.id,'provider':(c:=config_for(i+1)).provider,'model':c.model or None,'configured':bool(c.model and c.base_url and (c.api_key or c.provider in ('ollama','vllm'))),'health':'unknown (inference not verified)'} for i,a in enumerate(AGENTS)]
@app.get('/api/v1/system/health',dependencies=[Depends(auth)])
async def health():
    from sqlalchemy import text
    try:
        with store.engine.connect() as c: c.execute(text('select 1'))
        db='ok'
    except Exception: db='unavailable'
    return {'database':db,'active_tasks':len(engine.jobs),'provider_health':'not probed','kronos':'configured, not probed' if os.getenv('KRONOS_URL') else 'not configured'}
@app.get('/api/v1/system/metrics',dependencies=[Depends(auth)])
async def metrics():
    outputs=store.list('output',limit=1000)
    return {'sample_size':len(outputs),'completed':sum(o['status']=='completed' for o in outputs),'failed':sum(o['status']=='failed' for o in outputs),'note':'Most recent 1000 persisted agent runs'}
@app.get('/api/v1/decisions',dependencies=[Depends(auth)])
async def decisions(): return store.list('decision')
@app.get('/api/v1/memory/search',dependencies=[Depends(auth)])
async def memory_search(q:str=Query(default='',max_length=200)):
    # Single-principal deployment only. Search audit summaries; no semantic retrieval claimed.
    return [x for x in store.list('output',limit=1000) if q.lower() in json.dumps(x).lower()][:50]
@app.get('/api/v1/performance',dependencies=[Depends(auth)])
async def performance(): return {'metrics':await metrics(),'calibration':'unavailable: evaluated outcomes required'}
class BacktestRequest(BaseModel):
    returns:list[float]=Field(min_length=1,max_length=10000)
    transaction_cost:float=Field(default=0,ge=0,le=1)
@app.post('/api/v1/backtests',dependencies=[Depends(auth)],status_code=201)
async def backtest(req:BacktestRequest):
    try: result=evaluate(req.returns,req.transaction_cost)
    except ValueError as e: raise HTTPException(422,str(e))
    item={'id':str(uuid.uuid4()),'result':result,'method':'user-supplied sequential returns; no strategy or market replay'}
    store.put(item['id'],'backtest',item); return item
@app.get('/api/v1/backtests/{backtest_id}',dependencies=[Depends(auth)])
async def get_backtest(backtest_id:str):
    x=store.get(backtest_id)
    if not x or 'result' not in x: raise HTTPException(404,'Backtest not found')
    return x
@app.websocket('/api/v1/events')
async def events(ws:WebSocket):
    # Browser clients authenticate with the first message, never with a URL query string.
    await ws.accept()
    try:
        token=await asyncio.wait_for(ws.receive_text(),timeout=5)
        expected=os.getenv('SIS_API_KEY','')
        if not expected or not hmac.compare_digest(token,expected): await ws.close(code=1008); return
        q=asyncio.Queue(maxsize=100); engine.subscribers.add(q)
        try:
            while True: await ws.send_json(await q.get())
        finally: engine.subscribers.discard(q)
    except (WebSocketDisconnect,TimeoutError,RuntimeError): pass
