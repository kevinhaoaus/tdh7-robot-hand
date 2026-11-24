import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    cfg = os.path.join(get_package_share_directory("tdh7_driver"), "config", "tdh7.yaml")
    return LaunchDescription([Node(package="tdh7_driver", executable="tdh7_node", name="tdh7_driver",
                                   parameters=[cfg], output="screen")])
