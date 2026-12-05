import {loadPyodide} from './runtime/pyodide.mjs';

const files = [
  'draft_protocol.py', 'series_planner.py', 'impact_audit.py',
  'planner_review.py', 'planner_service.py', 'planner-web/champions.json',
];
const ready = (async () => {
  const py = await loadPyodide({indexURL: new URL('./runtime/', import.meta.url).href});
  py.FS.mkdirTree('/app/planner-web');
  await Promise.all(files.map(async name => {
    const response = await fetch(new URL(`./python/${name}`, import.meta.url));
    if (!response.ok) throw Error('Could not load rule engine files.');
    py.FS.writeFile(`/app/${name}`, (await response.text()).replace(/^\uFEFF/, ''));
  }));
  py.runPython(`
import sys, json
sys.path.insert(0, '/app')
from planner_service import Planner
from draft_protocol import ORDER
_planner = Planner()
def _dispatch(request):
    q = json.loads(request)
    if q['path'] == '/api/bootstrap':
        result = {'build':'series-planner-0.2-browser', 'catalog':_planner.catalog,
                  'order':ORDER, 'example':_planner.example()}
    else:
        result = _planner.handle(q['path'], q['body'])
    return json.dumps(result)
`);
  return py.globals.get('_dispatch');
})();

self.onmessage = async ({data: {id, path, body}}) => {
  try {
    const dispatch = await ready;
    const result = JSON.parse(dispatch(JSON.stringify({path, body})));
    self.postMessage({id, result});
  } catch {
    self.postMessage({id, error: 'The plan could not be opened or changed. Check the file format, champion names and version limit. If the engine is still loading, reload and try again. Your saved workspace has been retained.'});
  }
};
