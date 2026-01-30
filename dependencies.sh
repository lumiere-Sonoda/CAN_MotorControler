#!/bin/bash
# Install all dependencies for Upper Body Humanoid Robot Control System

set -e

echo "=== Installing Dependencies ==="

# Update package list
echo "Updating package list..."
sudo apt update

# ROS 2 Humble packages
echo "Installing ROS 2 packages..."
sudo apt install -y \
    ros-humble-desktop \
    ros-humble-robot-state-publisher \
    ros-humble-joint-state-publisher \
    ros-humble-xacro \
    ros-humble-rviz2 \
    ros-humble-rqt \
    ros-humble-rqt-gui \
    ros-humble-rqt-gui-py

# Development tools
echo "Installing development tools..."
sudo apt install -y \
    python3-pip \
    python3-colcon-common-extensions \
    python3-rosdep \
    python3-vcstool \
    git

# CAN tools
echo "Installing CAN tools..."
sudo apt install -y \
    can-utils

# Qt5
echo "Installing Qt5..."
sudo apt install -y \
    python3-pyqt5 \
    python3-pyqt5.qtsvg

# Python packages
echo "Installing Python packages..."
pip3 install --upgrade pip
pip3 install -r requirements.txt

# Initialize rosdep (if not already initialized)
echo "Initializing rosdep..."
if [ ! -d /etc/ros/rosdep ]; then
    sudo rosdep init
fi
rosdep update

echo ""
echo "=== Dependencies installed successfully! ==="
echo ""
echo "Next steps:"
echo "  1. Build the workspace: ./scripts/build.sh"
echo "  2. Source the workspace: source install/setup.bash"
echo "  3. Setup CAN: sudo ./scripts/setup_can.sh both"
echo "  4. Launch the system: ros2 launch upper_body_bringup bringup.launch.py"
