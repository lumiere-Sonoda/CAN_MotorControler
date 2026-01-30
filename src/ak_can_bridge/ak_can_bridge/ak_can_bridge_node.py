#!/usr/bin/env python3
"""
AK CAN Bridge Node

JointStateトピックを購読し、AKモータへCAN経由で位置指令を送信する
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from std_srvs.srv import Trigger, SetBool
import can
import struct
import math
import yaml
import threading
import time
from typing import Dict, Any, Optional


class JointConfig:
    """単一関節の設定"""
    def __init__(self, config_dict: Dict[str, Any]):
        self.enabled = config_dict.get('enabled', False)
        self.display_name = config_dict.get('display_name', '')
        self.joint_name = config_dict.get('joint_name', '')
        self.can_interface = config_dict.get('can_interface', '')
        self.drive_id = config_dict.get('drive_id', None)
        self.direction = config_dict.get('direction', 1)
        self.scale = config_dict.get('scale', 1.0)
        self.offset_deg = config_dict.get('offset_deg', 0.0)
        self.motor_min_deg = config_dict.get('motor_min_deg', -180.0)
        self.motor_max_deg = config_dict.get('motor_max_deg', 180.0)

    def is_valid(self) -> bool:
        """設定が有効（実機送信可能）かチェック"""
        if not self.enabled:
            return False
        if not self.joint_name or self.joint_name == '':
            return False
        if not self.can_interface or self.can_interface == '':
            return False
        if self.drive_id is None:
            return False
        if self.drive_id < 0 or self.drive_id > 255:
            return False
        return True

    def get_validation_errors(self) -> list:
        """設定の問題をリストで返す"""
        errors = []
        if self.enabled:
            if not self.joint_name or self.joint_name == '':
                errors.append("joint_name が未設定")
            if not self.can_interface or self.can_interface == '':
                errors.append("can_interface が未設定")
            if self.drive_id is None:
                errors.append("drive_id が未設定")
            elif self.drive_id < 0 or self.drive_id > 255:
                errors.append(f"drive_id が範囲外: {self.drive_id}")
        return errors


class AKCANBridge(Node):
    """AK CAN Bridge Node"""

    def __init__(self):
        super().__init__('ak_can_bridge')

        # パラメータ宣言
        self.declare_parameter('config_file', '')
        self.declare_parameter('send_rate', 100.0)
        self.declare_parameter('endianness', 'big')

        # 設定（スレッドセーフにする）
        self.config_lock = threading.Lock()
        self.joint_configs: Dict[str, JointConfig] = {}
        self.can_buses: Dict[str, can.Bus] = {}
        self.can_bus_errors: Dict[str, float] = {}  # エラー時のバックオフ用
        self.endianness = self.get_parameter('endianness').value
        self.enable_all = True
        self.send_rate = self.get_parameter('send_rate').value

        # 最新の目標位置（JointStateから更新）
        self.latest_targets: Dict[str, float] = {}

        # 設定ファイル読み込み
        config_file = self.get_parameter('config_file').value
        if config_file:
            self.load_config(config_file)

        # Subscriber
        self.joint_sub = self.create_subscription(
            JointState,
            '/joint_targets',
            self.joint_state_callback,
            10
        )

        # Publisher (診断情報)
        self.diag_pub = self.create_publisher(
            DiagnosticArray,
            '/diagnostics',
            10
        )

        # Services
        self.reload_config_srv = self.create_service(
            Trigger,
            '/ak_can_bridge/reload_config',
            self.reload_config_callback
        )

        self.enable_all_srv = self.create_service(
            SetBool,
            '/ak_can_bridge/enable_all',
            self.enable_all_callback
        )

        # 送信タイマー
        timer_period = 1.0 / self.send_rate
        self.send_timer = self.create_timer(timer_period, self.send_can_commands)

        # 診断情報タイマー（1Hz）
        self.diag_timer = self.create_timer(1.0, self.publish_diagnostics)

        # 起動時に設定検証
        self.validate_and_report_config()

        self.get_logger().info(f'AK CAN Bridge started (send_rate={self.send_rate}Hz, endianness={self.endianness})')

    def load_config(self, config_file: str):
        """設定ファイルを読み込む"""
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)

            with self.config_lock:
                # グローバル設定
                global_config = config.get('global', {})
                self.endianness = global_config.get('endianness', 'big')
                self.enable_all = global_config.get('enable_all', True)
                new_send_rate = global_config.get('send_rate', 100.0)

                # send_rateが変わったらタイマーを再作成
                if new_send_rate != self.send_rate:
                    self.send_rate = new_send_rate
                    self.recreate_send_timer()

                # 関節設定
                joints = config.get('joints', {})
                self.joint_configs.clear()
                for joint_key, joint_dict in joints.items():
                    self.joint_configs[joint_key] = JointConfig(joint_dict)

            self.get_logger().info(f'Loaded config from {config_file}')

        except Exception as e:
            self.get_logger().error(f'Failed to load config: {e}')
            raise

    def recreate_send_timer(self):
        """送信タイマーを再作成（send_rate変更時）"""
        if hasattr(self, 'send_timer'):
            self.send_timer.cancel()
        timer_period = 1.0 / self.send_rate
        self.send_timer = self.create_timer(timer_period, self.send_can_commands)
        self.get_logger().info(f'Send timer recreated: {self.send_rate}Hz')

    def reload_config_callback(self, request, response):
        """設定再読み込みサービス"""
        try:
            config_file = self.get_parameter('config_file').value
            if not config_file:
                response.success = False
                response.message = 'config_file parameter is not set'
                return response

            # 設定を再読み込み
            self.load_config(config_file)

            # 使用されなくなったCANバスをクローズ
            self.cleanup_unused_can_buses()

            # 検証
            valid_count, invalid_count, error_summary = self.validate_and_report_config_summary()

            response.success = True
            response.message = f'Config reloaded: {valid_count} valid, {invalid_count} invalid. {error_summary}'
            self.get_logger().info(response.message)

        except Exception as e:
            response.success = False
            response.message = f'Failed to reload config: {e}'
            self.get_logger().error(response.message)

        return response

    def enable_all_callback(self, request, response):
        """全体送信ON/OFFサービス"""
        self.enable_all = request.data
        response.success = True
        response.message = f'enable_all set to {self.enable_all}'
        if self.enable_all:
            self.get_logger().info('CAN transmission ENABLED')
        else:
            self.get_logger().warn('CAN transmission DISABLED (STOP)')
        return response

    def cleanup_unused_can_buses(self):
        """使用されていないCANバスをクローズ"""
        with self.config_lock:
            used_interfaces = set()
            for joint_cfg in self.joint_configs.values():
                if joint_cfg.is_valid():
                    used_interfaces.add(joint_cfg.can_interface)

            unused = set(self.can_buses.keys()) - used_interfaces
            for can_if in unused:
                try:
                    self.can_buses[can_if].shutdown()
                    del self.can_buses[can_if]
                    self.get_logger().info(f'Closed unused CAN interface: {can_if}')
                except Exception as e:
                    self.get_logger().error(f'Failed to close CAN interface {can_if}: {e}')

    def validate_and_report_config(self):
        """設定を検証し、問題をログ出力"""
        self.get_logger().info('=== Configuration Validation ===')

        valid_count = 0
        invalid_count = 0

        with self.config_lock:
            for key, joint_cfg in self.joint_configs.items():
                errors = joint_cfg.get_validation_errors()
                if joint_cfg.enabled and errors:
                    invalid_count += 1
                    error_str = ', '.join(errors)
                    self.get_logger().warn(
                        f'Joint "{joint_cfg.display_name}" ({key}): {error_str} → 実機送信されません'
                    )
                elif joint_cfg.is_valid():
                    valid_count += 1
                    self.get_logger().info(
                        f'Joint "{joint_cfg.display_name}" ({key}): OK '
                        f'[{joint_cfg.can_interface}, ID={joint_cfg.drive_id}]'
                    )

        if invalid_count > 0:
            self.get_logger().warn(
                f'{invalid_count} 個の関節に設定不備があります。UIで設定を完了してください。'
            )
        else:
            self.get_logger().info(f'{valid_count} 個の関節が有効です。')

        self.get_logger().info('================================')

    def validate_and_report_config_summary(self):
        """設定を検証してサマリを返す"""
        valid_count = 0
        invalid_count = 0
        error_list = []

        with self.config_lock:
            for key, joint_cfg in self.joint_configs.items():
                errors = joint_cfg.get_validation_errors()
                if joint_cfg.enabled and errors:
                    invalid_count += 1
                    error_list.append(f'{key}: {", ".join(errors)}')
                elif joint_cfg.is_valid():
                    valid_count += 1

        error_summary = '; '.join(error_list[:3])  # 最初の3つまで
        if len(error_list) > 3:
            error_summary += f' (and {len(error_list)-3} more)'

        return valid_count, invalid_count, error_summary

    def joint_state_callback(self, msg: JointState):
        """JointStateトピックのコールバック"""
        for i, name in enumerate(msg.name):
            if i < len(msg.position):
                # radで受け取る
                self.latest_targets[name] = msg.position[i]

    def send_can_commands(self):
        """CANコマンドを送信（タイマーコールバック）"""
        if not self.enable_all:
            return

        with self.config_lock:
            # 有効な関節のみ送信
            for key, joint_cfg in self.joint_configs.items():
                if not joint_cfg.is_valid():
                    continue

                # 最新目標を取得
                joint_name = joint_cfg.joint_name
                if joint_name not in self.latest_targets:
                    continue

                target_rad = self.latest_targets[joint_name]

                # rad → deg 変換
                display_deg = math.degrees(target_rad)

                # motor_deg への変換
                motor_deg = joint_cfg.direction * joint_cfg.scale * display_deg + joint_cfg.offset_deg

                # クリップ
                motor_deg = max(joint_cfg.motor_min_deg, min(joint_cfg.motor_max_deg, motor_deg))

                # CAN送信
                self.send_position_command(
                    joint_cfg.can_interface,
                    joint_cfg.drive_id,
                    motor_deg
                )

    def send_position_command(self, can_interface: str, drive_id: int, pos_deg: float):
        """位置指令をCANで送信"""
        # エラーバックオフチェック
        if can_interface in self.can_bus_errors:
            if time.time() - self.can_bus_errors[can_interface] < 5.0:
                # 最後のエラーから5秒以内は再試行しない
                return

        # CANバスを取得（なければ作成）
        if can_interface not in self.can_buses:
            try:
                # virtualインターフェースの場合
                if can_interface == 'virtual':
                    bus = can.Bus(interface='virtual', channel='test')
                    self.get_logger().info(f'Opened CAN interface: {can_interface} (virtual)')
                else:
                    # socketcanはホスト側でbitrate設定済み前提
                    bus = can.Bus(interface='socketcan', channel=can_interface)
                    self.get_logger().info(f'Opened CAN interface: {can_interface}')

                self.can_buses[can_interface] = bus
                # エラーフラグをクリア
                if can_interface in self.can_bus_errors:
                    del self.can_bus_errors[can_interface]

            except Exception as e:
                self.get_logger().error(f'Failed to open CAN interface {can_interface}: {e}')
                # エラー時刻を記録（バックオフ）
                self.can_bus_errors[can_interface] = time.time()
                return

        bus = self.can_buses[can_interface]

        # Position Mode command = 4
        cmd = 4

        # Extended CAN ID: (cmd << 8) | drive_id
        can_id = (cmd << 8) | drive_id

        # 位置データ: int32(pos_deg * 10000)
        pos_value = int(pos_deg * 10000)

        # エンディアン設定でバイト列を作成
        if self.endianness == 'big':
            data = struct.pack('>i', pos_value)  # big-endian
        else:
            data = struct.pack('<i', pos_value)  # little-endian

        # CANメッセージ送信
        msg = can.Message(
            arbitration_id=can_id,
            is_extended_id=True,
            data=data
        )

        try:
            bus.send(msg)
            # virtualモードの場合はDEBUGログ
            if can_interface == 'virtual':
                self.get_logger().debug(
                    f'[virtual] CAN TX: ID=0x{can_id:08X}, data={data.hex()}, '
                    f'drive_id={drive_id}, pos={pos_deg:.2f}deg'
                )
        except Exception as e:
            self.get_logger().error(f'Failed to send CAN message: {e}')
            self.can_bus_errors[can_interface] = time.time()

    def publish_diagnostics(self):
        """診断情報をパブリッシュ"""
        diag_array = DiagnosticArray()
        diag_array.header.stamp = self.get_clock().now().to_msg()

        with self.config_lock:
            for key, joint_cfg in self.joint_configs.items():
                status = DiagnosticStatus()
                status.name = f'ak_can_bridge: {joint_cfg.display_name}'
                status.hardware_id = key

                if joint_cfg.is_valid():
                    status.level = DiagnosticStatus.OK
                    status.message = 'OK'
                elif joint_cfg.enabled:
                    status.level = DiagnosticStatus.WARN
                    errors = joint_cfg.get_validation_errors()
                    status.message = ', '.join(errors)
                else:
                    status.level = DiagnosticStatus.OK
                    status.message = 'Disabled'

                status.values.append(KeyValue(key='enabled', value=str(joint_cfg.enabled)))
                status.values.append(KeyValue(key='can_interface', value=joint_cfg.can_interface))
                status.values.append(KeyValue(key='drive_id', value=str(joint_cfg.drive_id)))

                diag_array.status.append(status)

        self.diag_pub.publish(diag_array)

    def destroy_node(self):
        """ノード終了時の処理"""
        # CANバスをクローズ
        with self.config_lock:
            for bus in self.can_buses.values():
                try:
                    bus.shutdown()
                except:
                    pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = AKCANBridge()

    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
