# -*- coding: utf-8 -*-
"""离线验证 redo_quiz_ai.ask_all 的答题质量（不连浏览器、不提交）。

用法: python test_quiz_offline.py
用 6-3 Viewing and understanding-1 的真实转录 + 8 道判断题，检查：
  1. JSON 模式能不能一次拿全 8 个答案（老实现每题单独问、还常返回空正文）
  2. 答案数量对不对（8 个）、是否都是合法字母
"""
import json
import os
import sys

import redo_quiz_ai as R

HERE = os.path.dirname(os.path.abspath(__file__))

STEMS = [
    '1. CRISPR has been used to reverse human aging.',
    '2. About a million dollars has been invested in CRISPR.',
    '3. CRISPR cuts out the unwanted genes and inserts the good stuff.',
    '4. The breaks in the DNA structure could be repaired with the help of CRISPR.',
    "5. Genetic changes are usually inherited by a quarter of an organism's offspring.",
    '6. CRISPR pigs may be raised so that their organs can be used in humans.',
    '7. CRISPR is the key to making bioengineering ethical.',
    '8. Some basic limits to ethical CRISPR research have been set.',
]


def main():
    cfg_path = os.path.join(HERE, 'config.json')
    if not os.path.exists(cfg_path):
        print('没有 config.json，跳过在线验证')
        return 0
    with open(cfg_path, encoding='utf-8') as f:
        cfg = json.load(f)
    tpath = os.path.join(HERE, 'logs', 'quiz_audio.txt')
    if not os.path.exists(tpath):
        print('没有 logs/quiz_audio.txt（先跑一次 redo_quiz_ai.py 生成转录）')
        return 0
    with open(tpath, encoding='utf-8') as f:
        transcript = f.read()

    groups = []
    for i, s in enumerate(STEMS):
        groups.append({'gid': i, 'stem': s,
                       'opts': [{'idx': i * 2, 'letter': 'A', 'text': 'True.'},
                                {'idx': i * 2 + 1, 'letter': 'B', 'text': 'False.'}]})
    answers = R.ask_all(cfg, transcript, groups)
    print('ANSWERS:', json.dumps(answers, sort_keys=True))
    ok = 0
    if len(answers) == len(STEMS):
        ok += 1
        print('PASS 拿到全部 %d 个答案' % len(STEMS))
    else:
        print('FAIL 只拿到 %d/%d 个答案' % (len(answers), len(STEMS)))
    if all(v in 'AB' for v in answers.values()):
        ok += 1
        print('PASS 答案字母合法')
    else:
        print('FAIL 出现非法字母: %s' % answers)
    print('通过 %d/2' % ok)
    return 0 if ok == 2 else 1


if __name__ == '__main__':
    sys.exit(main())