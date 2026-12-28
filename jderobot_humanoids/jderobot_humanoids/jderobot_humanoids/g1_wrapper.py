"""
Wrapper around the G1 locomotion policies for use in Robotics Academy.

Provides velocity commands, policy switching, fall detection and pose access.
"""

import math
from typing import List

from rclpy.node import Node
from rclpy.qos import (
    QoSProfile,
    QoSReliabilityPolicy,
    QoSDurabilityPolicy,
)
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from std_msgs.msg import String

from g1_locomotion.msg import PolicyList


class G1Wrapper(Node):
    """
    Wrapper around the policy_manager node of g1_locomotion.

    The robot walks with the velocity sent to cmd_vel. Policies switch between
    walking with the whole body, walking with free arms and getting up.
    """

    # Above 2.5 m/s the walk becomes unstable and it falls past 3 m/s
    MAX_LINEAR = 2.5
    # Highest turn rate measured without falls
    MAX_ANGULAR = 3.0
    # Pelvis height below which the robot is considered fallen (standing 0.65 m)
    FALLEN_HEIGHT = 0.4

    def __init__(self, namespace: str = "g1") -> None:
        """
        Initialize the wrapper publishers and subscriptions.

        :param namespace: Topic prefix of the robot (e.g. "g1").
        """
        super().__init__(namespace + "_wrapper")

        self.odometry = None
        self.active_policy = ""
        self.available_policies = []

        latched = QoSProfile(
            depth=1,
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
        )
        sensor = QoSProfile(depth=1, reliability=QoSReliabilityPolicy.BEST_EFFORT)
        command = QoSProfile(depth=1, reliability=QoSReliabilityPolicy.RELIABLE)

        self.cmd_vel_pub = self.create_publisher(
            Twist, "/" + namespace + "/cmd_vel", command
        )
        self.set_policy_pub = self.create_publisher(
            String, "/" + namespace + "/locomotion/set_policy", command
        )

        self.create_subscription(
            Odometry, "/" + namespace + "/pelvis/odometry", self.odometry_cb, sensor
        )
        self.create_subscription(
            String,
            "/" + namespace + "/locomotion/active_policy",
            self.active_policy_cb,
            latched,
        )
        self.create_subscription(
            PolicyList,
            "/" + namespace + "/locomotion/available_policies",
            self.available_policies_cb,
            latched,
        )

    def odometry_cb(self, msg: Odometry) -> None:
        self.odometry = msg

    def active_policy_cb(self, msg: String) -> None:
        self.active_policy = msg.data

    def available_policies_cb(self, msg: PolicyList) -> None:
        self.available_policies = list(msg.names)

    def set_cmd_vel(self, vx: float, vy: float, az: float) -> None:
        """
        Send a velocity command in the robot frame, clamped to the safe range.

        Turning in place from standstill needs at least about 1 rad/s.

        :param vx: Forward velocity in m/s.
        :param vy: Lateral velocity in m/s (left positive).
        :param az: Angular velocity around the vertical axis in rad/s.
        """
        msg = Twist()
        msg.linear.x = float(max(-self.MAX_LINEAR, min(self.MAX_LINEAR, vx)))
        msg.linear.y = float(max(-self.MAX_LINEAR, min(self.MAX_LINEAR, vy)))
        msg.angular.z = float(max(-self.MAX_ANGULAR, min(self.MAX_ANGULAR, az)))
        self.cmd_vel_pub.publish(msg)

    def stop(self) -> None:
        """Send a zero velocity command. The robot keeps stepping in place."""
        self.set_cmd_vel(0.0, 0.0, 0.0)

    def set_policy(self, name: str) -> None:
        """
        Request a locomotion policy by name.

        :param name: One of get_policies(), e.g. "walk", "walk_with_box", "get_up".
        """
        self.set_policy_pub.publish(String(data=name))

    def get_policy(self) -> str:
        """Return the name of the active policy, empty while none is active."""
        return self.active_policy

    def get_policies(self) -> List[str]:
        """Return the names of the policies the robot can switch to."""
        return self.available_policies

    def get_up(self) -> None:
        """Switch to the policy that stands the robot up after a fall."""
        self.set_policy("get_up")

    def is_fallen(self) -> bool:
        """Return True when the pelvis is too low for the robot to be standing."""
        return self.get_position()[2] < self.FALLEN_HEIGHT

    def get_position(self) -> List[float]:
        """Return the pelvis position [x, y, z] in meters."""
        if self.odometry is None:
            return [0.0, 0.0, 0.0]
        p = self.odometry.pose.pose.position
        return [p.x, p.y, p.z]

    def get_yaw(self) -> float:
        """Return the heading of the robot in radians."""
        if self.odometry is None:
            return 0.0
        q = self.odometry.pose.pose.orientation
        return math.atan2(
            2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
        )

    def get_velocity(self) -> List[float]:
        """Return the measured velocity [vx, vy, az] in the robot frame."""
        if self.odometry is None:
            return [0.0, 0.0, 0.0]
        t = self.odometry.twist.twist
        return [t.linear.x, t.linear.y, t.angular.z]
