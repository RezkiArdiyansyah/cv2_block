# Tutorial: Menjalankan node ROS 2 secara terpisah

Panduan ini untuk menjalankan dan mengatur node tanpa `run_all.sh`. Contoh
perintah mengasumsikan proyek ada di `~/cv2_block`, ROS 2 Humble sudah terpasang,
dan board Arduino terhubung ke komputer Linux/RDK X3 atau diteruskan ke WSL
melalui USBIPD.

## 1. Build paket satu kali

Jalankan di terminal Linux. Jika folder proyek berada di lokasi lain, ganti
`$HOME/cv2_block` dengan lokasi folder yang berisi `setup.py` dan `package.xml`.

```bash
source /opt/ros/humble/setup.bash
mkdir -p "$HOME/ros2_ws_cv2_block/src"
ln -s "$HOME/cv2_block" "$HOME/ros2_ws_cv2_block/src/cv2_block"
cd "$HOME/ros2_ws_cv2_block"
colcon build --symlink-install --packages-select cv2_block
```

Jika perintah `ln -s` melaporkan bahwa tujuan sudah ada, jangan jalankan ulang
perintah itu. Pastikan tautan
`$HOME/ros2_ws_cv2_block/src/cv2_block` mengarah ke folder proyek yang benar,
lalu lanjutkan build.

Setiap kali membuka terminal baru untuk menjalankan node, muat environment ROS
dan paket:

```bash
source /opt/ros/humble/setup.bash
source "$HOME/ros2_ws_cv2_block/install/setup.bash"
```

Setelah mengubah kode, build ulang dari workspace:

```bash
cd "$HOME/ros2_ws_cv2_block"
colcon build --symlink-install --packages-select cv2_block
```

## 2. Periksa dan jalankan kamera

Jika kamera USB terhubung ke Windows dan ROS 2 berjalan di WSL, teruskan
kamera dengan USBIPD. Periksa VID:PID kamera di PowerShell Windows:

```powershell
usbipd list
```

Untuk C922, VID:PID-nya `046d:085c`. Jika statusnya `Not shared`, buka
PowerShell sebagai Administrator lalu bind kamera:

```powershell
$device = usbipd list | Select-String '046d:085c' | Select-Object -First 1
if (-not $device) { throw 'Kamera C922 (046d:085c) tidak ditemukan.' }
$busid = ($device.ToString().Trim() -split '\s+')[0]
usbipd bind --busid $busid
```

Jika sudah `Shared`, lewati bind. Di PowerShell biasa, attach kamera jika
statusnya belum `Attached`:

```powershell
$device = usbipd list | Select-String '046d:085c' | Select-Object -First 1
if (-not $device) { throw 'Kamera C922 (046d:085c) tidak ditemukan.' }
$busid = ($device.ToString().Trim() -split '\s+')[0]
usbipd attach --wsl --busid $busid
```

Di WSL, periksa node video dan nama perangkatnya:

```bash
ls /dev/video*
v4l2-ctl --list-devices
```

Node `tracking_node` membuka kamera berdasarkan indeks OpenCV. C922 biasanya
muncul sebagai `/dev/video0` dan `/dev/video1`; mulai dengan indeks `0`. Jika
tidak berhasil, cocokkan indeks dengan perangkat yang ditampilkan `v4l2-ctl`:

```bash
ros2 run cv2_block tracking_node --ros-args -p camera_index:=0
```

Node menampilkan jendela pratinjau dan menerbitkan perintah PWM ke topik
`/robot/strafe_pwm`. Untuk menghentikan node, tekan `Ctrl+C`.
Jika `serial_bridge` juga sedang aktif, perintah tersebut dapat menggerakkan
robot; angkat roda saat pengujian.

> Node menggunakan `cv2.imshow`, jadi perlu sesi desktop/grafis yang dapat
> menampilkan jendela. Jika kamera tidak dapat dibuka, coba indeks lain yang
> sesuai. Kamera CSI mungkin memerlukan konfigurasi atau pipeline kamera khusus
> pada sistem RDK.

