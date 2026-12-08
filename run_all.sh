#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROS_SETUP="/opt/ros/humble/setup.bash"
WORKSPACE="${ROS2_WS:-$HOME/ros2_ws_cv2_block}"
PACKAGE_PATH="$WORKSPACE/src/cv2_block"

if [[ ! -f "$ROS_SETUP" ]]; then
  echo "ROS 2 Humble tidak ditemukan di $ROS_SETUP." >&2
  exit 1
fi

# Script setup ROS dapat membaca variabel opsional yang belum diatur.
set +u
source "$ROS_SETUP"
set -u

# Pastikan perintah ROS dan modul Python yang dibutuhkan sudah tersedia.
for command in colcon ros2; do
  if ! command -v "$command" >/dev/null 2>&1; then
    echo "Perintah '$command' tidak ditemukan. Periksa instalasi ROS 2." >&2
    exit 1
  fi
done

if ! python3 -c "import cv2, numpy, rclpy, serial, std_msgs" >/dev/null 2>&1; then
  echo "Dependensi Python belum tersedia. Pasang python3-opencv," \
       "python3-numpy, python3-serial, dan paket ROS 2 Humble." >&2
  exit 1
fi

# Gunakan workspace khusus dan tautkan sumber proyek tanpa menyalin file.
mkdir -p "$WORKSPACE/src"
if [[ -e "$PACKAGE_PATH" || -L "$PACKAGE_PATH" ]]; then
  if [[ "$(realpath "$PACKAGE_PATH")" != "$SCRIPT_DIR" ]]; then
    echo "Lokasi $PACKAGE_PATH sudah dipakai oleh folder proyek lain." >&2
    echo "Atur workspace lain, misalnya: ROS2_WS=~/ros2_ws_robot bash run_all.sh" >&2
    exit 1
  fi
else
  ln -s "$SCRIPT_DIR" "$PACKAGE_PATH"
fi

# Pilih port serial Linux; MEGA_PORT tetap didukung sebagai alias lama.
ARDUINO_PORT="${ARDUINO_PORT:-${MEGA_PORT:-}}"
if [[ "$ARDUINO_PORT" =~ ^[Cc][Oo][Mm][0-9]+$ ]]; then
  echo "'$ARDUINO_PORT' adalah nama port Windows, bukan port WSL." >&2
  echo "Attach board dengan USBIPD lalu gunakan ARDUINO_PORT=/dev/ttyACM0." >&2
  exit 1
fi

if [[ -z "$ARDUINO_PORT" ]]; then
  ports=()
  for candidate in /dev/ttyACM* /dev/ttyUSB*; do
    [[ -e "$candidate" ]] && ports+=("$candidate")
  done

  if [[ ${#ports[@]} -eq 1 ]]; then
    ARDUINO_PORT="${ports[0]}"
  elif [[ ${#ports[@]} -eq 0 ]]; then
    echo "Port serial board tidak ditemukan. Pastikan USBIPD sudah attach ke WSL." >&2
    echo "Atur ARDUINO_PORT ke port Linux, misalnya /dev/ttyACM0." >&2
    exit 1
  else
    echo "Lebih dari satu port serial ditemukan: ${ports[*]}" >&2
    echo "Tentukan board dengan ARDUINO_PORT=/dev/ttyACM0." >&2
    exit 1
  fi
fi

if [[ ! -e "$ARDUINO_PORT" ]]; then
  echo "Port serial '$ARDUINO_PORT' tidak ditemukan." >&2
  exit 1
fi
if [[ ! -r "$ARDUINO_PORT" || ! -w "$ARDUINO_PORT" ]]; then
  echo "Tidak punya akses ke $ARDUINO_PORT. Periksa izin serial/dialout." >&2
  exit 1
fi

# Bangun paket lalu muat executable ROS yang baru dibuat.
cd "$WORKSPACE"
colcon build --symlink-install --packages-select cv2_block
set +u
source "$WORKSPACE/install/setup.bash"
set -u

# Jalankan bridge dan tracking sebagai proses bersamaan.
echo "Menjalankan board melalui $ARDUINO_PORT. Tekan Ctrl+C untuk berhenti."
TRACKING_SHOW_WINDOW="${TRACKING_SHOW_WINDOW:-true}"
CAMERA_INDEX="${CAMERA_INDEX:-8}"
ros2 run cv2_block serial_bridge --ros-args \
  -p "serial_port:=$ARDUINO_PORT" -p baud_rate:=115200 &
BRIDGE_PID=$!
TRACKING_PID=""

# Hentikan node pendamping jika salah satu proses berhenti atau pengguna menekan Ctrl+C.
cleanup() {
  trap - EXIT INT TERM
  for pid in "$TRACKING_PID" "$BRIDGE_PID"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill -INT "$pid" 2>/dev/null || true
    fi
  done
  for pid in "$TRACKING_PID" "$BRIDGE_PID"; do
    if [[ -n "$pid" ]]; then
      wait "$pid" 2>/dev/null || true
    fi
  done
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

sleep 1
if ! kill -0 "$BRIDGE_PID" 2>/dev/null; then
  wait "$BRIDGE_PID" || true
  echo "Serial bridge gagal dijalankan." >&2
  exit 1
fi

ros2 run cv2_block tracking_node --ros-args \
  -p "camera_index:=$CAMERA_INDEX" \
  -p "show_window:=$TRACKING_SHOW_WINDOW" &
TRACKING_PID=$!

if wait -n "$BRIDGE_PID" "$TRACKING_PID"; then
  status=0
else
  status=$?
fi

echo "Salah satu node berhenti; menutup node lainnya."
exit "$status"
