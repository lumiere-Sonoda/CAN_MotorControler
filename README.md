# Upper Body Humanoid Robot Control System

ROS 2 (Humble) + Python で開発された人型ロボット用の操作ソフトウェアです。
GUIから関節を操作し、RViz2で可視化しながら、実機モータ（CubeMars AK45-36 Servo）にCANで位置指令を送信します。

## 特徴

- **直感的なGUI操作**: rqt pluginで各関節をスライダー + 数値入力で操作
- **即時反映**: UIで設定→適用で、ブリッジに再起動なしで即反映
- **安全設計**: 未設定の関節は絶対に送信しない（joint_name、CAN IF、Drive ID が揃うまで送信されず、UI上で赤表示）
- **送信停止**: STOPボタンで送信を完全停止（0度送信ではなく、送信自体を停止）
- **RViz2可視化**: 簡易ロボットモデルをリアルタイム表示
- **柔軟な設定**: 関節ごとに CAN IF、Drive ID、方向、スケール、オフセット等を詳細設定
- **キャリブレーション**: 現在の姿勢を0°として登録
- **YAML管理**: 設定をYAMLで保存/読み込み
- **Docker対応**: Raspberry Pi OS / Ubuntu で動作
- **開発用virtual CAN**: Mac等でも開発テスト可能

## システム構成

```
┌─────────────────────┐
│  ak_humanoid_ui     │ ← GUIで関節操作・設定編集
│  (rqt plugin)       │    「適用」で即時反映
└──────────┬──────────┘
           │ /joint_targets (30Hz)
           │ reload_config サービス
           │ enable_all サービス
           │
           ├──────────────────────────────┐
           │                              │
           v                              v
┌──────────────────┐          ┌──────────────────────┐
│ joint_state_relay│          │  ak_can_bridge       │
│                  │          │                      │
└────────┬─────────┘          │ ・設定検証           │
         │                    │ ・JointState受信     │
         │ /joint_states      │ ・角度変換           │
         v                    │ ・CAN送信 (100Hz)    │
┌──────────────────────┐      │ ・diagnostics送信    │
│ robot_state_publisher│      └──────────┬───────────┘
│ + RViz2              │                 │ CAN frames
│                      │                 │ (Extended ID)
│ ・URDFモデル表示     │                 v
└──────────────────────┘          ┌──────────────┐
                                  │  SocketCAN   │
                                  │  (can0/can1) │
                                  └──────┬───────┘
                                         │
                                         v
                                  ┌──────────────┐
                                  │ AK Motor     │
                                  │ (Servo Mode) │
                                  └──────────────┘
```

## ハードウェア要件

- **コンピュータ**: Raspberry Pi 4 推奨（Raspberry Pi OS 64bit Desktop）
- **CANインターフェース**: MCP2515 + SN65HVD230 (2ch: can0/can1)
- **モータ**: CubeMars AK45-36 (Servo Mode)
- **通信**: CAN 2.0B Extended ID, 1Mbps

## クイックスタート

### 1. 依存関係インストール

```bash
cd /path/to/CAN_MotorControler
./dependencies.sh
```

### 2. ビルド

```bash
./scripts/build.sh
source install/setup.bash
```

### 3. CAN設定（実機の場合）

```bash
sudo ./scripts/setup_can.sh both
```

### 4. システム起動

**ターミナル1**: メインシステム

```bash
source install/setup.bash
ros2 launch upper_body_bringup bringup.launch.py
```

**ターミナル2**: GUI

```bash
source install/setup.bash
ros2 run rqt_gui rqt_gui
```

rqt_gui で `Plugins` → `Robot Tools` → `AK Humanoid Control` を選択

### 5. 初期設定（重要）

GUIが開いたら：

1. **デフォルト設定が読み込まれます**（すべて無効状態）
2. **各関節の設定を編集**（設定パネルを開く）：
   - ☑ enabled にチェック
   - Joint Name: URDFのジョイント名（例: `left_shoulder_yaw`）
   - CAN IF: `virtual`（開発用）または `can0`/`can1`（実機用）
   - Drive ID: `unset` を選択して、モータのID（例: 1, 2, 3, 4）を入力
   - Direction: `+1` or `-1` （モータの回転方向）
3. **「設定を保存」** ボタンで保存
4. **「適用（ブリッジへ反映）」** ボタンでブリッジに設定を反映
5. **Status が緑色の "OK" になることを確認**
6. スライダーまたは数値入力で関節を動かす

**重要**: 設定が不完全な関節は実機送信されません。Status が赤色の場合、設定を完了してから「適用」してください。

## 設定の適用フロー

```
UI で編集 → 「保存」 → 「適用」 → ブリッジが設定を再読み込み → 実機に反映
```

- **未設定は送信されない**: `joint_name` が空、`CAN IF` が空、`Drive ID` が unset の場合、実機送信されません
- **ブリッジ再起動不要**: 「適用」ボタンで設定が即座に反映されます

