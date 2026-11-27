var out = [];
document.querySelectorAll('.option').forEach(function (n, i) {
    var t = ((n.innerText) || '').replace(/\s+/g, ' ').trim();
    if (t && /^[A-D][\s.、]/.test(t)) {
        out.push(i + ': ' + t.slice(0, 90));
    }
});
return JSON.stringify(out, null, 1);