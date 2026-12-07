# -*- coding: utf-8 -*-
"""诊断：整段朗读页里有几个录音键、每个录音键管哪段文本。

6-4 Practice-2 的 detect 结果是 records=2 / sents=0 / passageChars=727，
而 redo_passage.py 只录第一个录音键 → 第二段永远是哑的，分数卡在 88。
"""
import json
import sys

import cdp

JS = r"""
var out = {recs: [], blocks: [], chars: 0};
document.querySelectorAll('.record-icon.button-record, .record-button-wrap, .ucomp-recorder').forEach(function(b){
  var r = b.getBoundingClientRect();
  var par = b.closest('.oral-paragraph-container') || b.closest('.record-sentence-container')
            || b.closest('[class*=paragraph]') || b.closest('.record-button-group');
  out.recs.push({
    cls: (b.className || '').slice(0, 50),
    x: Math.round(r.x), y: Math.round(r.y),
    vis: !!(b.offsetWidth || b.offsetHeight),
    par: par ? (par.className || '').slice(0, 45) : null,
    txt: par ? (par.innerText || '').replace(/\s+/g, ' ').slice(0, 120) : ''
  });
});
document.querySelectorAll('.oral-paragraph-container, .record-sentence-container, .sentence-container, [class*=paragraph]').forEach(function(p){
  var t = (p.innerText || '').replace(/\s+/g, ' ').trim();
  if (!t) return;
  out.blocks.push((p.className || '').slice(0, 45) + ' || len=' + t.length + ' || ' + t.slice(0, 110));
});
out.chars = ((document.querySelector('.oral-paragraph-container') || document.body).innerText || '').length;
return JSON.stringify(out);
"""


def main():
    ws = cdp.connect()
    data = json.loads(cdp.eval_js(ws, JS))
    print('录音相关节点 %d 个' % len(data['recs']))
    for i, r in enumerate(data['recs']):
        mark = 'KEY' if 'button-record' in r['cls'] else '   '
        print('  [%d] %s %-32s vis=%s @%d,%d par=%s' % (i, mark, r['cls'], r['vis'], r['x'], r['y'], r['par']))
        if r['txt']:
            print('       text: %s' % r['txt'])
    print('\n段落块 %d 个' % len(data['blocks']))
    for b in data['blocks']:
        print('  - %s' % b)
    return 0


if __name__ == '__main__':
    sys.exit(main())