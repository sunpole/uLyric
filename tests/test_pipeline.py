import unittest
from ulyric.core import candidate
from ulyric.pipeline import analyze, corpus


class Pipeline(unittest.TestCase):
    def test_corpus(self):
        a=analyze(['Лампа светит.'])
        b=analyze(['Лампа горит.'])
        c=corpus([('a',a),('b',b)])
        self.assertEqual(c['word_tokens'],4)
        self.assertEqual(c['ttr_forms'],.75)
        self.assertEqual(c['frequencies']['forms']['лампа'],2)
        self.assertEqual(c['document_frequencies']['forms']['лампа'],2)
        self.assertEqual(sum(c['frequencies']['form_ngrams'].values()),2)
        self.assertIsNone(c['ttr_lemmas'])
        with self.assertRaises(ValueError):
            corpus([('a',a),('a',b)])

    def test_partial_alignment(self):
        class Split:
            def parse(self, body):
                c=candidate('pronoun','кто','context')
                return [(0,3,c),(4,6,c)]
        result=analyze(['Кто-то'],context=Split())
        self.assertEqual(result['context_aligned'],0)
        self.assertEqual(len(result['tokens']),1)
        self.assertEqual(len(result['tokens'][0]['candidates']),2)
        self.assertEqual(result['tokens'][0]['pos_resolution'],'unresolved')

    def test_lemma_gap(self):
        class Dictionary:
            def parse(self, surface):
                return [] if surface=='и' else [candidate('noun','кот','dictionary',raw={'known':True})]
        a=analyze(['Кот и кот'],dictionary=Dictionary())
        self.assertEqual(a['summary']['lemma_ngrams'],{})
        self.assertIsNone(a['summary']['metrics']['ttr_lemmas'])
