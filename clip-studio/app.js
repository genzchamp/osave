const $ = id => document.getElementById(id);
let videoId, objectUrl, busy = false, previewEnd;
function setStatus(text) { $('status').textContent = text; }
function setBusy(value) {
  busy = value;
  $('file').disabled = value;
  $('analyze').disabled = value || !$('file').files.length;
  $('export').disabled = value;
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
    setStatus('Copying video to the local workspace…');
    videoId = (await request('/api/upload', file, true)).video_id;
    const job = await request('/api/analyze', {video_id: videoId});
    const result = await waitJob(job.job_id);
    $('suggestions').replaceChildren();
    $('end').max = $('start').max = result.duration;
    const clips = result.clips.length ? result.clips : [{start:0,end:Math.min(result.duration, 30),text:'Manual selection'}];
    clips.forEach((clip, i) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'suggestion';
      b.textContent = (i+1) + '. ' + clip.start.toFixed(1) + '–' + clip.end.toFixed(1) + 's · ' + clip.text;
      b.onclick = () => choose(clip, b);
      $('suggestions').append(b);
      if (i === 0) choose(clip, b);
    });
    $('resultsPanel').hidden = false;
    setStatus(result.clips.length ? 'Highlights ready. Review the suggestions below.' : 'No strong candidates found. Adjust the times manually.');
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
    const job = await request('/api/render', {video_id:videoId, ...range, layout:$('layout').value, captions:$('captions').checked});
    const result = await waitJob(job.job_id);
    $('download').href = result.download;
    $('download').hidden = false;
    setStatus('Export ready. Download your clip below.');
  } catch (error) { setStatus(error.message); }
  finally { setBusy(false); }
};
