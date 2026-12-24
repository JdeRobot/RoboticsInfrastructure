#!/usr/bin/env python3
"""Runs the Nav2 bringup and starts it again every time the simulation is reset.

Nav2 stops working when the clock goes back to zero and only a new process recovers.

    nav2_bringup.py [launch arguments of bringup_launch.py]
"""

import subprocess
import sys
import threading

import psutil

from gz.msgs.clock_pb2 import Clock
from gz.transport import Node, SubscribeOptions

CLOCK_TOPIC = "/world/default/clock"
CLOCK_RATE = 10


class ResetDetector:
    def __init__(self):
        self.reset = threading.Event()
        self._last = 0.0
        self._node = Node()
        options = SubscribeOptions()
        options.msgs_per_sec = CLOCK_RATE
        self._node.subscribe(Clock, CLOCK_TOPIC, self._on_clock, options)

    def _on_clock(self, msg):
        now = msg.sim.sec + msg.sim.nsec * 1e-9
        if now < self._last:
            self.reset.set()
        self._last = now


def start(arguments):
    return subprocess.Popen(
        ["ros2", "launch", "nav2_bringup", "bringup_launch.py", *arguments]
    )


def kill(process):
    # Nav2 cannot shut down cleanly because its threads sleep until the old time
    parent = psutil.Process(process.pid)
    for child in parent.children(recursive=True) + [parent]:
        try:
            child.kill()
        except psutil.NoSuchProcess:
            pass
    process.wait()


def main():
    detector = ResetDetector()
    nav2 = start(sys.argv[1:])
    while True:
        detector.reset.wait()
        detector.reset.clear()
        print("Simulation reset, starting Nav2 again", flush=True)
        kill(nav2)
        nav2 = start(sys.argv[1:])


if __name__ == "__main__":
    main()
