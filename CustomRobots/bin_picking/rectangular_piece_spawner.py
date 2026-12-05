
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

        # Separacion aproximada entre piezas
        self.MIN_GAP = 0.005

        # Variacion maxima de orientacion
        self.MAX_YAW_ANGLE = math.radians(10.0)

        # ==========================================
        # DIMENSIONES DEL CONTENEDOR
        # ==========================================

        self.BOX_CENTER_X = -0.5
        self.BOX_CENTER_Y = 0.0

        self.BOX_INNER_X = 0.47
        self.BOX_INNER_Y = 0.37

        # Altura de la superficie interior
        self.FLOOR_Z = 0.78

        # ==========================================
        # POSICIONES DE LA DISTRIBUCION
        # ==========================================

        # Cuatro posiciones en X
        self.X_OFFSETS = [
            -0.174,
            -0.058,
             0.058,
             0.174
        ]

        # Cuatro posiciones en Y
        self.Y_OFFSETS = [
            -0.1365,
            -0.0455,
             0.0455,
             0.1365
        ]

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

        # Crear las 16 posiciones de la matriz 4x4
        slots = []

        for x_offset in self.X_OFFSETS:

            for y_offset in self.Y_OFFSETS:

                x = self.BOX_CENTER_X + x_offset
                y = self.BOX_CENTER_Y + y_offset

                slots.append({
                    "x": x,
                    "y": y
                })

        # Mezclar las posiciones
        random.shuffle(slots)

        # Seleccionar solamente NUM_PIECES posiciones
        selected_slots = slots[:self.NUM_PIECES]

        for slot in selected_slots:

            # Orientacion aleatoria de +/- 10 grados
            yaw = random.uniform(
                -self.MAX_YAW_ANGLE,
                self.MAX_YAW_ANGLE
            )

            positions.append({
                "x": slot["x"],
                "y": slot["y"],
                "yaw": yaw
            })

        return positions

    # ==============================================
    # SPAWNEAR UNA PIEZA
    # ==============================================

    def spawn_piece(self, name, position, z):

        x = position["x"]
        y = position["y"]
        yaw = position["yaw"]

        # Mantener las piezas verticales
        roll = 0.0
        pitch = 0.0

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
            f"yaw={math.degrees(yaw):.2f} degrees"
        )

        return True

    # ==============================================
    # SPAWNEAR TODAS LAS PIEZAS
    # ==============================================

    def spawn_all_pieces(self):

        self.get_logger().info(
            f"Starting spawn of {self.NUM_PIECES} pieces."
        )

        # Generar todas las posiciones antes del spawn
        positions = self.generate_positions()

        # Centro de la pieza:
        # mitad de su altura por encima del fondo
        z = self.FLOOR_Z + self.PIECE_Z / 2.0

        self.get_logger().info(
            f"Piece spawn height: {z:.3f} m"
        )

        # Crear las piezas consecutivamente,
        # sin pausas deliberadas entre ellas
        for i, position in enumerate(positions):

            name = f"piece_{i}"

            self.spawn_piece(
                name,
                position,
                z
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
