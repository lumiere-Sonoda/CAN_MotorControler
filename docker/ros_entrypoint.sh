#!/bin/bash
set -e

# ROS 2環境をセットアップ
source /opt/ros/${ROS_DISTRO}/setup.bash

# ワークスペースがビルド済みならセットアップ
if [ -f "/workspace/install/setup.bash" ]; then
    source /workspace/install/setup.bash
fi

exec "$@"
