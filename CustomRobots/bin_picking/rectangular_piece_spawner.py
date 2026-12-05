
#!/usr/bin/env python3

import rclpy
from rclpy.node import Node

import subprocess
import time
import random
import math

from std_msgs.msg import String


class rectangularPieceSpawner(Node):

    def __init__(self):
        super().__init__("rectangular_piece_spawner")

        # ==========================================
        # CONFIGURACION GENERAL
        # ==========================================

        self.NUM_PIECES = 15

        # ==========================================
        # DIMENSIONES DE LAS PIEZAS (metros)
        # ==========================================

        self.PIECE_X = 0.100
        self.PIECE_Y = 0.070
        self.PIECE_Z = 0.110

        # ==========================================
        # ORIENTACIONES ALEATORIAS
        # ==========================================

        self.MAX_ROLL_ANGLE = math.radians(20.0)
        self.MAX_PITCH_ANGLE = math.radians(20.0)
        self.MAX_YAW_ANGLE = math.pi

        # ==========================================
        # DIMENSIONES DEL CONTENEDOR
        # ==========================================

        self.BOX_CENTER_X = -0.5
        self.BOX_CENTER_Y = 0.0

        self.BOX_INNER_X = 0.67
        self.BOX_INNER_Y = 0.57

        # Altura de la superficie interior
        self.FLOOR_Z = 0.78

        # Alturas aleatorias de aparición
        self.MIN_SPAWN_HEIGHT = 0.14
        self.MAX_SPAWN_HEIGHT = 0.45

        # ==========================================
        # ARCHIVO SDF
        # ==========================================

        self.PIECE_SDF = (
            "/home/ws/src/CustomRobots/"
            "bin_picking/rectangular_piece.sdf"
        )

        # ==========================================
        # VARIABLES
        # ==========================================

        self.counter = 0
        self.pieces = {}

        # ==========================================
        # PUBLICADOR
        # ==========================================

        self.graspable_pub = self.create_publisher(
            String,
            "/graspable_objects",
            10
        )

        # ==========================================
        # INICIO
        # ==========================================

        self.get_logger().info(
            "Waiting 5 seconds for Gazebo..."
        )

        time.sleep(5)

        self.get_logger().info(
            "Waiting 3 seconds before spawning pieces..."
        )

        time.sleep(3)

        self.spawn_all_pieces()

    # ==============================================
    # PUBLICAR PIEZAS DETECTABLES / AGARRABLES
    # ==============================================

    def publish_graspable_objects(self):

        msg = String()

        # Publicar solamente las piezas creadas correctamente
        msg.data = ",".join(
            self.pieces.keys()
        )

        self.graspable_pub.publish(msg)

        self.get_logger().info(
            f"Graspable objects -> {msg.data}"
        )

    # ==============================================
    # GENERAR POSICIONES DE LAS PIEZAS
    # ==============================================

    
    def generate_positions(self):

        positions = []

        # Margen para evitar que las piezas aparezcan
        # atravesando las paredes del contenedor.
        # Se utiliza la semidiagonal espacial como margen.
        margin = math.sqrt(
            (self.PIECE_X / 2.0) ** 2 +
            (self.PIECE_Y / 2.0) ** 2 +
            (self.PIECE_Z / 2.0) ** 2
        )

        # Límites de spawn en X e Y
        min_x = (
            self.BOX_CENTER_X -
            self.BOX_INNER_X / 2.0 +
            margin
        )

        max_x = (
            self.BOX_CENTER_X +
            self.BOX_INNER_X / 2.0 -
            margin
        )

        min_y = (
            self.BOX_CENTER_Y -
            self.BOX_INNER_Y / 2.0 +
            margin
        )

        max_y = (
            self.BOX_CENTER_Y +
            self.BOX_INNER_Y / 2.0 -
            margin
        )

        for i in range(self.NUM_PIECES):

            # Posición aleatoria dentro de la caja
            x = random.uniform(min_x, max_x)
            y = random.uniform(min_y, max_y)

            # Altura aleatoria
            z = self.FLOOR_Z + random.uniform(
                self.MIN_SPAWN_HEIGHT,
                self.MAX_SPAWN_HEIGHT
            )

            # Orientación aleatoria en los tres ejes
            roll = random.uniform(
                -self.MAX_ROLL_ANGLE,
                self.MAX_ROLL_ANGLE
            )

            pitch = random.uniform(
                -self.MAX_PITCH_ANGLE,
                self.MAX_PITCH_ANGLE
            )

            yaw = random.uniform(
                -self.MAX_YAW_ANGLE,
                self.MAX_YAW_ANGLE
            )

            positions.append({
                "x": x,
                "y": y,
                "z": z,
                "roll": roll,
                "pitch": pitch,
                "yaw": yaw
            })

        return positions


    # ==============================================
    # SPAWNEAR UNA PIEZA
    # ==============================================

    
    def spawn_piece(self, name, position):

        x = position["x"]
        y = position["y"]
        z = position["z"]

        roll = position["roll"]
        pitch = position["pitch"]
        yaw = position["yaw"]

        cmd = [
            "ros2",
            "run",
            "ros_gz_sim",
            "create",

            "-name",
            name,

            "-x",
            str(x),

            "-y",
            str(y),

            "-z",
            str(z),

            "-R",
            str(roll),

            "-P",
            str(pitch),

            "-Y",
            str(yaw),

            "-file",
            self.PIECE_SDF,
        ]

        result = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True
        )

        if result.returncode != 0:

            self.get_logger().error(
                f"Failed to spawn {name}: "
                f"{result.stderr.strip()}"
            )

            return False

        self.pieces[name] = {
            "x": x,
            "y": y,
            "z": z,
            "roll": roll,
            "pitch": pitch,
            "yaw": yaw
        }

        self.counter += 1

        self.get_logger().info(
            f"Spawned {name} "
            f"at x={x:.3f}, "
            f"y={y:.3f}, "
            f"z={z:.3f}, "
            f"roll={math.degrees(roll):.1f}, "
            f"pitch={math.degrees(pitch):.1f}, "
            f"yaw={math.degrees(yaw):.1f}"
        )

        return True


    # ==============================================
    # SPAWNEAR TODAS LAS PIEZAS
    # ==============================================

    
    def spawn_all_pieces(self):

        self.get_logger().info(
            f"Starting spawn of {self.NUM_PIECES} pieces."
        )

        # Generar posiciones y orientaciones aleatorias
        positions = self.generate_positions()

        self.get_logger().info(
            "Spawning pieces with random positions "
            "and orientations."
        )

        for i, position in enumerate(positions):

            name = f"piece_{i}"

            self.spawn_piece(
                name,
                position
            )

        # Publicar los nombres de las piezas creadas
        self.publish_graspable_objects()

        self.get_logger().info(
            f"Spawn completed: {self.counter}/"
            f"{self.NUM_PIECES} pieces."
        )



# ==============================================
# MAIN
# ==============================================

def main():

    rclpy.init()

    node = rectangularPieceSpawner()

    try:

        rclpy.spin(node)

    except KeyboardInterrupt:

        pass

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
