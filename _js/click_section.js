var want = __WANT__;
var nodes = document.querySelectorAll('.pc-slider-menu-node');
var hit = null, all = [];
for (var i = 0; i < nodes.length; i++) {
  var t = (nodes[i].innerText || '').replace(/\s+/g, ' ').trim();
  if (t.indexOf(want) >= 0) all.push(t.slice(0, 34));
  if (!hit && t.indexOf(want) === 0) hit = nodes[i];
}
if (!hit) { return JSON.stringify({err: 'not found', total: nodes.length, all: all}); }
if (hit.querySelector('.pc-menu-micro-lock')) {
  return JSON.stringify({err: 'locked', text: (hit.innerText || '').slice(0, 34)});
}
// React 17+ 把事件委托挂在 root 容器上，CDP 合成点击和 element.click()
// 都触发不了这里的 onClick —— 实测点了 6 次 hash 一动不动。
// 直接取 fiber 上的 props.onClick 调用，一次就跳。
var key = Object.keys(hit).find(function (k) { return k.indexOf('__reactProps$') === 0; });
var props = key ? hit[key] : null;
if (props && typeof props.onClick === 'function') {
  props.onClick({
    preventDefault: function () {},
    stopPropagation: function () {},
    currentTarget: hit,
    target: hit,
    nativeEvent: {stopPropagation: function () {}}
  });
  return JSON.stringify({ok: true, via: 'react', text: (hit.innerText || '').replace(/\s+/g, ' ').slice(0, 34)});
}
hit.scrollIntoView({block: 'center'});
var r = hit.getBoundingClientRect();
return JSON.stringify({
  ok: false, via: 'rect',
  x: Math.round(r.x + r.width / 2),
  y: Math.round(r.y + r.height / 2),
  text: (hit.innerText || '').replace(/\s+/g, ' ').slice(0, 34)
});
