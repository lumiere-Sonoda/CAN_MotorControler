#!/usr/bin/env python3
"""
Joint State Relay Node

/joint_targets (JointState) を /joint_states にリレーして
robot_state_publisher に表示させる簡易ノード
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState


class JointStateRelay(Node):
    """Joint State Relay Node"""

    def __init__(self):
        super().__init__('joint_state_relay')

        # Subscriber
        self.target_sub = self.create_subscription(
            JointState,
            '/joint_targets',
            self.target_callback,
            10
        )

        # Publisher
        self.state_pub = self.create_publisher(
            JointState,
            '/joint_states',
            10
        )

        # 最新のJointState
        self.latest_state = JointState()

        # 定期的にパブリッシュ（10Hz）
        self.timer = self.create_timer(0.1, self.publish_state)

        self.get_logger().info('Joint State Relay started')

    def target_callback(self, msg: JointState):
        """目標値を受け取り、最新状態を更新"""
        # 既存の関節状態を保持しつつ、新しい値で更新
        for i, name in enumerate(msg.name):
            if i < len(msg.position):
                # 既存の状態に関節があれば更新、なければ追加
                if name in self.latest_state.name:
                    idx = self.latest_state.name.index(name)
                    self.latest_state.position[idx] = msg.position[i]
                else:
                    self.latest_state.name.append(name)
                    self.latest_state.position.append(msg.position[i])

    def publish_state(self):
        """現在の状態をパブリッシュ"""
        if self.latest_state.name:
            self.latest_state.header.stamp = self.get_clock().now().to_msg()
            self.state_pub.publish(self.latest_state)


def main(args=None):
    rclpy.init(args=args)
    node = JointStateRelay()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
