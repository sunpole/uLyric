"""Offline, read-only linguistic primitives. No repository or network access."""
from collections import Counter
from dataclasses import dataclass
import re
import unicodedata as ud

CATEGORIES = tuple('noun verb adjective pronoun adverb numeral participle gerund preposition conjunction particle interjection other'.split())
CONTENT = set('noun verb adjective adverb participle gerund'.split())
WORD = re.compile(r"[^\W_]+(?:[-\u2011'’][^\W_]+)*", re.UNICODE)


def key(s):
    return ud.normalize('NFC', s).lower()


@dataclass(frozen=True)
class Word:
    token_id: int
    source_line: int
    verse_line: int
    stanza: int
    start: int
    end: int
    absolute_start: int
    absolute_end: int
    surface: str


def tokenize(lines, source_lines=None):
    """Input is already approved body, split into logical lines without CR/LF."""
    lines = list(lines)
    ids = list(range(1, len(lines) + 1)) if source_lines is None else list(source_lines)
    if len(ids) != len(lines) or any(type(i) is not int or i < 1 for i in ids) or ids != sorted(set(ids)):
        raise ValueError('invalid source line mapping')
    if any('\n' in line or '\r' in line for line in lines):
        raise ValueError('expected individual lines')
    words, offset, stanza, verse, active = [], 0, 0, 0, False
    for source, line in zip(ids, lines):
        if line.strip():
            if not active:
                stanza += 1
            active = True
            verse += 1
            for m in WORD.finditer(line):
                words.append(Word(len(words)+1, source, verse, stanza, m.start(), m.end(), offset+m.start(), offset+m.end(), m.group()))
        else:
            active = False
        offset += len(line)+1
    return '\n'.join(lines), words


def candidate(category, lemma, source, *, upos=None, features=None, raw=None):
    if category not in CATEGORIES:
        raise ValueError('invalid category')
    return dict(report_category=category, lemma=key(lemma) if lemma else None, source=source, upos=upos, features=features or {}, raw=raw or {})


def resolve(word, dictionary, context=None):
    """Accept only known dictionary consensus or a uniquely aligned matching context candidate."""
    options = list(dictionary)
    known = [c for c in options if c['raw'].get('known') is True]
    selected = known
    decision = 'rule'
    ordinal_agreement = False
    if word.surface.isdecimal():
        selected = [candidate('numeral', word.surface, 'numeric-rule', upos='NUM')]
        options.extend(selected)
    elif context is not None:
        options.append(context)
        selected = [c for c in known if c['report_category'] == context['report_category']]
        if context['upos'] == 'ADJ' and context['report_category'] == 'adjective':
            adjectival = [c for c in known if c['lemma'] == context['lemma']
                          and c['raw'].get('grammemes') and 'ADJF' in c['raw']['grammemes']]
            ordinal_agreement = bool(adjectival) and all(
                c['report_category'] == 'numeral' and 'Anum' in c['raw']['grammemes'] for c in adjectival)
            if ordinal_agreement:
                selected = adjectival
        if selected:
            decision = 'agreed'
        else:
            selected = []
    categories = {c['report_category'] for c in selected if not c['raw'].get('category_uncertain')}
    pos = next(iter(categories)) if len(categories) == 1 and all(not c['raw'].get('category_uncertain') for c in selected) else None
    lemmas = {c['lemma'] for c in selected}
    if context is not None and not word.surface.isdecimal():
        lemmas &= {context['lemma']}
    lemma = next(iter(lemmas)) if len(lemmas) == 1 else None
    # Do not silently normalize an explicitly written ё into е.
    if lemma and 'ё' in key(word.surface) and key(word.surface).replace('ё', 'е') == lemma:
        lemma = None
    chosen = context if context is not None and (ordinal_agreement or pos == context['report_category']) else (selected[0] if len(selected) == 1 else None)
    if pos is None or lemma is None:
        decision = 'unresolved'
    evidence = [dict(kind='rule', source='morphology-1', version='1', note='numeric / known dictionary consensus / exact context agreement; otherwise unresolved')]
    if ordinal_agreement:
        evidence.append(dict(kind='rule', source='OpenCorpora Anum + UD ADJ', version='1',
                             note='Same adjectival lemma and unambiguous ordinal dictionary marker.'))
    return dict(token_id=word.token_id, source_line=word.source_line, verse_line=word.verse_line,
                start=word.start, end=word.end, surface=word.surface, form_key=key(word.surface),
                lemma=lemma, report_category=pos or 'other', upos=chosen['upos'] if chosen else None,
                features=chosen['features'] if chosen else {}, decision=decision, candidates=options,
                evidence=evidence, lexical_review='pending', pos_resolution='resolved' if pos else 'unresolved',
                lemma_resolution='resolved' if lemma is not None else 'unresolved')


