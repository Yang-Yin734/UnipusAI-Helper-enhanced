var t = (document.body.innerText || '').replace(/\s+/g, ' ');
var ce = Array.from(document.querySelectorAll('[contenteditable="true"], [contenteditable]')).map(function (n) {
    return ((n.className || '') + ' :: ' + (n.innerText || '')).slice(0, 60);
});
var cls = {};
document.querySelectorAll('[class]').forEach(function (n) {
    var c = (n.className || '').toString();
    if (/blank|fill|input|answer|option|choice|drag|drop|select|gap/i.test(c)) { cls[c] = (cls[c] || 0) + 1; }
});
return JSON.stringify({
    hash: location.hash.split('/courseware/')[1],
    len: t.length,
    text: t.slice(0, 1600),
    contenteditables: ce,
    classes: Object.keys(cls).slice(0, 20)
}, null, 1);