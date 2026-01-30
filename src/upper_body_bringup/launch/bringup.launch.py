#!/usr/bin/env python3
"""
Launch file for upper body humanoid robot system
"""

import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro


def launch_setup(context, *args, **kwargs):
    """Launch setup function"""
    # パッケージディレクトリ
    description_pkg = get_package_share_directory('upper_body_description')
    config_pkg = get_package_share_directory('upper_body_config')
    bringup_pkg = get_package_share_directory('upper_body_bringup')

    # Launch引数を取得
    use_sim_time = LaunchConfiguration('use_sim_time').perform(context)
    config_file_arg = LaunchConfiguration('config_file').perform(context)

    # URDFファイルのパス
    urdf_file = os.path.join(description_pkg, 'urdf', 'upper_body.urdf.xacro')

    # 設定ファイルのパス（引数があればそれを使う）
    if config_file_arg:
        config_file = config_file_arg
    else:
        config_file = os.path.join(config_pkg, 'config', 'mapping.yaml')

    # RViz設定ファイルのパス
    rviz_config = os.path.join(bringup_pkg, 'rviz', 'upper_body.rviz')

    # URDFをxacro処理（Python API使用）
    robot_description = xacro.process_file(urdf_file).toxml()

    # robot_state_publisherの起動
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{
            'use_sim_time': use_sim_time == 'true',
            'robot_description': robot_description,
        }]
    )

    # joint_state_relay（/joint_targets -> /joint_states）
    joint_state_relay = Node(
        package='ak_can_bridge',
        executable='joint_state_relay',
        name='joint_state_relay',
        output='screen',
    )

    # ak_can_bridge
    ak_can_bridge = Node(
        package='ak_can_bridge',
        executable='ak_can_bridge_node',
        name='ak_can_bridge',
        output='screen',
        parameters=[{
            'config_file': config_file,
            'send_rate': 100.0,
            'endianness': 'big',
        }]
    )

    # RViz2
    rviz2 = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        arguments=['-d', rviz_config],
        output='screen',
    )

    return [
        robot_state_publisher,
        joint_state_relay,
        ak_can_bridge,
        rviz2,
    ]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='false',
            description='Use simulation time'
        ),
        DeclareLaunchArgument(
            'config_file',
            default_value='',
            description='Path to mapping.yaml config file (default: upper_body_config/config/mapping.yaml)'
        ),
        OpaqueFunction(function=launch_setup),
    ])
