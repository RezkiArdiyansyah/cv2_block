import time

import rclpy
import serial
from rclpy.node import Node
from std_msgs.msg import Int16


COMMAND_TOPIC = "/robot/strafe_pwm"
MAX_PWM = 255


class MegaSerialBridge(Node):
    def __init__(self) -> None:
        super().__init__("mega_serial_bridge")

        self.declare_parameter("serial_port", "/dev/ttyACM0")
        self.declare_parameter("baud_rate", 115200)
        serial_port = str(self.get_parameter("serial_port").value)
        baud_rate = int(self.get_parameter("baud_rate").value)
        if not serial_port:
            raise ValueError("Parameter serial_port tidak boleh kosong.")
        if baud_rate <= 0:
            raise ValueError("Parameter baud_rate harus lebih besar dari 0.")

        try:
            self.serial_port = serial.Serial(
                serial_port,
                baudrate=baud_rate,
                timeout=0,
                write_timeout=0.2,
            )
        except serial.SerialException as exc:
            raise RuntimeError(
                f"Tidak dapat membuka port serial {serial_port}: {exc}"
            ) from exc

        time.sleep(2.0)
        self.subscription = self.create_subscription(
            Int16, COMMAND_TOPIC, self.command_callback, 10
        )
        self.get_logger().info(
            f"Bridge serial aktif: {serial_port} @ {baud_rate} baud; "
            f"meneruskan {COMMAND_TOPIC}."
        )

    def command_callback(self, message: Int16) -> None:
        pwm = int(message.data)
        if not -MAX_PWM <= pwm <= MAX_PWM:
            self.get_logger().warning(
                f"Perintah PWM di luar rentang; motor dihentikan: {pwm}"
            )
            pwm = 0
        try:
            self.serial_port.write(f"{pwm}\n".encode("ascii"))
        except serial.SerialException as exc:
            self.get_logger().error(f"Gagal mengirim perintah serial: {exc}")
            rclpy.shutdown()

    def destroy_node(self) -> bool:
        try:
            if self.serial_port.is_open:
                self.serial_port.write(b"0\n")
        except serial.SerialException as exc:
            self.get_logger().error(
                f"Gagal mengirim perintah berhenti ke Mega: {exc}"
            )
        finally:
            self.serial_port.close()
        return super().destroy_node()


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = MegaSerialBridge()
        rclpy.spin(node)
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
