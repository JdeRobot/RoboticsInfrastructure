#!/usr/bin/env python3
"""
Ultra-lightweight Racing Lights & Tunnel LED Controller for Monaco Circuit.
Controls:
  - racing_light_pods   (all 20 start/sector lights -> Standby RED -> Racing GREEN on race start)
  - tunnel_light_panels (8 tunnel ceiling LED fixtures -> Dark OFF outside -> Cool Ice-White LED ON inside)
  - tunnel_led_0..5     (6 real Gazebo point LED lights inside tunnel -> OFF/dark outside -> Cool 7500K LED ON
                         when the car enters the tunnel, contrasting clearly with warm exterior sunlight)
"""

import math
import time
import threading

import gz.transport as gzt
from gz.msgs.empty_pb2 import Empty
from gz.msgs.scene_pb2 import Scene
from gz.msgs.visual_pb2 import Visual
from gz.msgs.light_pb2 import Light
from gz.msgs.boolean_pb2 import Boolean
from gz.msgs.material_color_pb2 import MaterialColor
from gz.msgs.twist_pb2 import Twist
from gz.msgs.odometry_pb2 import Odometry

START_X = -105.223
START_Y = -70.77
WORLD_NAME = "default"
MODEL_NAME = "monaco_racing_lights"
LINK_NAME = "lights_link"
RACING_VIS = "racing_light_pods"
TUNNEL_VIS = "tunnel_light_panels"

TUNNEL_ANCHORS = [
    (96.1, 111.5),
    (95.2, 100.0),
    (93.4, 88.0),
    (90.7, 75.0),
    (87.0, 62.0),
    (82.4, 49.0),
    (76.6, 37.5),
    (68.5, 28.0),
    (59.0, 23.5),
]

TUNNEL_LIGHTS = [
    ("tunnel_led_0", (96.05, 109.40, 3.55)),
    ("tunnel_led_1", (94.20, 91.00, 3.68)),
    ("tunnel_led_2", (89.80, 71.50, 3.60)),
    ("tunnel_led_3", (83.80, 53.00, 3.20)),
    ("tunnel_led_4", (75.50, 36.50, 2.75)),
    ("tunnel_led_5", (61.50, 24.50, 2.35)),
]

# Enter/exit hysteresis: tunnel stays visibly dark right up to the portal, then snaps ON as the car enters
TUNNEL_ENTER_DIST = 7.5
TUNNEL_EXIT_DIST = 11.5

COLOR_STANDBY_RED = (0.95, 0.08, 0.05, 1.0)
COLOR_RACING_GREEN = (0.04, 1.00, 0.16, 1.0)

# Unlit dark ceiling fixtures when outside vs crisp cool artificial LEDs inside tunnel
COLOR_TUNNEL_PANEL_OFF = (0.04, 0.05, 0.07, 1.0)
COLOR_TUNNEL_PANEL_ON = (0.68, 0.94, 1.00, 1.0)

# Real Gazebo point-light LED parameters (cool 7500K cyan-white contrasting with warm golden sun)
LED_DIFFUSE_ON = (0.42, 0.84, 1.00, 1.0)
LED_SPECULAR_ON = (0.60, 0.92, 1.00, 1.0)
LED_INTENSITY_ON = 4.0


