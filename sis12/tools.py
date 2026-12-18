"""Deterministic tools; no trading or external side effects."""
import math, os
import httpx

def risk_check(capital, loss, exposure, max_loss_fraction, max_exposure_fraction):
    values=[capital,loss,exposure,max_loss_fraction,max_exposure_fraction]
    if not all(math.isfinite(x) for x in values) or capital <= 0 or loss < 0 or exposure < 0 or not 0 < max_loss_fraction <= 1 or not 0 < max_exposure_fraction <= 1:
        raise ValueError('Invalid risk inputs')
    reasons=[]
    if loss/capital > max_loss_fraction: reasons.append('maximum loss limit exceeded')
    if exposure/capital > max_exposure_fraction: reasons.append('maximum exposure limit exceeded')
    return {'approved':not reasons,'loss_fraction':loss/capital,'exposure_fraction':exposure/capital,'reasons':reasons}

def indicators(closes, period=14):
    if period < 2 or len(closes)<period+1 or not all(math.isfinite(x) and x>0 for x in closes): raise ValueError('Insufficient or invalid closing prices')
    sma=sum(closes[-period:])/period
    alpha=2/(period+1); ema=closes[0]
    for x in closes[1:]: ema=alpha*x+(1-alpha)*ema
    changes=[b-a for a,b in zip(closes[-period-1:-1],closes[-period:])]
    gain=sum(max(x,0) for x in changes)/period; loss=sum(max(-x,0) for x in changes)/period
    rsi=50 if gain==loss==0 else 100 if loss==0 else 100-100/(1+gain/loss)
    return {'sma':sma,'ema':ema,'rsi_simple':rsi,'period':period,'samples':len(closes)}

async def kronos_forecast(candles, horizon):
    url=os.getenv('KRONOS_URL','').rstrip('/')
    if not url: return {'status':'unavailable','reason':'KRONOS_URL is not configured; install and run a compatible forecast service and configure its URL.'}
    if not candles or not 1 <= horizon <= 1000: raise ValueError('Invalid forecast inputs')
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r=await client.post(url+'/forecast',json={'candles':candles,'horizon':horizon}); r.raise_for_status(); data=r.json()
            if not isinstance(data,dict) or not isinstance(data.get('predictions'),list) or len(data['predictions']) != horizon or not all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) for x in data['predictions']): raise ValueError('Invalid forecast response')
            return {'status':'available','result':data}
    except (httpx.HTTPError, ValueError): return {'status':'unavailable','reason':'Forecast service failed or returned invalid output.'}
