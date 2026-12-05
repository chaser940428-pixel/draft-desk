"""Assemble the explicitly selected, GRID-free standalone planner sources."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parents[1] / 'outputs/cloud9-draft/series-planner'
FILES = [
    'series_planner.py', 'draft_protocol.py', 'planner_app.py', 'planner_review.py',
    'launch_planner.pyw', 'impact_audit.py', 'planner_service.py', 'test_series_planner.py',
    'test_planner_app.py', 'test_impact_audit.py', 'SERIES-PLANNER.txt',
    'PLANNER-README.txt', 'START.cmd', 'JETBRAINS-DEVELOPMENT.txt',
    'planner-web/index.html', 'planner-web/planner.js', 'planner-web/planner.css',
    'planner-web/champions.json', 'LICENSE', 'THIRD-PARTY.txt', 'README.md',
]

if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    archive = OUT / 'draft-desk-series-planner-0.2.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as bundle:
        for name in FILES:
            bundle.write(ROOT / name, name)
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        assert set(bundle.namelist()) == set(FILES)
    manifest = {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in FILES}
    (OUT/'source-manifest-0.2.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(f'{archive}\n{len(FILES)} selected files; archive integrity passed.')
