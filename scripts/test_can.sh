#!/bin/bash
# CAN通信テストスクリプト

INTERFACE=${1:-can1}

echo "=== CAN Interface Test for ${INTERFACE} ==="

# インターフェースの状態確認
echo ""
echo "1. Interface status:"
ip -details link show ${INTERFACE}

if [ $? -ne 0 ]; then
    echo "Error: ${INTERFACE} not found!"
    echo "Run: sudo ./setup_can.sh ${INTERFACE}"
    exit 1
fi

# 統計情報をクリア
echo ""
echo "2. Clearing statistics..."
ip -s -s link show ${INTERFACE}

# テスト送信
echo ""
echo "3. Sending test CAN frame..."
echo "   CAN ID: 0x401 (Position Mode, Drive ID=1)"
echo "   Data: 0x00000000 (0 degrees)"

cansend ${INTERFACE} 00000401#00000000

if [ $? -eq 0 ]; then
    echo "   ✓ Test frame sent successfully"
else
    echo "   ✗ Failed to send test frame"
    exit 1
fi

# モニタリング指示
echo ""
echo "4. To monitor CAN traffic, run in another terminal:"
echo "   candump ${INTERFACE}"
echo ""
echo "5. To send a manual test frame:"
echo "   cansend ${INTERFACE} 00000401#00000000"
echo ""
echo "=== Test complete ==="
