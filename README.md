# Pemusatan visual dengan ROS 2 dan Arduino Mega

Node ROS 2 mendeteksi area merah terbesar dan menghitung selisih posisi piksel
horizontalnya terhadap tengah gambar untuk menghasilkan perintah PWM geser
dengan tanda positif atau negatif. Node menerbitkan pesan `std_msgs/msg/Int16`
ke topik `/robot/strafe_pwm`; nilai positif berarti arah X positif pada
`kinematikaGerak()`. Node `serial_bridge` meneruskan nilai tersebut sebagai
baris teks bertanda lewat USB serial ke Arduino Mega 2560. Jika kotak sudah
dalam batas toleransi tengah, tidak terdeteksi, atau node dihentikan, perintah
nol dikirim ke board.

PID menggunakan umpan balik posisi visual, bukan umpan balik RPM roda yang
diukur. Rangkaian dan kode saat ini tidak menggunakan encoder roda. Sesuaikan
gain PID dan batas PWM dengan robot yang digunakan. Saat pengujian awal,
angkat roda robot dan siapkan tombol berhenti darurat.

## Komputer host ROS 2 Humble (Ubuntu 22.04)

Letakkan folder proyek ini di `~/ros2_ws/src/cv2_block`. Pasang ROS 2 Humble,
OpenCV, NumPy, pyserial, dan colcon. Dari folder `~/ros2_ws`, muat lingkungan
ROS 2 lalu bangun paket:

```bash
source /opt/ros/humble/setup.bash
sudo apt install python3-colcon-common-extensions python3-opencv python3-numpy python3-serial
colcon build --packages-select cv2_block
source install/setup.bash
```

Jalankan bridge serial (ganti nama perangkat jika diperlukan), lalu jalankan
node pelacak pada terminal lain yang juga sudah memuat lingkungan ROS 2:

```bash
ros2 run cv2_block serial_bridge --ros-args -p serial_port:=/dev/ttyACM0 -p baud_rate:=115200
ros2 run cv2_block tracking_node
```

Node menerima parameter ROS `camera_index`, `kp`, `ki`, `kd`, `max_pwm`,
`min_pwm`, `center_tolerance`, dan `loop_rate_hz`. Contoh:

```bash
ros2 run cv2_block tracking_node --ros-args -p kp:=0.2 -p ki:=0.001 -p kd:=0.002 -p max_pwm:=60
```

## Firmware Arduino Mega 2560

Sketch `teensy_microros/teensy_microros.ino` menggunakan serial biasa pada
115200 baud dan tidak memerlukan library micro-ROS. Bridge mengirim satu angka
PWM bertanda (`-255` sampai `255`) diakhiri newline; Mega menggerakkan motor
dan menghentikannya jika perintah tidak diterima selama 500 ms.

Pastikan port serial cocok dengan sistem operasi, dan tutup Serial Monitor
sebelum menjalankan bridge karena satu port hanya dapat dibuka satu aplikasi.
Proyek PlatformIO Teensy 4.1 di
`C:\Users\MSI\Documents\PlatformIO\Projects\Teensy4.1` tetap terpisah dan masih
menggunakan `micro_ros_platformio`.

## Menjalankan semuanya

Upload sketch ke Mega 2560 satu kali melalui Arduino IDE. Setelah ROS 2 Humble
dan dependensi terpasang, sambungkan Mega ke Ubuntu/WSL, tutup Serial Monitor,
lalu jalankan dari terminal Ubuntu/WSL:

```bash
bash "/mnt/d/Projek Coding/cv2_block/run_all.sh"
```

Script membangun paket, memilih satu-satunya port board yang terdeteksi, lalu
menjalankan `serial_bridge` dan `tracking_node` bersamaan. Runner memilih
kamera dengan indeks OpenCV `8` secara default. Ubah indeks tanpa mengedit
script dengan `CAMERA_INDEX`; contohnya, indeks `0` untuk webcam di WSL. Jika
ada beberapa port serial, tentukan port Linux secara eksplisit. Di WSL, nama
port Windows seperti `COM17` harus diteruskan melalui USBIPD dahulu, lalu
gunakan perangkat seperti `/dev/ttyACM0`:

```bash
ARDUINO_PORT=/dev/ttyACM0 CAMERA_INDEX=0 \
  bash "/mnt/d/Projek Coding/cv2_block/run_all.sh"
```

Secara default runner menampilkan jendela preview. Untuk menjalankannya tanpa
display grafis, atur `TRACKING_SHOW_WINDOW=false`; pada systemd, tambahkan
`Environment=TRACKING_SHOW_WINDOW=false` ke unit service.

Tekan `Ctrl+C` untuk menghentikan node. Saat memakai WSL, port USB board harus
sudah diteruskan ke WSL dan bisa diakses oleh pengguna. `MEGA_PORT` tetap
didukung sebagai alias lama untuk `ARDUINO_PORT`.

File `teensy.cpp` lama kini mempertahankan pin enable motor dalam kondisi LOW
dan tidak mengirim perintah gerak.

Pastikan nama perangkat USB dan arah putaran motor saat roda robot terangkat
sebelum robot dijalankan di lantai. Jika PWM positif menggerakkan robot
menjauhi target, balik tanda perintah X di node host atau periksa kembali
kabel arah motor.
