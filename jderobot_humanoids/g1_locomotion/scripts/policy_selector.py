#!/usr/bin/env python3

"""Selector interactivo de políticas de G1 para una terminal de Linux.

Requiere un entorno con ROS 2 y el workspace de g1_locomotion cargados.
Introduce un índice para enviar una política, Enter para actualizar el menú
o q para salir. No termina después de enviar una selección.
"""

import select
import sys

import rclpy
from g1_locomotion.msg import PolicyList
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    HistoryPolicy,
    QoSProfile,
    ReliabilityPolicy,
)
from std_msgs.msg import String


class PolicySelector(Node):
    def __init__(self):
        super().__init__("policy_selector")
        self.names = ()
        self.menu_names = ()
        self.received_list = False

        # Recibir también la última lista publicada antes de iniciar el nodo.
        list_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )
        command_qos = QoSProfile(
            history=HistoryPolicy.KEEP_LAST,
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
        )
        self.subscription = self.create_subscription(
            PolicyList,
            "/g1/locomotion/available_policies",
            self.on_policies,
            list_qos,
        )
        self.publisher = self.create_publisher(
            String, "/g1/locomotion/set_policy", command_qos
        )

    def on_policies(self, msg):
        self.names = tuple(msg.names)
        if not self.received_list or (not self.menu_names and self.names):
            self.received_list = True
            self.show_menu()

    def show_menu(self):
        # Conservar esta copia evita cambiar los índices mientras escribes.
        self.menu_names = self.names
        print("\nPolíticas disponibles:")
        if self.menu_names:
            for index, name in enumerate(self.menu_names, start=1):
                print(f"  {index}. {name}")
        else:
            print("  No hay políticas disponibles.")
        print("Enter: actualizar lista | q: salir")
        print("Selecciona una política: ", end="", flush=True)

    def select_policy(self, text):
        """Procesar una entrada; devolver False únicamente al pedir salir."""
        if text.lower() == "q":
            return False
        if not text:
            self.show_menu()
            return True

        try:
            index = int(text)
        except ValueError:
            print("Introduce un índice válido.")
        else:
            if not 1 <= index <= len(self.menu_names):
                print("Índice fuera de la lista.")
            else:
                name = self.menu_names[index - 1]
                if name not in self.names:
                    print("Esa política ya no está disponible. Elige de nuevo.")
                elif self.publisher.get_subscription_count() == 0:
                    print("No hay receptor en set_policy. Vuelve a intentarlo.")
                else:
                    self.publisher.publish(String(data=name))
                    print(f"Solicitud enviada: {name}")

        self.show_menu()
        return True


def main(args=None):
    rclpy.init(args=args)
    node = PolicySelector()
    print("Esperando /g1/locomotion/available_policies... (q: salir)", flush=True)

    try:
        while rclpy.ok():
            # Atender ROS y consultar la terminal sin bloquear los callbacks.
            rclpy.spin_once(node, timeout_sec=0.1)
            if not rclpy.ok():
                break
            readable, _, _ = select.select([sys.stdin], [], [], 0)
            if readable:
                line = sys.stdin.readline()
                if not line or not node.select_policy(line.strip()):
                    break
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
        print("\nSelector cerrado.")


if __name__ == "__main__":
    main()
