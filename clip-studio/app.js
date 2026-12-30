const $ = id => document.getElementById(id);
let videoId, objectUrl, busy = false, previewEnd;
let moments = [], duration = 0;
function setStatus(text) { $('status').textContent = text; $('montageStatus').textContent = text; }
function setBusy(value) {
  busy = value;
  $('file').disabled = value;
  $('analyze').disabled = value || !$('file').files.length;
  $('export').disabled = value;
  $('exportMontage').disabled = value;
  $('replan').disabled = value;
  for (const id of ['targetLength','lengthUnit','momentCount','resolution','layout','captions']) $(id).disabled = value;
}
let previousUnit = 'seconds';
$('lengthUnit').onchange = () => {
  const unit = $('lengthUnit').value;
  const seconds = Number($('targetLength').value) * (previousUnit === 'minutes' ? 60 : 1);
  if (Number.isFinite(seconds) && seconds > 0) $('targetLength').value = unit === 'minutes' ? Number((seconds / 60).toFixed(4)) : Number(seconds.toFixed(2));
  previousUnit = unit;
};
function settings() {
  const target = Number($('targetLength').value) * ($('lengthUnit').value === 'minutes' ? 60 : 1);
  const count = Number($('momentCount').value);
  if (!Number.isFinite(target) || target < 10 || target > 120 || !Number.isInteger(count) || count < 2 || count > 6) throw Error('Choose 10–120 seconds (up to 2 minutes) and 2–6 moments.');
  return {target_seconds:target, moment_count:count};
}
async function request(url, data, raw = false) {
  const response = await fetch(url, {
    method: 'POST',
    headers: raw ? {'Content-Type':'application/octet-stream'} : {'Content-Type':'application/json'},
    body: raw ? data : JSON.stringify(data)
  });
  const result = await response.json();
  if (!response.ok) throw Error(result.error || 'Request failed.');
  return result;
}
async function waitJob(id) {
  for (;;) {
    await new Promise(resolve => setTimeout(resolve, 1500));
    const response = await fetch('/api/jobs/' + id);
    if (!response.ok) throw Error('The local server could not be reached.');
    const job = await response.json();
    setStatus(job.phase || job.status);
    if (job.status === 'error') throw Error(job.error);
    if (job.status === 'done') return job.result;
  }
}
$('file').onchange = () => {
  videoId = null;
  moments = [];
  $('montagePanel').hidden = $('montageDownload').hidden = true;
  $('resultsPanel').hidden = $('download').hidden = true;
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  const file = $('file').files[0];
  $('source').hidden = !file;
  if (file) {
    objectUrl = URL.createObjectURL(file);
    $('source').src = objectUrl;
  } else {
    $('source').removeAttribute('src');
  }
  $('analyze').disabled = !file;
  setStatus(file ? 'Ready to find highlights.' : 'Select a video to begin.');
};
function choose(clip, button) {
  $('start').value = clip.start;
  $('end').value = clip.end;
  document.querySelectorAll('.suggestion').forEach(b => b.setAttribute('aria-pressed', String(b === button)));
  $('download').hidden = true;
}
$('analyze').onclick = async () => {
  const file = $('file').files[0];
  if (!file) return;
  if (file.size > 2 * 1024**3) { setStatus('Choose a file smaller than 2 GiB.'); return; }
  setBusy(true);
  $('resultsPanel').hidden = $('download').hidden = true;
  try {
    const prefs = settings();
    setStatus('Copying video to the local workspace…');
    videoId = (await request('/api/upload', file, true)).video_id;
    const job = await request('/api/analyze', {video_id: videoId, ...prefs});
    const result = await waitJob(job.job_id);
    duration = result.duration;
    $('suggestions').replaceChildren();
    $('end').max = $('start').max = result.duration;
    const clips = result.clips.length ? result.clips : [{start:0,end:Math.min(result.duration, 30),text:'Manual selection'}];
    clips.forEach((clip, i) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'suggestion';
      b.textContent = (i+1) + '. ' + clip.start.toFixed(1) + '–' + clip.end.toFixed(1) + 's · ' + clip.text;
      b.title = clip.reason || 'Adjust the start and end times manually';
      b.onclick = () => choose(clip, b);
      $('suggestions').append(b);
      if (i === 0) choose(clip, b);
    });
    $('resultsPanel').hidden = false;
    showPlan(result, prefs);
    $('montagePanel').hidden = false;
    $('montageDownload').hidden = true;
    drawMoments();
    setStatus(result.clips.length ? 'Highlights ready. Review the suggestions below.' : 'No strong candidates found. Adjust the times manually.');
  } catch (error) { setStatus(error.message); }
  finally { setBusy(false); }
};

function showPlan(result, prefs) {
  moments = (result.montage || []).map(m => ({...m}));
  const basis = result.montage_basis === 'visual' ? 'Visual scene changes' : 'Related speech';
  $('montageHint').textContent = moments.length ? basis + ' suggested ' + moments.length + ' of ' + prefs.moment_count + ' moments. Review the cuts for meaning.' : 'No suitable moments found. Add selections from the section above.';
  $('montageDownload').hidden = true;
  drawMoments();
}
$('replan').onclick = async () => {
  if (busy || !videoId) return;
  try {
    const prefs = settings();
    setBusy(true);
    const job = await request('/api/plan', {video_id:videoId, ...prefs});
    const result = await waitJob(job.job_id);
    showPlan(result, prefs);
    setStatus('Updated moment suggestions.');
  } catch (error) { setStatus(error.message); }
  finally { setBusy(false); }
};

