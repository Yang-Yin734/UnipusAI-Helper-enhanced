function setVal(el, v) {
    var d = Object.getOwnPropertyDescriptor(el.__proto__, 'value');
    d.set.call(el, v);
    el.dispatchEvent(new Event('input', {bubbles: true}));
    el.dispatchEvent(new Event('change', {bubbles: true}));
}
var u = document.querySelector('input[name=username]');
var p = document.querySelector('input[name=password]');
if (!u || !p) return 'no form: ' + location.href;
setVal(u, window.__UC_USERNAME__ || '');
setVal(p, window.__UC_PASSWORD__ || '');
Array.from(document.querySelectorAll('input[type=checkbox]')).filter(function (c) {
    return c.offsetWidth || c.offsetHeight;
}).forEach(function (c) {
    if (!c.checked) c.click();
});
var btn = document.getElementById('login');
if (!btn) return 'no login button';
btn.click();
return 'submitted';