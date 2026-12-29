const $ = id => document.getElementById(id);
const tool = document.body.dataset.tool;
const panels = {video: 'videoPanel', hooks: 'hooksPanel', checklist: 'checklistPanel'};
function showTab(tab) {
  Object.entries(panels).forEach(([key, id]) => $(id).hidden = key !== tab);
  document.querySelectorAll('[data-tab]').forEach(b => b.setAttribute('aria-selected', String(b.dataset.tab === tab)));
}
document.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => showTab(b.dataset.tab));
showTab(tool === 'checklist' ? 'checklist' : tool.includes('hook') ? 'hooks' : 'video');
if (['tiktok','reels','shorts'].includes(tool)) $('platform').value = tool;
if (tool === 'cover' || tool === 'crop') $('platform').value = 'none';
const zones = {tiktok:'12% 18% 24% 6%', reels:'13% 16% 22% 6%', shorts:'11% 17% 21% 6%'};
function updateGuide() {
  const z = zones[$('platform').value];
  $('guide').hidden = !z;
  if (z) $('guide').style.inset = z;
  $('stage').style.aspectRatio = $('ratio').value;
}
$('platform').onchange = $('ratio').onchange = updateGuide;
updateGuide();
let videoUrl, imageUrl;
const video = $('video');
$('file').onchange = () => {
  const file = $('file').files[0];
  if (!file) return;
  video.pause();
  video.removeAttribute('src');
  video.load();
  if (videoUrl) URL.revokeObjectURL(videoUrl);
  if (imageUrl) URL.revokeObjectURL(imageUrl);
  $('cover').hidden = $('download').hidden = true;
  $('grab').disabled = $('seek').disabled = true;
  $('status').textContent = 'Loading video…';
  videoUrl = URL.createObjectURL(file);
  video.src = videoUrl;
};
video.onloadeddata = () => {
  if (!Number.isFinite(video.duration) || !video.videoWidth) {
    $('status').textContent = 'This video cannot be previewed.';
    return;
  }
  $('empty').hidden = true;
  $('seek').max = video.duration;
  $('seek').value = 0;
  $('time').textContent = '0.0s';
  $('seek').disabled = $('grab').disabled = false;
  $('status').textContent = 'Ready. Capture exports the full frame, up to 1280 px on its longest edge.';
};
video.onerror = () => {
  $('status').textContent = 'Unable to play this format. Try an MP4 with a browser-supported codec.';
  $('empty').hidden = false;
  $('grab').disabled = $('seek').disabled = true;
};
video.ontimeupdate = () => {
  $('seek').value = video.currentTime;
  $('time').textContent = video.currentTime.toFixed(1) + 's';
};
$('seek').oninput = () => {
  video.pause();
  video.currentTime = Number($('seek').value);
  $('time').textContent = video.currentTime.toFixed(1) + 's';
};
$('grab').onclick = () => {
  if (video.seeking || !video.videoWidth || video.readyState < 2) return;
  video.pause();
  const scale = Math.min(1, 1280 / Math.max(video.videoWidth, video.videoHeight));
  const c = $('canvas');
  c.width = Math.max(1, Math.round(video.videoWidth * scale));
  c.height = Math.max(1, Math.round(video.videoHeight * scale));
  c.getContext('2d').drawImage(video, 0, 0, c.width, c.height);
  c.toBlob(blob => {
    if (!blob) { $('status').textContent = 'Frame export failed.'; return; }
    if (imageUrl) URL.revokeObjectURL(imageUrl);
    imageUrl = URL.createObjectURL(blob);
    $('cover').src = $('download').href = imageUrl;
    $('cover').hidden = $('download').hidden = false;
  }, 'image/jpeg', 0.9);
};
if (tool === 'shorts-hook') $('tone').value = 'shorts';
$('hookForm').onsubmit = e => {
  e.preventDefault();
  const topic = $('topic').value.trim();
  if (!topic) return;
  const tags = {tiktok:'#TikTokTips #ShortVideo', reels:'#Reels #ContentCreator', shorts:'#Shorts #YouTubeShorts'};
  const drafts = [
    'What I wish I knew about ' + topic,
    'A beginner’s guide to ' + topic,
    'Three things to know about ' + topic,
    topic + '\n\n' + tags[$('tone').value]
  ];
  $('results').replaceChildren();
  drafts.forEach(text => {
    const box = document.createElement('div');
    const p = document.createElement('p');
    p.textContent = text;
    p.style.whiteSpace = 'pre-wrap';
    const b = document.createElement('button');
    b.className = 'secondary';
    b.textContent = 'Copy';
    b.onclick = async () => {
      try { await navigator.clipboard.writeText(text); b.textContent = 'Copied'; }
      catch { b.textContent = 'Select text to copy'; }
    };
    box.append(p,b);
    $('results').append(box);
  });
};
['Check the first three seconds','Review text placement','Choose a cover frame','Check captions and audio','Review the platform preview','Save your original clip'].forEach(text => {
  const label = document.createElement('label');
  const input = document.createElement('input');
  input.type = 'checkbox';
  label.append(input, document.createTextNode(text));
  $('checks').append(label);
});
$('reset').onclick = () => $('checks').querySelectorAll('input').forEach(i => i.checked = false);
let installEvent;
window.addEventListener('beforeinstallprompt', e => {
  e.preventDefault(); installEvent = e; $('install').hidden = false;
});
$('install').onclick = async () => {
  if (!installEvent) return;
  await installEvent.prompt();
  await installEvent.userChoice;
  installEvent = null;
  $('install').hidden = true;
};
if ('serviceWorker' in navigator && location.protocol !== 'file:') {
  navigator.serviceWorker.register('./sw.js').catch(() => {});
}
