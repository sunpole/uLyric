"""Compose local adapters and counters without writing to any archive."""
from collections import Counter
from .core import tokenize, resolve, summarize, validate_tokens
from .adapters import align


def analyze(lines, source_lines=None, *, dictionary=None, context=None):
    body, words = tokenize(lines, source_lines)
    spans = context.parse(body) if context is not None and words else []
    aligned = align(words, spans)
    tokens = []
    for w in words:
        d = dictionary.parse(w.surface) if dictionary is not None else []
        c = aligned.get(w.token_id)
        t = resolve(w, d, c)
        if context is not None and c is None:
            # Preserve split/overlapping spans instead of pretending they aligned.
            overlaps = [(a,b,x) for a,b,x in spans if a < w.absolute_end and b > w.absolute_start]
            for a,b,x in overlaps:
                if x is not None:
                    t['candidates'].append(dict(x, raw=dict(x['raw'], unaligned_span=[a,b])))
            t['evidence'].append(dict(kind='rule',source='alignment',version='1',note='no single exact contextual span; dictionary-only resolution, if possible'))
        tokens.append(t)
    return dict(body=body, words=words, tokens=tokens, summary=summarize(body,words,tokens),
                context_requested=context is not None, context_aligned=sum(c is not None for c in aligned.values()))


def corpus(documents):
    """Iterable of (unique document ID, analysis); no cross-document ngrams."""
    seen = set()
    totals = {k:Counter() for k in ('forms','lemmas','form_ngrams','lemma_ngrams')}
    df = {k:Counter() for k in totals}
    n = resolved = windows = lemma_windows = 0
    weighted = lemma_weighted = 0.0
    for doc_id, result in documents:
        if not doc_id or doc_id in seen:
            raise ValueError('duplicate or empty document ID')
        seen.add(doc_id)
        s = summarize(result['body'],result['words'],result['tokens'])
        m = s['metrics']
        for k in totals:
            totals[k].update(s[k])
            df[k].update(s[k].keys())
        n += m['word_tokens']
        resolved += m['resolved_lemma_tokens']
        w = max(m['word_tokens']-24,0)
        if m['mattr25_forms'] is not None:
            windows += w
            weighted += w*m['mattr25_forms']
        if m['mattr25_lemmas'] is not None:
            lemma_windows += w
            lemma_weighted += w*m['mattr25_lemmas']
    return dict(documents=len(seen),word_tokens=n,resolved_lemma_tokens=resolved,frequencies=totals,document_frequencies=df,
                ttr_forms=len(totals['forms'])/n if n else None,
                ttr_lemmas=len(totals['lemmas'])/n if n and resolved==n else None,
                mattr25_forms=weighted/windows if windows else None,mattr25_lemmas=lemma_weighted/lemma_windows if lemma_windows else None,
                windows=windows,lemma_windows=lemma_windows)
