"""Set and confidence metrics for extracted skills."""
from __future__ import annotations
from collections.abc import Iterable

def precision_recall_f1(predicted: Iterable, expected: Iterable) -> dict[str,float]:
    p,e=set(predicted),set(expected);tp=len(p&e)
    precision=tp/len(p) if p else (1.0 if not e else 0.0)
    recall=tp/len(e) if e else (1.0 if not p else 0.0)
    f1=2*precision*recall/(precision+recall) if precision+recall else 0.0
    return {"precision":precision,"recall":recall,"f1":f1}

def evaluate_extraction(predicted: Iterable, expected: Iterable, threshold: float=0.5) -> dict[str,float]:
    """Evaluate candidate dicts ({skill_name, confidence}) by normalized skill name."""
    normalize=lambda s:" ".join(str(s).casefold().split())
    rows=list(predicted); picked=[r.get("skill_name","") for r in rows if float(r.get("confidence",1))>=threshold]
    result=precision_recall_f1(map(normalize,picked),map(normalize,expected))
    result["coverage"] = len({normalize(r.get("skill_name","")) for r in rows})/max(1,len(set(map(normalize,expected))))
    return result
