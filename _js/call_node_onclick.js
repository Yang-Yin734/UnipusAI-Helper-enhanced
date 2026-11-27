var n = document.querySelectorAll('.pc-slider-menu-node')[23];
if (!n) { return JSON.stringify({err: 'no node'}); }
var key = Object.keys(n).find(function (k) { return k.indexOf('__reactProps$') === 0; });
var p = n[key] || {};
var out = {
  key: key || '',
  hasOnClick: typeof p.onClick === 'function',
  propKeys: Object.keys(p).slice(0, 14),
  before: location.hash
};
if (out.hasOnClick) {
  try {
    p.onClick({
      preventDefault: function () {},
      stopPropagation: function () {},
      currentTarget: n,
      target: n,
      nativeEvent: {stopPropagation: function () {}}
    });
    out.called = true;
  } catch (e) {
    out.err = String(e).slice(0, 140);
  }
}
return JSON.stringify(out);
