import json
from fastapi.testclient import TestClient
from sis12 import api
from sis12.db import Store
from sis12.engine import Engine

class Fake:
    async def complete(self, system, prompt):
        if 'Select relevant' in system: return json.dumps({'specialists':['research'],'rationale':'test'}),{}
        return json.dumps({'summary':'finding','confidence':0.5,'evidence_ids':[],'assumptions':[],'limitations':[],'recommendation':'NONE'}),{}

def test_api_auth_tasks_and_events(tmp_path,monkeypatch):
    monkeypatch.setenv('SIS_API_KEY','test-key')
    s=Store('sqlite:///'+str(tmp_path/'api.db')); e=Engine(s,lambda _:Fake())
    monkeypatch.setattr(api,'store',s); monkeypatch.setattr(api,'engine',e); api.rate.clear()
    with TestClient(api.app) as client:
        assert client.get('/api/v1/agents').status_code==401
        headers={'X-API-Key':'test-key'}
        assert len(client.get('/api/v1/agents',headers=headers).json())==12
        with client.websocket_connect('/api/v1/events') as ws:
            ws.send_text('test-key')
            r=client.post('/api/v1/tasks',headers=headers,json={'objective':'test','specialists':['research'],'idempotency_key':'abc'})
            assert r.status_code==202
            event=ws.receive_json(); assert event['type']=='task.started'
        r2=client.post('/api/v1/tasks',headers=headers,json={'objective':'test','specialists':['research'],'idempotency_key':'abc'})
        assert r2.json()['id']==r.json()['id']
        assert client.post('/api/v1/tasks',headers=headers,json={'objective':'different','idempotency_key':'abc'}).status_code==409
        assert client.get('/api/v1/tasks/'+r.json()['id'],headers=headers).status_code==200
        assert client.post('/api/v1/backtests',headers=headers,json={'returns':[.1,-.05]}).json()['result']['label']=='simulation'
