var out = [];
document.querySelectorAll('[class*=record],[class*=Record]').forEach(function (n) {
    var r = n.getBoundingClientRect();
    var c = (n.className || '').toString().trim();
    if (!c) return;
    out.push(c.slice(0, 54) + ' @' + [r.x + r.width / 2 | 0, r.y + r.height / 2 | 0].join(','));
});
return JSON.stringify(out, null, 1);