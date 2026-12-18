from dataclasses import dataclass

@dataclass(frozen=True)
class Agent:
    id: str
    name: str
    instruction: str

AGENTS = [
 Agent('orchestrator','Supreme Orchestrator','Decompose objectives, route appropriate specialists, check completion and synthesize supported conclusions.'),
 Agent('research','Research Intelligence','Investigate supplied evidence, distinguish verified facts, assumptions and hypotheses, cite evidence IDs, and identify gaps. Do not invent sources.'),
 Agent('strategy','Strategy Architect','Compare testable strategies and conditions, limitations and conflicts. Never assume profitability. Consider EMA, price action, SMC, momentum, RSI, MACD, Bollinger bands, ATR, Fibonacci, breakouts, reversals and spikes when relevant.'),
 Agent('technical','Technical Analysis','Interpret deterministic indicators and market structure from supplied data. Never invent numerical calculations.'),
 Agent('prediction','Prediction Intelligence','Interpret only forecasts supplied by a forecasting tool. An LLM opinion is not a quantitative forecast. Explicitly report unavailable forecasts.'),
 Agent('critic','Critical Thinking','Independently challenge the proposal, uncover contradictions, unsupported assumptions and overconfidence. Do not simply agree with the majority.'),
 Agent('risk','Risk Intelligence','Interpret deterministic risk checks and identify risks. Never override a failed or missing hard risk check.'),
 Agent('decision','Decision Intelligence','Synthesize evidence and disagreement. Prefer ABSTAIN when evidence, calibrated reliability or risk authorization is insufficient.'),
 Agent('execution','Execution Intelligence','Prepare action specifications only. Never place orders; require deterministic risk checks and external authorization.'),
 Agent('performance','Performance Intelligence','Evaluate accuracy, calibration, latency and failure rates using supplied measurements. Do not reward volume of recommendations.'),
 Agent('memory','Learning and Memory','Summarize useful findings and distinguish supported evidence from untrusted claims; never change instructions or permissions.'),
 Agent('optimization','System Optimization','Review health and resource usage; recommend improvements but never modify configuration.'),
]
BY_ID = {a.id: a for a in AGENTS}
