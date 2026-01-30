#!/usr/bin/env python3
"""
Humanoid UI - rqt plugin for controlling humanoid robot joints
"""

import os
import yaml
import math
from typing import Dict, Any

from python_qt_binding.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSlider, QDoubleSpinBox,
    QPushButton, QGroupBox, QCheckBox, QLineEdit, QSpinBox, QComboBox,
    QFileDialog, QMessageBox, QScrollArea, QFrame, QInputDialog
)
from python_qt_binding.QtCore import Qt, Signal, Slot

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_srvs.srv import Trigger, SetBool

from rqt_gui_py.plugin import Plugin


class JointWidget(QWidget):
    """単一関節の操作ウィジェット"""

    value_changed = Signal(str, float)  # joint_name, value_rad
    config_changed = Signal()  # 設定変更通知

    def __init__(self, joint_key: str, config: Dict[str, Any], parent=None):
        super().__init__(parent)

        self.joint_key = joint_key
        self.config = config
        self.updating = False

        self.init_ui()
        self.update_from_config()

    def init_ui(self):
        """UIを初期化"""
        layout = QVBoxLayout()

        # ヘッダー（表示名編集可、有効/無効）
        header_layout = QHBoxLayout()

        self.enabled_cb = QCheckBox()
        self.enabled_cb.setChecked(self.config.get('enabled', False))
        self.enabled_cb.stateChanged.connect(self.on_config_changed)
        header_layout.addWidget(self.enabled_cb)

        # 表示名を編集可能に
        header_layout.addWidget(QLabel("表示名:"))
        self.display_name_edit = QLineEdit(self.config.get('display_name', self.joint_key))
        self.display_name_edit.setMaximumWidth(150)
        self.display_name_edit.textChanged.connect(self.on_config_changed)
        header_layout.addWidget(self.display_name_edit)

        header_layout.addStretch()

        # キャリブレーションボタン
        self.calib_btn = QPushButton("現在を0°に設定")
        self.calib_btn.clicked.connect(self.on_calibrate)
        header_layout.addWidget(self.calib_btn)

        layout.addLayout(header_layout)

        # 角度操作（スライダー + SpinBox）
        control_layout = QHBoxLayout()

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setMinimum(-180)
        self.slider.setMaximum(180)
        self.slider.setValue(0)
        self.slider.valueChanged.connect(self.on_slider_changed)
        control_layout.addWidget(self.slider, 3)

        self.spinbox = QDoubleSpinBox()
        self.spinbox.setMinimum(-180.0)
        self.spinbox.setMaximum(180.0)
        self.spinbox.setValue(0.0)
        self.spinbox.setSuffix(" °")
        self.spinbox.valueChanged.connect(self.on_spinbox_changed)
        control_layout.addWidget(self.spinbox, 1)

        layout.addLayout(control_layout)

        # 設定パネル（折りたたみ可能）
        self.config_group = QGroupBox("設定")
        self.config_group.setCheckable(True)
        self.config_group.setChecked(False)
        config_layout = QVBoxLayout()

        # Joint Name
        jn_layout = QHBoxLayout()
        jn_layout.addWidget(QLabel("Joint Name:"))
        self.joint_name_edit = QLineEdit(self.config.get('joint_name', ''))
        self.joint_name_edit.textChanged.connect(self.on_config_changed)
        jn_layout.addWidget(self.joint_name_edit)
        config_layout.addLayout(jn_layout)

        # CAN Interface
        can_layout = QHBoxLayout()
        can_layout.addWidget(QLabel("CAN IF:"))
        self.can_if_combo = QComboBox()
        self.can_if_combo.addItems(['', 'can0', 'can1', 'virtual'])
        self.can_if_combo.setEditable(True)  # カスタム入力可能
        self.can_if_combo.setCurrentText(self.config.get('can_interface', ''))
        self.can_if_combo.currentTextChanged.connect(self.on_config_changed)
        can_layout.addWidget(self.can_if_combo)
        config_layout.addLayout(can_layout)

        # Drive ID（unset可能に）
        did_layout = QHBoxLayout()
        did_layout.addWidget(QLabel("Drive ID:"))
        self.drive_id_spin = QSpinBox()
        self.drive_id_spin.setMinimum(-1)  # -1 = unset
        self.drive_id_spin.setMaximum(255)
        self.drive_id_spin.setSpecialValueText("unset")  # -1のとき表示
        drive_id = self.config.get('drive_id', None)
        if drive_id is not None:
            self.drive_id_spin.setValue(drive_id)
        else:
            self.drive_id_spin.setValue(-1)
        self.drive_id_spin.valueChanged.connect(self.on_config_changed)
        did_layout.addWidget(self.drive_id_spin)
        config_layout.addLayout(did_layout)

        # Direction（正しい選択肢）
        dir_layout = QHBoxLayout()
        dir_layout.addWidget(QLabel("Direction:"))
        self.direction_combo = QComboBox()
        self.direction_combo.addItems(['+1', '-1'])
        direction = self.config.get('direction', 1)
        self.direction_combo.setCurrentText('+1' if direction > 0 else '-1')
        self.direction_combo.currentTextChanged.connect(self.on_config_changed)
        dir_layout.addWidget(self.direction_combo)
        config_layout.addLayout(dir_layout)

        # Scale
        scale_layout = QHBoxLayout()
        scale_layout.addWidget(QLabel("Scale:"))
        self.scale_spin = QDoubleSpinBox()
        self.scale_spin.setMinimum(0.01)
        self.scale_spin.setMaximum(100.0)
        self.scale_spin.setValue(self.config.get('scale', 1.0))
        self.scale_spin.valueChanged.connect(self.on_config_changed)
        scale_layout.addWidget(self.scale_spin)
        config_layout.addLayout(scale_layout)

        # Offset
        offset_layout = QHBoxLayout()
        offset_layout.addWidget(QLabel("Offset (deg):"))
        self.offset_spin = QDoubleSpinBox()
        self.offset_spin.setMinimum(-360.0)
        self.offset_spin.setMaximum(360.0)
        self.offset_spin.setValue(self.config.get('offset_deg', 0.0))
        self.offset_spin.valueChanged.connect(self.on_config_changed)
        offset_layout.addWidget(self.offset_spin)
        config_layout.addLayout(offset_layout)

        # Motor limits
        minmax_layout = QHBoxLayout()
        minmax_layout.addWidget(QLabel("Motor Min:"))
        self.motor_min_spin = QDoubleSpinBox()
        self.motor_min_spin.setMinimum(-360.0)
        self.motor_min_spin.setMaximum(360.0)
        self.motor_min_spin.setValue(self.config.get('motor_min_deg', -180.0))
        minmax_layout.addWidget(self.motor_min_spin)

        minmax_layout.addWidget(QLabel("Max:"))
        self.motor_max_spin = QDoubleSpinBox()
        self.motor_max_spin.setMinimum(-360.0)
        self.motor_max_spin.setMaximum(360.0)
        self.motor_max_spin.setValue(self.config.get('motor_max_deg', 180.0))
        minmax_layout.addWidget(self.motor_max_spin)
        config_layout.addLayout(minmax_layout)

        self.config_group.setLayout(config_layout)
        layout.addWidget(self.config_group)

        # ステータス表示
        self.status_label = QLabel("Status: OK")
        layout.addWidget(self.status_label)

        # 区切り線
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        layout.addWidget(line)

        self.setLayout(layout)
        self.update_status()

    def update_from_config(self):
        """設定から値を更新"""
        self.updating = True

        self.enabled_cb.setChecked(self.config.get('enabled', False))
        self.display_name_edit.setText(self.config.get('display_name', self.joint_key))
        self.joint_name_edit.setText(self.config.get('joint_name', ''))
        self.can_if_combo.setCurrentText(self.config.get('can_interface', ''))

        drive_id = self.config.get('drive_id', None)
        if drive_id is not None:
            self.drive_id_spin.setValue(drive_id)
        else:
            self.drive_id_spin.setValue(-1)

        direction = self.config.get('direction', 1)
        self.direction_combo.setCurrentText('+1' if direction > 0 else '-1')

        self.scale_spin.setValue(self.config.get('scale', 1.0))
        self.offset_spin.setValue(self.config.get('offset_deg', 0.0))
        self.motor_min_spin.setValue(self.config.get('motor_min_deg', -180.0))
        self.motor_max_spin.setValue(self.config.get('motor_max_deg', 180.0))

        self.updating = False
        self.update_status()

    def get_config(self) -> Dict[str, Any]:
        """現在の設定を取得"""
        drive_id_val = self.drive_id_spin.value()
        config = {
            'enabled': self.enabled_cb.isChecked(),
            'display_name': self.display_name_edit.text(),
            'joint_name': self.joint_name_edit.text(),
            'can_interface': self.can_if_combo.currentText(),
            'drive_id': drive_id_val if drive_id_val >= 0 else None,
            'direction': 1 if self.direction_combo.currentText() == '+1' else -1,
            'scale': self.scale_spin.value(),
            'offset_deg': self.offset_spin.value(),
            'motor_min_deg': self.motor_min_spin.value(),
            'motor_max_deg': self.motor_max_spin.value(),
        }
        return config

    def is_valid(self) -> bool:
        """設定が有効かチェック"""
        if not self.enabled_cb.isChecked():
            return False
        if not self.joint_name_edit.text():
            return False
        if self.can_if_combo.currentText() == '':
            return False
        if self.drive_id_spin.value() < 0:
            return False
        return True

    def update_status(self):
        """ステータス表示を更新"""
        if not self.enabled_cb.isChecked():
            self.status_label.setText("Status: 無効")
            self.status_label.setStyleSheet("color: gray;")
        elif not self.is_valid():
            self.status_label.setText("Status: 設定不備（実機送信されません）")
            self.status_label.setStyleSheet("color: red; font-weight: bold;")
        else:
            self.status_label.setText("Status: OK")
            self.status_label.setStyleSheet("color: green;")

    def on_config_changed(self):
        """設定変更通知"""
        if not self.updating:
            self.update_status()
            self.config_changed.emit()

    def on_slider_changed(self, value):
        """スライダー変更"""
        if self.updating:
            return
        self.updating = True
        self.spinbox.setValue(float(value))
        self.updating = False
        self.emit_value()

    def on_spinbox_changed(self, value):
        """SpinBox変更"""
        if self.updating:
            return
        self.updating = True
        self.slider.setValue(int(value))
        self.updating = False
        self.emit_value()

    def emit_value(self):
        """値変更を通知"""
        if not self.enabled_cb.isChecked():
            return

        joint_name = self.joint_name_edit.text()
        if not joint_name:
            return

        # 度からラジアンに変換
        deg = self.spinbox.value()
        rad = math.radians(deg)

        self.value_changed.emit(joint_name, rad)

    def on_calibrate(self):
        """キャリブレーション：現在の角度を0°として設定"""
        current_deg = self.spinbox.value()

        direction = 1 if self.direction_combo.currentText() == '+1' else -1
        scale = self.scale_spin.value()
        offset = self.offset_spin.value()

        motor_deg = direction * scale * current_deg + offset
        new_offset = motor_deg

        self.offset_spin.setValue(new_offset)

        # スライダーとSpinBoxを0にリセット
        self.updating = True
        self.slider.setValue(0)
        self.spinbox.setValue(0.0)
        self.updating = False

        self.emit_value()
        self.config_changed.emit()

    def get_current_angle_rad(self) -> float:
        """現在の角度をradで取得"""
        return math.radians(self.spinbox.value())


