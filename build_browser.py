"""Copy the allowlisted app and the pinned, locally downloaded Python runtime."""
from pathlib import Path
import argparse
import json
import shutil
import hashlib

ROOT = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=ROOT/'web-site')
parser.add_argument('--runtime', type=Path, default=ROOT/'.cache/pyodide/314.0.8')
args = parser.parse_args()
SITE = args.output.resolve()
DIST = SITE/'dist'
VERSION = '314.0.8'
RUNTIME = args.runtime.resolve()
PYTHON = ['draft_protocol.py','series_planner.py','impact_audit.py',
          'planner_review.py','planner_service.py','planner-web/champions.json']
RUNTIME_FILES = ['pyodide.mjs','pyodide.asm.mjs','pyodide.asm.wasm',
                 'python_stdlib.zip','pyodide-lock.json']

def build():
    DIST.mkdir(parents=True, exist_ok=True)
    for name in RUNTIME_FILES:
        if not (RUNTIME/name).is_file(): raise RuntimeError(f'Missing pinned runtime: {name}')
    for name in ['planner.js','planner.css']:
        shutil.copy2(ROOT/'planner-web'/name, DIST/name)
    html = (ROOT/'planner-web/index.html').read_text(encoding='utf-8-sig')
    html = html.replace('<script src="/planner.js" defer>',
        '<script src="/browser-runtime.js" defer></script><script src="/planner.js" defer>')
    (DIST/'index.html').write_text(html,encoding='utf-8')
    for name in ['browser-runtime.js','planner-worker.mjs']:
        shutil.copy2(ROOT/name,DIST/name)
    for name in PYTHON:
        target = DIST/'python'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/name,target)
    (DIST/'runtime').mkdir(exist_ok=True)
    for name in RUNTIME_FILES+['LICENSE']:
        shutil.copy2(RUNTIME/name,DIST/'runtime'/name)
    hashes = {name:hashlib.sha256((RUNTIME/name).read_bytes()).hexdigest() for name in RUNTIME_FILES}
    (DIST/'runtime/provenance.json').write_text(json.dumps({
        'version':VERSION,'source':f'https://cdn.jsdelivr.net/pyodide/v{VERSION}/full/',
        'sha256':hashes},indent=2),encoding='utf-8')
    # A source copy for the Site repository contains only the selected planner.
    source = SITE/'source'; source.mkdir(exist_ok=True)
    from package_planner import FILES
    for name in FILES+['LICENSE','THIRD-PARTY.txt','README.md','build_browser.py',
                       'browser-runtime.js','planner-worker.mjs']:
        target = source/name; target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(ROOT/name,target)
    shutil.copy2(ROOT/'README.md', SITE/'README.md')
    shutil.copy2(ROOT/'LICENSE', SITE/'LICENSE')
    print(f'Built {DIST}; runtime and selected source only, no GRID data.')

if __name__ == '__main__': build()
