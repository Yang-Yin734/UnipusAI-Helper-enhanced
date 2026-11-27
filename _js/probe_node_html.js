var n = document.querySelectorAll('.pc-slider-menu-node')[23];
if (!n) { return JSON.stringify({err: 'none'}); }
var p = n.parentElement;
return JSON.stringify({
  self: n.outerHTML.slice(0, 380),
  parentCls: p ? String(p.className) : '',
  parentHtml: p ? p.outerHTML.slice(0, 300) : '',
  keys: Object.keys(n).slice(0, 10)
});
