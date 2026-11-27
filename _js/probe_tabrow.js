var row = document.querySelector('.pc-tab-row');
var cols = Array.from(document.querySelectorAll('.pc-tab-row .ant-col'));
var info = cols.map(function (n, i) {
    var r = n.getBoundingClientRect();
    return i + ': ' + (n.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 24) +
        ' rect=' + [r.x | 0, r.y | 0, r.width | 0, r.height | 0].join(',');
});
var wrap = row ? row.parentElement : null;
return JSON.stringify({
    hash: location.hash,
    colCount: cols.length,
    rowScroll: row ? [row.scrollWidth, row.clientWidth] : null,
    wrapCls: wrap ? (wrap.className || '').toString().slice(0, 60) : '',
    wrapScroll: wrap ? [wrap.scrollWidth, wrap.clientWidth] : null,
    cols: info
}, null, 1);