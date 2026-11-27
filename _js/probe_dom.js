function walk(el, depth, max) {
    if (depth > max) return [];
    var out = [];
    var kids = Array.from(el.children);
    kids.forEach(function (c) {
        var cls = (c.className || '').toString().trim().slice(0, 50);
        var id = c.id ? '#' + c.id : '';
        var txt = '';
        if (c.children.length === 0) {
            txt = (c.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 40);
        }
        out.push('  '.repeat(depth) + c.tagName + id + (cls ? '.' + cls : '') + (txt ? ' :: ' + txt : ''));
        if (c.children.length) out = out.concat(walk(c, depth + 1, max));
    });
    return out;
}
var root = document.querySelector('.pc-slider-body, .pc-content, .layoutBody-container, .pc-tab-view-container');
var lines = root ? walk(root, 0, 5) : ['no root'];
var rec = Array.from(document.querySelectorAll('[class*=ucomp],[class*=recorder],[class*=record]')).length;
return JSON.stringify({root: root ? root.className.toString().slice(0, 60) : 'none', recorderNodes: rec, lines: lines.slice(0, 120)}, null, 1);