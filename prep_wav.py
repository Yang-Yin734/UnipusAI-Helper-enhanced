#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把一段英文文本合成为 Edge 假麦克风使用的 16k 单声道 wav。

用法:
  python prep_wav.py --file <文本文件> [--target 秒]
  python prep_wav.py "Text to speak"

输出: logs/oral_input.wav（Edge 启动参数 --use-file-for-fake-audio-capture 指向它）
注意: 写入后必须重启 Edge 才会生效（Chromium 在启动时打开文件句柄）。
"""
import argparse
import asyncio
import glob
import os
import re
import shutil
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
WAV = os.path.join(BASE, 'logs', 'oral_input.wav')
MP3 = os.path.join(BASE, 'logs', 'oral_input.mp3')
VOICE = 'en-US-GuyNeural'
CPS = 18.9


def find_ffmpeg(tool='ffmpeg'):
    p = shutil.which(tool)
    if p:
        return p
    local = os.environ.get('LOCALAPPDATA', '')
    patterns = [
        os.path.join(local, 'Microsoft', 'WinGet', 'Packages',
                     'Gyan.FFmpeg*', '**', 'bin', tool + '.exe'),
        os.path.join(local, 'Microsoft', 'WinGet', 'Links', tool + '.exe'),
        r'C:\ffmpeg\bin\%s.exe' % tool,
        r'C:\Program Files\ffmpeg\bin\%s.exe' % tool,
    ]
    for pat in patterns:
        hits = glob.glob(pat, recursive=True)
        if hits:
            return hits[0]
    raise SystemExit('%s 未找到' % tool)


def clean_text(text):
    """去掉 Directions 前缀与页面尾注，只留要朗读的正文。"""
    t = re.sub(r'\s+', ' ', text).strip()
    m = re.search(r'(In a recent|Here is|Good morning|The |Many )', t)
    if m and m.start() > 0:
        t = t[m.start():]
    for tail in ('本单元学习时间', '提交', 'start', '上一页', '下一页', '版权所有'):
        i = t.find(tail)
        if i > 0:
            t = t[:i]
    return t.strip()


def duration(path):
    ffprobe = find_ffmpeg('ffprobe')
    out = subprocess.run(
        [ffprobe, '-v', 'error', '-show_entries', 'format=duration',
         '-of', 'default=nw=1:nk=1', path],
        capture_output=True, text=True, timeout=60)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return os.path.getsize(path) / 32000.0


def rate_for(text, target=None):
    """按目标时长估算 edge-tts 相对语速。"""
    if not target:
        return '-5%'
    natural = max(1.0, len(text) / CPS)
    pct = int(round((natural / float(target) - 1.0) * 100))
    pct = max(-30, min(45, pct))
    return '%+d%%' % pct


async def synth(text, rate):
    import edge_tts
    comm = edge_tts.Communicate(text, VOICE, rate=rate)
    await comm.save(MP3)


def to_wav():
    ffmpeg = find_ffmpeg('ffmpeg')
    subprocess.run([ffmpeg, '-y', '-v', 'error', '-i', MP3,
                    '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', WAV],
                   check=True, timeout=180)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('text', nargs='*', help='直接给文本')
    ap.add_argument('--file', help='从文件读文本')
    ap.add_argument('--target', type=float, default=0, help='目标时长秒')
    args = ap.parse_args()

    if args.file:
        with open(args.file, encoding='utf-8') as f:
            raw = f.read()
    elif args.text:
        raw = ' '.join(args.text)
    else:
        raw = sys.stdin.read()

    text = clean_text(raw)
    if len(text) < 20:
        raise SystemExit('文本太短，检查输入')

    rate = rate_for(text, args.target)
    print('文本 %d 字符，语速 %s' % (len(text), rate))
    asyncio.run(synth(text, rate))
    to_wav()
    print('已写入 %s，时长 %.2f 秒' % (WAV, duration(WAV)))
    print('--- 正文 ---')
    print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())