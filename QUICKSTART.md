# クイックスタートガイド

このガイドでは、最短でシステムを起動し、virtualモードで動作確認するための手順を説明します。

## 前提条件

- Raspberry Pi OS 64bit Desktop または Ubuntu 22.04
- ROS 2 Humble がインストール済み（未インストールの場合は `./dependencies.sh` を実行）

## 5分でスタート（virtualモード）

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

### 3. システム起動

**ターミナル1**: メインシステム

```bash
source install/setup.bash
ros2 launch upper_body_bringup bringup.launch.py
```

これで以下が起動します：
- robot_state_publisher（URDFモデル）
- joint_state_relay（トピックリレー）
- ak_can_bridge（CAN送信ノード）
- RViz2（可視化）

**ターミナル2**: GUI起動

```bash
source install/setup.bash
ros2 run rqt_gui rqt_gui
```

rqt_gui が起動したら：
1. メニューから `Plugins` → `Robot Tools` → `AK Humanoid Control` を選択
2. UIが表示されます

### 4. 初期設定（重要）

GUI起動後、最初に設定を行います：

#### 4-1. デフォルト設定の確認

デフォルトでは4つの関節が表示されますが、すべて **無効** 状態です。

#### 4-2. 1つの関節を設定してテスト

例として `left_shoulder_yaw` を設定します：

1. **enabled** にチェックを入れる
2. **設定パネル**を開く（「設定」をクリック）
3. 以下を入力：
   - **Joint Name**: `left_shoulder_yaw`（そのまま）
   - **CAN IF**: `virtual`（ドロップダウンから選択）
   - **Drive ID**: `unset` を選択して `1` に変更
   - **Direction**: `+1`（デフォルト）
4. **Status** が緑色の「OK」になることを確認

#### 4-3. 保存と適用

1. **「設定を保存」** ボタンをクリック（YAMLに保存）
2. **「適用（ブリッジへ反映）」** ボタンをクリック
3. ターミナル1（ブリッジ）に以下のようなログが出ることを確認：
   ```
   [INFO] [ak_can_bridge]: Config reloaded: 1 valid, 3 invalid. ...
   [INFO] [ak_can_bridge]: Joint "左肩Yaw" (left_shoulder_yaw): OK [virtual, ID=1]
   ```

#### 4-4. 動作確認

1. `left_shoulder_yaw` のスライダーを動かす
2. RViz2でロボットモデルが動くことを確認
3. ターミナル1でDEBUGログを見る（virtualモードの場合）：
   ```bash
   # ログレベルをDEBUGに変更して再起動
   ros2 run ak_can_bridge ak_can_bridge_node --ros-args --log-level debug
   ```
   以下のようなログが出ます：
   ```
   [DEBUG] [ak_can_bridge]: [virtual] CAN TX: ID=0x00000401, data=..., drive_id=1, pos=45.00deg
   ```

## 実機で動かす（CAN使用）

### 1. CANインターフェース起動

```bash
# can1 を 1Mbps で起動
sudo ./scripts/setup_can.sh can1

# 確認
ip link show can1
```

### 2. 設定を実機用に変更

1. GUIで `left_shoulder_yaw` の設定パネルを開く
2. **CAN IF** を `virtual` から `can1` に変更
3. **Drive ID** を実機のIDに設定（例: 1）
4. **「設定を保存」**→**「適用」**

### 3. 動作確認

```bash
# CANトラフィックをモニタ
candump can1
```

スライダーを動かすと、CANフレームが流れることを確認できます：
```
can1  00000401  [4] 00 06 DD D0
```

## 全関節を設定する

残りの関節（left_shoulder_roll、left_shoulder_pitch、left_elbow_pitch）も同様に設定します：

1. 各関節の **enabled** にチェック
2. 設定パネルで **CAN IF**（virtual or can1）と **Drive ID**（2, 3, 4など）を設定
3. **「設定を保存」**→**「適用」**
4. すべての関節が緑色の「OK」になることを確認

## 停止と再開

- **全体停止**: 赤色の「全体停止」ボタンをクリック
  - CAN送信が完全に停止します（送信自体が停止）
  - ターミナル1に `CAN transmission DISABLED (STOP)` と表示されます
- **再開**: 青色の「再開」ボタンをクリック
  - CAN送信が再開されます

## キャリブレーション

1. ロボットを基準姿勢にする（例: 腕を下げた状態）
2. 該当する関節の「現在を0°に設定」ボタンをクリック
3. オフセットが更新され、表示が0°になります
4. **「設定を保存」**→**「適用」** で永続化

## トラブルシューティング

### rqtでプラグインが見つからない

```bash
# プラグインを強制的に再発見
rqt --force-discover
```

### 「適用」ボタンが反応しない

- ブリッジが起動しているか確認：
  ```bash
  ros2 node list | grep ak_can_bridge
  ```
- サービスが利用可能か確認：
  ```bash
  ros2 service list | grep reload_config
  ```

### Status が赤色のまま

以下を確認：
- **Joint Name** が入力されているか
- **CAN IF** が選択されているか（空欄でないか）
- **Drive ID** が `unset` でないか（0以上の値を設定）

### CANインターフェースエラー

```bash
# 状態確認
ip link show

# can1 が表示されない場合、手動起動
sudo ip link set can1 type can bitrate 1000000
sudo ip link set can1 up
```

### RViz2でモデルが表示されない

```bash
# joint_states トピックが配信されているか確認
ros2 topic echo /joint_states

# TFが配信されているか確認
ros2 run tf2_tools view_frames
```

## Docker運用

```bash
# X11転送を許可
xhost +local:docker

# コンテナ起動とビルド
docker-compose -f docker/docker-compose.yml run --rm ros2_humanoid
./scripts/build.sh
source install/setup.bash

# システム起動
ros2 launch upper_body_bringup bringup.launch.py

# 別ターミナルでGUI起動
docker exec -it ros2_humanoid bash
source install/setup.bash
ros2 run rqt_gui rqt_gui
```

## 次のステップ

- [README.md](README.md): システムの詳細説明
- [docs/SETUP_RASPBERRY_PI.md](docs/SETUP_RASPBERRY_PI.md): Raspberry Pi固有のセットアップ
- [docs/API.md](docs/API.md): APIリファレンス

## よくある詰まりポイント

1. **rqtでプラグインが出ない**: `rqt --force-discover`
2. **Drive ID が 0 になる**: UIで `unset` を選択してから正しいIDを入力
3. **適用しても動かない**: 「設定を保存」→「適用」の順番を守る
4. **Status が赤いまま**: joint_name、CAN IF、Drive ID をすべて設定
5. **CANが開けない**: `sudo ./scripts/setup_can.sh can1` でインターフェースを起動

## ヘルプ

```bash
# CANテスト
./scripts/test_can.sh can1

# ROS 2トピックのモニタリング
./scripts/monitor_topics.sh

# サービス一覧
ros2 service list

# ノード一覧
ros2 node list
```
