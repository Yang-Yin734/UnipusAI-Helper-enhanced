#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""复用 UnipusAI_Helper 的解析 + 作答逻辑，重做当前页面上的题。

不启动 GUI，只 attach 到已经开着的 Edge（9222），所以可以和 cdp.py 配合：
  python cdp.py nav "<内容页URL>"
  python redo_task.py --url "<内容页URL>"
"""
import argparse
import sys
import time

from selenium import webdriver
from selenium.webdriver.edge.options import Options

import UnipusAI_Helper as U


def attach():
    opts = Options()
    opts.add_experimental_option('debuggerAddress', '127.0.0.1:9222')
    return webdriver.Edge(options=opts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='')
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--wait', type=float, default=8.0)
    # 浏览器已经停在目标页时用 --no-nav：再 get() 一次会整页重载，
    # hash 路由有时会退回该节的第一题，等于做错题。
    ap.add_argument('--no-nav', action='store_true',
                    help='不导航，直接在当前页作答')
    args = ap.parse_args()

    drv = attach()
    if args.url and not args.no_nav:
        try:
            drv.get(args.url)
        except Exception as exc:
            print('导航失败: %s: %s' % (type(exc).__name__, str(exc)[:90]))
            print('  浏览器会话可能已失效，先重启 Edge 再重试')
            return 2
        time.sleep(args.wait)

    cfg = U.Config.from_json(args.config)
    solver = U.AISolver(drv, cfg)
    try:
        print('开始作答:', drv.current_url)
    except Exception:
        pass
    n = solver.solve_current_page()
    print('本页作答 %s 题' % n)
    return 0


if __name__ == '__main__':
    sys.exit(main())