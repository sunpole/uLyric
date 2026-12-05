"""Offline source-backed lexical proposals; absence of evidence is not neutrality."""
from collections import Counter
from copy import deepcopy

CATEGORIES = frozenset('neutral colloquial bookish elevated poetic archaic church theological biblical phraseological vernacular slang neologism occasionalism'.split())
MARKED = frozenset('colloquial bookish elevated poetic archaic vernacular slang'.split())
KINDS = frozenset('dictionary context_model context_review manual_review rule corpus_reference'.split())
REVIEW_KINDS = frozenset(('context_review', 'manual_review'))


def require_evidence(evidence):
    if not isinstance(evidence, list) or not evidence:
        raise ValueError('evidence required')
    for e in evidence:
        if e.get('kind') not in KINDS or any(not isinstance(e.get(k), str) or not e[k].strip() for k in ('source', 'version', 'note')):
            raise ValueError('source, version and reason required')


def apply(tokens, proposals=(), reviews=()):
    """Proposals cite a local source; only explicit context review can support a label.

    Reviews are independently evidenced decisions about a token, not automatic
    deductions from the absence of a dictionary match. Inputs remain unchanged.
    """
    result = deepcopy(list(tokens))
    reviews = list(reviews)
    ids = {t['token_id'] for t in result}
    if ids != set(range(1, len(result)+1)) or [t['token_id'] for t in result] != list(range(1, len(result)+1)):
        raise ValueError('invalid token order')
    labels, seen, by_token = [], set(), {}
    for item in proposals:
        label = deepcopy(item)
        span = label['token_ids']
        category, status = label['category'], label['status']
        if category not in CATEGORIES or status not in ('supported','provisional','disputed') or label['confidence'] not in ('high','medium','low'):
            raise ValueError('invalid lexical label')
        if not span or any(type(i) is not int or i not in ids for i in span) or span != list(range(span[0], span[-1]+1)):
            raise ValueError('invalid token range')
        require_evidence(label['evidence'])
        if status == 'supported' and not any(e['kind'] in REVIEW_KINDS for e in label['evidence']):
            raise ValueError('supported label needs contextual review')
        k = (category, tuple(span))
        if k in seen:
            raise ValueError('duplicate label')
        seen.add(k)
        labels.append(label)
        if status == 'supported':
            for i in span:
                by_token.setdefault(i,set()).add(category)
    if any('neutral' in cats and cats & MARKED for cats in by_token.values()):
        raise ValueError('conflicting supported register')
    decisions = {}
    for review in reviews:
        i = review['token_id']
        if type(i) is not int or i not in ids or i in decisions or review['status'] not in ('reviewed','uncertain','not_applicable'):
            raise ValueError('invalid review decision')
        require_evidence(review['evidence'])
        if not any(e['kind'] in REVIEW_KINDS for e in review['evidence']):
            raise ValueError('review needs contextual evidence')
        decisions[i] = review['status']
    for t in result:
        t['lexical_review'] = decisions.get(t['token_id'], 'pending')
    covered = Counter(c for cats in by_token.values() for c in cats)
    reviewed = sum(x == 'reviewed' for x in decisions.values())
    n = len(result)
    complete = reviewed == n and all(l['status'] == 'supported' for l in labels)
    return dict(tokens=result, labels=labels, reviews=deepcopy(list(reviews)), reviewed=reviewed,
                coverage=reviewed/n if n else None,
                supported_counts={c:covered[c] for c in sorted(CATEGORIES)} if complete else dict(covered),
                complete=complete)


def propose(tokens, records):
    """Match local curated lemma sequences exactly; never claim sense confirmation.

    Every record includes evidence from a versioned source; no built-in dictionary
    or remote lookups. Multiword matches are provisional until contextual review.
    """
    found = []
    for record in records:
        keys = record['lemmas']
        if not isinstance(keys,list) or not keys or any(not isinstance(k,str) or not k for k in keys) or record['category'] not in CATEGORIES:
            raise ValueError('invalid lexicon entry')
        require_evidence(record['evidence'])
        if not any(e['kind'] in ('dictionary','corpus_reference') for e in record['evidence']):
            raise ValueError('lexicon record needs a cited source')
        for start in range(len(tokens)-len(keys)+1):
            chunk = tokens[start:start+len(keys)]
            if [t.get('lemma') for t in chunk] == keys and all(t.get('lemma_resolution')=='resolved' for t in chunk):
                found.append(dict(category=record['category'], token_ids=[t['token_id'] for t in chunk], status='provisional', confidence='low', evidence=deepcopy(record['evidence'])))
    return found