Untuk menjalankan tanpa jendela pratinjau, misalnya dari SSH atau service
systemd, atur parameter `show_window` ke `false`:

```bash
ros2 run cv2_block tracking_node --ros-args \
  -p camera_index:=8 \
  -p show_window:=false
```

## 3. Jalankan bridge serial secara terpisah

Tutup Arduino Serial Monitor sebelum membuka bridge. Jika board muncul sebagai
`COM17` di Windows dan ROS 2 berjalan di WSL, teruskan perangkat USB ke WSL
terlebih dahulu. `COM17` hanya nama port di Windows; jangan gunakan `COM17`
sebagai nilai `serial_port` di WSL.

Di PowerShell Windows, cari perangkat COM17 berdasarkan VID:PID `16c0:0483`:

```powershell
usbipd list
```

Perangkat COM17 terlihat sebagai `16c0:0483`. `BUSID` dapat berubah setiap kali
USB tersambung kembali, jadi ambil nilainya dari baris `16c0:0483` yang terbaru.
Skrip `attach_usbipd.ps1` juga mengenali perangkat ini.

Jika statusnya `Not shared`, buka PowerShell sebagai Administrator dan bind
perangkat menggunakan `BUSID` yang diambil dari baris COM17:

```powershell
$device = usbipd list | Select-String '16c0:0483' | Select-Object -First 1
if (-not $device) { throw 'Perangkat COM17 (16c0:0483) tidak ditemukan.' }
$busid = ($device.ToString().Trim() -split '\s+')[0]
usbipd bind --busid $busid
```

Kembali ke PowerShell biasa lalu attach perangkat ke WSL:

```powershell
$device = usbipd list | Select-String '16c0:0483' | Select-Object -First 1
if (-not $device) { throw 'Perangkat COM17 (16c0:0483) tidak ditemukan.' }
$busid = ($device.ToString().Trim() -split '\s+')[0]
usbipd attach --wsl --busid $busid
```

Di terminal WSL, cari nama port Linux yang muncul:

```bash
ls /dev/ttyACM* /dev/ttyUSB*
```

Jalankan bridge dengan port Linux yang ditemukan, misalnya:

```bash
ros2 run cv2_block serial_bridge --ros-args \
  -p serial_port:=/dev/ttyACM0 \
  -p baud_rate:=115200
```

`serial_port` dan `baud_rate` adalah parameter ROS node. Ganti `/dev/ttyACM0`
dengan nama port Linux yang benar. Untuk menemukan identitas USB yang lebih
stabil, jika tersedia:

```bash
ls -l /dev/serial/by-id/
```

Kemudian gunakan path `/dev/serial/by-id/...` sebagai nilai
`serial_port`. Jika akses port ditolak, tambahkan akun ke grup serial lalu
keluar-masuk kembali ke sesi Linux:

```bash
sudo usermod -aG dialout "$USER"
```

## 4. Jalankan dua node secara manual

Buka dua terminal. Muat environment ROS dan paket pada **masing-masing**
terminal menggunakan perintah di bagian 1.

Terminal pertama menjalankan bridge:

```bash
ros2 run cv2_block serial_bridge --ros-args \
  -p serial_port:=/dev/ttyACM0 \
  -p baud_rate:=115200
```

Terminal kedua menjalankan kamera dan pelacakan:

```bash
ros2 run cv2_block tracking_node --ros-args -p camera_index:=0
```

Jangan menjalankan tracking bersama bridge jika belum siap menggerakkan robot:
tracking mengirim perintah motor saat target merah terdeteksi. Saat pengujian
awal, angkat roda robot dari lantai dan siapkan cara untuk memutus daya motor.

## 5. Atur parameter tracking

Parameter diberikan setelah `--ros-args -p`. Contoh pengaturan kamera, PID,
batas PWM, toleransi tengah, dan frekuensi loop:

