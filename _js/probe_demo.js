var out = [];
document.querySelectorAll('.oral-study-sentence').forEach(function (s, i) {
    var a = s.querySelector('audio');
    out.push({i: i, src: a ? (a.currentSrc || a.src) : null, dur: a ? a.duration : null});
});
return JSON.stringify(out, null, 1);