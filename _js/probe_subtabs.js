var out = [];
document.querySelectorAll('*').forEach(function (n) {
    var t = (n.innerText || '').replace(/\s+/g, ' ').trim();
    if (/^Passage-1\s*Passage-2/.test(t) && n.children.length <= 6) {
        out.push({
            cls: (n.className || '').toString().slice(0, 70),
            text: t.slice(0, 80),
            kids: Array.from(n.children).map(function (c) {
                return (c.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 20) + ' ## ' + (c.className || '').toString().slice(0, 40);
            })
        });
    }
});
return JSON.stringify(out.slice(0, 3), null, 1);