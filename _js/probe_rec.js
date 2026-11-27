var out = [];
document.querySelectorAll('[class*=ucomp],[class*=recorder]').forEach(function (n, i) {
    if (i > 12) return;
    var chain = [];
    var p = n;
    for (var k = 0; k < 6 && p; k++) {
        chain.push(p.tagName + '.' + (p.className || '').toString().slice(0, 44));
        p = p.parentElement;
    }
    var r = n.getBoundingClientRect();
    out.push({
        i: i,
        cls: (n.className || '').toString().slice(0, 60),
        at: [r.x + r.width / 2 | 0, r.y + r.height / 2 | 0],
        vis: !!(n.offsetWidth || n.offsetHeight),
        chain: chain
    });
});
return JSON.stringify(out, null, 1);