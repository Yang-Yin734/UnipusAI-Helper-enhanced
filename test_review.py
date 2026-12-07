#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline-ish regression test for review.py's task-type detection.

Navigates the live Edge session to a list of known tasks and checks that review.py
detects the right strategy for each page. Read-only: never clicks record or submits.

  python test_review.py
  python test_review.py --only quiz
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

# (label, node, tab, sub, expected kind)  node = index in .pc-slider-menu-node
CASES = [
    ('2-4 Practice-1 纯听力', 11, 1, 0, 'media'),
    ('2-4 Practice-2 逐句跟读', 11, 1, 1, 'sentences'),
    ('2-4 Practice-4 整段朗读', 11, 1, 3, 'passage'),
    ('2-6 News report 1 听力选择', 13, 0, 0, 'quiz'),
    ('2-3 Viewing-2 视频填空', 10, 0, 1, 'blanks'),
]


def nav(node, tab, sub):
    cmd = [PY, os.path.join(HERE, 'nav_task.py'), '--node', str(node), '--tab', str(tab)]
    if sub >= 0:
        cmd += ['--sub', str(sub)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', timeout=180)
    return r.returncode == 0


def detect():
    r = subprocess.run([PY, os.path.join(HERE, 'review.py'), '--detect'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace',
                       timeout=120)
    kind = None
    for ln in (r.stdout or '').splitlines():
        if '题型判定:' in ln:
            kind = ln.split('题型判定:')[1].strip()
    return kind, (r.stdout or '')[-300:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='')
    args = ap.parse_args()

    ok, fail = 0, 0
    for label, node, tab, sub, expect in CASES:
        if args.only and args.only not in label and args.only != expect:
            continue
        print('\n== %s（期望 %s）' % (label, expect))
        if not nav(node, tab, sub):
            print('   导航失败')
            fail += 1
            continue
        kind, tail = detect()
        if kind == expect:
            print('   OK 判定=%s' % kind)
            ok += 1
        else:
            print('   FAIL 判定=%s（期望 %s）' % (kind, expect))
            print('   ' + tail.replace('\n', '\n   '))
            fail += 1

    print('\n检测用例: 通过 %d / 失败 %d' % (ok, fail))
    return 0 if fail == 0 else 1


if __name__ == '__main__':
    sys.exit(main())