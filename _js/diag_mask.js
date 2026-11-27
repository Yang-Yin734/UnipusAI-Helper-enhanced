var out = [];
document.querySelectorAll('.ant-modal-wrap, .ant-modal-mask, .ant-modal-root').forEach(function (e) {
  var b = e.getBoundingClientRect();
  var s = getComputedStyle(e);
  out.push({
    cls: e.getAttribute('class'),
    text: (e.innerText || '').replace(/\s+/g, ' ').slice(0, 70),
    w: Math.round(b.width), h: Math.round(b.height),
    display: s.display, pe: s.pointerEvents, vis: s.visibility
  });
});
var sents = document.querySelectorAll('.oral-study-sentence').length;
var recs = document.querySelectorAll('.record-icon.button-record').length;
return JSON.stringify({ masks: out, sents: sents, recs: recs, gum: (window.__gum || 'none') });