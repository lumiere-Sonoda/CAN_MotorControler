# Raspberry Pi セットアップガイド

## ハードウェア構成

- Raspberry Pi 4 Model B (4GB以上推奨)
- MicroSD カード (32GB以上推奨)
- MCP2515 + SN65HVD230 CAN HAT (2ch)
- CubeMars AK45-36 モータ（Servo Mode）

## Raspberry Pi OS のインストール

1. **Raspberry Pi Imager** を使用して Raspberry Pi OS (64-bit) Desktop をインストール
2. SSH有効化、Wi-Fi設定などを事前に設定
3. 起動後、システムを最新化：

```bash
sudo apt update
sudo apt upgrade -y
```

## CAN HAT の設定

### 1. SPI の有効化と CAN ドライバの設定

`/boot/config.txt` を編集：

```bash
sudo nano /boot/config.txt
```

以下を追加（MCP2515の設定）：

```
# SPI有効化
dtparam=spi=on

# MCP2515 CAN0 (CS0, interrupt GPIO25)
dtoverlay=mcp2515-can0,oscillator=16000000,interrupt=25

# MCP2515 CAN1 (CS1, interrupt GPIO24)
dtoverlay=mcp2515-can1,oscillator=16000000,interrupt=24
```

**注意**: 使用するCANハットによって `oscillator` や `interrupt` の値が異なる場合があります。
ハットのドキュメントを確認してください。

### 2. 再起動

```bash
sudo reboot
```

### 3. CANインターフェースの確認

再起動後、以下のコマンドでCAN インターフェースが認識されているか確認：

```bash
ip link show

# can0 と can1 が表示されればOK
```

カーネルモジュールの確認：

```bash
lsmod | grep mcp251x
# mcp251x が表示されればOK
```

### 4. CAN インターフェースの起動

```bash
# can0 を 1Mbps で起動
sudo ip link set can0 type can bitrate 1000000
sudo ip link set can0 up

# can1 を 1Mbps で起動
sudo ip link set can1 type can bitrate 1000000
sudo ip link set can1 up

# 状態確認
ip -details link show can0
ip -details link show can1
```

または、本リポジトリのスクリプトを使用：

```bash
sudo ./scripts/setup_can.sh both
```

### 5. CAN 通信テスト

```bash
# ターミナル1: can0 をモニタ
candump can0

# ターミナル2: can0 にテストメッセージ送信
cansend can0 123#DEADBEEF

# ターミナル1にメッセージが表示されればOK
```

## ROS 2 Humble のインストール

### 1. ROS 2 リポジトリの追加

```bash
# locale設定
sudo apt update && sudo apt install locales
sudo locale-gen en_US en_US.UTF-8
sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
export LANG=en_US.UTF-8

# ソースリストの設定
sudo apt install software-properties-common
sudo add-apt-repository universe

sudo apt update && sudo apt install curl -y
sudo curl -sSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key -o /usr/share/keyrings/ros-archive-keyring.gpg

echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(. /etc/os-release && echo $UBUNTU_CODENAME) main" | sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null
```

### 2. ROS 2 Humble Desktop のインストール

```bash
sudo apt update
sudo apt upgrade

# ROS 2 Humble Desktop をインストール
sudo apt install ros-humble-desktop -y

# 開発ツールをインストール
sudo apt install ros-dev-tools -y
```

### 3. 環境設定

```bash
# .bashrc に追加
echo "source /opt/ros/humble/setup.bash" >> ~/.bashrc
source ~/.bashrc
```

### 4. rosdep の初期化

```bash
sudo rosdep init
rosdep update
```

## プロジェクトのセットアップ

### 1. 依存パッケージのインストール

```bash
sudo apt install -y \
    python3-pip \
    python3-colcon-common-extensions \
    can-utils \
    ros-humble-robot-state-publisher \
    ros-humble-joint-state-publisher \
    ros-humble-xacro \
    ros-humble-rviz2 \
    ros-humble-rqt* \
    python3-pyqt5

pip3 install python-can pyyaml
```

### 2. プロジェクトのクローン/コピー

```bash
cd ~
# Gitリポジトリからクローン、またはファイルをコピー
```

### 3. ビルド

```bash
cd ~/CAN_MotorControler
./scripts/build.sh
source install/setup.bash
```

## モータ設定

### Drive ID の設定

各AKモータには固有のDrive IDを設定する必要があります。
AKモータの設定ツール（CubeMars提供）を使用してDrive IDを設定してください。

推奨設定：
- 左肩Yaw: ID=1
- 左肩Roll: ID=2
- 左肩Pitch: ID=3
- 左肘Pitch: ID=4

### モータモードの設定

AKモータを **Servo Mode (Position Mode)** に設定してください。

## 起動テスト

### 1. CAN インターフェースの起動

```bash
sudo ./scripts/setup_can.sh both
```

### 2. ROS 2 システムの起動

```bash
source install/setup.bash
ros2 launch upper_body_bringup bringup.launch.py
```

### 3. GUI の起動（別ターミナル）

```bash
source install/setup.bash
ros2 run rqt_gui rqt_gui
```

rqt_gui で `Plugins` → `Robot Tools` → `AK Humanoid Control` を選択

### 4. モータ設定と動作確認

1. GUI で各関節の設定を行う（CAN IF, Drive ID等）
2. 設定を保存
3. スライダーを動かしてモータが動作することを確認

## 自動起動設定（オプション）

起動時に自動的にCANインターフェースを起動する場合：

### systemd サービスの作成

`/etc/systemd/system/can-setup.service` を作成：

```ini
[Unit]
Description=CAN Interface Setup
After=network.target

[Service]
Type=oneshot
ExecStart=/home/pi/CAN_MotorControler/scripts/setup_can.sh both
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
```

有効化：

```bash
sudo systemctl enable can-setup.service
sudo systemctl start can-setup.service
```

## トラブルシューティング

### CANインターフェースが起動しない

- `/boot/config.txt` の設定を再確認
- カーネルログを確認: `dmesg | grep mcp251x`
- SPIが有効か確認: `lsmod | grep spi`

### モータが動かない

- CAN通信を確認: `candump can0` または `candump can1`
- Drive IDが正しいか確認
- モータの電源が入っているか確認
- CANバスのターミネーション抵抗を確認

### RViz2の動作が重い

Raspberry Pi 4 でも RViz2 は重い場合があります。
別のPCから RViz2 を起動することも可能です：

```bash
# Raspberry Pi 側
export ROS_DOMAIN_ID=0

# 別PC側（同じネットワーク）
export ROS_DOMAIN_ID=0
ros2 run rviz2 rviz2
```
