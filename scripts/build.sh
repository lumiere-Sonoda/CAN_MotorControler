#!/bin/bash
# Build script for ROS 2 workspace

cd "$(dirname "$0")/.."

echo "Building ROS 2 workspace..."

# rosdep install
rosdep install --from-paths src --ignore-src -r -y

# colcon build
colcon build --symlink-install

echo "Build complete!"
echo "Source the workspace: source install/setup.bash"
