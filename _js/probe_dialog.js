var body = document.querySelector('.ant-modal-confirm-content');
var btns = Array.from(document.querySelectorAll('.ant-modal-confirm-btns button'));
return JSON.stringify({
    text: body ? (body.innerText || '').replace(/\s+/g, ' ').slice(0, 400) : '(none)',
    title: (document.querySelector('.ant-modal-confirm-title') || {}).innerText || '',
    buttons: btns.map(function (b, i) {
        var r = b.getBoundingClientRect();
        return i + ': ' + (b.innerText || '').trim() + ' @(' + (r.x + r.width / 2 | 0) + ',' + (r.y + r.height / 2 | 0) + ')';
    })
}, null, 1);