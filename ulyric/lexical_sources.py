"""Read local Wiktextract JSONL and OpenCorpora metadata; never access the network."""
import gzip
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

from .core import WORD, key, validate_tokens
from .lexical import contiguous, merge_proposal

# Map only explicit, reasonably specific source markers to provisional candidates.
STYLE = dict(colloquial='colloquial', literary='bookish', elevated='elevated',
             poetic='poetic', archaic='archaic', obsolete='archaic',
             slang='slang', neologism='neologism', idiomatic='phraseological',
             vernacular='vernacular', biblical='biblical', ecclesiastical='church',
             theological='theological')
RAW_RU = {'разг.':'colloquial', 'книжн.':'bookish', 'высок.':'elevated',
          'поэт.':'poetic', 'трад.-поэт.':'poetic', 'нар.-поэт.':'poetic',
          'устар.':'archaic', 'старин.':'archaic', 'прост.':'vernacular',
          'жарг.':'slang', 'сленг.':'slang', 'неол.':'neologism',
          'церк.':'church', 'библейск.':'biblical', 'богосл.':'theological'}
# Explicit sense categories observed in the Russian extraction.
RU_SENSE_CATEGORIES = {
    'Поэтические выражения/ru': 'poetic',
    'Возвышенные выражения/ru': 'elevated',
    'Устаревшие выражения/ru': 'archaic',
    'Разговорные выражения/ru': 'colloquial',
    'Жаргонизмы/ru': 'slang',
}
OC = {'Infr':'colloquial', 'Arch':'archaic', 'Slng':'slang'}
RUSSIAN = re.compile(r"[а-яё]+(?:[-\u2011'’][а-яё]+)*", re.IGNORECASE)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def headwords(word):
    # Source spelling may contain a combining acute stress mark; never fold ё.
    parts = key(word.replace('\u0301', '')).split()
    if not parts or not all(RUSSIAN.fullmatch(p) for p in parts):
        return ()
    return tuple(parts)


def source_markers(entry, sense, edition):
    # Russian extractor sometimes collapses different raw labels into one tag
    # (e.g. literary may represent букв.); do not infer bookish from it.
    for tag in sense.get('tags', []):
        if tag in STYLE and not (edition == 'ru' and tag == 'literary'):
            yield STYLE[tag], 'sense tag=' + tag
    if edition == 'ru':
        for name in sense.get('categories', []):
            if isinstance(name, str) and name in RU_SENSE_CATEGORIES:
                yield RU_SENSE_CATEGORIES[name], 'sense category=' + name
        for tag in sense.get('raw_tags', []):
            if tag in RAW_RU:
                yield RAW_RU[tag], 'sense raw_tag=' + tag
        if 'Фразеологизмы/ru' in entry.get('categories', []) or 'Фразеологизмы/ru' in sense.get('categories', []):
            if len(headwords(entry['word'])) > 1:
                yield 'phraseological', 'source category=Фразеологизмы/ru'
    for topic in sense.get('topics', []):
        if topic == 'theology':
            yield 'theological', 'sense topic=theology'
    # Generic religion, formal, figurative, historical, no tag, unknown:
    # no automatic mapping. No automatic neutral or author-specific labels.


class WiktionarySnapshot:
    """Load only source markers, not definitions/examples, in one local pass.

    expected_sha256 pins the exact downloaded bytes, not a publisher signature.
    The caller records the dump date, extraction revision and edition.
    """
    def __init__(self, path, *, edition, version, expected_sha256):
        if edition not in ('en', 'ru') or not isinstance(version, str) or not version.strip():
            raise ValueError('edition and snapshot version required')
        if not re.fullmatch('[0-9a-f]{64}', expected_sha256):
            raise ValueError('expected lowercase SHA-256 required')
        path = Path(path)
        if digest(path) != expected_sha256:
            raise ValueError('snapshot checksum mismatch')
        self.version = version + '; sha256=' + expected_sha256
        self.index = defaultdict(list)
        self.russian_entries = 0
        opener = gzip.open if path.suffix == '.gz' else open
        with opener(path, 'rt', encoding='utf-8') as stream:
            for lineno, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                entry = json.loads(line)
                if entry.get('lang_code') != 'ru':
                    continue
                self.russian_entries += 1
                parts = headwords(entry['word'])
                if not parts:
                    continue
                url = 'https://' + edition + '.wiktionary.org/wiki/' + quote(entry['word'].replace(' ', '_'))
                for n, sense in enumerate(entry.get('senses', []), 1):
                    if sense.get('form_of') or sense.get('alt_of') or 'form-of' in sense.get('tags', []):
                        continue
                    for category, marker in sorted(set(source_markers(entry, sense, edition))):
                        evidence = dict(kind='dictionary', source=url, version=self.version,
                                        note=f'Wiktextract line {lineno}, sense {n}, pos={entry.get("pos", "?")}; {marker}')
                        self.index[parts].append((category, evidence))
        if not self.russian_entries:
            raise ValueError('snapshot contains no Russian entries')
        if digest(path) != expected_sha256:
            raise ValueError('snapshot changed while reading')
        self.lengths = sorted({len(k) for k in self.index})
        self.index = dict(self.index)


def propose_sources(body, words, tokens, *, snapshots=(), opencorpora_version=None):
    """Run on already analyzed local text; return evidence-backed proposals only.

    For phrases, match exact headword sequence by surface or resolved lemmas.
    Reject punctuation, stanza/source-line gaps and non-whitespace separators.
    Inflected variants that cannot match the source headword remain unknown.
    """
    validate_tokens(words, tokens)
    found = {}
    if opencorpora_version is not None:
        if not isinstance(opencorpora_version, str) or not opencorpora_version.strip():
            raise ValueError('OpenCorpora dictionary version required')
        for t in tokens:
            if t['lemma_resolution'] != 'resolved' or t['pos_resolution'] != 'resolved':
                continue
            for c in t['candidates']:
                raw = c.get('raw', {})
                if (c.get('source') != 'pymorphy3' or raw.get('known') is not True
                        or c.get('lemma') != t['lemma']
                        or c.get('report_category') != t['report_category']):
                    continue
                for gram in sorted(set(raw.get('grammemes', [])) & OC.keys()):
                    evidence = dict(kind='dictionary', source='https://opencorpora.org/',
                                    version=opencorpora_version, note='known matching dictionary form; grammeme=' + gram)
                    merge_proposal(found, OC[gram], [t['token_id']], [evidence])
    for snapshot in snapshots:
        for i in range(len(tokens)):
            for length in snapshot.lengths:
                if i + length > len(tokens):
                    break
                chunk = tokens[i:i+length]
                if not all(t['lemma_resolution'] == 'resolved' for t in chunk):
                    continue
                if length > 1 and not contiguous(body, words[i:i+length]):
                    continue
                # Exact surface handles fixed expressions whose components
                # differ from the dictionary lemmas (e.g. plural objects).
                keys = {tuple(t['form_key'] for t in chunk), tuple(t['lemma'] for t in chunk)}
                for k in sorted(keys):
                    for category, evidence in snapshot.index.get(k, []):
                        merge_proposal(found, category, [t['token_id'] for t in chunk], [evidence])
    return list(found.values())
