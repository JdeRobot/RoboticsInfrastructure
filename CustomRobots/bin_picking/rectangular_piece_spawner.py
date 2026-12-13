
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

        self.NUM_PIECES = 10

        # Separacion minima aproximada entre centros
        self.MIN_DISTANCE = 0.125

        # Intentos para encontrar una posicion libre
        self.MAX_POSITION_ATTEMPTS = 1000

        # Semilla aleatoria:
        # None = posiciones diferentes en cada ejecucion
        self.RANDOM_SEED = None

        if self.RANDOM_SEED is not None:
            random.seed(self.RANDOM_SEED)

        # ==========================================
        # DIMENSIONES DE LAS PIEZAS (metros)
        # ==========================================

        self.PIECE_X = 0.080
        self.PIECE_Y = 0.056
        self.PIECE_Z = 0.088

        # ==========================================
        # ORIENTACIONES
        # ==========================================

        # Las piezas descansan sobre su cara grande.
        # Roll = 90 grados.
        # Pitch = 0 grados.
        # Yaw = aleatorio entre 0 y 180 grados.

        self.INITIAL_ROLL = math.pi / 2.0
        self.INITIAL_PITCH = 0.0

        self.MIN_YAW = 0.0
        self.MAX_YAW = math.pi

        # ==========================================
        # DIMENSIONES DEL CONTENEDOR
        # ==========================================

        self.BOX_CENTER_X = -0.5
        self.BOX_CENTER_Y = 0.0

        self.BOX_INNER_X = 0.57
        self.BOX_INNER_Y = 0.47

        # Altura de la superficie interior
        self.FLOOR_Z = 0.78

        # Altura vertical de la pieza al apoyarla
        # Roll = 90 grados -> PIECE_Y queda vertical
        self.PIECE_THICKNESS = self.PIECE_Y

        # Pequeña separación inicial respecto al suelo
        self.SPAWN_CLEARANCE = 0.005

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

        # Publicar periodicamente los objetos agarrables.
        # Evita perder la primera publicacion si el HAL
        # todavia no se ha suscrito al topic.

        self.graspable_timer = self.create_timer(
            1.0,
            self.publish_graspable_objects
        )

    # ==============================================
    # PUBLICAR PIEZAS DETECTABLES / AGARRABLES
    # ==============================================

    def publish_graspable_objects(self):

        msg = String()

        msg.data = ",".join(self.pieces.keys())

        self.graspable_pub.publish(msg)

    # ==============================================
    # GENERAR POSICIONES DE LAS PIEZAS
    # ==============================================

    def generate_positions(self):

        positions = []

        # Dimensiones horizontales de la pieza:
        #
        # X = 100 mm
        # Y = 110 mm (antiguo eje Z)
        #
        # El espesor vertical será 70 mm.

        half_x = self.PIECE_X / 2.0
        half_y = self.PIECE_Z / 2.0

        # Limites del contenedor
        min_x = self.BOX_CENTER_X - self.BOX_INNER_X / 2.0
        max_x = self.BOX_CENTER_X + self.BOX_INNER_X / 2.0

        min_y = self.BOX_CENTER_Y - self.BOX_INNER_Y / 2.0
        max_y = self.BOX_CENTER_Y + self.BOX_INNER_Y / 2.0

        # Radio aproximado de la pieza en planta.
        # Se utiliza para evitar solapamientos.

        piece_radius = math.sqrt(
            half_x ** 2 + half_y ** 2
        )

        min_distance = max(
            self.MIN_DISTANCE,
            2.0 * piece_radius + 0.005
        )

        for i in range(self.NUM_PIECES):

            placed = False

            for attempt in range(self.MAX_POSITION_ATTEMPTS):

                yaw = random.uniform(
                    self.MIN_YAW,
                    self.MAX_YAW
                )

                # Dimensiones de la pieza proyectadas
                # sobre los ejes X e Y del mundo.

                cos_yaw = abs(math.cos(yaw))
                sin_yaw = abs(math.sin(yaw))

                extent_x = (
                    half_x * cos_yaw +
                    half_y * sin_yaw
                )

                extent_y = (
                    half_x * sin_yaw +
                    half_y * cos_yaw
                )

                # Posicion aleatoria respetando paredes

                x = random.uniform(
                    min_x + extent_x,
                    max_x - extent_x
                )

                y = random.uniform(
                    min_y + extent_y,
                    max_y - extent_y
                )

                # Comprobar distancia respecto a las
                # piezas que ya han sido colocadas.

                valid_position = True

                for previous in positions:

                    dx = x - previous["x"]
                    dy = y - previous["y"]

                    distance = math.sqrt(
                        dx ** 2 + dy ** 2
                    )

                    if distance < min_distance:
                        valid_position = False
                        break

                if not valid_position:
                    continue

                # Altura inicial:
                # centro de la pieza + pequeño margen.

                z = (
                    self.FLOOR_Z +
                    self.PIECE_THICKNESS / 2.0 +
                    self.SPAWN_CLEARANCE
                )

                positions.append({
                    "x": x,
                    "y": y,
                    "z": z,
                    "roll": self.INITIAL_ROLL,
                    "pitch": self.INITIAL_PITCH,
                    "yaw": yaw
                })

                placed = True
                break

            if not placed:

                self.get_logger().warning(
                    f"Could not find a free position "
                    f"for piece {i}. Skipping."
                )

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

        positions = self.generate_positions()

        self.get_logger().info(
            f"Generated {len(positions)} valid positions."
        )

        for i, position in enumerate(positions):

            name = f"piece_{i}"

            self.spawn_piece(
                name,
                position
            )

            # Pequeña pausa entre spawns
            time.sleep(0.2)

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
