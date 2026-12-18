import asyncio, json
import httpx
import pytest
from sis12.agents import AGENTS
from sis12.db import Store
from sis12.engine import Engine
from sis12.providers import ModelConfig, Provider, ProviderError
from sis12.tools import indicators, risk_check, kronos_forecast
from sis12.evaluation import evaluate

class FakeProvider:
    async def complete(self, system, prompt):
        if 'Select relevant' in system: return json.dumps({'specialists':['research','strategy'],'rationale':'test'}),{}
        return json.dumps({'summary':'A bounded finding','confidence':0.5,'evidence_ids':['e1'],'assumptions':[],'limitations':['Not verified'],'recommendation':'BUY'}),{'total_tokens':10}

@pytest.fixture
def store(tmp_path): return Store('sqlite:///'+str(tmp_path/'test.db'))

def test_registry():
    assert len(AGENTS)==12 and len({a.id for a in AGENTS})==12

@pytest.mark.asyncio
async def test_all_agents_and_debate(store):
    from sis12.schemas import TaskRequest, Evidence
    engine=Engine(store,lambda _:FakeProvider(),concurrency=2)
    for a in AGENTS:
        out=await engine.run_agent(a.id,'independent','objective',[{'id':'e1','content':'data','source':''}])
        assert out['status']=='completed'
    req=TaskRequest(objective='Analyze',evidence=[Evidence(id='e1',content='data')])
    store.put('t','task',{'id':'t','status':'queued'},'t')
    await engine.execute('t',req)
    task=store.get('t')
    assert task['status']=='completed' and task['decision']['action']=='ABSTAIN'
    outputs=store.list('output','t')
    assert {x['phase'] for x in outputs} >= {'independent','review','revision','synthesis'}
    assert len(store.list('message','t'))>=3
    assert Store(str(store.engine.url)).get('t')['status']=='completed'

@pytest.mark.asyncio
async def test_provider_http_and_auth():
    def handler(req):
        assert req.headers['Authorization']=='Bearer secret'
        return httpx.Response(200,json={'choices':[{'message':{'content':'{"ok":true}'}}], 'usage':{'total_tokens':5}})
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        p=Provider(ModelConfig('openai','model','https://example.test/v1','secret'),client)
        text,usage=await p.complete('system','prompt')
        assert json.loads(text)['ok'] and usage['total_tokens']==5

@pytest.mark.asyncio
async def test_provider_failure():
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda r:httpx.Response(401,text='secret details'))) as c:
        p=Provider(ModelConfig('openai','model','https://example.test/v1','secret'),c)
        with pytest.raises(ProviderError,match='HTTP 401'): await p.complete('s','p')

@pytest.mark.asyncio
async def test_kronos_unavailable(monkeypatch):
    monkeypatch.delenv('KRONOS_URL',raising=False)
    assert (await kronos_forecast([1],1))['status']=='unavailable'

def test_deterministic_checks():
    assert not risk_check(100,11,20,.1,.5)['approved']
    assert risk_check(100,10,20,.1,.5)['approved']
    assert indicators([1]*20)['rsi_simple']==50
    assert evaluate([.1,-.1])['label']=='simulation'
    with pytest.raises(ValueError): risk_check(0,1,1,.1,.5)

@pytest.mark.asyncio
async def test_concurrency_limit_and_timeout(store):
    from sis12.schemas import TaskRequest
    active=0; peak=0
    class Slow:
        async def complete(self, system, prompt):
            nonlocal active,peak
            active+=1; peak=max(peak,active)
            try: await asyncio.sleep(.02)
            finally: active-=1
            return json.dumps({'summary':'ok','confidence':.5,'evidence_ids':[],'assumptions':[],'limitations':[],'recommendation':'NONE'}),{}
    engine=Engine(store,lambda _:Slow(),concurrency=2)
    outputs=await asyncio.gather(*(engine.run_agent('research','t','test',[]) for _ in range(5)))
    assert all(o['status']=='completed' for o in outputs) and peak==2
    class Never:
        async def complete(self,*args): await asyncio.sleep(10)
    engine=Engine(store,lambda _:Never())
    store.put('timeout','task',{'id':'timeout','status':'queued'},'timeout')
    req=TaskRequest(objective='test',specialists=['research'])
    # Override validation minimum to exercise the deadline without waiting five seconds.
    req.deadline_seconds=.01
    await engine.execute('timeout',req)
    assert store.get('timeout')['status']=='timed_out'

@pytest.mark.asyncio
async def test_invalid_evidence_and_confidence(store):
    class Bad:
        async def complete(self,*args): return json.dumps({'summary':'x','confidence':2,'evidence_ids':['invented']}),{}
    result=await Engine(store,lambda _:Bad()).run_agent('research','t','test',[])
    assert result['status']=='failed'

def test_restart_recovery(store):
    store.put('t','task',{'status':'running'},'t')
    store.recover()
    assert store.get('t')['status']=='interrupted'
