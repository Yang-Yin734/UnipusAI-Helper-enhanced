var out = [];
document.querySelectorAll('.icons_luyin, .icons_laba, [class*=huifang]').forEach(function (n, i) {
    var chain = [];
    var p = n;
    for (var k = 0; k < 5 && p; k++) {
        chain.push(p.tagName + '.' + (p.className || '').toString().slice(0, 46));
        p = p.parentElement;
    }
    var r = n.getBoundingClientRect();
    out.push({i: i, at: [r.x + r.width / 2 | 0, r.y + r.height / 2 | 0], chain: chain});
});
var marks = Array.from(document.querySelectorAll('.mark-edit-in')).map(function (n, i) {
    var r = n.getBoundingClientRect();
    return {i: i, at: [r.x + r.width / 2 | 0, r.y + r.height / 2 | 0], text: (n.innerText || '').replace(/\s+/g, ' ').slice(0, 60)};
});
return JSON.stringify({icons: out, marks: marks}, null, 1);