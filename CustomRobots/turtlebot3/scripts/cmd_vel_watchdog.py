#!/usr/bin/env python3
"""Forwards cmd_vel to the real Burger and stops it when commands go quiet."""

import traceback

import rclpy
from geometry_msgs.msg import Twist
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node

# A paused or reset exercise stops sending cmd_vel, but the OpenCR keeps
# going at the last speed it got, so once commands go quiet for this long we
# stop it ourselves
COMMAND_TIMEOUT = 0.3


class CmdVelWatchdog(Node):
    def __init__(self):
        super().__init__("cmd_vel_watchdog")
        self.pub = self.create_publisher(Twist, "cmd_vel_safe", 10)
        self.create_subscription(Twist, "cmd_vel", self.on_cmd_vel, 10)
        self.create_timer(0.1, self.check_command_timeout)
        self.last_cmd_time = self.get_clock().now()
        # Sends one stop right after starting so a respawn never inherits a stale speed
        self.stopped = False
        self.get_logger().info("Watchdog running")

    def on_cmd_vel(self, msg: Twist):
        self.last_cmd_time = self.get_clock().now()
        self.stopped = False
        self.pub.publish(msg)

    def check_command_timeout(self):
        idle = (self.get_clock().now() - self.last_cmd_time).nanoseconds / 1e9
        if not self.stopped and idle > COMMAND_TIMEOUT:
            self.get_logger().warning("No cmd_vel for a while, stopping the robot")
            self.pub.publish(Twist())
            self.stopped = True


def main():
    rclpy.init()
    node = CmdVelWatchdog()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        node.get_logger().warning("Watchdog shut down by a signal")
    except Exception:
        node.get_logger().error("Watchdog crashed\n" + traceback.format_exc())
        raise
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
