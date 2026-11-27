var out = {editable: [], blanks: [], rich: []};
document.querySelectorAll('[contenteditable="true"],[contenteditable=""]').forEach(function (n, i) {
    var r = n.getBoundingClientRect();
    out.editable.push({i: i, cls: (n.className || '').toString().slice(0, 50),
                       text: (n.innerText || '').replace(/\s+/g, ' ').slice(0, 40),
                       x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2),
                       vis: !!(n.offsetWidth || n.offsetHeight)});
});
document.querySelectorAll('[class*=blank],[class*=fill],[class*=input-box],[class*=answer]').forEach(function (n, i) {
    if (n.children.length < 6) {
        out.blanks.push({i: i, tag: n.tagName, cls: (n.className || '').toString().slice(0, 50),
                         text: (n.innerText || '').replace(/\s+/g, ' ').slice(0, 30),
                         vis: !!(n.offsetWidth || n.offsetHeight)});
    }
});
document.querySelectorAll('.mark-edit-in, .mark-edit-in-focus').forEach(function (n, i) {
    out.rich.push({i: i, cls: (n.className || '').toString().slice(0, 50),
                   text: (n.innerText || '').slice(0, 30)});
});
return JSON.stringify(out, null, 1);