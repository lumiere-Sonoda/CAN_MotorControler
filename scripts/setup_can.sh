#!/bin/bash
# CAN interface setup script for MCP2515 on Raspberry Pi

# Usage: sudo ./setup_can.sh [can0|can1|both]

INTERFACE=${1:-both}
BITRATE=1000000

setup_can() {
    local iface=$1
    echo "Setting up ${iface} at ${BITRATE} bps..."

    # インターフェースをダウン
    sudo ip link set ${iface} down 2>/dev/null || true

    # ビットレート設定
    sudo ip link set ${iface} type can bitrate ${BITRATE}

    # インターフェースをアップ
    sudo ip link set ${iface} up

    # 状態確認
    ip -details link show ${iface}
}

case ${INTERFACE} in
    can0)
        setup_can can0
        ;;
    can1)
        setup_can can1
        ;;
    both)
        setup_can can0
        setup_can can1
        ;;
    *)
        echo "Usage: $0 [can0|can1|both]"
        exit 1
        ;;
esac

echo "CAN setup complete!"
echo "To monitor CAN traffic: candump ${INTERFACE}"
