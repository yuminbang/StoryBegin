#!/bin/bash

# 获取当前时间作为默认提交信息
TIMESTAMP=$(date "+%Y-%m-%d %H:%M:%S")
COMMIT_MSG="Sync update: $TIMESTAMP"

# 如果用户提供了参数，则使用用户提供的参数作为提交信息
if [ ! -z "$1" ]; then
    COMMIT_MSG="$1"
fi

echo "============================================"
echo "开始同步代码到 Gitee..."
echo "提交信息: $COMMIT_MSG"
echo "============================================"

# 添加所有变更
echo "1. 添加文件变更..."
git add .

# 提交变更
echo "2. 提交本地变更..."
git commit -m "$COMMIT_MSG"

# 推送到远程仓库
echo "3. 推送到远程 Gitee 仓库..."
current_branch=$(git symbolic-ref --short HEAD)
git push origin $current_branch

if [ $? -eq 0 ]; then
    echo "============================================"
    echo "✅ 代码同步成功！"
    echo "============================================"
else
    echo "============================================"
    echo "❌ 代码同步失败，请检查网络或冲突。"
    echo "============================================"
fi
