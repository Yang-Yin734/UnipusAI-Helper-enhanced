var out = {rec: [], all: [], cls: []};
document.querySelectorAll('[class*=record],[class*=microphone],[class*=ucomp]').forEach(function (n, i) {
    var r = n.getBoundingClientRect();
    out.rec.push({i: i, tag: n.tagName, cls: (n.className || '').toString().slice(0, 60),
                  x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2),
                  vis: !!(n.offsetWidth || n.offsetHeight)});
});
document.querySelectorAll('button,.btn,[role=button]').forEach(function (n) {
    var t = (n.innerText || '').replace(/\s+/g, ' ').trim();
    if (n.offsetWidth || n.offsetHeight) out.all.push((t || n.tagName) + ' ## ' + (n.className || '').toString().slice(0, 30));
});
return JSON.stringify(out, null, 1);