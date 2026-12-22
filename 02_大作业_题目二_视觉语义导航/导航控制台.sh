#!/bin/bash
cd "$(dirname "$0")" || exit 1  # 从桌面打开也能找到项目
exec python3 src/console_nav.py  # 使用系统图形库
