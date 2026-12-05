'use strict';
const $ = id => document.getElementById(id);
const esc = x => String(x ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const KEY = 'draft-desk-series-planner-v1';
let boot, view, game = 1, busy = false, editing = null, pendingFirst = null, highlight = null;
let storageOK = true;
const statusName = s => ({complete:'Draft checks passed', conflict:'Rule conflict', conditional:'Conditional', incomplete:'Incomplete'}[s]);
const name = c => c === null ? 'Passed ban' : (view?.workspace.champions[c] || 'Not recorded');
const active = () => view.workspace.revisions.find(r => r.id === view.selected);
const option = (id, text, selected) => `<option value="${esc(id)}" ${id === selected ? 'selected' : ''}>${esc(text)}</option>`;

async function api(path, body) {
  if (window.plannerAPI) return window.plannerAPI(path, body);
  const r = await fetch(path, {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const result = await r.json();
  if (!r.ok) throw Error(result.error || 'The change could not be saved.');
  return result;
}
function persist() {
  try { localStorage.setItem(KEY, JSON.stringify({workspace:view.workspace, revision:view.selected, baseline:view.baseline, game})); storageOK = true; }
  catch { storageOK = false; }
}
function accept(result, message) {
  view = result; game = Math.min(game, view.games.length); highlight = null;
  persist(); render(); $('notice').textContent = message || '';
}
async function run(action, errorId = 'error') {
  if (busy) return;
  busy = true; $(errorId).hidden = true;
  document.body.setAttribute('aria-busy','true');
  document.querySelectorAll('button,select,input').forEach(e => e.disabled = true);
  try { await action(); }
  catch (e) { $(errorId).hidden = false; $(errorId).textContent = e.message; }
  finally {
    busy = false; document.body.removeAttribute('aria-busy');
    document.querySelectorAll('button,select,input').forEach(e => e.disabled = false);
    document.querySelectorAll('[data-unavailable]').forEach(e => e.disabled = true);
  }
}
function payload(extra = {}) { return {workspace:view.workspace, revision:view.selected, baseline:view.baseline, ...extra}; }

function render() {
  const w = view.workspace, r = active(), g = view.games[game-1], report = view.report;
  $('title').textContent = w.title || 'Untitled series';
  $('context').textContent = `${w.teams.join(' vs ')} · ${view.games.length} planned games · ${w.mode === 'full-fearless' ? 'Full Fearless' : 'Standard'}`;
  $('current-label').textContent = `v${r.id} · ${r.label}`;
  $('current-parent').textContent = r.parent ? `Branched from v${r.parent}. Other versions are preserved.` : 'Original version';
  $('status').textContent = report.conflict_count ? `${report.conflict_count} rule ${report.conflict_count === 1 ? 'conflict' : 'conflicts'}` : report.ready ? 'Draft checks passed' : 'Plan incomplete / conditional';
  $('status').className = `badge ${report.conflict_count ? 'conflict' : report.ready ? '' : 'pending'}`;
  $('versions').innerHTML = view.revisions.map(v => `<button class="version ${v.id === r.id ? 'active' : ''}" data-version="${v.id}" aria-current="${v.id === r.id ? 'true' : 'false'}"><strong>v${v.id} · ${esc(v.label)}</strong><small>${v.parent ? `From v${v.parent} · ` : ''}${v.conflict_count ? `${v.conflict_count} conflicts` : v.ready ? 'Checks passed' : 'Pending'}</small></button>`).join('');
  $('games').innerHTML = report.games.map(g => `<button data-game="${g.game}" class="${g.game === game ? 'active' : ''}" aria-current="${g.game === game ? 'true' : 'false'}">Game ${g.game}<span>${statusName(g.status)}</span></button>`).join('');
  $('game-title').textContent = `Game ${game}`;
  $('game-status').textContent = `${g.actions.length}/20 actions recorded · ${statusName(report.games[game-1].status)}`;
  $('first-pick').innerHTML = w.teams.map(t => option(t,t,g.first_pick)).join('');
  const teams = [g.first_pick,w.teams.find(t => t !== g.first_pick)];
  const issues = report.games[game-1].conflicts;
  const changed = new Set(view.changes.filter(c => c.game === game && c.field === 'action').map(c => c.action));
  $('steps').innerHTML = boot.order.map(([kind,t,phase],i) => {
    const recorded = i < g.actions.length, enabled = i <= g.actions.length;
    const champion = recorded ? g.actions[i] === null ? kind === 'ban' ? 'Passed ban' : 'Empty pick' : name(g.actions[i]) : 'Not recorded';
    const bad = issues.some(e => e.target.action === i+1);
    return `<button class="step ${kind} ${bad ? 'issue' : ''} ${changed.has(i+1) ? 'diff' : ''} ${i === g.actions.length ? 'next' : ''} ${highlight === i+1 ? 'selected' : ''}" data-step="${i+1}" ${enabled ? '' : 'disabled data-unavailable'} aria-label="Game ${game}, action ${i+1}, ${teams[t]} ${kind}: ${esc(champion)}"><span class="kind">${i+1} · ${kind.toUpperCase()} · PHASE ${phase}</span><strong>${esc(champion)}</strong><span class="team">${esc(teams[t])}${bad ? ' · Conflict' : ''}</span></button>`;
  }).join('');
  $('conflict-count').textContent = `${report.conflict_count} in this version`;
  const allIssues = report.games.flatMap(g => g.conflicts);
  const delta = view.impact;
  const issueKey = e => JSON.stringify([e.code,...['game','action','team','kind','champion'].map(k=>e.target[k])]);
  const introduced = new Set((delta?.introduced || []).map(issueKey));
  const causeChanged = new Set((delta?.changed_causes || []).map(e=>issueKey(e.after)));
  const issueLabel = e => !delta ? '' : introduced.has(issueKey(e)) ? `New since v${view.baseline}` : causeChanged.has(issueKey(e)) ? 'Source changed' : 'Existing in reference';
  const issueText = code => ({'picked-in-earlier-game':'Already picked in an earlier game', 'already-used-this-game':'Already picked or banned in this game', 'missing-pick':'A pick has no champion'}[code]);
  let impact = allIssues.map(e => `<article class="impact"><span class="impact-label">${esc(issueLabel(e))}</span><strong>Game ${e.target.game} · Action ${e.target.action} · ${e.target.champion === null ? 'Empty pick' : esc(name(e.target.champion))}</strong><p>${issueText(e.code)}. ${e.code === 'picked-in-earlier-game' ? 'Recorded earlier picks exclude this champion under Full Fearless.' : ''}</p><button class="source" data-source-game="${e.target.game}" data-source-action="${e.target.action}">View conflict</button> ${e.sources.map(s => `<button class="source" data-source-game="${s.game}" data-source-action="${s.action}">Source: G${s.game} · ${s.action} · ${esc(s.team)} ${s.kind}</button>`).join(' ')}</article>`).join('');
  if (!allIssues.length) impact = `<p class="clear">${report.ready ? 'No rule conflicts in the recorded series plan.' : 'No conflicts found in recorded actions. This does not certify unfinished games.'}</p>`;
  if (delta) {
    impact = `<p class="delta-summary">Compared with v${view.baseline}: <b>${delta.introduced.length} new</b> · ${delta.resolved.length} no longer present · ${delta.changed_causes.length} source changes · ${delta.unchanged.length} unchanged</p>` + impact;
    impact += delta.resolved.map(e=>`<article class="impact resolved"><strong>No longer present: G${e.target.game} · Action ${e.target.action} · ${e.target.champion === null ? 'Empty pick' : esc(name(e.target.champion))}</strong><p>This reference issue is absent from the current version. Check the overall plan status for any remaining conflicts or unfinished games.</p><button class="source" data-previous-game="${e.target.game}" data-previous-action="${e.target.action}">Inspect reference issue</button></article>`).join('');
  }
  if (report.games.some(g => g.upstream_pending)) impact += '<p class="pending-note">An earlier game is unfinished or conflicted. Later games remain conditional until it is resolved.</p>';
  $('impacts').innerHTML = impact;
  $('baseline').innerHTML = w.revisions.map(v => option(v.id,`v${v.id} · ${v.label}`,view.baseline)).join('');
  const value = (x, kind) => !x.present ? 'Not recorded' : x.champion === null ? kind === 'ban' ? 'Passed ban' : 'Empty pick' : name(x.champion);
  $('comparison').innerHTML = view.changes.length ? `<table class="diff-table"><thead><tr><th>Changed step</th><th>Reference · v${view.baseline}</th><th>Current · v${view.selected}</th></tr></thead><tbody>${view.changes.map(c => {
    if (c.field === 'action') {
      const kind = boot.order[c.action-1][0];
      const oldGame = view.baseline_games[c.game-1], newGame = view.games[c.game-1], actor = boot.order[c.action-1][1];
      const teamAt = g => [g.first_pick,w.teams.find(t => t !== g.first_pick)][actor];
      return `<tr><td>G${c.game} · Action ${c.action}<small>${kind.toUpperCase()}</small></td><td>${esc(value(c.before,kind))}<small>${esc(teamAt(oldGame))}</small></td><td>${esc(value(c.after,kind))}<small>${esc(teamAt(newGame))}</small></td></tr>`;
    }
    return `<tr><td>G${c.game} · ${c.field === 'first_pick' ? 'First-pick team' : 'Game'}</td><td>${esc(c.field === 'game' ? c.before ? 'Present' : 'Absent' : c.before)}</td><td>${esc(c.field === 'game' ? c.after ? 'Present' : 'Absent' : c.after)}</td></tr>`;
  }).join('')}</tbody></table>` : '<p class="no-diff">No draft changes between these versions.</p>';
  $('storage').textContent = storageOK ? 'Saved in this browser. Export a backup.' : 'Browser storage is unavailable or full. Export now to keep this workspace.';
  $('catalog').innerHTML = `Champion names: <a href="${esc(boot.catalog.source)}" target="_blank" rel="noreferrer">Riot Data Dragon ${esc(boot.catalog.version)}</a>. Plans stay on this device.`;
}

async function change(extra, message) {
  const result = await api('/api/change',payload(extra));
  accept(result,message || `Saved as v${result.selected}. Previous versions are preserved.`);
}
function openEditor(action) {
  const g = view.games[game-1], [kind,actor] = boot.order[action-1];
  editing = {game,action,kind};
  $('edit-title').textContent = `Game ${game} · Action ${action} · ${kind === 'pick' ? 'Pick' : 'Ban'}`;
  $('edit-description').textContent = `${[g.first_pick,view.workspace.teams.find(t => t !== g.first_pick)][actor]} · Editing v${view.selected}`;
  $('champion').value = action <= g.actions.length && g.actions[action-1] !== null ? name(g.actions[action-1]) : '';
  $('version-label').value = `G${game} · Action ${action} change`;
  $('pass').hidden = kind !== 'ban'; $('empty-pick').hidden = kind !== 'pick' || action > g.actions.length;
  $('edit-help').textContent = 'Saving creates a new version and retains all later actions. Conflicting choices can be saved for comparison.';
  $('edit-error').hidden = true; $('availability').textContent = '';
  $('editor').showModal(); $('champion').focus(); checkAvailability();
}
function championId() {
  const text = $('champion').value.trim().toLocaleLowerCase().replaceAll('’',"'");
  return Object.keys(view.workspace.champions).find(c => name(c).toLocaleLowerCase().replaceAll('’',"'") === text);
}
function checkAvailability() {
  const cid = championId();
  if (!cid || !editing) { $('availability').textContent = ''; return; }
  const sources = [];
  for (let i=0;i<editing.game;i++) {
    const g = view.games[i];
    for (let j=0;j<g.actions.length;j++) {
      if (i === editing.game-1 && j === editing.action-1) continue;
      if (g.actions[j] !== cid) continue;
      if (i < editing.game-1 && view.workspace.mode === 'full-fearless' && boot.order[j][0] === 'pick') sources.push(`picked in G${i+1} action ${j+1}`);
      if (i === editing.game-1) sources.push(`already recorded at action ${j+1}`);
    }
  }
  $('availability').textContent = sources.length ? `Potential conflict: ${sources.join('; ')}. Saving will keep and flag the conflict.` : 'No recorded availability conflict. Later games will be rechecked on save.';
}
async function saveAction(champion) {
  await change({operation:'action',game:editing.game,action:editing.action,champion,label:$('version-label').value.trim()});
  $('editor').close();
}

document.addEventListener('click',e => {
  const close = e.target.closest('[data-close]');
  if (close) $(close.dataset.close).close();
  const v = e.target.closest('[data-version]');
  if (v) run(async () => { const rid = Number(v.dataset.version), r = view.workspace.revisions.find(x => x.id === rid); accept(await api('/api/view',payload({revision:rid,baseline:r.parent || rid})),`Opened v${rid}.`); });
  const g = e.target.closest('[data-game]');
  if (g) { game = Number(g.dataset.game); highlight = null; persist(); render(); }
  const step = e.target.closest('[data-step]');
  if (step && !step.disabled) openEditor(Number(step.dataset.step));
  const source = e.target.closest('[data-source-game]');
  if (source) { game = Number(source.dataset.sourceGame); highlight = Number(source.dataset.sourceAction); persist(); render(); const target = document.querySelector(`[data-step="${highlight}"]`); target.scrollIntoView({block:'center',behavior:'smooth'}); target.focus(); }
  const previous = e.target.closest('[data-previous-game]');
  if (previous) run(async () => {
    const targetGame=Number(previous.dataset.previousGame), targetAction=Number(previous.dataset.previousAction);
    const reference=view.baseline, current=view.selected;
    accept(await api('/api/view',payload({revision:reference,baseline:current})),`Opened reference v${reference}.`);
    game=targetGame;highlight=targetAction;persist();render();
    const target=document.querySelector(`[data-step="${highlight}"]`);target.scrollIntoView({block:'center',behavior:'smooth'});target.focus();
  });
});
$('baseline').onchange = () => run(async () => accept(await api('/api/view',payload({baseline:Number($('baseline').value)})),'Comparison updated.'));
$('champion').oninput = checkAvailability;
$('edit-form').onsubmit = e => {e.preventDefault();run(async () => { const cid = championId(); if (!cid) throw Error('Choose a champion from the list, or use Pass ban.'); await saveAction(cid); },'edit-error');};
$('pass').onclick = () => run(() => saveAction(null),'edit-error');
$('empty-pick').onclick = () => run(() => saveAction(null),'edit-error');
$('fork').onclick = () => { $('fork-label').value = `Branch from v${view.selected}`; $('fork-error').hidden = true; $('fork-dialog').showModal(); };
$('fork-form').onsubmit = e => {e.preventDefault();run(async () => {await change({operation:'fork',label:$('fork-label').value.trim()});$('fork-dialog').close();},'fork-error');};
$('first-pick').onchange = () => {pendingFirst=$('first-pick').value;$('first-pick').value=view.games[game-1].first_pick;$('first-label').value=`G${game} · ${pendingFirst} first pick`;$('first-error').hidden=true;$('first-dialog').showModal();};
$('first-form').onsubmit = e => {e.preventDefault();run(async () => {await change({operation:'first_pick',game,first_pick:pendingFirst,label:$('first-label').value.trim()});$('first-dialog').close();},'first-error');};
$('new').onclick = () => {$('new-error').hidden=true;$('create').showModal();};
$('new-form').onsubmit = e => {e.preventDefault();run(async () => { const teams=[$('team-a').value.trim(),$('team-b').value.trim()];if (!teams[0] || !teams[1] || teams[0] === teams[1]) throw Error('Enter two different team names.');game=1;accept(await api('/api/new',{teams,games:Number($('game-count').value),mode:$('rules').value,title:$('plan-title').value.trim()}),'New workspace created.');$('create').close();},'new-error');};
$('example').onclick = () => {if (window.confirm('Replace this workspace with invented example plans? Export first to keep a separate backup.')) run(async () => {game=1;accept(await api('/api/example',{}),'Loaded invented example plans.');});};
$('export').onclick = () => {
  const blob = new Blob([JSON.stringify({workspace:view.workspace,revision:view.selected,baseline:view.baseline,game},null,2)],{type:'application/json'});
  const url=URL.createObjectURL(blob), a=document.createElement('a');a.href=url;a.download='draft-desk-workspace.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);$('notice').textContent='Workspace exported, including all versions.';
};
$('import').onclick = () => $('file').click();
$('file').onchange = () => run(async () => {
  const file=$('file').files[0]; if (!file) return;
  try {
    if (file.size > 1024*1024) throw Error('Choose a workspace JSON file smaller than 1 MB.');
    const parsed=JSON.parse(await file.text()), w=parsed.workspace || parsed;
    if (!Array.isArray(w.revisions) || !w.revisions.length) throw Error('This file is not a workspace. The open plan is unchanged.');
    const rid=Number(parsed.revision || w.revisions[0].id), baseline=Number(parsed.baseline || rid);
    const result=await api('/api/view',{workspace:w,revision:rid,baseline});
    game=Number.isInteger(parsed.game) && parsed.game>=1 ? Math.min(parsed.game,result.games.length) : 1;
    accept(result,'Imported all versions.');
  } finally { $('file').value=''; }
});
async function init() {
  await run(async () => {
    if (window.plannerAPI) {
      $('notice').textContent='Loading the local rule engine. First visit may take a moment…';
      boot=await window.plannerAPI('/api/bootstrap');
    } else {
      const response=await fetch('/api/bootstrap');if (!response.ok) throw Error('Cannot load the planner.');
      boot=await response.json();
    }
    $('champions').innerHTML=Object.values(boot.catalog.champions).sort().map(n=>`<option value="${esc(n)}"></option>`).join('');
    let saved;
    try { const raw=localStorage.getItem(KEY);saved=raw?JSON.parse(raw):null; }
    catch { storageOK=false; }
    if (saved) {
      try {const result=await api('/api/view',saved);game=Number.isInteger(saved.game)&&saved.game>=1?Math.min(saved.game,result.games.length):1;accept(result,'Restored this browser’s saved workspace.');return;}
      catch { throw Error('Saved workspace could not be opened. It has been retained in browser storage; use Import or New plan to continue.'); }
    }
    accept(await api('/api/view',{workspace:boot.example,revision:1,baseline:1}),'Example plans are invented. Start a new plan to enter your own choices.');
  });
}
init();
