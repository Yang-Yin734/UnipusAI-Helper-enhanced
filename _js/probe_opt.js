var out = [];
document.querySelectorAll('[class*=option],[class*=Option]').forEach(function (n, i) {
    var t = (n.innerText || '').replace(/\s+/g, ' ').trim();
    if (t && t.length < 130) {
        out.push({
            i: i,
            cls: (n.className || '').toString(),
            tag: n.tagName,
            text: t.slice(0, 70),
            vis: !!(n.offsetWidth || n.offsetHeight),
            kids: n.children.length
        });
    }
});
return JSON.stringify(out.slice(0, 40), null, 1);