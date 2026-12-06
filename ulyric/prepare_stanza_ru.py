"""Prepare the pinned Stanza Russian weights before running offline QA."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile
from time import monotonic


RESOURCE_VERSION = '1.15.0'
REPO = 'stanfordnlp/stanza-ru'
REVISION = '5cb6d5c9240c721af08c9a66edefdc9ea8dc4c0b'
INDEX_REVISION = '101d0edc6fc05913d7f4ba3c1ab56f25ddb525fe'
INDEX_URL = (
    'https://raw.githubusercontent.com/stanfordnlp/stanza-resources/'
    f'{INDEX_REVISION}/resources_{RESOURCE_VERSION}.json'
)
INDEX_SHA256 = '86e3410a5279fd8fa123c00c3bb967d8b0d5f3276f8578b7c59cba27f67dd351'
WEIGHT_SHA256 = {
    'tokenize/syntagrus_nocharlm.pt': 'f33ec764f5e32d6b34ed200a71cc2beeb2132691a2369502d9c1f63122ef0f74',
    'pos/syntagrus_charlm.pt': '7fc77bd096242d4cc86ff57d84d8bedf52b444f578d458c1f0e4b71a07c43a52',
    'lemma/syntagrus_nocharlm.pt': '9a4649a361e7fa352441a92c740d286ad799bd457f230e54aa4a3f9d4d26ff16',
    'forward_charlm/newswiki.pt': '6fc164c7ae8ba89b4e707844e75e0f5e78ddb8bb2d9a7ad61204e4a336b0fd93',
    'backward_charlm/newswiki.pt': 'eb447f476692399b2c742f2abcd17f2ba62cd9afabad0459bf468c58ce98c59f',
    'pretrain/conll17.pt': '35a5ab2fa207f484c467de547e42726c2d3a95812f6eae58504f34416565d8cb',
}


def digest(path):
    algorithm = sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            algorithm.update(block)
    return algorithm.hexdigest()


def matches(path, expected):
    return path.is_file() and digest(path) == expected


def publish(target, write, expected):
    target.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target.parent, suffix='.part', delete=False) as stream:
        temporary = Path(stream.name)
    try:
        write(temporary)
        if not matches(temporary, expected):
            raise ValueError(f'Checksum mismatch: {target.name}')
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def fetch_https(path, url, timeout):
    # Resume slow transfers without spending the full deadline on a stalled socket.
    deadline = monotonic() + timeout
    for attempt in range(3):
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError('Download deadline elapsed')
        offset = path.stat().st_size
        transfer_url = url
        resume = []
        if offset:
            sep = '&' if '?' in url else '?'
            transfer_url = f'{url}{sep}resume={offset}'
            resume = ['--continue-at', str(offset)]
        try:
            subprocess.run(
                ['curl', '--disable', '--fail', '--location', '--proto', '=https',
                 '--proto-redir', '=https', '--connect-timeout', '15',
                 '--speed-limit', '1024', '--speed-time', '45',
                 '--progress-bar', '--output', str(path), *resume, transfer_url],
                check=True, timeout=remaining,
            )
            return
        except subprocess.CalledProcessError as error:
            if attempt == 2:
                raise
            if error.returncode == 33:
                # The server rejected the range. Retry from byte zero.
                path.write_bytes(b'')


def prepare(root, timeout, verify_only):
    index = root / 'resources.json'
    if not matches(index, INDEX_SHA256):
        if verify_only:
            raise ValueError('Missing or incorrect resources.json')
        publish(index, lambda path: fetch_https(path, INDEX_URL, timeout), INDEX_SHA256)
    failures = []
    for filename, expected in WEIGHT_SHA256.items():
        target = root / 'ru' / filename
        if matches(target, expected):
            status = 'REUSED'
        elif verify_only:
            print(f'INVALID {filename}', flush=True)
            failures.append(filename)
            continue
        else:
            print(f'DOWNLOADING {filename}', flush=True)
            url = f'https://huggingface.co/{REPO}/resolve/{REVISION}/models/{filename}?download=true'
            try:
                publish(target, lambda path: fetch_https(path, url, timeout), expected)
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                print(f'FAILED {filename}: {type(error).__name__}', flush=True)
                failures.append(filename)
                continue
            status = 'DOWNLOADED'
        print(f'{status} {filename} sha256={expected}', flush=True)
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models', required=True, type=Path)
    parser.add_argument('--timeout', type=int, default=1200, help='Seconds per download')
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error('--timeout must be positive')
    try:
        return prepare(args.models, args.timeout, args.verify_only)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    raise SystemExit(main())
