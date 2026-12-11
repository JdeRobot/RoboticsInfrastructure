import json
import math
import os
import threading
import time

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.qos import QoSProfile, QoSDurabilityPolicy, qos_profile_sensor_data
from std_msgs.msg import String

freq = 30.0

RIVAL_NAMESPACE = "f1_rival"

DEFAULT_LEVEL = "medium"
LEVEL_TIMEOUT = 10.0

# Top speed, corner speed and lateral grip of the rival on each level
LEVELS = {
    "easy": {"V_MAX": 3.0, "V_MIN": 2.0, "A_LAT": 1.5},
    "medium": {"V_MAX": 4.0, "V_MIN": 2.5, "A_LAT": 2.0},
    "hard": {"V_MAX": 5.0, "V_MIN": 3.0, "A_LAT": 2.5},
}

BRAKE = 3.0
SEARCH_WINDOW = 15

ROUTE_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "simple_circuit_route.csv"
)

### NODE ###

if not rclpy.ok():
    rclpy.init()

node = rclpy.create_node("f1_race_rival")
executor = rclpy.executors.MultiThreadedExecutor()

latched = QoSProfile(depth=1, durability=QoSDurabilityPolicy.TRANSIENT_LOCAL)

rival = [None]
level = [None]
race_state = ["racing"]


def pose_from(msg):
    p = msg.pose.pose.position
    q = msg.pose.pose.orientation
    yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
    return (p.x, p.y, yaw)


def rival_callback(msg):
    rival[0] = pose_from(msg)


def level_callback(msg):
    level[0] = msg.data


def status_callback(msg):
    try:
        race_state[0] = json.loads(msg.data)["state"]
    except Exception:
        pass


node.create_subscription(
    Odometry, "/" + RIVAL_NAMESPACE + "/odom", rival_callback, qos_profile_sensor_data
)
# Latched by the world launcher, so it arrives however late this starts
node.create_subscription(String, "/f1_race/level", level_callback, latched)
# The student WebGUI referees the race and latches how it ended
node.create_subscription(String, "/f1_race/status", status_callback, latched)

cmd_pub = node.create_publisher(Twist, "/" + RIVAL_NAMESPACE + "/cmd_vel", 10)

executor.add_node(node)


def __auto_spin() -> None:
    while rclpy.ok():
        try:
            executor.spin_once(timeout_sec=0)
        except Exception:
            pass
        time.sleep(1 / freq)


executor_thread = threading.Thread(target=__auto_spin, daemon=True)
executor_thread.start()

### TRACK ###


def load_route():
    points = []
    with open(ROUTE_FILE) as route_file:
        for line in route_file:
            if line.startswith("#") or not line.strip():
                continue
            x, y = line.split(",")
            points.append((float(x), float(y)))
    stations = [0.0]
    for i in range(1, len(points)):
        stations.append(stations[-1] + math.dist(points[i - 1], points[i]))
    return points, stations, stations[-1] + math.dist(points[-1], points[0])


def curvature(i):
    a, b, c = TRACK[i - 3], TRACK[i], TRACK[(i + 3) % N]
    cross = abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]))
    sides = math.dist(a, b) * math.dist(b, c) * math.dist(c, a)
    return 2.0 * cross / sides if sides > 1e-9 else 0.0


def speed_profile(cfg):
    speeds = []
    for i in range(N):
        bend = max(curvature(i), 1e-6)
        speeds.append(
            min(cfg["V_MAX"], max(cfg["V_MIN"], math.sqrt(cfg["A_LAT"] / bend)))
        )
    # Brake ahead of every corner, twice round so the lap wraps cleanly
    for _ in range(2):
        for i in range(N - 1, -1, -1):
            step = math.dist(TRACK[i], TRACK[(i + 1) % N])
            reachable = math.sqrt(speeds[(i + 1) % N] ** 2 + 2.0 * BRAKE * step)
            speeds[i] = min(speeds[i], reachable)
    return speeds


def nearest(x, y, hint=None):
    if hint is None:
        candidates = range(N)
    else:
        candidates = (
            i % N for i in range(hint - SEARCH_WINDOW, hint + SEARCH_WINDOW + 1)
        )
    return min(
        candidates, key=lambda i: (TRACK[i][0] - x) ** 2 + (TRACK[i][1] - y) ** 2
    )


### RACE ###


def set_cmd(v, w):
    msg = Twist()
    msg.linear.x = float(v)
    msg.angular.z = float(w)
    cmd_pub.publish(msg)


waited = time.time()
while level[0] is None and time.time() - waited < LEVEL_TIMEOUT:
    time.sleep(0.05)
level_name = level[0] if level[0] in LEVELS else DEFAULT_LEVEL

TRACK, STATIONS, LAP = load_route()
N = len(TRACK)
SPEEDS = speed_profile(LEVELS[level_name])

while rival[0] is None:
    time.sleep(0.05)

index = nearest(rival[0][0], rival[0][1])
stopped = False

while rclpy.ok():
    if race_state[0] != "racing":
        if not stopped:
            set_cmd(0.0, 0.0)
            stopped = True
        time.sleep(0.1)
        continue

    x, y, yaw = rival[0]
    index = nearest(x, y, index)

    # Pure pursuit on the route round the parked cars, the lookahead grows with speed
    speed = SPEEDS[index]
    lookahead = max(2.0, 0.6 * speed)
    target = index
    while math.dist(TRACK[target % N], (x, y)) < lookahead and target - index < N // 4:
        target += 1
    tx, ty = TRACK[target % N]
    alpha = math.atan2(ty - y, tx - x) - yaw
    alpha = math.atan2(math.sin(alpha), math.cos(alpha))
    set_cmd(speed, 2.0 * speed * math.sin(alpha) / lookahead)
    time.sleep(1 / freq)
