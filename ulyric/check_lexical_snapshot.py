"""Run P03.5 acceptance on the pinned local dump and neutral, controlled tokens."""
import argparse
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

from .core import candidate, resolve, tokenize
from .lexical import CATEGORIES, review_candidates
from .lexical_sources import WiktionarySnapshot, propose_sources

SHA256 = '98bebfb8013064d23bc6f0981b64cd097f64e098c9e434ebb97684c9606cc2da'
VERSION = 'ruwiktionary 2026-11-01, wiktextract 19f9a30, wikitextprocessor 6f96ddf'


def check(path):
    started = perf_counter()
    snapshot = WiktionarySnapshot(path, edition='ru', version=VERSION, expected_sha256=SHA256)
    loaded = perf_counter()

    def classify(lines):
        body, words = tokenize(lines)
        tokens = [resolve(w, [candidate('noun', w.surface, 'neutral_fixture', raw={'known': True})]) for w in words]
        labels = propose_sources(body, words, tokens, snapshots=[snapshot])
        return tokens, labels

    tokens, labels = classify(['чело печи'])
    decision = dict(category='poetic', token_ids=[1], decision='reject', evidence=[dict(
        kind='context_review', source='neutral fixture: stove opening', version='1',
        note='Technical usage excludes the poetic sense.')])
    review = review_candidates(tokens, labels, [decision])
    if not review['rejected_candidates'] or review['supported_counts']:
        raise ValueError('context decision mismatch')
    for lines, category, expected in [
        (['десница'], 'elevated', True),
        (['бить баклуши'], 'phraseological', True),
        (['бить, баклуши'], 'phraseological', False),
        (['бить', '', 'баклуши'], 'phraseological', False),
    ]:
        _, labels = classify(lines)
        if any(x['category'] == category for x in labels) != expected:
            raise ValueError('neutral lexical acceptance mismatch')
    if classify(['абвгдёжз'])[1]:
        raise ValueError('unknown token received a label')
    counts = Counter(cat for values in snapshot.index.values() for cat, _ in values)
    return dict(status='PASS', russian_entries=snapshot.russian_entries,
                marked_headwords=len(snapshot.index), markers=dict(sorted(counts.items())),
                absent=sorted(CATEGORIES-counts.keys()), load_seconds=round(loaded-started, 3),
                query_seconds=round(perf_counter()-loaded, 3), sha256=SHA256)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dump', type=Path)
    print(json.dumps(check(parser.parse_args().dump), sort_keys=True))
