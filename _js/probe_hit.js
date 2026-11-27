var tabs = document.querySelectorAll('.pc-tab-row .ant-col');
var out = [];
for (var i = 0; i < tabs.length; i++) {
    var r = tabs[i].getBoundingClientRect();
    var cx = r.x + r.width / 2, cy = r.y + r.height / 2;
    var top = document.elementFromPoint(cx, cy);
    out.push(i + ' ' + (tabs[i].innerText || '').replace(/\s+/g, ' ').trim().slice(0, 16) +
        ' point=(' + (cx | 0) + ',' + (cy | 0) + ')' +
        ' top=' + (top ? (top.tagName + '.' + (top.className || '').toString().slice(0, 40)) : 'null') +
        ' same=' + (top === tabs[i] || (tabs[i].contains(top) ? 'child' : 'no')));
}
var masks = Array.from(document.querySelectorAll('[class*=mask],[class*=Mask],[class*=modal],[class*=Modal],[class*=guide],[class*=Guide]')).filter(function (n) {
    var s = getComputedStyle(n);
    return s.display !== 'none' && s.visibility !== 'hidden' && parseFloat(s.opacity || '1') > 0.1 && (n.offsetWidth > 100);
}).map(function (n) {
    var r = n.getBoundingClientRect();
    return (n.className || '').toString().slice(0, 50) + ' rect=' + [r.x | 0, r.y | 0, r.width | 0, r.height | 0].join(',');
});
return JSON.stringify({hits: out, masks: masks.slice(0, 10)}, null, 1);