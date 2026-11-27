#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把一个单元里还没做完的任务挨个过一遍。

和 ensure_scores.py 的分工：
  ensure_scores.py  只管「分数不够」的题，按达标线反复重做
  sweep_unit.py     先把「没做过」的题做掉，做完再交给 ensure_scores.py 提分

按 review.detect 的判定自动选对策：
  media     纯听力/示范页 → 播完即算完成
  quiz      听力选择题     → 转录 + 大模型作答 + 提交
  blanks    视频/音频填空  → 转录 + 填答案 + 提交
  sentences 逐句跟读       → 示范音频 + 垫静音逐句重录 + 提交
  passage   整段朗读       → 合成 + 垫静音整段重录 + 提交

用法：
  python sweep_unit.py --unit 3 --dry-run   # 只看待办清单
  python sweep_unit.py --unit 3             # 全部做掉
  python sweep_unit.py --unit 3 --limit 3   # 只做前 3 条
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

import cdp
import demo_rec
import ensure_scores
import review
import review_all

HERE = os.path.dirname(os.path.abspath(__file__))


def clean_task(raw):
    """`Conversation-1 必修` → `Conversation-1`"""
    return re.sub(r'\s*(必修|选修)\s*$', '', str(raw or '')).strip()


def pending(unit):
    """从 scores.json 里挑出该单元还没完成的任务。"""
    path = os.path.join(HERE, 'scores.json')
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    out = []
    seen = set()
    for t in data.get('tasks', []):
        sec = str(t.get('section') or '')
        if not sec.startswith('%d-' % unit):
            continue
        state = str(t.get('state') or '')
        if '已完成' in state:
            continue
        name = clean_task(t.get('task'))
        if not name or (sec, name) in seen:
            continue
        seen.add((sec, name))
        out.append((sec, name))
    return out


def run_fixer(ws, info, rate, engine='review', url=''):
    """跑单题处理器。

    engine='review' 用 review.py 的轻量策略（快、只认四类页面）
    engine='ai'     用 redo_task.py，也就是主程序那套 14 个 Strategy（慢但覆盖全）
    两者都走子进程：单题里的 socket 断、页面重载都隔离开，不拖垮整轮。
    """
    kind = info['kind']
    if engine == 'ai':
        if not url:
            return False
        cmd = [sys.executable, os.path.join(HERE, 'redo_task.py'), '--url', url]
    else:
        if kind not in review.FIXERS:
            return False
        cmd = [sys.executable, os.path.join(HERE, 'review.py'), '--type', kind]
        if kind in ('passage', 'sentences', 'roleplay') and rate:
            cmd += ['--rate=' + rate]
    try:
        r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=2400)
    except subprocess.TimeoutExpired:
        print('     超时')
        return False
    for line in (r.stdout or '').splitlines()[-14:]:
        print('     ' + line)
    if r.returncode != 0:
        for line in [x for x in (r.stderr or '').splitlines() if x.strip()][-3:]:
            print('     ! ' + line)
        return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--unit', type=int, default=3)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--rate', default='-12%', help='录音类语速，默认 -12%%')
    ap.add_argument('--no-fetch', action='store_true', help='直接用现有 scores.json')
    ap.add_argument('--engine', default='review', choices=['review', 'ai'],
                    help='review=轻量四类页面；ai=主程序 14 个 Strategy')
    args = ap.parse_args()

    if not ensure_scores.ensure_edge():
        return 2

    if not args.no_fetch:
        print('正在抓学习记录...')
        ensure_scores.refresh()

    todo = pending(args.unit)
    print('\nUnit %d 未完成任务: %d 条' % (args.unit, len(todo)))
    for sec, name in todo:
        print('   %-8s %s' % (sec, name))
    if not todo:
        print('没有待做的任务')
        return 0
    if args.dry_run:
        return 0
    if args.limit:
        todo = todo[:args.limit]

    done = 0
    failed = []
    for i, (sec, name) in enumerate(todo, 1):
        print('\n' + '=' * 56)
        print('[%d/%d] %s / %s' % (i, len(todo), sec, name))
        print('=' * 56)
        try:
            ws, info = ensure_scores.open_task(sec, name)
        except Exception as exc:
            print('   定位失败: %s' % str(exc)[:80])
            failed.append((sec, name, '定位失败'))
            continue
        if not ws:
            failed.append((sec, name, '页面打不开'))
            continue

        kind = info.get('kind')
        print('   题型=%s' % kind)
        if kind in (None, 'unknown'):
            print('   题型未识别，跳过（可在主程序里跑这一节）')
            failed.append((sec, name, '题型未识别'))
            continue

        try:
            url = ''
            if args.engine == 'ai':
                try:
                    url = review.ev(ws, 'return location.href') or ''
                except Exception:
                    url = ''
            if run_fixer(ws, info, args.rate, engine=args.engine, url=url):
                done += 1
                print('   完成')
            else:
                failed.append((sec, name, '处理器返回失败'))
        except Exception as exc:
            print('   处理异常: %s' % str(exc)[:100])
            failed.append((sec, name, str(exc)[:60]))
        time.sleep(3)

    print('\n' + '=' * 56)
    print('Unit %d 本轮完成 %d/%d' % (args.unit, done, len(todo)))
    if failed:
        print('未完成 %d 条:' % len(failed))
        for sec, name, why in failed:
            print('   %-8s %-26s %s' % (sec, name, why))
    print('=' * 56)
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())