class HumanoidUI(Plugin):
    """rqt plugin for humanoid robot control"""

    def __init__(self, context):
        super(HumanoidUI, self).__init__(context)
        self.setObjectName('HumanoidUI')

        # ROS 2 node
        self._node = context.node

        # Publisher
        self._joint_pub = self._node.create_publisher(
            JointState,
            '/joint_targets',
            10
        )

        # Service clients
        self._reload_config_client = self._node.create_client(
            Trigger,
            '/ak_can_bridge/reload_config'
        )

        self._enable_all_client = self._node.create_client(
            SetBool,
            '/ak_can_bridge/enable_all'
        )

        # Config
        self.config_file = ''
        self.joint_configs = {}
        self.joint_widgets = {}

        # 内部状態（周期publish用）
        self.current_joint_targets = {}

        # UI
        self._widget = QWidget()
        self._main_layout = QVBoxLayout()

        self.init_ui()

        if context.serial_number() > 1:
            self._widget.setWindowTitle(
                self._widget.windowTitle() + (' (%d)' % context.serial_number())
            )

        context.add_widget(self._widget)

        # デフォルト設定を読み込み
        self.load_default_config()

        # 周期publishタイマー（30Hz）
        self.publish_timer = self._node.create_timer(1.0/30.0, self.periodic_publish)

    def init_ui(self):
        """UIを初期化"""
        # トップコントロール
        top_layout = QHBoxLayout()

        # ファイル操作
        load_btn = QPushButton("設定を読み込み")
        load_btn.clicked.connect(self.on_load_config)
        top_layout.addWidget(load_btn)

        save_btn = QPushButton("設定を保存")
        save_btn.clicked.connect(self.on_save_config)
        top_layout.addWidget(save_btn)

        # 適用ボタン（重要）
        self.apply_btn = QPushButton("適用（ブリッジへ反映）")
        self.apply_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.apply_btn.clicked.connect(self.on_apply_config)
        top_layout.addWidget(self.apply_btn)

        top_layout.addStretch()

        # STOP/再開ボタン
        self.stop_btn = QPushButton("全体停止")
        self.stop_btn.setStyleSheet("background-color: red; color: white; font-weight: bold;")
        self.stop_btn.clicked.connect(self.on_stop_all)
        top_layout.addWidget(self.stop_btn)

        self.resume_btn = QPushButton("再開")
        self.resume_btn.setStyleSheet("background-color: blue; color: white; font-weight: bold;")
        self.resume_btn.clicked.connect(self.on_resume_all)
        top_layout.addWidget(self.resume_btn)

        self._main_layout.addLayout(top_layout)

        # グローバル設定
        global_group = QGroupBox("グローバル設定")
        global_layout = QHBoxLayout()

        global_layout.addWidget(QLabel("Endianness:"))
        self.endianness_combo = QComboBox()
        self.endianness_combo.addItems(['big', 'little'])
        global_layout.addWidget(self.endianness_combo)

        global_layout.addWidget(QLabel("Send Rate (Hz):"))
        self.send_rate_spin = QDoubleSpinBox()
        self.send_rate_spin.setMinimum(1.0)
        self.send_rate_spin.setMaximum(1000.0)
        self.send_rate_spin.setValue(100.0)
        global_layout.addWidget(self.send_rate_spin)

        global_layout.addStretch()

        # 関節追加ボタン
        add_joint_btn = QPushButton("関節を追加")
        add_joint_btn.clicked.connect(self.on_add_joint)
        global_layout.addWidget(add_joint_btn)

        global_group.setLayout(global_layout)
        self._main_layout.addWidget(global_group)

        # 関節ウィジェット用のスクロールエリア
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_widget = QWidget()
        self.joints_layout = QVBoxLayout()
        scroll_widget.setLayout(self.joints_layout)
        scroll_area.setWidget(scroll_widget)

        self._main_layout.addWidget(scroll_area)

        self._widget.setLayout(self._main_layout)

    def load_default_config(self):
        """デフォルト設定を読み込み"""
        try:
            from ament_index_python.packages import get_package_share_directory
            pkg_dir = get_package_share_directory('upper_body_config')
            default_config = os.path.join(pkg_dir, 'config', 'mapping.yaml')

            if os.path.exists(default_config):
                self.load_config_file(default_config)
            else:
                self._node.get_logger().warn(f'Default config not found: {default_config}')
        except Exception as e:
            self._node.get_logger().error(f'Failed to load default config: {e}')

    def load_config_file(self, filepath: str):
        """設定ファイルを読み込み"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)

            self.config_file = filepath

            # グローバル設定
            global_config = config.get('global', {})
            self.endianness_combo.setCurrentText(global_config.get('endianness', 'big'))
            self.send_rate_spin.setValue(global_config.get('send_rate', 100.0))

            # 関節設定を更新
            joints = config.get('joints', {})
            self.joint_configs.clear()
            for joint_key, joint_config in joints.items():
                self.joint_configs[joint_key] = joint_config

            # UIを再構築
            self.rebuild_joint_widgets()

            self._node.get_logger().info(f'Loaded config from {filepath}')

        except Exception as e:
            self._node.get_logger().error(f'Failed to load config: {e}')
            QMessageBox.critical(self._widget, "エラー", f"設定の読み込みに失敗しました:\n{e}")

    def rebuild_joint_widgets(self):
        """関節ウィジェットを再構築"""
        # 既存のウィジェットを削除
        for widget in self.joint_widgets.values():
            widget.deleteLater()
        self.joint_widgets.clear()

        # レイアウトをクリア
        while self.joints_layout.count():
            item = self.joints_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # 新しいウィジェットを作成
        for joint_key, joint_config in self.joint_configs.items():
            widget = JointWidget(joint_key, joint_config, self._widget)
            widget.value_changed.connect(self.on_joint_value_changed)
            widget.config_changed.connect(self.on_any_config_changed)
            self.joints_layout.addWidget(widget)
            self.joint_widgets[joint_key] = widget

        self.joints_layout.addStretch()

    def on_load_config(self):
        """設定読み込みボタン"""
        filepath, _ = QFileDialog.getOpenFileName(
            self._widget,
            "設定ファイルを選択",
            "",
            "YAML Files (*.yaml *.yml)"
        )

        if filepath:
            self.load_config_file(filepath)

    def on_save_config(self):
        """設定保存ボタン"""
        if not self.config_file:
            # 初回保存
            self.on_save_as_config()
            return

        self.save_config_file(self.config_file)

    def on_save_as_config(self):
        """名前を付けて保存"""
        filepath, _ = QFileDialog.getSaveFileName(
            self._widget,
            "設定ファイルを保存",
            self.config_file if self.config_file else "mapping.yaml",
            "YAML Files (*.yaml *.yml)"
        )

        if filepath:
            self.save_config_file(filepath)

    def save_config_file(self, filepath: str):
        """設定ファイルを保存"""
        try:
            # 現在の設定を取得
            config = {
                'global': {
                    'endianness': self.endianness_combo.currentText(),
                    'send_rate': self.send_rate_spin.value(),
                    'enable_all': True,
                },
                'joints': {}
            }

            for joint_key, widget in self.joint_widgets.items():
                config['joints'][joint_key] = widget.get_config()

            # YAML保存
            with open(filepath, 'w', encoding='utf-8') as f:
                yaml.dump(config, f, default_flow_style=False, allow_unicode=True)

            self.config_file = filepath
            self._node.get_logger().info(f'Saved config to {filepath}')
            QMessageBox.information(self._widget, "成功", f"設定を保存しました:\n{filepath}")

        except Exception as e:
            self._node.get_logger().error(f'Failed to save config: {e}')
            QMessageBox.critical(self._widget, "エラー", f"設定の保存に失敗しました:\n{e}")

    def on_apply_config(self):
        """適用ボタン：保存→ブリッジに反映"""
        # まず保存
        if not self.config_file:
            QMessageBox.warning(self._widget, "警告", "先に設定を保存してください")
            return

        self.save_config_file(self.config_file)

        # ブリッジに再読み込み指示
        if not self._reload_config_client.service_is_ready():
            QMessageBox.warning(self._widget, "警告", "ブリッジが起動していません")
            return

        request = Trigger.Request()
        future = self._reload_config_client.call_async(request)
        future.add_done_callback(self.reload_config_response_callback)

        self._node.get_logger().info('Applying config to bridge...')

    def reload_config_response_callback(self, future):
        """reload_config応答コールバック"""
        try:
            response = future.result()
            if response.success:
                self._node.get_logger().info(f'Config applied: {response.message}')
                QMessageBox.information(self._widget, "成功", f"設定を適用しました:\n{response.message}")
            else:
                self._node.get_logger().error(f'Config apply failed: {response.message}')
                QMessageBox.critical(self._widget, "エラー", f"設定の適用に失敗しました:\n{response.message}")
        except Exception as e:
            self._node.get_logger().error(f'Service call failed: {e}')
            QMessageBox.critical(self._widget, "エラー", f"サービス呼び出しに失敗しました:\n{e}")

    def on_stop_all(self):
        """全体停止：送信を停止"""
        if not self._enable_all_client.service_is_ready():
            self._node.get_logger().warn('Bridge not ready')
            return

        request = SetBool.Request()
        request.data = False
        future = self._enable_all_client.call_async(request)

        self._node.get_logger().warn('STOP requested')

    def on_resume_all(self):
        """再開：送信を再開"""
        if not self._enable_all_client.service_is_ready():
            self._node.get_logger().warn('Bridge not ready')
            return

        request = SetBool.Request()
        request.data = True
        future = self._enable_all_client.call_async(request)

        self._node.get_logger().info('RESUME requested')

    def on_add_joint(self):
        """関節を追加"""
        joint_key, ok = QInputDialog.getText(
            self._widget,
            "関節を追加",
            "関節のキー（例: right_shoulder_yaw）:"
        )

        if ok and joint_key:
            if joint_key in self.joint_configs:
                QMessageBox.warning(self._widget, "警告", f"関節 '{joint_key}' は既に存在します")
                return

            # デフォルト設定で追加
            new_config = {
                'enabled': False,
                'display_name': joint_key,
                'joint_name': joint_key,
                'can_interface': '',
                'drive_id': None,
                'direction': 1,
                'scale': 1.0,
                'offset_deg': 0.0,
                'motor_min_deg': -180.0,
                'motor_max_deg': 180.0,
            }

            self.joint_configs[joint_key] = new_config

            # ウィジェットを追加
            widget = JointWidget(joint_key, new_config, self._widget)
            widget.value_changed.connect(self.on_joint_value_changed)
            widget.config_changed.connect(self.on_any_config_changed)

            # 最後のstretchの前に挿入
            insert_pos = self.joints_layout.count() - 1
            self.joints_layout.insertWidget(insert_pos, widget)
            self.joint_widgets[joint_key] = widget

            self._node.get_logger().info(f'Added joint: {joint_key}')

    def on_joint_value_changed(self, joint_name: str, value_rad: float):
        """関節値変更時の処理（内部dictに保存）"""
        self.current_joint_targets[joint_name] = value_rad

    def on_any_config_changed(self):
        """設定変更通知（今は何もしない）"""
        pass

    def periodic_publish(self):
        """周期的に全関節の目標値をpublish"""
        if not self.current_joint_targets:
            return

        msg = JointState()
        msg.header.stamp = self._node.get_clock().now().to_msg()
        msg.name = []
        msg.position = []

        for joint_name, value_rad in self.current_joint_targets.items():
            msg.name.append(joint_name)
            msg.position.append(value_rad)

        if msg.name:
            self._joint_pub.publish(msg)

    def shutdown_plugin(self):
        """プラグイン終了時の処理"""
        if hasattr(self, 'publish_timer'):
            self.publish_timer.cancel()

    def save_settings(self, plugin_settings, instance_settings):
        """設定の保存"""
        pass

    def restore_settings(self, plugin_settings, instance_settings):
        """設定の復元"""
        pass
