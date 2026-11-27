var box = document.querySelector('.pc-header-tasks-container');
var subs = box ? Array.from(box.querySelectorAll('*')).filter(function (n) {
    return n.children.length === 0 && (n.innerText || '').trim();
}).map(function (n) { return (n.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 30); }) : [];
var active = Array.from(document.querySelectorAll('.pc-tab-row .ant-col')).map(function (n, i) {
    return (n.className || '').toString().indexOf('activity') >= 0 ? i + ':' + (n.innerText || '').trim() : null;
}).filter(Boolean);
return JSON.stringify({hash: location.hash.split('/courseware/')[1] || location.hash, activeTabs: active, subs: subs});