## 停止と再開

- **全体停止**: 赤色の「全体停止」ボタン → CAN送信を完全停止（0度送信ではなく送信自体を停止）
- **再開**: 青色の「再開」ボタン → CAN送信を再開

## キャリブレーション

1. ロボットを基準姿勢（例: 腕を下げた状態）にする
2. 該当する関節の「現在を0°に設定」ボタンをクリック
3. オフセットが更新され、表示が0°になります
4. 「設定を保存」→「適用」で永続化

## 関節の追加

1. 「関節を追加」ボタンをクリック
2. 関節キー（例: `right_shoulder_yaw`）を入力
3. 設定パネルで詳細を編集
4. 「設定を保存」→「適用」

## Docker運用

```bash
# X11転送を許可
xhost +local:docker

# コンテナ起動
docker-compose -f docker/docker-compose.yml run --rm ros2_humanoid

# コンテナ内でビルド
./scripts/build.sh
source install/setup.bash

# システム起動
ros2 launch upper_body_bringup bringup.launch.py

# 別ターミナルでコンテナに入る
docker exec -it ros2_humanoid bash
source install/setup.bash
ros2 run rqt_gui rqt_gui
```

## トラブルシューティング

### rqtでプラグインが見つからない

```bash
# プラグインを強制的に再発見
rqt --force-discover

# または環境を再source
source install/setup.bash
rqt
```

### 「適用」しても反映されない

- ブリッジが起動しているか確認:
  ```bash
  ros2 node list | grep ak_can_bridge
  ```
- サービスが利用可能か確認:
  ```bash
  ros2 service list | grep ak_can_bridge
  ```

### CANインターフェースが見つからない

```bash
# 状態確認
ip link show

# 手動起動
sudo ip link set can1 type can bitrate 1000000
sudo ip link set can1 up
```

### virtualモードでテスト

設定ファイルで `can_interface: virtual` に設定すると、python-can の virtual bus を使って開発できます。

## 設定ファイル形式

### mapping.yaml

```yaml
global:
  endianness: "big"        # "big" or "little"
  send_rate: 100.0         # Hz
  enable_all: true         # true or false

joints:
  left_shoulder_yaw:
    enabled: true           # 有効/無効
    display_name: "左肩Yaw"  # UI表示名
    joint_name: "left_shoulder_yaw"  # URDFのjoint名
    can_interface: "can1"   # "can0", "can1", "virtual"
    drive_id: 1             # 0-255 (未設定の場合は null)
    direction: 1            # +1 or -1
    scale: 1.0              # スケール
    offset_deg: 0.0         # オフセット（deg）
    motor_min_deg: -180.0   # モータ最小角度
    motor_max_deg: 180.0    # モータ最大角度
```

## CANプロトコル

### CAN ID（Extended ID, 29-bit）

```
CAN_ID = (command << 8) | drive_id
```

- Position Mode: command = 4
- 例: Drive ID=5 → CAN_ID = 0x405

### データフレーム（4バイト）

```
data[0:3] = int32(pos_deg * 10000)
```

- エンディアン: デフォルト big-endian（設定で変更可）
- 例: 45.0° → 450000 → 0x0006DDD0

### 角度変換

```
display_deg = GUI上の角度（-180 ~ 180°）
motor_deg = direction * scale * display_deg + offset_deg
motor_deg = clamp(motor_deg, motor_min_deg, motor_max_deg)
pos_value = int(motor_deg * 10000)
```

## よくある詰まりポイント

1. **rqtでプラグインが出ない**: `rqt --force-discover` を実行
2. **X11エラー（Docker）**: `xhost +local:docker` を実行
3. **can1未起動**: `sudo ./scripts/setup_can.sh can1` を実行
4. **権限エラー**: `sudo` でCANコマンドを実行
5. **Drive ID が 0 になる**: UIで `unset` を選択してから正しいIDを入力
6. **適用しても動かない**: 「設定を保存」→「適用」の順番を守る

## ディレクトリ構成

```
.
├── README.md
├── QUICKSTART.md
├── docker/
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── ros_entrypoint.sh
├── scripts/
│   ├── build.sh
│   ├── setup_can.sh
│   ├── test_can.sh
│   └── monitor_topics.sh
└── src/
    ├── upper_body_description/   # URDFモデル
    ├── upper_body_config/        # 設定ファイル
    ├── ak_can_bridge/            # CANブリッジノード
    ├── ak_humanoid_ui/           # rqt GUIプラグイン
    └── upper_body_bringup/       # Launchファイル
```

## ライセンス

Apache-2.0

## 参考資料

- [ROS 2 Humble Documentation](https://docs.ros.org/en/humble/)
- [python-can Documentation](https://python-can.readthedocs.io/)
- [CubeMars AK Motor Documentation](https://www.cubemars.com/)
