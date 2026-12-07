#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""批量重做「逐句跟读」口语题：每句都用官方示范音频，并在前面垫静音对齐录音起点。

用法:
  python redo_sentences.py --url <内容页URL> --start 1 --scores
"""
import argparse
import json
import subprocess
import sys

import prep_wav

BASE = 'https://ucontent.cdn.unipus.cn/edx/course-v1:Unipus+ngce_vl_tg1+2018_09/resource/audio/'

# 2-2 Language in use 五句的示范音频
SENT_2_2 = [
    BASE + 'fc2c4e9a7c7fa2da18a9209f02de756743087123_96k.mp3',
    BASE + 'a8d4bafe4a509562064ff5196cd5413e0d9b156e_96k.mp3',
    BASE + '713b00e419066a6eee8c02b5682f2d626f3a56f2_96k.mp3',
    BASE + '1e746e90240d8de7edf6d65ada3ff16064670c92_96k.mp3',
    BASE + 'ba3f9bb5de0cf3fb5a15dddbe15da6d629826a4e_96k.mp3',
]

PY = sys.executable


def run_one(url, index, demo_url, lead, pad):
    cmd = [PY, 'demo_rec.py', '--url', url, '--index', str(index),
           '--demo-url', demo_url, '--lead', str(lead), '--pad', str(pad)]
    print('\n===== 第 %d 句 =====' % (index + 1))
    r = subprocess.run(cmd, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=600)
    tail = [ln for ln in r.stdout.splitlines() if ln.strip()][-3:]
    print('\n'.join(tail))
    if r.returncode != 0:
        print('失败:', (r.stderr or '')[-400:])
    return r.returncode == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', required=True)
    ap.add_argument('--start', type=int, default=0, help='从第几句开始（0 基）')
    ap.add_argument('--lead', type=float, default=1.3)
    ap.add_argument('--pad', type=float, default=1.0)
    ap.add_argument('--only', type=int, default=-1, help='只做这一句（0 基）')
    args = ap.parse_args()

    idxs = [args.only] if args.only >= 0 else list(range(args.start, len(SENT_2_2)))
    ok = 0
    for i in idxs:
        if run_one(args.url, i, SENT_2_2[i], args.lead, args.pad):
            ok += 1
    print('\n完成 %d/%d 句' % (ok, len(idxs)))
    return 0


if __name__ == '__main__':
    sys.exit(main())