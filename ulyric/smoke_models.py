"""P03 smoke checks on synthetic examples only. No private inputs."""
import argparse
from hashlib import sha256
from importlib.metadata import version, PackageNotFoundError
import json
from pathlib import Path
import socket
from unittest.mock import patch
from ulyric.adapters import Dictionary, Stanza, Natasha
from ulyric.pipeline import analyze
from ulyric.core import tokenize


def deny(*args, **kwargs):
    raise RuntimeError('network blocked during analysis')


def digest(path):
    h = sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def run(model, model_dir, fixtures):
    # All imports and local loading are inside a process-level network guard.
    # This is not an OS-level firewall. Only synthetic texts enter this process.
    with patch.object(socket.socket, 'connect', deny), patch.object(socket.socket, 'connect_ex', deny), patch.object(socket, 'create_connection', deny), patch.object(socket, 'getaddrinfo', deny):
        dictionary = Dictionary() if model == 'pymorphy3' else None
        context = Stanza(model_dir) if model == 'stanza' else Natasha() if model == 'natasha' else None
        cases = tokens = aligned = candidates = resolved_pos = resolved_lemmas = 0
        for case in fixtures['cases']:
            if 'text' not in case or not case['text']:
                continue
            lines = case['text'].replace('\\n', '\n').splitlines()
            result = analyze(lines, dictionary=dictionary, context=context)
            n = len(result['tokens'])
            if n != case['expect']['words'] or sum(result['summary']['counts'].values()) != n:
                raise ValueError('token count mismatch')
            if not n:
                continue
            cases += 1
            tokens += n
            aligned += result['context_aligned']
            candidates += sum(bool(t['candidates']) for t in result['tokens'])
            resolved_pos += sum(t['pos_resolution']=='resolved' for t in result['tokens'])
            resolved_lemmas += sum(t['lemma_resolution']=='resolved' for t in result['tokens'])
        if not cases or not candidates or (context is not None and not aligned):
            raise ValueError('no model output')
    return dict(status='PASS',cases=cases,tokens=tokens,aligned=aligned,candidate_tokens=candidates,
                resolved_pos=resolved_pos,resolved_lemmas=resolved_lemmas,
                accuracy='NOT_MEASURED', mode='smoke_only')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--model',choices=['pymorphy3','stanza','natasha'],required=True)
    p.add_argument('--models',type=Path,required=True)
    p.add_argument('--fixtures',type=Path,required=True)
    a = p.parse_args()
    out = {'model':a.model}
    try:
        out.update(run(a.model,a.models,json.loads(a.fixtures.read_text(encoding='utf-8'))))
        out['package_version']=version(a.model)
    except Exception as e:
        out.update(status='FAIL',error_type=type(e).__name__)
    print(json.dumps(out,sort_keys=True))
    return int(out['status']!='PASS')


if __name__ == '__main__':
    raise SystemExit(main())
