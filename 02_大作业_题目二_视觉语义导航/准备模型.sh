#!/usr/bin/env bash
set -euo pipefail  # 任一步骤失败或使用未定义变量就终止，管道也检查失败
cd "$(dirname "$0")"  # 切换到脚本所在项目目录
if [[ ! -f models/qwen.gguf ]]; then  # 本机缺少语言模型文件时才下载
    url='https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf'  # 指定 Qwen 量化模型的下载地址
    tmp=$(mktemp models/qwen.part.XXXXXX)  # 先创建临时文件，避免留下不完整的正式模型
    trap 'rm -f "$tmp"' EXIT  # 脚本退出时清理未用完的临时文件
    curl -fL --retry 3 --connect-timeout 20 "$url" -o "$tmp"  # 允许重试三次，将模型下载到临时文件
    expected=$(awk '$2=="models/qwen.gguf" {print $1}' models/SHA256SUMS)  # 从清单中查找该权重应有的摘要
    echo "$expected  $tmp" | sha256sum -c -  # 比较 SHA-256 摘要，检测文件损坏
    mv "$tmp" models/qwen.gguf  # 校验通过后才改成正式模型文件名
fi  # 结束前面的条件分支
sha256sum -c models/SHA256SUMS  # 核验清单中的模型文件
