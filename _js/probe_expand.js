var out = {rows: document.querySelectorAll('tr.ant-table-row').length, icons: []};
Array.from(document.querySelectorAll('[class*=iconLayout], .ant-table-row-expand-icon')).forEach(function (b, i) {
    if (!b.offsetWidth) return;
    var r = b.getBoundingClientRect();
    out.icons.push({i: i, cls: (b.className || '').toString().slice(0, 80), y: Math.round(r.y)});
});
return JSON.stringify(out, null, 1);