var t = Array.from(document.querySelectorAll('.ant-tabs-tab-btn')).filter(function (n) {
    return (n.innerText || '').trim() === '学习记录';
});
if (!t.length) return 'no tab';
t[t.length - 1].click();
return 'ok';