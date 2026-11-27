var res = [];
[[198, 301], [198, 404], [604, 448]].forEach(function (p) {
    var e = document.elementFromPoint(p[0], p[1]);
    res.push(p.join(',') + ' -> ' + (e ? (e.tagName + '.' + (e.className || '').toString().slice(0, 50)) : 'null'));
});
var rec = document.querySelectorAll('.oral-study-sentence .ucomp-recorder')[0];
var r = rec.getBoundingClientRect();
res.push('rec rect: x=' + (r.x | 0) + ' y=' + (r.y | 0) + ' w=' + (r.width | 0) + ' h=' + (r.height | 0));
res.push('viewport: ' + window.innerWidth + 'x' + window.innerHeight + ' scrollY=' + (window.scrollY | 0));
res.push('iframe count: ' + document.querySelectorAll('iframe').length);
return JSON.stringify(res, null, 1);