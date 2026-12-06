"""Independent text-counts-1 audit. Boundaries must be approved beforehand."""
from collections import Counter
from hashlib import sha1, sha256
import unicodedata as ud


def git_blob_sha(data):
    return sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest()


def body_from_source(data, expected_sha, source_lines):
    if git_blob_sha(data) != expected_sha:
        raise ValueError('source blob SHA mismatch')
    lines = data.decode('utf-8').replace('\r\n', '\n').replace('\r', '\n').split('\n')
    ids = list(source_lines)
    if (not ids or any(type(i) is not int or not 1 <= i <= len(lines) for i in ids)
            or ids != sorted(set(ids))):
        raise ValueError('invalid approved source lines')
    body = [lines[i-1] for i in ids]
    if not body[0].strip() or not body[-1].strip():
        raise ValueError('external empty lines must be excluded')
    return body


def words(line):
    def atom(c):
        return ud.category(c)[0] in ('L', 'N')
    i = 0
    while i < len(line):
        if not atom(line[i]):
            i += 1
            continue
        start = i
        i += 1
        while i < len(line):
            if atom(line[i]):
                i += 1
            elif line[i] in "-\u2011'’" and i+1 < len(line) and atom(line[i+1]):
                i += 2
            else:
                break
        yield line[start:i]


def count(lines):
    lines = list(lines)
    if any('\n' in l or '\r' in l for l in lines):
        raise ValueError('expected individual lines')
    if lines and (not lines[0].strip() or not lines[-1].strip()):
        raise ValueError('external empty lines must be excluded')
    per_line, tokens, punctuation = [], [], Counter()
    stanza, active = 0, False
    for line in lines:
        if not line.strip():
            active = False
            continue
        if not active:
            stanza += 1
        active = True
        w = list(words(line))
        tokens.extend(w)
        p = Counter(c for c in line if ud.category(c).startswith('P'))
        punctuation.update(p)
        per_line.append(dict(line=len(per_line)+1, stanza=stanza, words=len(w),
                             letters=sum(ud.category(c).startswith('L') for c in line),
                             syllables_orthographic=sum(c.lower() in 'аеёиоуыэюя' for c in line),
                             characters=len(line), punctuation=dict(p)))
    body = '\n'.join(lines)
    return dict(verse_lines=len(per_line), stanzas=stanza, blank_lines=len(lines)-len(per_line),
                words=len(tokens), unique_word_forms=len({w.lower() for w in tokens}),
                letters=sum(p['letters'] for p in per_line),
                characters_with_spaces_no_linebreaks=sum(map(len, lines)),
                characters_without_whitespace=sum(not c.isspace() for c in body),
                characters_including_linebreaks=len(body), punctuation=dict(punctuation),
                punctuation_total=sum(punctuation.values()), per_line=per_line)


def audit(data, expected_sha, source_lines, expected_metrics):
    lines = body_from_source(data, expected_sha, source_lines)
    result = count(lines)
    mismatches = sorted(k for k in set(result) | set(expected_metrics)
                        if k not in result or k not in expected_metrics or result[k] != expected_metrics[k])
    return dict(ok=not mismatches, mismatch_fields=mismatches,
                body_sha256=sha256('\n'.join(lines).encode('utf-8')).hexdigest())