def validate_tokens(words, tokens):
    if len(words) != len(tokens):
        raise ValueError('word count mismatch')
    for w, t in zip(words, tokens):
        for field in ('token_id', 'source_line', 'verse_line', 'start', 'end', 'surface'):
            if t[field] != getattr(w, field):
                raise ValueError('token alignment mismatch')
        if t['form_key'] != key(w.surface) or t['report_category'] not in CATEGORIES:
            raise ValueError('invalid token key/category')
        if t['pos_resolution'] not in ('resolved', 'unresolved') or (t['pos_resolution']=='unresolved' and t['report_category']!='other'):
            raise ValueError('invalid POS status')
        if t['lemma_resolution'] not in ('resolved', 'unresolved') or (t['lemma_resolution']=='unresolved') != (t['lemma'] is None):
            raise ValueError('invalid lemma status')
        if t['lemma'] is not None and (not t['lemma'] or key(t['lemma'])!=t['lemma']):
            raise ValueError('invalid lemma')


def mattr(values, window=25):
    if len(values) < window or None in values:
        return None
    return sum(len(set(values[i:i+window]))/window for i in range(len(values)-window+1))/(len(values)-window+1)


def ngrams(body, words, values):
    out = Counter()
    run = []
    previous = None
    for w, v in zip(words, values):
        if previous is not None and (w.stanza != previous.stanza or any(ud.category(ch).startswith('P') for ch in body[previous.absolute_end:w.absolute_start])):
            run.clear()
        if v is None:
            run.clear()
        else:
            run.append(v)
            for k in (2, 3):
                if len(run) >= k:
                    out[tuple(run[-k:])] += 1
        previous = w
    return out


def summarize(body, words, tokens):
    validate_tokens(words, tokens)
    forms = [t['form_key'] for t in tokens]
    lemmas = [t['lemma'] for t in tokens]
    n = len(forms)
    f, l = Counter(forms), Counter(x for x in lemmas if x is not None)
    resolved = sum(l.values())
    complete = resolved == n
    categories = Counter(t['report_category'] for t in tokens)
    unknown_pos = sum(t['pos_resolution']=='unresolved' for t in tokens)
    ratio = lambda a, b: a/b if b else None
    metrics = dict(word_tokens=n, unique_forms=len(f), unique_lemmas=len(l) if complete else None,
                   resolved_lemma_tokens=resolved, unresolved_lemma_tokens=n-resolved,
                   hapax_forms=sum(v==1 for v in f.values()), hapax_lemmas=sum(v==1 for v in l.values()) if complete else None,
                   ttr_forms=ratio(len(f), n), ttr_lemmas=ratio(len(l), n) if complete else None,
                   mattr25_forms=mattr(forms), mattr25_lemmas=mattr(lemmas),
                   lexical_density=ratio(sum(categories[c] for c in CONTENT), n) if not unknown_pos else None,
                   repeat_token_share=ratio(n-len(f), n))
    return dict(counts={c:categories[c] for c in CATEGORIES}, metrics=metrics, unresolved_pos=unknown_pos,
                forms=f, lemmas=l, form_ngrams=ngrams(body, words, forms), lemma_ngrams=ngrams(body, words, lemmas))
