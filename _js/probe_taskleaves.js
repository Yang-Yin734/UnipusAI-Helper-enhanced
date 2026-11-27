var box = document.querySelector('.pc-header-tasks-container');
if (!box) return 'no box';
var leaves = [];
box.querySelectorAll('*').forEach(function (n) {
    if (n.children.length === 0 && (n.innerText || '').trim()) {
        var r = n.getBoundingClientRect();
        leaves.push({
            i: leaves.length,
            tag: n.tagName,
            cls: (n.className || '').toString().slice(0, 50),
            text: (n.innerText || '').trim().slice(0, 24),
            at: [r.x + r.width / 2 | 0, r.y + r.height / 2 | 0]
        });
    }
});
return JSON.stringify(leaves, null, 1);