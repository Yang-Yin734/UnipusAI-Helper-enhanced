var out = [];
Array.from(document.querySelectorAll('[class*=iconLayout]')).forEach(function (b, i) {
    var r = b.getBoundingClientRect();
    out.push(i + ' | ' + b.className + ' | w=' + Math.round(r.width) + ' h=' + Math.round(r.height) +
        ' | ' + (b.outerHTML || '').replace(/\s+/g, ' ').slice(0, 150));
});
return JSON.stringify({count: out.length, items: out}, null, 1);
