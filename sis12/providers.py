"""Real HTTP inference adapters. No provider is considered healthy until inference succeeds."""
import asyncio, json, os, time
from dataclasses import dataclass
import httpx

class ProviderError(Exception): pass
@dataclass(frozen=True)
class ModelConfig:
    provider: str
    model: str
    base_url: str
    api_key: str
    timeout: float = 45
    retries: int = 1
    max_tokens: int = 1200
    temperature: float = 0.2

def config_for(agent_index):
    prefix = f'AGENT_{agent_index:02d}_'
    p = os.getenv(prefix+'PROVIDER', os.getenv('DEFAULT_PROVIDER','openai')).lower()
    model = os.getenv(prefix+'MODEL', os.getenv('DEFAULT_MODEL',''))
    defaults = {'openai':'https://api.openai.com/v1','deepseek':'https://api.deepseek.com/v1', 'anthropic':'https://api.anthropic.com/v1','gemini':'https://generativelanguage.googleapis.com/v1beta','ollama':'http://localhost:11434/v1'}
    return ModelConfig(p, model, os.getenv(prefix+'BASE_URL', os.getenv(p.upper()+'_BASE_URL', defaults.get(p,''))).rstrip('/'), os.getenv(prefix+'API_KEY', os.getenv(p.upper()+'_API_KEY','')), timeout=float(os.getenv(prefix+'TIMEOUT','45')), retries=int(os.getenv(prefix+'RETRIES','1')))

class Provider:
    def __init__(self, config, client=None):
        self.config, self.client = config, client
    async def complete(self, system, prompt):
        c = self.config
        if not c.model or not c.base_url: raise ProviderError('Model or provider base URL is not configured')
        if c.provider not in {'openai','deepseek','anthropic','gemini','ollama','compatible','vllm'}: raise ProviderError('Unsupported provider: '+c.provider)
        if not c.api_key and c.provider not in {'ollama','vllm'}: raise ProviderError('Provider API key is not configured')
        headers = {'Content-Type':'application/json'}
        if c.provider == 'anthropic':
            headers.update({'x-api-key':c.api_key,'anthropic-version':'2023-06-01'})
            url=c.base_url+'/messages'; body={'model':c.model,'max_tokens':c.max_tokens,'temperature':c.temperature,'system':system,'messages':[{'role':'user','content':prompt}]}
        elif c.provider == 'gemini':
            # Key is sent in a header, not the URL, to avoid URL logging.
            headers['x-goog-api-key']=c.api_key
            url=c.base_url+'/models/'+c.model+':generateContent'; body={'systemInstruction':{'parts':[{'text':system}]},'contents':[{'role':'user','parts':[{'text':prompt}]}], 'generationConfig':{'maxOutputTokens':c.max_tokens,'temperature':c.temperature,'responseMimeType':'application/json'}}
        else:
            if c.api_key: headers['Authorization']='Bearer '+c.api_key
            url=c.base_url+'/chat/completions'; body={'model':c.model,'max_tokens':c.max_tokens,'temperature':c.temperature,'messages':[{'role':'system','content':system},{'role':'user','content':prompt}]}
        own = self.client is None
        client = self.client or httpx.AsyncClient(timeout=c.timeout)
        try:
            for attempt in range(c.retries+1):
                try:
                    r=await client.post(url,headers=headers,json=body,timeout=c.timeout)
                    if r.status_code in (429,500,502,503,504) and attempt<c.retries:
                        await asyncio.sleep(min(2**attempt,4)); continue
                    if r.is_error: raise ProviderError(f'Provider HTTP {r.status_code}')
                    d=r.json()
                    if c.provider=='anthropic': text=''.join(x.get('text','') for x in d['content'] if x.get('type')=='text')
                    elif c.provider=='gemini': text=''.join(x.get('text','') for x in d['candidates'][0]['content']['parts'])
                    else: text=d['choices'][0]['message']['content']
                    return text, d.get('usage',d.get('usageMetadata',{}))
                except (httpx.TimeoutException,httpx.NetworkError) as e:
                    if attempt==c.retries: raise ProviderError('Provider connection failed or timed out') from e
                    await asyncio.sleep(min(2**attempt,4))
                except (KeyError,IndexError,TypeError,ValueError) as e: raise ProviderError('Invalid provider response') from e
        finally:
            if own: await client.aclose()

def parse_json(text):
    text=text.strip()
    if text.startswith('```'):
        text=text.split('\n',1)[-1].rsplit('```',1)[0].strip()
    try: return json.loads(text)
    except (ValueError,TypeError) as e: raise ProviderError('Provider returned invalid JSON') from e
