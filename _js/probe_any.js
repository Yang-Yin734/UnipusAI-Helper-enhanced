var q = function (s) { return document.querySelectorAll(s); };
var vis = function (e) { var r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
var txt = function (e) { return ((e.innerText || e.textContent || '') + '').replace(/\s+/g, ' ').trim(); };
var audios = [];
q('audio,video').forEach(function (a) {
  audios.push(a.tagName.charAt(0) + '|' + (a.currentSrc || a.src || '').slice(-40) + '|' + (+(a.duration || 0)).toFixed(1));
});
var iframes = [];
q('iframe').forEach(function (f) { iframes.push((f.src || '').slice(-46)); });
var nodes = [];
q('.comp-abs-input,input[type=text],textarea,select,.p-oral-aloud,.oral-study-sentence,.sentence-container,.option,.record-icon,.button-start').forEach(function (e) {
  nodes.push(e.tagName.charAt(0) + '.' + ((e.className || '') + '').slice(0, 30) + '|v' + (vis(e) ? 1 : 0) + '|' + txt(e).slice(0, 16));
});
var submits = 0;
q('button,.btn').forEach(function (e) { if (vis(e) && txt(e).replace(/\s/g, '') === '提交') { submits++; } });
return JSON.stringify({
  url: location.href.slice(-56),
  counts: {
    options: q('.option').length,
    sents: q('.oral-study-sentence').length,
    records: q('.record-icon').length,
    blanks: q('.comp-abs-input').length,
    inputs: q('input[type=text],textarea').length,
    selects: q('select').length,
    audios: q('audio').length,
    videos: q('video').length,
    start: q('.button-start').length,
    submit: submits
  },
  audios: audios.slice(0, 6),
  iframes: iframes.slice(0, 4),
  nodes: nodes.slice(0, 24),
  text: txt(document.querySelector('.layoutBody-container') || document.body).slice(0, 480)
});