# API リファレンス

## トピック

### パブリッシュ

#### `/joint_targets` (sensor_msgs/JointState)

GUI から発行される関節目標位置。

**フィールド**:
- `header.stamp`: タイムスタンプ
- `name`: 関節名のリスト（例: `["left_shoulder_yaw"]`）
- `position`: 目標位置（ラジアン）のリスト

**例**:
```yaml
header:
  stamp:
    sec: 1234567890
    nanosec: 0
  frame_id: ''
name:
  - left_shoulder_yaw
  - left_shoulder_roll
position:
  - 0.7854  # 45度
  - -0.5236  # -30度
velocity: []
effort: []
```

#### `/joint_states` (sensor_msgs/JointState)

`/joint_targets` からリレーされた関節状態。`robot_state_publisher` が購読して TF を発行。

#### `/diagnostics` (diagnostic_msgs/DiagnosticArray)

`ak_can_bridge` からの診断情報（将来実装予定）。

### サブスクライブ

#### `ak_can_bridge`: `/joint_targets`

関節目標位置を受け取り、CAN経由でモータに送信。

## ノード

### `ak_can_bridge_node`

**パッケージ**: `ak_can_bridge`

**機能**:
- `/joint_targets` を購読
- 角度変換（display → motor）
- CANフレームを生成・送信（100Hz）

**パラメータ**:
- `config_file` (string): 設定ファイルのパス
- `send_rate` (double): 送信周期 [Hz]、デフォルト: 100.0
- `endianness` (string): エンディアン ("big" or "little")、デフォルト: "big"

**起動例**:
```bash
ros2 run ak_can_bridge ak_can_bridge_node \
  --ros-args \
  -p config_file:=/path/to/mapping.yaml \
  -p send_rate:=100.0 \
  -p endianness:=big
```

### `joint_state_relay`

**パッケージ**: `ak_can_bridge`

**機能**:
- `/joint_targets` を `/joint_states` にリレー
- `robot_state_publisher` にフィード

**起動例**:
```bash
ros2 run ak_can_bridge joint_state_relay
```

### `robot_state_publisher`

**パッケージ**: `robot_state_publisher` (ROS 2標準)

**機能**:
- URDFを読み込み
- `/joint_states` を購読して TF を発行

### `rviz2`

**パッケージ**: `rviz2` (ROS 2標準)

**機能**:
- ロボットモデルの可視化
- TF、Grid、その他のビジュアル要素を表示

## rqt プラグイン

### `AK Humanoid Control`

**パッケージ**: `ak_humanoid_ui`

**機能**:
- 関節操作（スライダー + 数値入力）
- 関節設定の編集
- キャリブレーション
- YAML設定の保存/読み込み

**起動方法**:
```bash
ros2 run rqt_gui rqt_gui
# メニューから Plugins → Robot Tools → AK Humanoid Control を選択
```

または、コマンドラインから直接起動：
```bash
rqt --standalone ak_humanoid_ui.humanoid_ui.HumanoidUI
```

## 設定ファイル形式

### mapping.yaml

```yaml
global:
  endianness: "big"        # "big" or "little"
  send_rate: 100.0         # Hz
  enable_all: true         # true or false

joints:
  <joint_key>:              # 任意のキー（例: left_shoulder_yaw）
    enabled: true           # true or false
    display_name: "表示名"   # UI上の表示名
    joint_name: "joint_name"  # URDFのjoint名
    can_interface: "can0"   # "can0", "can1", "virtual" など
    drive_id: 1             # 0-255
    direction: 1            # +1 or -1
    scale: 1.0              # float
    offset_deg: 0.0         # float（度）
    motor_min_deg: -180.0   # float（度）
    motor_max_deg: 180.0    # float（度）
```

## CANプロトコル

### CAN ID（Extended ID, 29-bit）

```
CAN_ID = (command << 8) | drive_id
```

- `command`: コマンド種別
  - Position Mode: `4`
- `drive_id`: モータのDrive ID（0-255）

**例**: Drive ID=5 の Position Mode
```
CAN_ID = (4 << 8) | 5 = 0x405
```

### データフレーム（4バイト）

```
data[0:3] = int32(pos_deg * 10000)
```

- `pos_deg`: 目標位置（度）
- エンディアンは設定に従う（デフォルト: big-endian）

**例**: 45.0度を送信（big-endian）
```
pos_value = int(45.0 * 10000) = 450000 = 0x0006DDD0
data = [0x00, 0x06, 0xDD, 0xD0]
```

### 角度変換

```python
# 1. GUI入力（度）→ ラジアン
target_rad = deg_to_rad(display_deg)

# 2. ラジアン → モータ角度（度）
display_deg = rad_to_deg(target_rad)
motor_deg = direction * scale * display_deg + offset_deg

# 3. クリッピング
motor_deg = clamp(motor_deg, motor_min_deg, motor_max_deg)

# 4. CAN送信値
pos_value = int(motor_deg * 10000)
```

## Python API（拡張用）

### JointConfig クラス

```python
class JointConfig:
    def __init__(self, config_dict: Dict[str, Any])
    def is_valid(self) -> bool
    def get_validation_errors(self) -> list
```

### AKCANBridge クラス

```python
class AKCANBridge(Node):
    def load_config(self, config_file: str)
    def validate_and_report_config(self)
    def joint_state_callback(self, msg: JointState)
    def send_can_commands(self)
    def send_position_command(self, can_interface: str, drive_id: int, pos_deg: float)
```

## 拡張例

### 新しい関節を追加

1. **URDF編集**: `upper_body.urdf.xacro` に新しいジョイントを追加
2. **設定編集**: `mapping.yaml` に新しい関節の設定を追加
3. **リビルド**: `colcon build --symlink-install`
4. **GUI設定**: rqtプラグインで新しい関節の設定を行う

### カスタムコマンドの実装

`ak_can_bridge_node.py` の `send_position_command` を拡張：

```python
def send_custom_command(self, can_interface: str, drive_id: int, custom_data: bytes):
    bus = self.can_buses.get(can_interface)
    if not bus:
        return

    cmd = 5  # カスタムコマンド
    can_id = (cmd << 8) | drive_id

    msg = can.Message(
        arbitration_id=can_id,
        is_extended_id=True,
        data=custom_data
    )

    bus.send(msg)
```
