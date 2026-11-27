var out = [];
Array.from(document.querySelectorAll('audio')).forEach(function (a, i) {
    out.push({i: i, dur: Math.round((a.duration || 0) * 100) / 100, paused: a.paused,
              src: (a.currentSrc || a.src || '').slice(-24)});
});
var b = document.querySelector('.btn-play');
if (b) {
    b.click();
}
Array.from(document.querySelectorAll('audio')).forEach(function (a) {
    try {
        a.muted = false;
        a.play();
    } catch (e) {}
});
return JSON.stringify(out);