```bash
ros2 run cv2_block tracking_node --ros-args \
  -p camera_index:=0 \
  -p show_window:=true \
  -p kp:=0.20 \
  -p ki:=0.001 \
  -p kd:=0.002 \
  -p max_pwm:=60 \
  -p min_pwm:=35 \
  -p center_tolerance:=20 \
  -p loop_rate_hz:=30.0
```

Parameter yang tersedia:

| Parameter | Default | Keterangan |
| --- | ---: | --- |
| `camera_index` | `0` | Indeks kamera OpenCV. |
| `show_window` | `true` | Tampilkan preview; gunakan `false` jika tidak ada display grafis. |
| `kp` | `0.20` | Gain proportional PID. |
| `ki` | `0.001` | Gain integral PID. |
| `kd` | `0.002` | Gain derivative PID. |
| `max_pwm` | `60` | Batas PWM tracking; harus `1` sampai `255`. |
| `min_pwm` | `35` | PWM minimum gerak; harus `0` sampai `max_pwm`. |
| `center_tolerance` | `20` | Selisih posisi dalam piksel yang dianggap berada di tengah; tidak boleh negatif. |
| `loop_rate_hz` | `30.0` | Frekuensi pemrosesan kamera; harus lebih besar dari nol. |

Sesuaikan gain dan PWM perlahan dengan roda terangkat. Arah gerak positif dan
negatif perlu diperiksa pada robot sebenarnya.

## 6. Periksa topik ROS

Saat node berjalan, periksa node dan topik:

```bash
ros2 node list
ros2 topic list
ros2 topic echo /robot/strafe_pwm
```

Untuk menguji bahwa bridge menerima pesan tanpa memberi perintah gerak,
terbitkan nilai nol dari terminal lain yang sudah memuat environment ROS:

```bash
ros2 topic pub --once /robot/strafe_pwm std_msgs/msg/Int16 "{data: 0}"
```

Firmware board juga menghentikan motor jika tidak menerima perintah valid
selama 500 ms. Tekan `Ctrl+C` untuk menghentikan node; bridge dan tracking
mengirim perintah nol saat dimatikan dengan normal.

## 7. Variabel environment dan parameter node

Variabel environment shell dan parameter ROS adalah dua hal berbeda:

- `ARDUINO_PORT` dipakai oleh `run_all.sh` untuk memilih port serial Linux,
  misalnya `/dev/ttyACM0` setelah USBIPD meneruskan board ke WSL. Nama port
  Windows seperti `COM17` tidak digunakan langsung di WSL. `MEGA_PORT` masih
  didukung sebagai alias lama. Saat menjalankan `serial_bridge` langsung,
  tentukan port dengan parameter `-p serial_port:=...`.
- `ROS2_WS` mengubah lokasi workspace yang dipakai oleh `run_all.sh`. Tanpa
  variabel ini, runner memakai `~/ros2_ws_cv2_block`. Saat menjalankan node
  langsung, source file `install/setup.bash` dari workspace yang dipakai.
- `CAMERA_INDEX` mengatur indeks kamera yang dipakai oleh `run_all.sh`.
  Default-nya `8`; gunakan `CAMERA_INDEX=0` untuk kamera WSL yang teruji pada
  indeks 0.
- `camera_index`, gain PID, batas PWM, dan parameter lainnya adalah parameter
  node ROS, bukan environment variable.

Contoh mengatur environment hanya untuk satu perintah runner:

```bash
ROS2_WS="$HOME/ros2_ws_robot" \
ARDUINO_PORT=/dev/ttyACM0 \
CAMERA_INDEX=0 \
TRACKING_SHOW_WINDOW=false \
bash "$HOME/cv2_block/run_all.sh"
```

Contoh mengatur variabel shell untuk beberapa perintah di terminal yang sama:

```bash
export ROS2_WS="$HOME/ros2_ws_cv2_block"
export ARDUINO_PORT=/dev/ttyACM0
```

`export` tersebut tidak menggantikan parameter `serial_port` ketika node
`serial_bridge` dijalankan secara langsung.
