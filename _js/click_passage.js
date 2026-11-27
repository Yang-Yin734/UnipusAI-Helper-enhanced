var target = 'Passage';
var tabs = Array.from(document.querySelectorAll('.pc-tab-row .ant-col'));
var hit = tabs.filter(function (n) {
    return (n.innerText || '').replace(/\s+/g, ' ').trim() === target;
})[0];
if (!hit) return 'no tab: ' + tabs.map(function (n) { return (n.innerText || '').trim(); }).join(',');
hit.click();
return 'clicked Passage';