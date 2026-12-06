import gzip
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from ulyric.core import tokenize, candidate, resolve
from ulyric.lexical import propose, review_candidates
from ulyric.lexical_sources import WiktionarySnapshot, propose_sources


class LexicalSources(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'fixture.jsonl.gz'
        # Invented fixture entries, not a copied dictionary.
        entries = [
            dict(lang_code='ru', word='лампа', pos='noun', senses=[
                dict(tags=['poetic']), dict(tags=['colloquial']), dict(tags=['poetic'])]),
            dict(lang_code='ru', word='лампа светит', pos='phrase', senses=[dict(tags=['idiomatic'])]),
            dict(lang_code='ru', word='ярко', pos='adverb', senses=[dict(tags=['rare'])]),
            dict(lang_code='ru', word='лампочка', pos='noun', senses=[dict(tags=['literary'])]),
            dict(lang_code='en', word='лампа', pos='noun', senses=[dict(tags=['archaic'])])]
        with gzip.open(self.path, 'wt', encoding='utf-8') as f:
            for e in entries:
                f.write(json.dumps(e, ensure_ascii=False)+'\n')
        self.sha=hashlib.sha256(self.path.read_bytes()).hexdigest()
        self.snapshot=WiktionarySnapshot(self.path, edition='en', version='synthetic fixture', expected_sha256=self.sha)

    def analysis(self, lines):
        body, words=tokenize(lines)
        tokens=[resolve(w,[candidate('noun',w.surface,'pymorphy3',raw=dict(known=True,grammemes=['Arch'] if w.surface=='ярко' else []))]) for w in words]
        return body,words,tokens

    def labels(self, lines, **kw):
        return propose_sources(*self.analysis(lines), snapshots=[self.snapshot], **kw)

    def test_hash_and_language(self):
        self.assertEqual(self.snapshot.russian_entries,4)
        with self.assertRaises(ValueError):
            WiktionarySnapshot(self.path,edition='en',version='test',expected_sha256='0'*64)

    def test_senses_merged_and_unknown_not_neutral(self):
        labels=self.labels(['лампа ярко'])
        self.assertEqual({x['category'] for x in labels},{'poetic','colloquial'})
        self.assertEqual(len(next(x for x in labels if x['category']=='poetic')['evidence']),2)
        self.assertTrue(all(x['status']=='provisional' for x in labels))

    def test_boundaries(self):
        for lines, expected in [(['лампа светит'],True),(['лампа','светит'],True),
                                (['лампа, светит'],False),(['лампа — светит'],False),
                                (['лампа','','светит'],False)]:
            self.assertEqual(any(x['category']=='phraseological' for x in self.labels(lines)),expected)

    def test_legacy_propose_requires_boundaries(self):
        body,words,tokens=self.analysis(['лампа, светит'])
        records=[dict(lemmas=['лампа','светит'],category='phraseological',
                      evidence=[dict(kind='dictionary',source='test',version='1',note='fixture')])]
        with self.assertRaises(ValueError):
            propose(tokens,records)
        self.assertEqual(propose(tokens,records,body=body,words=words),[])

    def test_dictionary_marker(self):
        labels=self.labels(['ярко'],opencorpora_version='fixture')
        self.assertEqual([x['category'] for x in labels],['archaic'])

    def test_ru_literary_is_ambiguous(self):
        snapshot=WiktionarySnapshot(self.path,edition='ru',version='fixture',expected_sha256=self.sha)
        self.assertEqual(propose_sources(*self.analysis(['лампочка']),snapshots=[snapshot]),[])

    def test_review_and_reject(self):
        body,words,tokens=self.analysis(['лампа'])
        labels=propose_sources(body,words,tokens,snapshots=[self.snapshot])
        evidence=[dict(kind='context_review',source='fixture',version='1',note='review of intended test meaning')]
        decisions=[dict(category='poetic',token_ids=[1],decision='reject',evidence=evidence),
                   dict(category='colloquial',token_ids=[1],decision='confirm',evidence=evidence)]
        result=review_candidates(tokens,labels,decisions)
        self.assertEqual(result['supported_counts'],{'colloquial':1})
        self.assertEqual(len(result['rejected_candidates']),1)
        self.assertFalse(result['complete'])
        self.assertTrue(all(x['status']=='provisional' for x in labels))
