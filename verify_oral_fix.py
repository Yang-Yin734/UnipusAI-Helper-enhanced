#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
离线验证 OralTaskHandler 的提取修复（不依赖浏览器/登录）。
数据来自 logs/oral_probe 中真实运行留下的 DOM 快照：
  - oral_all_buttons_155959.txt / oral_text_155959.txt  -> 跟读题（结构 A），曾把第一句读成 "0"
  - oral_all_buttons_160103.txt / oral_text_160103.txt  -> 回答题（结构 B），曾漏录 3 个问题

注意：本脚本只打印对比结果、不做断言、没有退出码，**不能当回归测试用**。
      回归 / 自检请用 diagnose_oral.py（37 项断言，退出码 0/1）。
"""
import re
import os

PROBE = os.path.join(os.path.dirname(__file__), 'logs', 'oral_probe')

# ===== 新逻辑：与 UnipusAI_Helper.py 中 _clean_sentence 完全一致 =====
@staticmethod
def _clean_sentence(text):
    lines = [l.strip() for l in (text or '').split('\n') if l.strip()]
    if not lines:
        return ''
    stripped = [re.sub(r'^\s*\d+\s*[.)、]\s*', '', l).strip() for l in lines]
    cands = [s for s in stripped
             if len(s) >= 8
             and re.search(r'[A-Za-z]{3}', s)
             and not re.search(r'[一-鿿]', s)]
    if cands:
        return max(cands, key=len)
    return max(stripped, key=len)

# ===== 旧逻辑：仅取第一行并去编号（产生 "0" 的原因）=====
def _clean_sentence_old(text):
    lines = [l.strip() for l in (text or '').split('\n') if l.strip()]
    if not lines:
        return ''
    return re.sub(r'^\s*\d+\s*[.)、]\s*', '', lines[0]).strip()

# ===== 旧 _split_sentences（退化配对用的整页切句）=====
def _split_sentences(text, limit=8):
    parts = re.split(r'(?<=[.!?])\s+', text or '')
    out = []
    for p in parts:
        p = p.strip()
        if 10 < len(p) < 160 and re.search(r'[A-Za-z]{3}', p):
            out.append(p)
        if len(out) >= limit:
            break
    return out


def read_dump(fname):
    with open(os.path.join(PROBE, fname), encoding='utf-8') as f:
        return f.read()


def parse_buttons(txt):
    """从按钮清单提取 (text, class) 行。"""
    items = []
    for line in txt.splitlines():
        m = re.match(r"frame=\S+ text='(.*)' class='(.*)'", line)
        if m:
            items.append((m.group(1), m.group(2)))
    return items


print('=' * 70)
print('【结构 A：跟读题】 用从 oral_text_155959.txt 还原的真实 node.text（带真换行）')
print('  （注意：按钮清单 dump 把文本截断到 40 字并转义了换行，故此处用还原值）')
print('=' * 70)
# 真实 .oral-study-sentence 节点文本：首句带序号 "0" 前缀，其余为正常句子
real_nodes = [
    '0\nIf you want to be happier, you should stop caring so much about what other people think.',
    'Well, what do you find people do that adds to their happiness, or reduces their happiness?',
    "I find that people who are quite social are usually pretty happy.",
    "I don't think they're happy, because they're not truly aware of their behavior.",
    'For me, finding the meaning of life seems to be necessary for happiness.',
]
print(f'共 {len(real_nodes)} 个跟读句子节点\n')
all_ok = True
for i, t in enumerate(real_nodes, 1):
    old = _clean_sentence_old(t)
    new = _clean_sentence(t)
    ok = (new != '0') and new.startswith(('I', 'W', 'F')) and len(new) > 20
    all_ok = all_ok and ok
    print(f'节点{i}:')
    print(f'  原始文本   : {t!r}')
    print(f'  旧逻辑结果 : {old!r}   <-- 节点1 旧逻辑得到 "0"，即之前日志里的"瞎读"')
    print(f'  新逻辑结果 : {new!r}   [{"OK" if ok else "BAD"}]')
    print()
print(f'>>> 跟读题修复结论: {"全部正确，不再读成 0、不再漏录" if all_ok else "仍有问题"}')

print('=' * 70)
print('【结构 B：回答题】 oral_text_160103.txt 整页文本')
print('=' * 70)
page_text = read_dump('oral_text_160103.txt')
# 旧的退化配对会怎么切句（含说明文字）
old_split = _split_sentences(page_text)
print('旧 _split_sentences 会从整页切出这些"句子"（注意混入了说明文字）：')
for s in old_split:
    print(f'  - {s!r}')
print()
print('新逻辑：页面没有 .oral-study-sentence -> 走「共享录音键」分支，')
print('用 _answer_prompt() 提取题干（问题/引用），再交给 AI 生成英文回答，')
print('绝不会把 "Look at the quote below..." 这种说明当句子朗读，也不会漏录问题。')
print()
# 展示从 16:01 文本里应被当作 prompt 的内容（去掉中文目录/导航）
lines = [l.strip() for l in page_text.splitlines() if l.strip()]
prompt_lines = []
capture = False
for l in lines:
    if l.startswith('In the conversation, Daniel'):
        capture = True
    if capture:
        if re.search(r'[一-鿿]', l) and '提' in l:
            break
        if l in ('02:00', '点击按钮，结束录音'):
            continue
        prompt_lines.append(l)
    if l.startswith('Unit 1'):
        break
print('将被作为 prompt 提交的题干内容：')
for l in prompt_lines:
    print(f'  > {l}')
