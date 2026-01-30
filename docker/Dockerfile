# ROS 2 Humble Desktop on Ubuntu 22.04
FROM osrf/ros:humble-desktop

# 環境変数
ENV DEBIAN_FRONTEND=noninteractive
ENV ROS_DISTRO=humble

# 必要なパッケージのインストール
RUN apt-get update && apt-get install -y \
    python3-pip \
    python3-colcon-common-extensions \
    python3-rosdep \
    python3-vcstool \
    git \
    wget \
    can-utils \
    net-tools \
    iputils-ping \
    vim \
    && rm -rf /var/lib/apt/lists/*

# Pythonパッケージのインストール
RUN pip3 install --upgrade pip && \
    pip3 install \
    python-can \
    pyyaml \
    pyqt5

# ワークスペースの準備
RUN mkdir -p /workspace/src
WORKDIR /workspace

# rosdep初期化
RUN rosdep update

# エントリーポイント設定
COPY docker/ros_entrypoint.sh /ros_entrypoint.sh
RUN chmod +x /ros_entrypoint.sh

# デフォルトコマンド
ENTRYPOINT ["/ros_entrypoint.sh"]
CMD ["bash"]
