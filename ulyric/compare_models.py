"""Evaluate the frozen neutral P04 cases through the normal uLyric resolver."""
import argparse
from collections import Counter
import json
from pathlib import Path
import socket
from time import perf_counter
from unittest.mock import patch

from .adapters import Dictionary, Natasha, Stanza
from .core import CATEGORIES
from .pipeline import analyze
from .smoke_models import deny


def ratio(a, b):
    return round(a / b, 5) if b else None


def evaluate(model, models):
    started = perf_counter()
    cases = json.loads((Path(__file__).resolve().parents[1] / 'tests/linguistics-neutral.json').read_text('utf-8'))['cases']
    cases = [c for c in cases if isinstance(c['expect'], dict) and 'categories' in c['expect']]
    cases += [dict(id='inversion', text='Тихо у окна\nгорела лампа', expect=dict(
        categories=['adverb','preposition','noun','verb','noun'], lemmas=['тихо','у','окно','гореть','лампа'])),
        dict(id='M15', text='Вуфрель.', expect=dict(categories=[None], lemmas=[None]))]
    dictionary = Dictionary()
    context = Stanza(models) if model == 'stanza' else Natasha() if model == 'natasha' else None
    initialized = perf_counter()
    totals = Counter()
    confusion = Counter()
    errors = []
    for case in cases:
        out = analyze(case['text'].splitlines(), dictionary=dictionary, context=context)
        totals['aligned'] += out['context_aligned']
        for i, (t, gold) in enumerate(zip(out['tokens'],case['expect']['categories'],strict=True)):
            pos = t['report_category'] if t['pos_resolution']=='resolved' else None
            confusion[gold,pos] += 1
            totals['words'] += 1
            totals['oov'] += not any(c['raw'].get('known') for c in t['candidates'])
            totals['unknown_pos'] += pos is None
            totals['unknown_lemma'] += t['lemma'] is None
            if pos != gold:
                totals['wrong_resolved_pos'] += pos is not None
                errors.append([case['id'], i+1, 'pos', gold, pos])
            if 'lemmas' in case['expect']:
                lemma = case['expect']['lemmas'][i]
                totals['lemma_gold'] += 1
                totals['lemma_correct'] += t['lemma']==lemma
                if t['lemma'] != lemma:
                    totals['wrong_resolved_lemma'] += t['lemma'] is not None
                    errors.append([case['id'],i+1,'lemma',lemma,t['lemma']])
    rows = {}
    for c in CATEGORIES:
        tp = confusion[c,c]
        actual = sum(n for (gold,pos),n in confusion.items() if gold==c)
        pred = sum(n for (gold,pos),n in confusion.items() if pos==c)
        rows[c] = dict(support=actual, predicted=pred, correct=tp, precision=ratio(tp,pred),
                       recall=ratio(tp,actual), f1=ratio(2*tp,actual+pred))
    scores = [r['f1'] for r in rows.values() if r['f1'] is not None]
    correct = sum(r['correct'] for r in rows.values())
    support = sum(r['support'] for r in rows.values())
    predicted = sum(r['predicted'] for r in rows.values())
    return dict(model=model, totals=dict(totals), categories=rows, errors=errors,
                micro_f1=ratio(2*correct,support+predicted), macro_f1=ratio(sum(scores),len(scores)),
                pos_accuracy=ratio(correct,support), lemma_accuracy=ratio(totals['lemma_correct'],totals['lemma_gold']),
                correct_oov_abstention=not any(e[0]=='M15' for e in errors),
                load_seconds=round(initialized-started,3), run_seconds=round(perf_counter()-initialized,3))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model',choices=['dictionary','stanza','natasha'],required=True)
    p.add_argument('--models',type=Path,required=True)
    args = p.parse_args()
    with patch.object(socket.socket,'connect',deny), patch.object(socket.socket,'connect_ex',deny), patch.object(socket,'getaddrinfo',deny):
        print(json.dumps(evaluate(args.model,args.models),ensure_ascii=True,sort_keys=True))
