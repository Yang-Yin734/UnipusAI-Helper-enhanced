var all = document.querySelectorAll('div,span,li,a,button');
for (var i = 0; i < all.length; i++) {
    var n = all[i];
    var t = (n.innerText || '').trim();
    if (t === '1' && (n.offsetWidth || n.offsetHeight) && n.children.length === 0) {
        n.scrollIntoView({block: 'center'});
        var r = n.getBoundingClientRect();
        return JSON.stringify({x: r.x + r.width / 2, y: r.y + r.height / 2,
                               cls: (n.className || '').toString()});
    }
}
return null;
