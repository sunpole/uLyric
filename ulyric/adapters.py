"""Optional local NLP adapters; never download models during analysis."""
from functools import lru_cache

from .core import candidate, key

OC = dict(NOUN='noun', VERB='verb', INFN='verb', ADJF='adjective', ADJS='adjective', NPRO='pronoun', ADVB='adverb', NUMR='numeral', PRTF='participle', PRTS='participle', GRND='gerund', PREP='preposition', CONJ='conjunction', PRCL='particle', INTJ='interjection')
UD = dict(NOUN='noun', PROPN='noun', VERB='verb', AUX='verb', ADJ='adjective', PRON='pronoun', ADV='adverb', NUM='numeral', ADP='preposition', CCONJ='conjunction', SCONJ='conjunction', PART='particle', INTJ='interjection')


def ud_category(pos, feats):
    if feats.get('VerbForm') == 'Conv':
        return 'gerund'
    if feats.get('VerbForm') == 'Part':
        return 'participle'
    if feats.get('NumType') == 'Ord' and pos in ('NUM','ADJ'):
        return 'numeral'
    if pos == 'DET' and feats.get('PronType'):
        return 'pronoun'
    return UD.get(pos, 'other')


class Dictionary:
    def __init__(self):
        import pymorphy3
        self.engine = pymorphy3.MorphAnalyzer(lang='ru')

    def parse(self, surface):
        result = []
        for p in self.engine.parse(key(surface)):
            tag = p.tag
            grams = sorted(tag.grammemes)
            category = OC.get(tag.POS, 'other')
            if tag.POS in ('ADJF','ADJS') and 'Anum' in grams:
                category = 'numeral'
            elif tag.POS in ('ADJF','ADJS') and 'Apro' in grams:
                category = 'pronoun'
            result.append(candidate(category, p.normal_form, 'pymorphy3', raw=dict(tag=str(tag), grammemes=grams, score=float(p.score), known=bool(p.is_known), category_uncertain=tag.POS in ('COMP','PRED',None))))
        return result


def context_candidate(pos, lemma, feats, source, raw=None):
    return candidate(ud_category(pos, feats), lemma, source, upos=pos, features=feats, raw=raw)


class Stanza:
    def __init__(self, model_dir, package='default'):
        import stanza
        self.engine = stanza.Pipeline('ru', dir=str(model_dir), package=package, processors='tokenize,pos,lemma', download_method=None, use_gpu=False, verbose=False)

    def parse(self, body):
        spans = []
        for sentence in self.engine(body).sentences:
            for t in sentence.tokens:
                if t.start_char is None or t.end_char is None:
                    continue
                if len(t.words) != 1:
                    spans.append((t.start_char, t.end_char, None))
                    continue
                w = t.words[0]
                feats = dict(f.split('=',1) for f in (w.feats or '').split('|') if '=' in f)
                spans.append((t.start_char, t.end_char, context_candidate(w.upos, w.lemma, feats, 'stanza', dict(xpos=w.xpos, text=w.text))))
        return spans


class NatashaVocabulary:
    def __init__(self):
        from natasha.morph.vocab import MorphForm, CACHE_SIZE
        from pymorphy3 import MorphAnalyzer

        # Keep Natasha's OpenCorpora-to-UD mapping with a modern analyzer.
        analyzer = MorphAnalyzer(lang='ru', result_type=MorphForm)
        self.forms = lru_cache(maxsize=CACHE_SIZE)(analyzer.parse)

    def lemmatize(self, word, pos, feats):
        from natasha.morph.lemma import lemmatize

        return lemmatize(self.forms, word, pos, feats)


class Natasha:
    def __init__(self):
        from natasha import Segmenter, NewsEmbedding, NewsMorphTagger
        self.segmenter = Segmenter()
        self.tagger = NewsMorphTagger(NewsEmbedding())
        self.vocab = NatashaVocabulary()

    def parse(self, body):
        from natasha import Doc
        doc = Doc(body)
        doc.segment(self.segmenter)
        doc.tag_morph(self.tagger)
        result = []
        for t in doc.tokens:
            t.lemmatize(self.vocab)
            result.append((t.start, t.stop, context_candidate(t.pos, t.lemma, dict(t.feats or {}), 'natasha')))
        return result


def align(words, spans):
    """Only one exactly matching contextual token may participate in resolution."""
    result = {}
    for w in words:
        overlap = [(a,b,c) for a,b,c in spans if a < w.absolute_end and b > w.absolute_start]
        if len(overlap)==1 and overlap[0][:2] == (w.absolute_start,w.absolute_end):
            result[w.token_id] = overlap[0][2]
    return result
