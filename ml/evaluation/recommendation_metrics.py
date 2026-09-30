"""Ranking metrics for evaluating learning-resource recommendations."""
from __future__ import annotations
import math
from collections.abc import Sequence

def precision_at_k(recommended: Sequence, relevant: set, k: int) -> float:
    if k <= 0: return 0.0
    chosen=list(recommended[:k])
    return sum(item in relevant for item in chosen) / k

def recall_at_k(recommended: Sequence, relevant: set, k: int) -> float:
    if k <= 0 or not relevant: return 0.0
    return len(set(recommended[:k]) & set(relevant)) / len(relevant)

def reciprocal_rank(recommended: Sequence, relevant: set) -> float:
    return next((1.0/(i+1) for i,item in enumerate(recommended) if item in relevant),0.0)

def ndcg_at_k(recommended: Sequence, relevance: dict, k: int) -> float:
    if k<=0:return 0.0
    dcg=sum(float(relevance.get(item,0))/math.log2(i+2) for i,item in enumerate(recommended[:k]))
    ideal=sorted((float(v) for v in relevance.values()),reverse=True)[:k]
    idcg=sum(v/math.log2(i+2) for i,v in enumerate(ideal))
    return dcg/idcg if idcg else 0.0

def catalog_coverage(recommendations: Sequence[Sequence], catalog_size: int) -> float:
    if catalog_size<=0:return 0.0
    return len({x for row in recommendations for x in row})/catalog_size
