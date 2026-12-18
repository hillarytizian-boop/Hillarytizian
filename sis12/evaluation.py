"""Evaluation on explicitly supplied simulated returns, not live performance."""
import math, random

def evaluate(returns, cost=0.0):
    if not returns or not all(math.isfinite(x) and x > -1 for x in returns) or not math.isfinite(cost) or cost<0: raise ValueError('Invalid returns or cost')
    xs=[x-cost for x in returns]
    if any(x<=-1 for x in xs): raise ValueError('Cost-adjusted return must exceed -100%')
    equity=peak=1.0; drawdown=0.0
    for x in xs:
        equity*=1+x; peak=max(peak,equity); drawdown=max(drawdown,1-equity/peak)
    wins=[x for x in xs if x>0]; losses=[x for x in xs if x<0]
    mean=sum(xs)/len(xs); variance=sum((x-mean)**2 for x in xs)/len(xs); downside=sum(min(x,0)**2 for x in xs)/len(xs)
    return {'label':'simulation','trades':len(xs),'win_rate':len(wins)/len(xs),'expectancy':mean,'profit_factor':sum(wins)/abs(sum(losses)) if losses else None,'max_drawdown':drawdown,'sharpe_per_observation':mean/math.sqrt(variance) if variance else None,'sortino_per_observation':mean/math.sqrt(downside) if downside else None,'ending_equity':equity}
