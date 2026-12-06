import unittest
from ulyric.lexical import apply, propose
from ulyric.core import tokenize, resolve, candidate


class Lexical(unittest.TestCase):
    def setUp(self):
        self.tokens = [dict(token_id=i+1,lemma=k,lemma_resolution='resolved',lexical_review='pending') for i,k in enumerate(['лампа','светить','ярко'])]
        self.source = dict(kind='dictionary',source='synthetic fixture',version='1',note='test-only dictionary entry')
        self.review = dict(kind='context_review',source='synthetic fixture',version='1',note='test-only contextual decision')

    def label(self, cat='poetic', span=None, status='supported', evidence=None):
        return dict(category=cat,token_ids=span or [1],status=status,confidence='medium',evidence=evidence or [self.review])

    def test_no_evidence_not_neutral(self):
        r=apply(self.tokens)
        self.assertEqual(r['supported_counts'],{})
        self.assertFalse(r['complete'])
        self.assertEqual(r['coverage'],0)

    def test_local_proposal_not_confirmed(self):
        body, words=tokenize(['Лампа светит ярко'])
        tokens=[resolve(w,[candidate('noun', t['lemma'], 'test', raw={'known':True})])
                for w,t in zip(words,self.tokens)]
        labels=propose(tokens,[dict(lemmas=['лампа','светить'],category='phraseological',evidence=[self.source])],body=body,words=words)
        self.assertEqual(labels[0]['token_ids'],[1,2])
        self.assertEqual(labels[0]['status'],'provisional')
        self.assertEqual(apply(self.tokens,labels)['supported_counts'],{})
        with self.assertRaises(ValueError):
            apply(self.tokens,[dict(labels[0],status='supported')])

    def test_review_coverage_and_no_mutation(self):
        reviews=[dict(token_id=i,status='reviewed',evidence=[self.review]) for i in (1,2,3)]
        r=apply(self.tokens,[self.label(span=[1,2]),self.label(cat='church',span=[2])],reviews)
        self.assertTrue(r['complete'])
        self.assertEqual(r['supported_counts']['poetic'],2)
        self.assertEqual(r['supported_counts']['church'],1)
        self.assertEqual(r['supported_counts']['slang'],0)
        self.assertEqual(self.tokens[0]['lexical_review'],'pending')

    def test_reject_invalid(self):
        for labels in ([self.label(span=[1,3])],[self.label(span=[4])],[self.label(),self.label()],
                       [self.label(cat='neutral'),self.label(cat='poetic')], [dict(self.label(),evidence=[])],
                       [dict(self.label(),evidence=[dict(self.review,version='')])]):
            with self.assertRaises(ValueError):
                apply(self.tokens,labels)

    def test_provisional_overlap_and_unknown(self):
        r=apply(self.tokens,[self.label(cat='neutral'),self.label(cat='poetic',status='provisional')])
        self.assertEqual(r['supported_counts'],{'neutral':1})
        self.tokens[0]['lemma_resolution']='unresolved'
        self.assertEqual(propose(self.tokens,[dict(lemmas=['лампа'],category='poetic',evidence=[self.source])]),[])
