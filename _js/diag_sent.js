var hosts = document.querySelectorAll('.oral-study-sentence');
if (!hosts.length) return 'no sentence';
var n = hosts[0];
var rec = n.querySelector('.record-icon.button-record');
if (!rec) return 'no record btn';
rec.scrollIntoView({block: 'center'});
var r = rec.getBoundingClientRect();
var x = r.x + r.width / 2, y = r.y + r.height / 2;
var top = document.elementFromPoint(x, y);
var out = {
    rect: {w: Math.round(r.width), h: Math.round(r.height)},
    pos: {x: Math.round(x), y: Math.round(y)},
    top: top ? (top.tagName + '.' + String(top.className).slice(0, 60)) : null,
    same: !!(top && (rec.contains(top) || top === rec)),
    recClass: rec.className,
    gum: window.__gum || null,
    masks: Array.from(document.querySelectorAll('.ant-modal-mask,.ant-modal-wrap,.ant-modal-confirm')).map(function (m) {
        var q = m.getBoundingClientRect();
        return String(m.className).slice(0, 40) + ' rect=' + [q.x, q.y, q.width, q.height].map(Math.round).join(',');
    }),
    scrollY: Math.round(window.scrollY)
};
return JSON.stringify(out, null, 1);