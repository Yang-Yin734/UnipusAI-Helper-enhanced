var out = {btns: []};
Array.from(document.querySelectorAll('.ant-modal-confirm-btns button')).forEach(function (b) {
    var r = b.getBoundingClientRect();
    out.btns.push({text: (b.innerText || '').trim(), x: r.x + r.width / 2, y: r.y + r.height / 2});
});
out.sents = Array.from(document.querySelectorAll('.oral-study-sentence')).map(function (s, i) {
    var sc = s.querySelector('.score_layout');
    var a = s.querySelectorAll('audio');
    return {
        i: i,
        score: sc ? (sc.innerText || '').trim() : null,
        rec: a.length > 1 ? (a[1].currentSrc || a[1].src || '').slice(-20) + '@' + a[1].duration : null
    };
});
return JSON.stringify(out, null, 1);