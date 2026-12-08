import time

import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from std_msgs.msg import Int16


CENTER_TOLERANCE = 20
MIN_OBJECT_AREA = 1_000
WINDOW_NAME = "Red Box Tracking"
TRACKING_BOX_COLOR = (0, 255, 0)
# Bridge meneruskan pesan ini sebagai angka bertanda per baris melalui serial.
COMMAND_TOPIC = "/robot/strafe_pwm"


def find_red_box(frame: np.ndarray) -> tuple[int, int, int, int] | None:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    # Warna merah berada di kedua ujung rentang hue HSV, jadi buat dua mask.
    lower_red = cv2.inRange(
        hsv,
        np.array((0, 80, 40), dtype=np.uint8),
        np.array((10, 255, 255), dtype=np.uint8),
    )
    upper_red = cv2.inRange(
        hsv,
        np.array((170, 80, 40), dtype=np.uint8),
        np.array((180, 255, 255), dtype=np.uint8),
    )
    mask = cv2.bitwise_or(lower_red, upper_red)
    # Tutup lubang kecil pada objek lalu hilangkan noise di sekelilingnya.
    kernel = np.ones((5, 5), dtype=np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

    contours, _ = cv2.findContours(
        mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    if not contours:
        return None

    # Lacak kontur merah terbesar hanya jika ukurannya cukup besar.
    largest_contour = max(contours, key=cv2.contourArea)
    if cv2.contourArea(largest_contour) < MIN_OBJECT_AREA:
        return None

    return cv2.boundingRect(largest_contour)


class RedBoxTrackingNode(Node):
    def __init__(self) -> None:
        super().__init__("red_box_tracking")

        # Parameter dapat diubah saat node dijalankan lewat argumen ROS.
        self.declare_parameter("camera_index", 0)
        self.declare_parameter("show_window", True)
        self.declare_parameter("kp", 0.20)
        self.declare_parameter("ki", 0.001)
        self.declare_parameter("kd", 0.002)
        self.declare_parameter("max_pwm", 60)
        self.declare_parameter("min_pwm", 35)
        self.declare_parameter("center_tolerance", CENTER_TOLERANCE)
        self.declare_parameter("loop_rate_hz", 30.0)

        camera_index = self.get_parameter("camera_index").value
        self.show_window = bool(self.get_parameter("show_window").value)
        self.kp = float(self.get_parameter("kp").value)
        self.ki = float(self.get_parameter("ki").value)
        self.kd = float(self.get_parameter("kd").value)
        self.max_pwm = int(self.get_parameter("max_pwm").value)
        self.min_pwm = int(self.get_parameter("min_pwm").value)
        self.center_tolerance = int(
            self.get_parameter("center_tolerance").value
        )
        loop_rate_hz = float(self.get_parameter("loop_rate_hz").value)

        # Tolak konfigurasi yang dapat menghasilkan perintah atau timer tidak valid.
        if not 1 <= self.max_pwm <= 255:
            raise ValueError("Parameter max_pwm harus berada di antara 1 dan 255.")
        if not 0 <= self.min_pwm <= self.max_pwm:
            raise ValueError("Parameter min_pwm harus di antara 0 dan max_pwm.")
        if self.center_tolerance < 0:
            raise ValueError("Parameter center_tolerance tidak boleh negatif.")
        if loop_rate_hz <= 0:
            raise ValueError("Parameter loop_rate_hz harus lebih besar dari 0.")

        # Node mengirim perintah PWM ke bridge dan membaca kamera yang dipilih.
        self.publisher = self.create_publisher(Int16, COMMAND_TOPIC, 10)
        self.camera = cv2.VideoCapture(camera_index)
        if not self.camera.isOpened():
            self.camera.release()
            raise RuntimeError(f"Kamera index {camera_index} tidak dapat dibuka.")

        # Simpan keadaan PID agar error antar-frame dapat dihitung.
        self.integral = 0.0
        self.previous_error: float | None = None
        self.previous_time: float | None = None
        self.timer = self.create_timer(1.0 / loop_rate_hz, self.process_frame)

        self.get_logger().info(
            f"Tracking berjalan; mengirim PWM lateral ke {COMMAND_TOPIC}."
        )

    def publish_pwm(self, pwm: int) -> None:
        # Batasi nilai pesan agar sesuai rentang PWM dan aman untuk firmware.
        message = Int16()
        message.data = max(-self.max_pwm, min(self.max_pwm, int(pwm)))
        self.publisher.publish(message)

    def reset_pid(self) -> None:
        # Mulai ulang riwayat PID saat target hilang atau sudah berada di tengah.
        self.integral = 0.0
        self.previous_error = None
        self.previous_time = None

    def calculate_pwm(self, error: float, now: float) -> int:
        # Jangan gerakkan robot jika posisi target sudah dalam toleransi tengah.
        if abs(error) <= self.center_tolerance:
            self.reset_pid()
            return 0

        dt = (
            now - self.previous_time
            if self.previous_time is not None
            else 0.0
        )
        derivative = 0.0
        if dt > 0.0 and self.previous_error is not None:
            derivative = (error - self.previous_error) / dt

        candidate_integral = self.integral + error * dt
        output = (
            self.kp * error
            + self.ki * candidate_integral
            + self.kd * derivative
        )
        # Hindari integral terus bertambah ketika keluaran PID melewati batas.
        if -self.max_pwm <= output <= self.max_pwm:
            self.integral = candidate_integral

        output = (
            self.kp * error
            + self.ki * self.integral
            + self.kd * derivative
        )
        self.previous_error = error
        self.previous_time = now
        pwm = round(output)
        # Atasi PWM kecil yang mungkin belum cukup kuat untuk mulai menggerakkan motor.
        if pwm != 0 and abs(pwm) < self.min_pwm:
            pwm = self.min_pwm if pwm > 0 else -self.min_pwm
        return max(-self.max_pwm, min(self.max_pwm, pwm))

    def process_frame(self) -> None:
        success, frame = self.camera.read()
        if not success:
            # Hentikan motor sebelum melaporkan kamera yang gagal membaca frame.
            self.publish_pwm(0)
            self.get_logger().error("Gagal membaca frame; motor dihentikan.")
            raise RuntimeError("Kamera berhenti mengirim frame.")

        # Garis ini menjadi acuan untuk mengukur posisi horizontal objek.
        frame_height, frame_width = frame.shape[:2]
        center_x = frame_width // 2
        cv2.line(
            frame,
            (center_x, 0),
            (center_x, frame_height - 1),
            (255, 0, 0),
            thickness=2,
        )

        box = find_red_box(frame)
        now = time.monotonic()
        if box is None:
            # Tanpa target, jangan gunakan keluaran PID dari frame sebelumnya.
            self.reset_pid()
            self.publish_pwm(0)
            status = "Kotak merah tidak terdeteksi - STOP"
            color = (0, 0, 255)
        else:
            x, y, width, height = box
            box_center = (x + width // 2, y + height // 2)
            # Error positif berarti kotak berada di kanan titik tengah gambar.
            error = float(box_center[0] - center_x)
            pwm = self.calculate_pwm(error, now)
            self.publish_pwm(pwm)

            cv2.rectangle(
                frame,
                (x, y),
                (x + width, y + height),
                TRACKING_BOX_COLOR,
                2,
            )
            cv2.circle(frame, box_center, 5, (0, 0, 255), -1)

            if pwm == 0:
                status = "Sejajar - STOP"
                color = (0, 255, 0)
            else:
                status = f"Error X: {error:.0f}px  PWM X: {pwm}"
                color = (0, 255, 255)

        cv2.putText(
            frame,
            status,
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            color,
            2,
            cv2.LINE_AA,
        )
        if self.show_window:
            cv2.imshow(WINDOW_NAME, frame)
            cv2.waitKey(1)

    def stop(self) -> None:
        # Kirim perintah berhenti sebelum melepas kamera saat node dimatikan.
        self.publish_pwm(0)
        self.camera.release()
        if self.show_window:
            cv2.destroyAllWindows()


def main(args: list[str] | None = None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = RedBoxTrackingNode()
        # Proses callback kamera dan timer sampai ROS meminta node berhenti.
        rclpy.spin(node)
    finally:
        if node is not None:
            node.stop()
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
