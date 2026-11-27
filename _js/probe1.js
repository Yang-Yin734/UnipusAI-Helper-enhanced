var m = {};
document.querySelectorAll('[class]').forEach(function (n) {
    var c = (n.className || '').toString();
    if (/tab|Tab|menu-item|nav|node/.test(c)) { m[c] = (m[c] || 0) + 1; }
});
return JSON.stringify({
    hash: location.hash,
    classes: Object.keys(m).slice(0, 30),
    text: (document.body.innerText || '').replace(/\s+/g, ' ').slice(0, 700)
}, null, 1);