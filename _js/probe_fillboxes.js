var out = [];
document.querySelectorAll('.comp-abs-input').forEach(function (n, i) {
    var r = n.getBoundingClientRect();
    out.push({i: i, x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2),
              w: Math.round(r.width), vis: !!(n.offsetWidth || n.offsetHeight),
              val: (n.innerText || '').trim().slice(0, 20)});
});
return JSON.stringify(out, null, 1);