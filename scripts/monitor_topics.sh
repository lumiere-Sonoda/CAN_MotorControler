#!/bin/bash
# ROS 2トピックをモニタリングするスクリプト

echo "=== ROS 2 Topic Monitor ==="
echo ""

# ノード一覧
echo "Active nodes:"
ros2 node list
echo ""

# トピック一覧
echo "Active topics:"
ros2 topic list
echo ""

# /joint_targets の購読状態
echo "=== /joint_targets info ==="
ros2 topic info /joint_targets
echo ""

# /joint_states の購読状態
echo "=== /joint_states info ==="
ros2 topic info /joint_states
echo ""

# 1つメッセージを受信してみる
echo "=== Latest /joint_targets (1 message) ==="
timeout 5 ros2 topic echo /joint_targets --once
echo ""

echo "=== Latest /joint_states (1 message) ==="
timeout 5 ros2 topic echo /joint_states --once
echo ""

echo "=== Monitor complete ==="
echo "To continuously monitor a topic:"
echo "  ros2 topic echo /joint_targets"
echo "  ros2 topic echo /joint_states"
