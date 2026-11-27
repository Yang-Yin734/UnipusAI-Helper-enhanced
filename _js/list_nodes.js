var ns = Array.from(document.querySelectorAll('.pc-slider-menu-node'));
var out = ns.map(function (n, i) {
    var locked = (n.className || '').toString().indexOf('micro-lock') >= 0;
    return i + (locked ? ' L ' : '   ') + (n.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 40);
});
return JSON.stringify(out, null, 1);