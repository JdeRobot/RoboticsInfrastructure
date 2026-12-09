import os

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    # Same Nav2 RViz config as the warehouse worlds
    rviz_config_file = os.path.join(
        "/opt/jderobot/Launchers", "rviz", "warehouse1.rviz"
    )

    rviz_node = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        output="log",
        arguments=["-d", rviz_config_file],
        parameters=[{"use_sim_time": True}],
    )

    return LaunchDescription([rviz_node])
