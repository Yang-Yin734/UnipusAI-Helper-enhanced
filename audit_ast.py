"""用 AST 精确审计：会「卡死 / 静默失败」的写法。

检查项：
  1. subprocess.run/call/check_output 缺 timeout=      → 子进程卡住 = 脚本卡住
  2. 裸 input()（不在 safe_input 包装里）               → 非交互运行时永久挂起
  3. while True 里没有 break/return/raise/sys.exit      → 死循环
  4. 裸 except:                                        → 吞掉 Ctrl+C，看不出原因
  5. driver.get() 不在 try 里                          → 会话失效直接中断整批

用法：python audit_ast.py        退出码：有 HIGH 级问题返回 1。
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKIP = ('audit_ast.py', 'diagnose_oral.py', 'verify_oral_fix.py', '_log_timeline.py')
SKIP_PREFIX = ('test_',)

SUB_CALLS = ('run', 'call', 'check_output', 'check_call')
INPUT_WRAPPERS = ('safe_input', '_safe_input', 'ask', 'ask_group', '_ask_text')


def files():
    for name in sorted(os.listdir(HERE)):
        if not name.endswith('.py'):
            continue
        if name in SKIP or any(name.startswith(p) for p in SKIP_PREFIX):
            continue
        yield name, os.path.join(HERE, name)


def has_kw(call, kw):
    return any(k.arg == kw for k in call.keywords)


def loop_has_exit(node):
    for sub in ast.walk(node):
        if isinstance(sub, (ast.Break, ast.Return, ast.Raise)):
            return True
        if isinstance(sub, ast.Call):
            name = getattr(sub.func, 'attr', None) or getattr(sub.func, 'id', None)
            if name in ('exit', '_exit', 'quit'):
                return True
    return False


class Walker(ast.NodeVisitor):
    def __init__(self, src):
        self.src = src
        self.func = []           # 函数名栈
        self.try_depth = 0
        self.hits = {'subprocess': [], 'input': [], 'loop': [],
                     'bare_except': [], 'nav': []}

    # --- 上下文 ---------------------------------------------------
    def visit_FunctionDef(self, node):
        self.func.append(node.name)
        self.generic_visit(node)
        self.func.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Try(self, node):
        self.try_depth += 1
        self.generic_visit(node)
        self.try_depth -= 1

    def visit_ExceptHandler(self, node):
        if node.type is None:
            self.hits['bare_except'].append(node.lineno)
        self.generic_visit(node)

    # --- 具体规则 -------------------------------------------------
    def visit_Call(self, node):
        f = node.func
        name = getattr(f, 'attr', None) or getattr(f, 'id', None)
        if isinstance(f, ast.Attribute) and getattr(f.value, 'id', '') == 'subprocess':
            if name in SUB_CALLS and not has_kw(node, 'timeout'):
                self.hits['subprocess'].append(node.lineno)
        if name in ('get',) and isinstance(f, ast.Attribute):
            obj = getattr(f.value, 'id', '') or getattr(getattr(f.value, 'attr', ''), '', '')
            if obj in ('driver', 'drv', 'browser') and self.try_depth == 0:
                self.hits['nav'].append(node.lineno)
        if name == 'input' and not isinstance(f, ast.Attribute):
            if not any(w in self.func for w in INPUT_WRAPPERS):
                self.hits['input'].append(node.lineno)
        self.generic_visit(node)

    def visit_While(self, node):
        if isinstance(node.test, ast.Constant) and node.test.value is True:
            if not loop_has_exit(node):
                self.hits['loop'].append(node.lineno)
        self.generic_visit(node)


LEVEL = {'subprocess': 'HIGH', 'input': 'HIGH', 'bare_except': 'HIGH',
         'loop': 'MED', 'nav': 'MED'}


def main():
    total_high = 0
    rows = []
    for name, path in files():
        src = open(path, encoding='utf-8').read()
        w = Walker(src)
        w.visit(ast.parse(src, filename=path))
        if any(w.hits.values()):
            rows.append((name, w.hits))
    if not rows:
        print('AST 审计：全部通过（没有卡死/静默失败风险点）')
        return 0
    for name, hits in rows:
        print(name)
        for key in ('subprocess', 'input', 'bare_except', 'loop', 'nav'):
            if not hits[key]:
                continue
            lvl = LEVEL[key]
            if lvl == 'HIGH':
                total_high += len(hits[key])
            print('   [%s] %-12s %s' % (lvl, key, hits[key]))
    print('-' * 60)
    print('HIGH 级合计 %d 处' % total_high)
    return 1 if total_high else 0


if __name__ == '__main__':
    sys.exit(main())
