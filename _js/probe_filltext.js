var box = document.querySelector('.fill-bl') || document.querySelector('.comp-scoop-reply') ||
          document.querySelector('.layoutBody-container');
if (!box) return null;
var clone = box.cloneNode(true);
clone.querySelectorAll('.comp-abs-input').forEach(function (n, i) {
    var sp = document.createElement('span');
    sp.textContent = ' __' + (i + 1) + '__ ';
    n.parentNode.replaceChild(sp, n);
});
return (clone.innerText || '').replace(/\n{3,}/g, '\n\n').slice(0, 4000);