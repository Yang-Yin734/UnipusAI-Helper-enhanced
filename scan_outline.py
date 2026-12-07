#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫描 U 校园课程目录，列出所有「必修 + 未完成」的任务。

依赖 cdp.py（同目录），Edge 需已用 cdp.py start 启动并登录。
用法: python scan_outline.py [单元数上限]
"""
import re
import sys
import time

from cdp import connect

CLICK_UNIT = """
(function(){
  var want = %s;
  var els = Array.from(document.querySelectorAll('*'))
    .filter(function(e){ return e.children.length === 0 &&
      (e.textContent||'').trim() === want; });
  if (!els.length) return 'no-unit';
  els[0].click();
  return 'ok';
})()
"""

GET_TEXT = "document.body.innerText"

# 目录行模式：任务名 / [任务名] / 必修|选修 / 状态
STATUS = ('已完成', '未开始', '进行中', '学习中')


def outline_items(text):
    """把目录正文切成 (路径, 必修/选修, 状态) 三元组。"""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    items = []
    section = ''
    group = ''
    i = 0
    while i < len(lines):
        line = lines[i]
        if re.match(r'^\d+-\d+ ', line):
            section = line
            group = ''
            i += 1
            continue
        # 形如「必修\n已完成」
        if line in ('必修', '选修', '必做', '选做') and i + 1 < len(lines) and lines[i + 1] in STATUS:
            name = lines[i - 1]
            path = ' / '.join(x for x in (section, group, name) if x)
            items.append({'path': path, 'required': line, 'status': lines[i + 1]})
            i += 2
            continue
        # 形如「任务名\n状态」（没有必修标记）
        if line in STATUS and i >= 1:
            name = lines[i - 1]
            path = ' / '.join(x for x in (section, group, name) if x)
            items.append({'path': path, 'required': '-', 'status': line})
            i += 1
            continue
        # 分组行：下一行是同类任务名
        if i + 1 < len(lines) and not re.match(r'^\d+-\d+ ', lines[i + 1]) \
                and lines[i + 1] not in STATUS and lines[i + 1] not in ('必修', '选修'):
            group = line
        i += 1
    return items


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    ws = connect()
    all_items = []
    for n in range(1, limit + 1):
        unit = 'Unit %d' % n
        r = ws.call('Runtime.evaluate', {
            'expression': CLICK_UNIT % repr(unit).replace("'", '"'),
            'returnByValue': True})
        res = r.get('result', {}).get('value')
        if res != 'ok':
            print('  跳过', unit, res)
            continue
        time.sleep(2.5)
        t = ws.call('Runtime.evaluate', {'expression': GET_TEXT,
                                         'returnByValue': True})
        text = t.get('result', {}).get('value') or ''
        items = outline_items(text)
        top = [it for it in items if it['path'].startswith('%d-' % n)]
        print('==== %s : %d 项 ====' % (unit, len(top)))
        all_items.extend(top)

    print('\n########## 必修 + 未完成 ##########')
    todo = [it for it in all_items if it['required'] == '必修' and it['status'] != '已完成']
    if not todo:
        print('（无）')
    for it in todo:
        print(' -', it['path'], '|', it['status'])

    print('\n########## 非必修 + 未完成 ##########')
    for it in all_items:
        if it['required'] != '必修' and it['status'] != '已完成':
            print(' -', it['path'], '|', it['status'])

    total = len(all_items)
    done = len([it for it in all_items if it['status'] == '已完成'])
    print('\n合计 %d 项，已完成 %d 项' % (total, done))
    return 0


if __name__ == '__main__':
    sys.exit(main())