from setuptools import setup


package_name = "cv2_block"

setup(
    name=package_name,
    version="0.1.0",
    packages=[],
    # Modul node yang dipasang bersama paket ROS ini.
    py_modules=["tracking", "serial_bridge"],
    # Daftarkan paket dan manifest agar bisa ditemukan oleh ROS 2.
    data_files=[
        (
            "share/ament_index/resource_index/packages",
            ["resource/cv2_block"],
        ),
        ("share/cv2_block", ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Project Maintainer",
    maintainer_email="maintainer@example.invalid",
    description="Red-box visual PID tracking and Mega serial motor control.",
    license="UNLICENSED",
    # Perintah yang tersedia setelah paket dibangun dan di-source.
    entry_points={
        "console_scripts": [
            "tracking_node = tracking:main",
            "serial_bridge = serial_bridge:main",
        ],
    },
)
