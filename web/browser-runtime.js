'use strict';
// Only application assets are fetched. Workspace messages stay in this browser.
const plannerWorker = new Worker('/planner-worker.mjs', {type: 'module'});
const waiting = new Map();
let sequence = 0, workerFailure = null;
plannerWorker.onmessage = ({data}) => {
  const task = waiting.get(data.id);
  if (!task) return;
  clearTimeout(task.timer); waiting.delete(data.id);
  if (data.error) task.reject(Error(data.error));
  else task.resolve(data.result);
};
plannerWorker.onerror = () => {
  workerFailure = 'The local rule engine could not start. Reload this page to try again. Your saved workspace has been retained.';
  for (const task of waiting.values()) { clearTimeout(task.timer); task.reject(Error(workerFailure)); }
  waiting.clear();
};
window.plannerAPI = (path, body = {}) => new Promise((resolve, reject) => {
  if (workerFailure) { reject(Error(workerFailure)); return; }
  const id = ++sequence;
  const timer = setTimeout(() => {
    waiting.delete(id);
    // Do not continue accepting changes after an uncertain timed-out operation.
    plannerWorker.terminate();
    plannerWorker.onerror();
    reject(Error(workerFailure));
  }, 120000);
  waiting.set(id, {resolve, reject, timer});
  plannerWorker.postMessage({id, path, body});
});
