var tabs = Array.from(document.querySelectorAll('.pc-tab-row .ant-col, .pc-tab-view-container > *'));
var info = tabs.map(function (n) {
    var c = (n.className || '').toString();
    return (n.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 40) + ' ## ' + c.slice(0, 60);
}).filter(function (s) { return s.replace('##', '').trim(); });

var hits = [];
document.querySelectorAll('*').forEach(function (n) {
    if (n.children.length === 0) {
        var t = (n.innerText || '').trim();
        if (/Language in use|Thinking and speaking|Language/i.test(t) && t.length < 40) {
            hits.push(t + ' ## ' + (n.className || '').toString().slice(0, 50));
        }
    }
});

return JSON.stringify({tabs: info, hits: hits.slice(0, 15)}, null, 1);