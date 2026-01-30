# Changelog

## [0.1.0] - 2026-01-29

### 追加
- ROS 2 Humbleベースの人型ロボット制御システムの初版
- 片腕4軸（肩3軸+肘1軸）のURDFモデル
- rqt GUIプラグインによる関節操作UI
  - スライダー + 数値入力
  - 関節ごとの詳細設定（CAN IF, Drive ID, direction, scale, offset等）
  - キャリブレーション機能
  - YAML設定の保存/読み込み
- AK CANブリッジノード
  - JointStateトピック購読
  - CANバス経由でモータに位置指令送信（100Hz）
  - 複数CANインターフェース対応（can0/can1）
  - virtual bus対応（開発用）
- RViz2による可視化
- Docker対応
- セットアップスクリプト
  - CAN設定スクリプト
  - ビルドスクリプト
