var counts = {};
['.oral-study-sentence', '.sentence-container', '.record-sentence-container',
 '.oral-paragraph-container', '.record-icon.button-record', '.ucomp-recorder'].forEach(function (s) {
    counts[s] = document.querySelectorAll(s).length;
});
var out = {counts: counts, items: []};
var hosts = document.querySelectorAll('.oral-study-sentence');
if (!hosts.length) hosts = document.querySelectorAll('.sentence-container');
hosts.forEach(function (s, i) {
    var rec = s.querySelector('.record-icon.button-record') || s.querySelector('.ucomp-recorder');
    var pos = null;
    if (rec) {
        rec.scrollIntoView({block: 'center'});
        var r = rec.getBoundingClientRect();
        pos = {x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2)};
    }
    var srcs = [];
    s.querySelectorAll('audio').forEach(function (a) { srcs.push((a.currentSrc || a.src || '').slice(0, 200)); });
    out.items.push({i: i, txt: (s.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 160),
                    srcs: srcs, pos: pos});
});
return JSON.stringify(out, null, 1);