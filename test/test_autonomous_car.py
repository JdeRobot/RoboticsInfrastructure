#!/usr/bin/env python3

"""Launch tests for Autonomous Ackermann Car modular robot."""

import os
import sys
import unittest
import pytest
import time

import launch_testing
import launch_testing.actions
from launch import LaunchDescription
from launch.actions import (
    IncludeLaunchDescription,
    AppendEnvironmentVariable,
    SetEnvironmentVariable,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory

import rclpy
from nav_msgs.msg import Odometry
from sensor_msgs.msg import Image
from geometry_msgs.msg import Twist

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from utils import stop_gazebo  # noqa: E402


@pytest.mark.launch_test
def generate_test_description():
    """Generate the launch description for autonomous Ackermann car tests."""
    custom_robots_dir = get_package_share_directory("custom_robots")
    ros_gz_sim = get_package_share_directory("ros_gz_sim")

    # Path to autonomous car launcher
    car_launcher_path = os.path.join(
        custom_robots_dir,
        "launch",
        "autonomous_car.launch.py",
    )

    world_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "empty_sensors.sdf"
    )

    # Start headless Gazebo simulation with Sensors system enabled
    gazebo_server = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(ros_gz_sim, "launch", "gz_sim.launch.py")
        ),
        launch_arguments={
            "gz_args": f"-r -s --headless-rendering -v4 {world_path}",
            "on_exit_shutdown": "true",
        }.items(),
    )

    # Launch autonomous Ackermann car in the autonomous_car namespace
    car_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(car_launcher_path),
        launch_arguments={
            "use_sim_time": "true",
            "namespace": "autonomous_car",
            "entity": "autonomous_car",
            "mode": "ackermann",
            "sensor": "camera",
        }.items(),
    )

    # Add model resource paths and headless rendering environment
    models_path = os.path.join(custom_robots_dir, "models")
    append_env_res = AppendEnvironmentVariable("GZ_SIM_RESOURCE_PATH", models_path)
    unset_display = SetEnvironmentVariable("DISPLAY", "")
    set_software_gl = SetEnvironmentVariable("LIBGL_ALWAYS_SOFTWARE", "1")
    set_ogre_rtt = SetEnvironmentVariable("OGRE_RTT_MODE", "Copy")

    return LaunchDescription(
        [
            append_env_res,
            unset_display,
            set_software_gl,
            set_ogre_rtt,
            gazebo_server,
            car_cmd,
            launch_testing.actions.ReadyToTest(),
        ]
    )


class TestAutonomousCar(unittest.TestCase):
    """Unit tests for verifying autonomous Ackermann car camera, odom, and control."""

    @classmethod
    def setUpClass(cls):
        """Set up ROS 2 node for testing."""
        rclpy.init()
        cls.node = rclpy.create_node("test_autonomous_car_node")

        # Wait for simulation and robot bridge nodes to initialize
        time.sleep(10)

    @classmethod
    def tearDownClass(cls):
        """Clean up ROS 2 resources and terminate Gazebo."""
        cls.node.destroy_node()
        rclpy.shutdown()
        stop_gazebo()

    def test_camera_image_topic(self, proc_output):
        """Test that the front camera publishes image frames."""
        msgs = []

        sub = self.__class__.node.create_subscription(
            Image,
            "/autonomous_car/camera/image_raw",
            lambda msg: msgs.append(msg),
            qos_profile=10,
        )

        for _ in range(30):
            rclpy.spin_once(self.__class__.node, timeout_sec=0.1)
            if msgs:
                break

        self.assertGreater(
            len(msgs),
            0,
            msg="No camera image messages received on /autonomous_car/camera/image_raw",
        )
        self.assertGreater(len(msgs[0].data), 0, msg="Received empty camera image")

        self.__class__.node.destroy_subscription(sub)

    def test_odom_topic_and_movement(self, proc_output):
        """Test that odometry updates upon Ackermann velocity and steering commands."""
        msgs = []

        sub = self.__class__.node.create_subscription(
            Odometry,
            "/autonomous_car/odom",
            lambda msg: msgs.append(msg),
            qos_profile=10,
        )

        # Wait for initial odometry messages
        for _ in range(30):
            rclpy.spin_once(self.__class__.node, timeout_sec=0.1)
            if msgs:
                break

        self.assertGreater(
            len(msgs),
            0,
            msg="No odometry messages received on /autonomous_car/odom",
        )

        # Publisher for Ackermann drive commands
        pub = self.__class__.node.create_publisher(
            Twist,
            "/autonomous_car/cmd_vel",
            qos_profile=10,
        )

        twist_msg = Twist()
        twist_msg.linear.x = 1.0  # Drive forward at 1.0 m/s
        twist_msg.angular.z = 0.3  # Apply steering command

        # Publish velocity commands to move the car
        for _ in range(25):
            pub.publish(twist_msg)
            rclpy.spin_once(self.__class__.node, timeout_sec=0.1)

        # Verify that odometry displacement occurred
        self.assertGreater(
            len(msgs),
            1,
            msg="Insufficient odometry updates received during velocity publish",
        )
        self.assertNotAlmostEqual(
            msgs[0].pose.pose.position.x,
            msgs[-1].pose.pose.position.x,
            places=3,
            msg="Autonomous car did not displace along x-axis upon receiving cmd_vel",
        )

        self.__class__.node.destroy_subscription(sub)
        self.__class__.node.destroy_publisher(pub)
