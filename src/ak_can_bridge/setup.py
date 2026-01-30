from setuptools import setup
import os
from glob import glob

package_name = 'ak_can_bridge'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='user',
    maintainer_email='user@example.com',
    description='CAN bridge for AK motor control',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'ak_can_bridge_node = ak_can_bridge.ak_can_bridge_node:main',
            'joint_state_relay = ak_can_bridge.joint_state_relay:main',
        ],
    },
)