function drawMoments() {
  const container = $('moments');
  container.replaceChildren();
  updateTotal();
  moments.forEach((m, i) => {
    const row = document.createElement('div');
    row.className = 'moment';
    const heading = document.createElement('strong');
    heading.textContent = 'Moment ' + (i+1);
    row.append(heading);
    if (m.text) {
      const description = document.createElement('p');
      description.textContent = m.text;
      row.append(description);
    }
    const times = document.createElement('div');
    times.className = 'times';
    for (const key of ['start', 'end']) {
      const label = document.createElement('label');
      label.textContent = key === 'start' ? 'Start (seconds)' : 'End (seconds)';
      const input = document.createElement('input');
      input.type = 'number'; input.min = '0'; input.max = duration; input.step = '0.01';
      input.value = m[key];
      input.oninput = () => { m[key] = input.value === '' ? NaN : Number(input.value); $('montageDownload').hidden = true; updateTotal(); };
      label.append(input); times.append(label);
    }
    row.append(times);
    const action = (name, fn, disabled = false) => {
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'secondary'; button.textContent = name;
      button.disabled = disabled; button.onclick = fn; row.append(button);
    };
    action('Preview', async () => {
      try {
        validateRanges([m], false);
        previewEnd = m.end; $('source').currentTime = m.start; await $('source').play();
      } catch (error) { setStatus(error.message); }
    });
    const redraw = () => { $('montageDownload').hidden = true; drawMoments(); };
    action('Up', () => { [moments[i-1], moments[i]] = [moments[i], moments[i-1]]; redraw(); }, i === 0);
    action('Down', () => { [moments[i+1], moments[i]] = [moments[i], moments[i+1]]; redraw(); }, i === moments.length-1);
    action('Remove', () => { moments.splice(i, 1); redraw(); });
    container.append(row);
  });
}
function updateTotal() {
  const total = moments.reduce((sum, m) => sum + m.end - m.start, 0);
  $('momentTotal').textContent = Number.isFinite(total) ? moments.length + ' moments · ' + total.toFixed(1) + ' seconds total' : 'Check the moment times.';
}
function validateRanges(ranges, joined = true) {
  if (joined && (ranges.length < 2 || ranges.length > 6)) throw Error('Choose 2–6 moments.');
  if (ranges.some(m => !Number.isFinite(m.start) || !Number.isFinite(m.end) || m.start < 0 || m.end > duration + .05 || m.end-m.start < 1 || m.end-m.start > 120)) throw Error('Check the moment times. Each must be at least one second.');
  if (ranges.reduce((sum, m) => sum + m.end-m.start, 0) > 120.05) throw Error('Joined video must be at most 120 seconds.');
  const sorted = [...ranges].sort((a,b) => a.start-b.start);
  if (sorted.some((m,i) => i && m.start < sorted[i-1].end)) throw Error('Moments must not overlap.');
}
$('addMoment').onclick = () => {
  try {
    const range = interval();
    validateRanges([...moments, range], false);
    if (moments.length >= 6) throw Error('You can add up to 6 moments.');
    moments.push(range); $('montageDownload').hidden = true; drawMoments();
    setStatus('Selection added to joined video.');
  } catch (error) { setStatus(error.message); }
};
$('exportMontage').onclick = async () => {
  if (busy || !videoId) return;
  try {
    validateRanges(moments);
    setBusy(true); $('montageDownload').hidden = true;
    const job = await request('/api/montage', {video_id:videoId, ranges:moments.map(({start,end}) => ({start,end})), layout:$('layout').value, resolution:$('resolution').value, captions:$('captions').checked});
    const result = await waitJob(job.job_id);
    $('montageDownload').href = result.download; $('montageDownload').hidden = false;
    setStatus('Joined video ready to download.');
  } catch (error) { setStatus(error.message); }
  finally { setBusy(false); }
};
function interval() {
  const start = Number($('start').value), end = Number($('end').value);
  if (!$('start').value || !$('end').value || !Number.isFinite(start) || !Number.isFinite(end) ||
      start < 0 || end-start < 1 || end-start > 120 || end > Number($('end').max) + .05) {
    throw Error('Choose a valid interval between 1 and 120 seconds.');
  }
  return {start, end};
}
$('preview').onclick = async () => {
  try {
    const {start, end} = interval();
    previewEnd = end;
    $('source').currentTime = start;
    await $('source').play();
  } catch (error) { setStatus(error.message); }
};
$('source').ontimeupdate = () => {
  if (previewEnd != null && $('source').currentTime >= previewEnd) {
    $('source').pause(); previewEnd = null;
  }
};
$('exportForm').onsubmit = async e => {
  e.preventDefault();
  if (busy || !videoId) return;
  try {
    const range = interval();
    setBusy(true);
    $('download').hidden = true;
    const job = await request('/api/render', {video_id:videoId, ...range, layout:$('layout').value, resolution:$('resolution').value, captions:$('captions').checked});
    const result = await waitJob(job.job_id);
    $('download').href = result.download;
    $('download').hidden = false;
    setStatus('Export ready. Download your clip below.');
  } catch (error) { setStatus(error.message); }
  finally { setBusy(false); }
};
