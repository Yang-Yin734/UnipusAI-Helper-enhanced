var sents = Array.from(document.querySelectorAll('.oral-study-sentence'));
var out = [];
sents.forEach(function (s, i) {
    if (i > 2) return;
    var kids = [];
    s.querySelectorAll('*').forEach(function (n) {
        var c = (n.className || '').toString().trim();
        if (c && (n.offsetWidth || n.offsetHeight)) {
            var r = n.getBoundingClientRect();
            kids.push({
                tag: n.tagName,
                cls: c.slice(0, 50),
                at: [r.x + r.width / 2 | 0, r.y + r.height / 2 | 0],
                sz: [r.width | 0, r.height | 0]
            });
        }
    });
    out.push({i: i, text: (s.innerText || '').replace(/\s+/g, ' ').slice(0, 60), kids: kids.slice(0, 12)});
});
return JSON.stringify(out, null, 1);