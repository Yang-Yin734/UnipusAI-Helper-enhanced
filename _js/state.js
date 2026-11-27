return JSON.stringify({
    options: document.querySelectorAll('.option').length,
    sents: document.querySelectorAll('.oral-study-sentence').length,
    records: document.querySelectorAll('.record-icon.button-record').length,
    blanks: document.querySelectorAll('.comp-abs-input').length,
    submit: (function () {
        var bs = document.querySelectorAll('.btn, button');
        for (var i = 0; i < bs.length; i++) {
            var t = (bs[i].innerText || '').replace(/\s+/g, '');
            if (t === '提交' && (bs[i].offsetWidth || bs[i].offsetHeight)) { return true; }
        }
        return false;
    })(),
    readonly: (document.body.innerText || '').indexOf('正确答案') > -1,
    text: (document.body.innerText || '').replace(/\s+/g, ' ').slice(0, 420)
});