#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Download a media url and transcribe it with Whisper.

Whisper 的 base 模型听数字/专有名词经常出错（488 meter → 488 meter 还行，
但 1,077 / 2,000 这类常被听成 1077 之外的词），填空题的答案恰恰就是这些细节。
所以这里默认用 small（比 base 准一档，CPU 上 78 秒音频约 40 秒），
需要更快可以 --model base，需要更准可以 --model medium。
"""
import argparse
import os
import sys

from redo_quiz_ai import download, transcribe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--media', default='logs/tmp_media.mp4')
    ap.add_argument('--model', default=os.environ.get('WHISPER_MODEL', 'small'),
                    help='Whisper 模型：tiny/base/small/medium（默认 small，听数字更准）')
    args = ap.parse_args()

    os.makedirs('logs', exist_ok=True)
    url = args.url.split('#')[0]
    size = download(url, args.media)
    print('downloaded %d bytes' % size)
    text = transcribe(args.media, model_name=args.model)
    with open(args.out, 'w', encoding='utf-8') as f:
        f.write(text)
    print('transcript %d chars (whisper=%s) -> %s' % (len(text), args.model, args.out))
    print(text[:300])
    return 0


if __name__ == '__main__':
    sys.exit(main())
