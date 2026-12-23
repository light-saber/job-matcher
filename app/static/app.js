const $ = (id) => document.getElementById(id);
let resumeId = null;
const setStatus = (id, message, error = false) => { const node = $(id); node.textContent = message; node.classList.toggle('error', error); };

function scoreTone(score) {
  return score >= 80 ? 'score-good' : score >= 65 ? 'score-neutral' : score >= 40 ? 'score-amber' : 'score-low';
}

function jobTitle(item) {
  if (item.job_url) {
    try {
      const url = new URL(item.job_url);
      const hint = decodeURIComponent(url.pathname).split('/').filter(Boolean).pop();
      return `${url.host}${hint ? ` / ${hint.replace(/[-_]+/g, ' ')}` : ''}`;
    } catch { return item.job_url; }
  }
  const line = (item.job_text || '').split(/\r?\n/).map(value => value.trim()).find(Boolean);
  if (!line) return 'Pasted job description';
  return line.length > 48 ? `${line.slice(0, 47).trimEnd()}…` : line;
}

function historyTime(value) {
  const date = new Date(value.replace(' ', 'T') + (/[zZ]|[+-]\d\d:\d\d$/.test(value) ? '' : 'Z'));
  if (Number.isNaN(date.getTime())) return { label: value, absolute: value, iso: value };
  const seconds = Math.max(0, Math.floor((Date.now() - date.getTime()) / 1000));
  let label;
  if (seconds < 60) label = 'just now';
  else if (seconds < 3600) { const n = Math.floor(seconds / 60); label = `${n} minute${n === 1 ? '' : 's'} ago`; }
  else if (seconds < 86400) { const n = Math.floor(seconds / 3600); label = `${n} hour${n === 1 ? '' : 's'} ago`; }
  else if (seconds < 172800) label = 'yesterday';
  else label = date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
  return { label, absolute: date.toLocaleString(), iso: date.toISOString() };
}

async function readResponse(response) {
  const body = await response.json();
  if (!response.ok) {
    const detail = Array.isArray(body.detail) ? body.detail.map(item => item.msg).join(' ') : body.detail;
    const error = new Error(body.message || detail || 'The request failed. Please try again.');
    error.blocked = body.error === 'blocked';
    throw error;
  }
  return body;
}

async function upload(file) {
  if (!file) return;
  if (file.size > 5 * 1024 * 1024) { setStatus('resume-status', 'Resume must be 5 MB or smaller.', true); return; }
  const body = new FormData(); body.append('file', file);
  setStatus('resume-status', 'Reading resume...');
  $('resume-file').disabled = true;
  try {
    const data = await readResponse(await fetch('/api/resume', { method: 'POST', body }));
    resumeId = data.resume_id;
    $('resume-name').textContent = data.filename;
    $('resume-chars').textContent = `${data.chars.toLocaleString()} characters`;
    $('resume-text').textContent = data.preview;
    $('resume-preview').hidden = false;
    setStatus('resume-status', 'Resume ready to analyze.');
  } catch (error) { setStatus('resume-status', error.message, true); }
  finally { $('resume-file').disabled = false; }
}

function addTextList(id, values, empty) {
  const parent = $(id); parent.replaceChildren();
  for (const value of values.length ? values : [empty]) {
    const item = document.createElement('li'); item.textContent = value; parent.append(item);
  }
}

function addChips(id, values, empty) {
  const parent = $(id); parent.replaceChildren();
  const isEmpty = !values.length;
  for (const value of isEmpty ? [empty] : values) {
    const chip = document.createElement('span');
    chip.className = isEmpty ? 'chip chip-empty' : 'chip';
    chip.textContent = value;
    parent.append(chip);
  }
}

function showResult(data) {
  const result = data.result;
  $('overall-score').textContent = result.overall;
  $('verdict').textContent = result.verdict;
  $('verdict').parentElement.className = `score-badge ${scoreTone(result.overall)}`;
  $('result-source').textContent = data.job_url || data.filename || 'Pasted job description';
  $('dimensions').replaceChildren();
  for (const dimension of result.dimensions) {
    const row = document.createElement('div');
    const head = document.createElement('div'); head.className = 'dimension-header';
    const label = document.createElement('strong'); label.textContent = dimension.label;
    const value = document.createElement('span'); value.textContent = `${dimension.score}% · ${Math.round(dimension.weight * 100)}% weight`;
    head.append(label, value);
    const track = document.createElement('div'); track.className = 'track';
    const fill = document.createElement('div'); fill.className = 'fill'; fill.style.width = `${dimension.score}%`;
    track.append(fill); row.append(head, track); $('dimensions').append(row);
  }
  addChips('matched', result.matched, 'No listed skills detected');
  addChips('missing', result.missing, 'No listed skills missing');
  addTextList('gaps', result.top_gaps, 'No major gaps detected.');
  addTextList('suggestions', result.suggestions, 'No suggestions available.');
  $('result').hidden = false;
  $('result').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

async function refreshHistory() {
  setStatus('history-status', 'Loading recent analyses...');
  $('refresh-history').disabled = true;
  try {
    const items = await readResponse(await fetch('/api/analyses?limit=20'));
    const list = $('history-list'); list.replaceChildren();
    for (const item of items) {
      const li = document.createElement('li'); const button = document.createElement('button'); button.type = 'button';
      const title = document.createElement('strong'); title.textContent = jobTitle(item);
      const time = historyTime(item.created_at);
      const detail = document.createElement('small'); detail.textContent = `${item.filename} · `;
      const timestamp = document.createElement('time'); timestamp.dateTime = time.iso; timestamp.title = time.absolute; timestamp.textContent = time.label;
      const score = document.createElement('span'); score.className = `history-score ${scoreTone(item.result.overall)}`; score.textContent = `${item.result.overall}%`;
      detail.append(timestamp, ' · ', score); button.append(title, detail); button.addEventListener('click', () => showResult(item)); li.append(button); list.append(li);
    }
    setStatus('history-status', items.length ? '' : 'No analyses yet. Upload a resume to begin.');
  } catch (error) { setStatus('history-status', error.message, true); }
  finally { $('refresh-history').disabled = false; }
}

$('resume-file').addEventListener('change', (event) => upload(event.target.files[0]));
const zone = $('drop-zone');
zone.addEventListener('dragover', (event) => { event.preventDefault(); zone.classList.add('drag-over'); });
zone.addEventListener('dragleave', () => zone.classList.remove('drag-over'));
zone.addEventListener('drop', (event) => { event.preventDefault(); zone.classList.remove('drag-over'); upload(event.dataTransfer.files[0]); });
$('analyze-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!resumeId) { setStatus('analyze-status', 'Upload a resume first.', true); return; }
  const text = $('job-text').value.trim(); const url = $('job-url').value.trim();
  if (!text && !url) { setStatus('analyze-status', 'Enter a job URL or paste a description.', true); return; }
  const body = text ? { resume_id: resumeId, job_text: text } : { resume_id: resumeId, job_url: url };
  $('analyze-button').disabled = true; setStatus('analyze-status', 'Analyzing the role...');
  try {
    const data = await readResponse(await fetch('/api/analyze', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }));
    showResult(data); setStatus('analyze-status', 'Analysis complete.'); await refreshHistory();
  } catch (error) {
    setStatus('analyze-status', error.blocked ? `${error.message} Paste the job description below.` : error.message, true);
    if (error.blocked) { $('paste-details').open = true; $('job-text').focus(); }
  } finally { $('analyze-button').disabled = false; }
});
$('refresh-history').addEventListener('click', refreshHistory);
refreshHistory();
