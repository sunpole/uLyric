"""Hand-curated factual markers, not copied definitions or actual bulk-dump data."""
import unittest
from ulyric.core import candidate, resolve, tokenize
from ulyric.lexical import propose, review_candidates


def record(lemmas, category, oldid, marker):
    return dict(lemmas=lemmas, category=category, evidence=[dict(
        kind='dictionary', source='https://ru.wiktionary.org/w/index.php?oldid='+oldid,
        version='ruwiktionary revision '+oldid, note=marker)])


REFERENCES = [
    record(['чело'], 'poetic', '12462192', 'Russian section, sense 1: поэт.'),
    record(['десница'], 'elevated', '13937356', 'Russian section, senses 1 and 2: высок.'),
    record(['бить', 'баклуша'], 'phraseological', '7728540', 'Russian entry: Фразеологизмы/ru'),
]


class References(unittest.TestCase):
    def analyze(self, lines, lemmas):
        body, words = tokenize(lines)
        tokens = [resolve(w, [candidate('noun', lemma, 'synthetic', raw={'known': True})])
                  for w, lemma in zip(words, lemmas)]
        return tokens, propose(tokens, REFERENCES, body=body, words=words)

    def test_real_reference_does_not_confirm_wrong_sense(self):
        tokens, proposals = self.analyze(['чело печи'], ['чело', 'печь'])
        self.assertEqual([x['category'] for x in proposals], ['poetic'])
        self.assertEqual(proposals[0]['status'], 'provisional')
        review = dict(category='poetic', token_ids=[1], decision='reject', evidence=[dict(
            kind='context_review', source='https://ru.wiktionary.org/w/index.php?oldid=12462192',
            version='ruwiktionary revision 12462192', note='Test context refers to a stove, not the first sense.')])
        result = review_candidates(iter(tokens), proposals, iter([review]))
        self.assertEqual(result['supported_counts'], {})
        self.assertEqual(result['candidate_decisions'], [review])
        self.assertEqual(len(result['rejected_candidates']), 1)

    def test_actual_idiom_and_boundary(self):
        for lines, expected in [(['бить баклуши'], True), (['бить, баклуши'], False)]:
            _, proposals = self.analyze(lines, ['бить', 'баклуша'])
            self.assertEqual(bool(proposals), expected)

    def test_elevated_reference(self):
        _, proposals = self.analyze(['десница'], ['десница'])
        self.assertEqual([x['category'] for x in proposals], ['elevated'])
