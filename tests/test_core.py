import unittest
from ulyric.core import tokenize, resolve, candidate, summarize, validate_tokens, mattr
from ulyric.adapters import align, ud_category


class Core(unittest.TestCase):
    def test_ordinal_requires_context_lemma_and_known_marker(self):
        word = tokenize(['Первое'])[1][0]
        ordinal = candidate('numeral','первый','pymorphy3',raw={'known':True,'grammemes':['ADJF','Anum']})
        noun = candidate('noun','первое','pymorphy3',raw={'known':True,'grammemes':['NOUN']})
        ctx = candidate('adjective','первый','stanza',upos='ADJ')
        result = resolve(word,[ordinal,noun],ctx)
        self.assertEqual((result['report_category'],result['lemma'],result['upos']),('numeral','первый','ADJ'))
        self.assertIsNone(resolve(word,[ordinal,noun],dict(ctx,lemma='иной'))['lemma'])
        ordinary = candidate('adjective','первый','pymorphy3',raw={'known':True,'grammemes':['ADJF']})
        self.assertEqual(resolve(word,[ordinal,ordinary],ctx)['report_category'],'adjective')
        self.assertEqual(resolve(word,[ordinal,noun],dict(ctx,upos='NOUN',report_category='noun',lemma='первое'))['report_category'],'noun')

    def test_positions(self):
        body, words = tokenize(['Ёж, кто-то.', '', 'Три 12.'], [2,3,4])
        self.assertEqual([w.surface for w in words], ['Ёж','кто-то','Три','12'])
        self.assertEqual([w.stanza for w in words], [1,1,2,2])
        self.assertEqual([w.source_line for w in words], [2,2,4,4])
        for w in words:
            self.assertEqual(body[w.absolute_start:w.absolute_end], w.surface)

    def test_unknowns_and_frequency(self):
        body, words = tokenize(['Лампа, лампа.', '', 'Лампа светит.'])
        tokens = [resolve(w, []) for w in words]
        s = summarize(body, words, tokens)
        self.assertEqual(sum(s['counts'].values()), 4)
        self.assertEqual(s['counts']['other'], 4)
        self.assertEqual(s['metrics']['ttr_forms'], .5)
        self.assertEqual(s['metrics']['repeat_token_share'], .5)
        self.assertEqual(s['metrics']['hapax_forms'], 1)
        self.assertIsNone(s['metrics']['unique_lemmas'])
        self.assertIsNone(s['metrics']['lexical_density'])
        self.assertEqual(s['form_ngrams'], {('лампа','светит'):1})

    def test_resolution(self):
        _, words = tokenize(['мыла'])
        w = words[0]
        d = [candidate('noun','мыло','dictionary',raw={'known':True}),candidate('verb','мыть','dictionary',raw={'known':True})]
        self.assertEqual(resolve(w,d)['pos_resolution'],'unresolved')
        c = candidate('verb','мыть','context',upos='VERB')
        t = resolve(w,d,c)
        self.assertEqual((t['report_category'],t['lemma'],t['decision']),('verb','мыть','agreed'))
        self.assertIsNone(resolve(w,d,candidate('verb','мыло','context'))['lemma'])
        self.assertEqual(resolve(w,d,candidate('adjective','мыть','context'))['pos_resolution'],'unresolved')

    def test_numbers_and_yo(self):
        _, words = tokenize(['12 Ёж шёл'])
        self.assertEqual(resolve(words[0],[])['lemma'],'12')
        self.assertIsNone(resolve(words[1],[candidate('noun','еж','dictionary',raw={'known':True})])['lemma'])
        self.assertEqual(resolve(words[2],[candidate('verb','идти','dictionary',raw={'known':True})])['lemma'],'идти')

    def test_empty_and_mattr(self):
        b,w=tokenize([])
        self.assertIsNone(summarize(b,w,[])['metrics']['ttr_forms'])
        self.assertIsNone(mattr(['a']*24))
        self.assertEqual(mattr(['a']*25), .04)
        self.assertIsNone(mattr(['a']*24+[None]))

    def test_bad_tokens(self):
        _,w=tokenize(['Кот кот'])
        ts=[resolve(x,[]) for x in w]
        for field,value in [('token_id',2),('surface','пёс'),('lemma',''),('report_category','noun')]:
            bad=[dict(ts[0],**{field:value}),ts[1]]
            with self.assertRaises(ValueError):
                validate_tokens(w,bad)
        with self.assertRaises(ValueError):
            validate_tokens(w,ts[:1])

    def test_alignment(self):
        _,w=tokenize(['Кто-то пришёл'])
        c=candidate('pronoun','кто-то','context')
        self.assertEqual(align(w,[(0,3,c),(4,6,c)]),{})
        self.assertEqual(align(w,[(0,6,c)]),{1:c})
        self.assertEqual(ud_category('VERB',{'VerbForm':'Part'}),'participle')
        self.assertEqual(ud_category('VERB',{'VerbForm':'Conv'}),'gerund')
        self.assertEqual(ud_category('ADJ',{'NumType':'Ord'}),'numeral')

    def test_reproducibility(self):
        b,w=tokenize(['Кот идёт.'])
        self.assertEqual(summarize(b,w,[resolve(x,[]) for x in w]),summarize(b,w,[resolve(x,[]) for x in w]))
