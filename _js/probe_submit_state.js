var out = {};
var e = document.elementFromPoint(1053, 835);
out.hit = e ? (e.tagName + '.' + (e.className || '').toString().slice(0, 40) + ' | ' + (e.innerText || '').slice(0, 20)) : 'null';
var m = document.querySelector('.ant-modal-wrap');
out.modal = m && m.offsetWidth ? (m.innerText || '').slice(0, 200) : 'none';
out.msgs = Array.from(document.querySelectorAll('.ant-message-notice')).map(function (n) {
    return n.innerText;
}).join(' | ');
out.scores = Array.from(document.querySelectorAll('.score_layout')).map(function (n) {
    return (n.innerText || '').trim();
});
out.submitBtns = Array.from(document.querySelectorAll('.btn, button')).filter(function (b) {
    return /提\s*交/.test(b.innerText || '') && (b.offsetWidth || b.offsetHeight);
}).map(function (b) {
    var r = b.getBoundingClientRect();
    return {x: r.x + r.width / 2, y: r.y + r.height / 2, dis: b.disabled};
});
return JSON.stringify(out, null, 1);