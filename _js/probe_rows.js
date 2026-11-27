var rows = Array.from(document.querySelectorAll('tr.ant-table-row'));
var out = rows.slice(0, 60).map(function (r, i) {
    var tds = Array.from(r.querySelectorAll('td'));
    return i + '|' + tds.length + '|' + tds.map(function (td) {
        return (td.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 28);
    }).join(' ~ ');
});
return JSON.stringify({total: rows.length, sample: out}, null, 1);