class RacingLightsController:
    def __init__(self):
        self.node = gzt.Node()
        self.lock = threading.Lock()
        self.race_state = "STANDBY"
        self.tunnel_lit = False
        self.vis_meta = {}  # vis_name -> (id, parent_id)
        self.light_ids = {}  # light_name -> id
        self.last_cmd_time = 0.0
        self.last_odom_check = 0.0
        self.stopped_at_start_since = None

        self.mat_pub = self.node.advertise(
            f"/world/{WORLD_NAME}/material_color", MaterialColor
        )
        self.node.subscribe(Twist, "/f1/cmd_vel", self._on_cmd_vel)
        self.node.subscribe(Odometry, "/f1/odom", self._on_odom)

    def discover_scene(self):
        req = Empty()
        ok, resp = self.node.request(
            f"/world/{WORLD_NAME}/scene/info", req, Empty, Scene, 2000
        )
        if not ok or resp is None:
            return False
        for model in resp.model:
            if model.name == MODEL_NAME:
                for link in model.link:
                    for vis in link.visual:
                        if vis.name in (RACING_VIS, TUNNEL_VIS):
                            self.vis_meta[vis.name] = (vis.id, vis.parent_id)
        for light in resp.light:
            if light.name.startswith("tunnel_led_"):
                self.light_ids[light.name] = light.id
        return RACING_VIS in self.vis_meta

    def set_visual_color(self, vis_name, rgba, emissive_scale=1.0):
        if vis_name not in self.vis_meta:
            self.discover_scene()
        r, g, b, a = rgba
        er, eg, eb = r * emissive_scale, g * emissive_scale, b * emissive_scale
        if vis_name in self.vis_meta:
            vis_id, parent_id = self.vis_meta[vis_name]
            vmsg = Visual()
            vmsg.id = vis_id
            vmsg.name = vis_name
            vmsg.parent_id = parent_id
            for ch in (vmsg.material.ambient, vmsg.material.diffuse):
                ch.r, ch.g, ch.b, ch.a = r, g, b, a
            vmsg.material.emissive.r = er
            vmsg.material.emissive.g = eg
            vmsg.material.emissive.b = eb
            vmsg.material.emissive.a = a
            vmsg.material.specular.r = 0.35
            vmsg.material.specular.g = 0.35
            vmsg.material.specular.b = 0.35
            vmsg.material.specular.a = 1.0
            try:
                ok, _ = self.node.request(
                    f"/world/{WORLD_NAME}/visual_config", vmsg, Visual, Boolean, 400
                )
                if ok:
                    return
            except Exception:
                pass

        mc = MaterialColor()
        mc.entity.name = f"{MODEL_NAME}::{LINK_NAME}::{vis_name}"
        mc.entity_match = MaterialColor.ALL
        for ch in (mc.ambient, mc.diffuse):
            ch.r, ch.g, ch.b, ch.a = r, g, b, a
        mc.emissive.r = er
        mc.emissive.g = eg
        mc.emissive.b = eb
        mc.emissive.a = a
        mc.specular.r = 0.35
        mc.specular.g = 0.35
        mc.specular.b = 0.35
        mc.specular.a = 1.0
        self.mat_pub.publish(mc)

    def set_tunnel_lights(self, enabled):
        if not self.light_ids:
            self.discover_scene()

        # 1. Update merged ceiling LED strip fixtures
        if enabled:
            self.set_visual_color(TUNNEL_VIS, COLOR_TUNNEL_PANEL_ON, emissive_scale=1.0)
        else:
            self.set_visual_color(
                TUNNEL_VIS, COLOR_TUNNEL_PANEL_OFF, emissive_scale=0.15
            )

        # 2. Toggle real Gazebo point LED lights inside the tunnel
        for light_name, (lx, ly, lz) in TUNNEL_LIGHTS:
            lmsg = Light()
            lmsg.name = light_name
            if light_name in self.light_ids:
                lmsg.id = self.light_ids[light_name]
            lmsg.type = Light.POINT
            lmsg.pose.position.x = lx
            lmsg.pose.position.y = ly
            lmsg.pose.position.z = lz
            lmsg.pose.orientation.w = 1.0
            lmsg.attenuation_constant = 0.2
            lmsg.attenuation_linear = 0.04
            lmsg.attenuation_quadratic = 0.012
            lmsg.cast_shadows = False
            if enabled:
                lmsg.range = 24.0
                lmsg.diffuse.r, lmsg.diffuse.g, lmsg.diffuse.b, lmsg.diffuse.a = (
                    LED_DIFFUSE_ON
                )
                lmsg.specular.r, lmsg.specular.g, lmsg.specular.b, lmsg.specular.a = (
                    LED_SPECULAR_ON
                )
                lmsg.intensity = LED_INTENSITY_ON
            else:
                # Non-zero epsilon values so gz-sim LightConfig applies the update instead of ignoring 0
                lmsg.range = 0.05
                lmsg.diffuse.r = lmsg.diffuse.g = lmsg.diffuse.b = 0.001
                lmsg.diffuse.a = 1.0
                lmsg.specular.r = lmsg.specular.g = lmsg.specular.b = 0.001
                lmsg.specular.a = 1.0
                lmsg.intensity = 0.001
            try:
                self.node.request(
                    f"/world/{WORLD_NAME}/light_config", lmsg, Light, Boolean, 400
                )
            except Exception:
                pass

    def _on_cmd_vel(self, msg):
        if abs(msg.linear.x) + abs(msg.linear.y) + abs(msg.angular.z) > 0.02:
            with self.lock:
                self.last_cmd_time = time.monotonic()
                if self.race_state != "RACING":
                    self.race_state = "RACING"
                    self.stopped_at_start_since = None
                    threading.Thread(
                        target=self.set_visual_color,
                        args=(RACING_VIS, COLOR_RACING_GREEN),
                        daemon=True,
                    ).start()

    def _on_odom(self, msg):
        # Throttle odom processing to 5 Hz for near-zero CPU usage
        now = time.monotonic()
        if (now - self.last_odom_check) < 0.20:
            return
        self.last_odom_check = now

        spd = math.hypot(msg.twist.linear.x, msg.twist.linear.y)
        px, py = msg.pose.position.x, msg.pose.position.y
        dist_start = math.hypot(px - START_X, py - START_Y)
        dist_tunnel = min(math.hypot(px - tx, py - ty) for tx, ty in TUNNEL_ANCHORS)

        with self.lock:
            if self.race_state == "STANDBY":
                if spd > 0.08 or dist_start > 0.45:
                    self.race_state = "RACING"
                    self.stopped_at_start_since = None
                    threading.Thread(
                        target=self.set_visual_color,
                        args=(RACING_VIS, COLOR_RACING_GREEN),
                        daemon=True,
                    ).start()
            elif self.race_state == "RACING":
                if dist_start < 1.5 and spd < 0.02 and (now - self.last_cmd_time) > 1.5:
                    if self.stopped_at_start_since is None:
                        self.stopped_at_start_since = now
                    elif (now - self.stopped_at_start_since) > 1.5:
                        self.race_state = "STANDBY"
                        self.stopped_at_start_since = None
                        threading.Thread(
                            target=self.set_visual_color,
                            args=(RACING_VIS, COLOR_STANDBY_RED),
                            daemon=True,
                        ).start()
                else:
                    self.stopped_at_start_since = None

            if not self.tunnel_lit and dist_tunnel < TUNNEL_ENTER_DIST:
                self.tunnel_lit = True
                threading.Thread(
                    target=self.set_tunnel_lights, args=(True,), daemon=True
                ).start()
            elif self.tunnel_lit and dist_tunnel > TUNNEL_EXIT_DIST:
                self.tunnel_lit = False
                threading.Thread(
                    target=self.set_tunnel_lights, args=(False,), daemon=True
                ).start()

    def run(self):
        for _ in range(60):
            if self.discover_scene():
                print(
                    f"[racing_lights_controller] Ready with visuals={list(self.vis_meta.keys())}, "
                    f"tunnel_lights={len(self.light_ids)}",
                    flush=True,
                )
                self.set_visual_color(RACING_VIS, COLOR_STANDBY_RED)
                self.set_tunnel_lights(False)
                break
            time.sleep(0.5)

        while True:
            time.sleep(2.0)
            if RACING_VIS not in self.vis_meta or not self.light_ids:
                if self.discover_scene():
                    self.set_visual_color(
                        RACING_VIS,
                        (
                            COLOR_RACING_GREEN
                            if self.race_state == "RACING"
                            else COLOR_STANDBY_RED
                        ),
                    )
                    self.set_tunnel_lights(self.tunnel_lit)


if __name__ == "__main__":
    RacingLightsController().run()
