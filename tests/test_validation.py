import json
import tempfile
import unittest
from pathlib import Path
from ulyric.schema_validation import OfflineSchemas
from ulyric.text_counts import audit, count, git_blob_sha, body_from_source, words


class Validation(unittest.TestCase):
    def test_schema_reference_and_negative(self):
        with tempfile.TemporaryDirectory() as d:
            schema = {'$schema':'https://json-schema.org/draft/2020-12/schema', '$id':'urn:test:common',
                      '$defs':{'record':{'type':'object','required':['n'],'properties':{'n':{'type':'integer','minimum':0}},'additionalProperties':False}}}
            root = {'$schema':schema['$schema'],'$ref':'urn:test:common#/$defs/record'}
            for name,value in [('common',schema),('root',root)]:
                Path(d,name+'.schema.json').write_text(json.dumps(value),encoding='utf-8')
            v=OfflineSchemas(d)
            self.assertEqual(v.validate('root.schema.json',{'n':0}),[])
            self.assertEqual(v.validate('root.schema.json',{'n':-1}),['minimum'])
            self.assertEqual(v.validate('root.schema.json',{'x':'private'}),['additionalProperties','required'])
            with self.assertRaises(ValueError):
                v.require('root.schema.json',{'n':None})

    def test_unknown_reference_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d,'root.schema.json').write_text(json.dumps({'$schema':'https://json-schema.org/draft/2020-12/schema','$ref':'https://example.invalid/schema'}))
            with self.assertRaises(Exception):
                OfflineSchemas(d).validate('root.schema.json',{})

    def test_counts(self):
        x=count(['Ёж, кто-то…','','Ёж.'])
        self.assertEqual((x['verse_lines'],x['stanzas'],x['blank_lines'],x['words'],x['unique_word_forms']), (2,2,1,3,2))
        self.assertEqual(x['punctuation'],{',':1,'-':1,'…':1,'.':1})
        self.assertEqual(x['characters_including_linebreaks'],x['characters_with_spaces_no_linebreaks']+2)
        self.assertEqual(x['letters'],9)

    def test_blob_and_approved_lines(self):
        data='Заглавие\r\n\r\nЁж.\r\n\r\nДата\r\n'.encode()
        sha=git_blob_sha(data)
        self.assertEqual(body_from_source(data,sha,[3]),['Ёж.'])
        self.assertTrue(audit(data,sha,[3],count(['Ёж.']))['ok'])
        self.assertEqual(audit(data,sha,[3],dict(count(['Ёж.']),words=99))['mismatch_fields'],['words'])
        for ids in ([3,3],[0],[2,3],[3,4],[]):
            with self.assertRaises(ValueError):
                body_from_source(data,sha,ids)
        with self.assertRaises(ValueError):
            body_from_source(data,'0'*40,[3])

    def test_unicode(self):
        self.assertEqual(list(words('Кто-то 12 а’б — в‑г')),['Кто-то','12','а’б','в‑г'])
        self.assertEqual(count(['... …'])['punctuation_total'],4)
