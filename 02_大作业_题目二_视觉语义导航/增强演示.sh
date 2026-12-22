#!/usr/bin/env bash
set -e  # 关键命令失败时中止脚本
cd "$(dirname "$0")"  # 切换到脚本所在项目目录
export NAV_TABLES=1  # 让场景生成器使用桌面版展板
if [ "${1:-}" = --voice ]; then  # 仅指定语音模式时才调用识别程序
  text=$(python3 src/voice.py "${2:-}") || exit 1  # 从文件或默认麦克风取文字，失败则不启动车辆
  echo "语音结果 $text"  # 显示本次识别文本
  if [[ "$text" != *桌* && "$text" != *水瓶* ]]; then  # 既不含桌也不含水瓶时转回普通场景
    unset NAV_TABLES  # 清除增强版场景标志
    exec bash 启动演示.sh "$text"  # 在基准场景中执行这条语音指令
  fi  # 结束前面的条件分支
  set -- "$text"  # 将语音文本改为后续脚本的输入参数
fi  # 结束前面的条件分支
if [[ $# == 0 ]]; then set -- "去有水瓶的桌子旁"; fi  # 没有提供指令时默认寻找放着水瓶的桌子
exec bash 启动演示.sh --plus "$@"  # 交给统一启动器，打开增强版并保留全部参数
