#!/bin/bash
# Double-click from the extracted public uLyric QA package.
set -eu
umask 077
cd "$(dirname "$0")"
report_dir=$(mktemp -d "${TMPDIR:-/tmp}/ulyric-qa.XXXXXX")
report="$report_dir/uLyric-QA.txt"
stage=PLATFORM
finish() {
    code=$?
    if [ "$code" -eq 0 ]; then
        echo 'MAC_LOCAL_QA=PASS' >> "$report"
    else
        echo "FAILED_STAGE=$stage" >> "$report"
        echo 'MAC_LOCAL_QA=INCOMPLETE' >> "$report"
    fi
    if command -v pbcopy >/dev/null; then pbcopy < "$report" || true; fi
    cat "$report"
    echo "Отчёт: $report"
}
trap finish EXIT
[ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ] || exit 2
mac_version=$(sw_vers -productVersion)
echo "MACOS_ARM64=$mac_version" >> "$report"
[ "${mac_version%%.*}" -ge 14 ] || exit 2
cache="$HOME/Library/Caches/uLyric/QA-2.4"
mkdir -p "$cache"
export UV_CACHE_DIR="$cache/uv-cache" UV_PYTHON_INSTALL_DIR="$cache/python"
stage=PYTHON
if [ ! -x "$cache/uv-0.13.13" ]; then
    temp=$(mktemp -d "$cache/bootstrap.XXXXXX")
    curl -fL --proto '=https' --proto-redir '=https' --connect-timeout 15 --max-time 300 --retry 2 -o "$temp/uv.tar.gz" 'https://github.com/astral-sh/uv/releases/download/0.13.13/uv-aarch64-apple-darwin.tar.gz'
    (cd "$temp" && echo '9e859ab62a9ad9a37ad8f33bb6982fd1529f1d6cd166355b77eb30fec703a5e5  uv.tar.gz' | shasum -a 256 -c -)
    tar -xzf "$temp/uv.tar.gz" -C "$temp" uv-aarch64-apple-darwin/uv
    mv "$temp/uv-aarch64-apple-darwin/uv" "$cache/uv-0.13.13"
fi
uv="$cache/uv-0.13.13"
if [ ! -x "$cache/venv/bin/python" ]; then
    "$uv" venv --managed-python --python 3.13 "$cache/venv"
fi
py="$cache/venv/bin/python"
"$py" --version >> "$report"
stage=DEPENDENCIES
"$uv" pip install --python "$py" --index-url https://pypi.org/simple     'jsonschema>=4.18,<5' 'numpy==2.5.5' 'torch==2.15.0' 'huggingface-hub==2.6.0'     'stanza==1.15.1' 'natasha==1.6.0' 'pymorphy3==2.0.6' 'pymorphy2==0.9.1' 'slovnet==0.6.0' 'navec==0.10.0'
stage=MODELS
"$py" -m ulyric.prepare_stanza_ru --models "$cache/stanza_resources"
"$py" -m ulyric.prepare_stanza_ru --models "$cache/stanza_resources" --verify-only
echo 'STANZA_RESOURCES_VALID=PASS' >> "$report"
stage=UNIT_TESTS
"$py" -m unittest discover -s tests
echo 'PUBLIC_TESTS=PASS' >> "$report"
export HF_HUB_OFFLINE=1
for model in stanza natasha pymorphy3; do
    stage="SMOKE_$model"
    "$py" -m ulyric.smoke_models --model "$model" --models "$cache/stanza_resources"         --fixtures tests/linguistics-neutral.json >> "$report"
done
