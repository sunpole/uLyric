"""Offline source-backed lexical proposals; absence of evidence is not neutrality."""
from collections import Counter
from copy import deepcopy
from .core import validate_tokens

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


def propose(tokens, records, *, body=None, words=None):
    """Match local curated lemma sequences exactly; never claim sense confirmation.

    Every record includes evidence from a versioned source; no built-in dictionary
    or remote lookups. Multiword matches are provisional until contextual review.
    """
    if (body is None) != (words is None):
        raise ValueError('body and words must be provided together')
    if words is not None:
        validate_tokens(words, tokens)
    found = {}
    for record in records:
        keys = record['lemmas']
        if not isinstance(keys,list) or not keys or any(not isinstance(k,str) or not k for k in keys) or record['category'] not in CATEGORIES:
            raise ValueError('invalid lexicon entry')
        require_evidence(record['evidence'])
        if not any(e['kind'] in ('dictionary','corpus_reference') for e in record['evidence']):
            raise ValueError('lexicon record needs a cited source')
        for start in range(len(tokens)-len(keys)+1):
            chunk = tokens[start:start+len(keys)]
            if len(keys) > 1:
                if words is None:
                    raise ValueError('multiword matching needs source boundaries')
                if not contiguous(body, words[start:start+len(keys)]):
                    continue
            if [t.get('lemma') for t in chunk] == keys and all(t.get('lemma_resolution')=='resolved' for t in chunk):
                merge_proposal(found, record['category'], [t['token_id'] for t in chunk], record['evidence'])
    return list(found.values())

def contiguous(body, words):
    """Only whitespace, within one stanza and adjacent source lines."""
    return all(a.stanza == b.stanza and b.source_line - a.source_line in (0, 1)
               and a.absolute_end < b.absolute_start
               and body[a.absolute_end:b.absolute_start].isspace()
               for a, b in zip(words, words[1:]))


def merge_proposal(found, category, ids, evidence):
    k = (category, tuple(ids))
    item = found.setdefault(k, dict(category=category, token_ids=list(ids),
                                   status='provisional', confidence='low', evidence=[]))
    for e in evidence:
        if e not in item['evidence']:
            item['evidence'].append(deepcopy(e))


def review_candidates(tokens, proposals, decisions=(), reviews=()):
    """Explicit human/context decisions; no inference of a word's meaning.
    Rejections are retained separately, not silently counted as neutral.
    """
    tokens, decisions = list(tokens), list(decisions)
    proposals = deepcopy(list(proposals))
    apply(tokens, proposals)
    by_key = {(x['category'], tuple(x['token_ids'])): x for x in proposals}
    seen, rejected = set(), []
    for d in decisions:
        k = (d['category'], tuple(d['token_ids']))
        if k not in by_key or k in seen or d['decision'] not in ('confirm', 'reject', 'dispute'):
            raise ValueError('invalid candidate decision')
        seen.add(k)
        require_evidence(d['evidence'])
        if not any(e['kind'] in REVIEW_KINDS for e in d['evidence']):
            raise ValueError('context decision needs contextual evidence')
        label = by_key[k]
        label['evidence'].extend(deepcopy(d['evidence']))
        if d['decision'] == 'reject':
            rejected.append(by_key.pop(k))
        elif d['decision'] == 'confirm':
            label['status'] = 'supported'
            label['confidence'] = 'medium'
        else:
            label['status'] = 'disputed'
    result = apply(tokens, list(by_key.values()), reviews)
    result['candidate_decisions'] = deepcopy(list(decisions))
    result['rejected_candidates'] = rejected
    return result
