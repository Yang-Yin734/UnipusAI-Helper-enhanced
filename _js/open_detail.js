var rows = Array.from(document.querySelectorAll('tr.ant-table-row'));
var hit = null;
rows.forEach(function (r) {
    var t = (r.innerText || '').replace(/\s+/g, ' ');
    if (/Language in use/.test(t)) { hit = r; }
});
if (!hit) return 'no row';
var link = Array.from(hit.querySelectorAll('*')).filter(function (n) {
    return (n.innerText || '').trim() === '查看详情';
})[0];
if (!link) return 'no link';
link.click();
return 'clicked ' + (hit.innerText || '').replace(/\s+/g, ' ').slice(0, 40);