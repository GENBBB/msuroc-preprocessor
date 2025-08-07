import os
import csv
import shutil
from datetime import datetime

# Конфигурационные параметры
CAMERA_PARAMS = {
    "cam0": {
        "intrinsics": [190.97847715128717, 190.9733070521226, 254.93170605935475, 256.8974428996504],
        "distortion": [0.0034823894022493434, 0.0007150348452162257, -0.0020532361418706202, 0.00020293673591811182],
        "resolution": [512, 512]
    },
    "cam1": {
        "intrinsics": [190.44236969414825, 190.4344384721956, 252.59949716835982, 254.91723064636983],
        "distortion": [0.0034003170790442797, 0.001766278153469831, -0.00266312569781606, 0.0003299517423931039],
        "resolution": [512, 512]
    }
}

MSUROC_YAML_CONTENT = """accelerometer_noise_density: 0.2
gyroscope_noise_density: 0.016968
accelerometer_random_walk: 0.003
gyroscope_random_walk: 0.000019393
integration_sigma: 0.316227
"""

CAMCHAIN_YAML_CONTENT = """cam0:
  T_cam_imu:
  - [-0.9995250378696743, 0.029615343885863205, -0.008522328211654736, 0.04727988224914392]
  - [0.0075019185074052044, -0.03439736061393144, -0.9993800792498829, -0.047443232143367084]
  - [-0.02989013031643309, -0.998969345370175, 0.03415885127385616, -0.0681999605066297]
  - [0.0, 0.0, 0.0, 1.0]
  cam_overlaps: [1]
  camera_model: pinhole
  distortion_coeffs: [0.0034823894022493434, 0.0007150348452162257, -0.0020532361418706202,
    0.00020293673591811182]
  distortion_model: equidistant
  intrinsics: [190.97847715128717, 190.9733070521226, 254.93170605935475, 256.8974428996504]
  resolution: [512, 512]
  rostopic: /cam0/image_raw
cam1:
  T_cam_imu:
  - [-0.9995110484978581, 0.030299116376600627, -0.0077218830287333565, -0.053697434688869734]
  - [0.008104079263822521, 0.012511643720192351, -0.9998888851620987, -0.046131737923635924]
  - [-0.030199136245891378, -0.9994625667418545, -0.012751072573940885, -0.07149261284195751]
  - [0.0, 0.0, 0.0, 1.0]
  T_cn_cnm1:
  - [0.9999994457734953, -0.0008233639921576076, -0.0006561436136444361, -0.10106110275180535]
  - [0.0007916877528168117, 0.9988994619156757, -0.04689603624058988, -0.0019764575873431013]
  - [0.0006940340102242531, 0.04689549078870055, 0.9988995601463054, -0.0011756424802046581]
  - [0.0, 0.0, 0.0, 1.0]
  cam_overlaps: [0]
  camera_model: pinhole
  distortion_coeffs: [0.0034003170790442797, 0.001766278153469831, -0.00266312569781606,
    0.0003299517423931039]
  distortion_model: equidistant
  intrinsics: [190.44236969414825, 190.4344384721956, 252.59949716835982, 254.91723064636983]
  resolution: [512, 512]
  rostopic: /cam1/image_raw
"""


def create_directory_structure(output_path):
    """Создает необходимую структуру папок в выходной директории"""
    seq_path = os.path.join(output_path, "seq1", "mav0")
    paths = {
        "root": seq_path,
        "cam0": os.path.join(seq_path, "cam0"),
        "cam1": os.path.join(seq_path, "cam1"),
        "cam0_data": os.path.join(seq_path, "cam0", "data"),
        "cam1_data": os.path.join(seq_path, "cam1", "data"),
    }

    for path in paths.values():
        os.makedirs(path, exist_ok=True)

    return paths


def write_camera_configs(paths):
    """Создает файлы конфигурации камер"""
    for cam in ["cam0", "cam1"]:
        params = CAMERA_PARAMS[cam]
        camera_txt_path = os.path.join(paths[cam], "camera.txt")

        with open(camera_txt_path, "w") as f:
            f.write(f"{' '.join(map(str, params['intrinsics']))} ")
            f.write(f"{' '.join(map(str, params['distortion']))}\n")
            f.write(f"{params['resolution'][0]} {params['resolution'][1]}\n")
            f.write("crop\n")
            f.write(f"{params['resolution'][0]} {params['resolution'][1]}\n")


def write_msuroc_configs(paths):
    """Создает IMU калибровочные файлы"""
    for cam in ["cam0", "cam1"]:
        msuroc_path = os.path.join(paths[cam], "msuroc.yaml")
        with open(msuroc_path, "w") as f:
            f.write(MSUROC_YAML_CONTENT)


def write_camchain_config(paths):
    """Создает файл преобразований между камерами и IMU"""
    camchain_path = os.path.join(paths["root"], "camchain.yaml")
    with open(camchain_path, "w") as f:
        f.write(CAMCHAIN_YAML_CONTENT)


def parse_image_timestamp(filename):
    """Парсит временную метку из имени файла изображения"""
    parts = filename.split('_')
    if len(parts) < 3:
        return None

    date_str = parts[0]
    time_str = parts[1]
    micro_str = parts[2].split('.')[0]

    # Форматируем в стандартный вид datetime
    dt_str = f"{date_str} {time_str.replace('-', ':')}.{micro_str}"
    return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S.%f")


def datetime_to_nanoseconds(dt):
    """Конвертирует datetime в наносекунды с начала эпохи Unix"""
    epoch = datetime(1970, 1, 1)
    delta = dt - epoch
    return int(delta.total_seconds() * 1e9)


def process_camera_images(input_path, paths, camera_name, source_folder):
    """Обрабатывает изображения для одной камеры"""
    source_path = os.path.join(input_path, source_folder)
    dest_path = paths[f"{camera_name}_data"]
    times_file_path = os.path.join(paths[camera_name], "times.txt")

    if not os.path.exists(source_path):
        print(f"Предупреждение: Папка {source_path} не найдена")
        return

    image_times = []

    for filename in os.listdir(source_path):
        if not filename.lower().endswith((".jpg", ".jpeg", ".png")):
            continue

        dt = parse_image_timestamp(filename)
        if not dt:
            print(f"Пропущен файл с неверным форматом времени: {filename}")
            continue

        # Конвертируем время и копируем файл
        ns = datetime_to_nanoseconds(dt)
        seconds = (ns / 1e9)
        new_name = f"{ns}.jpeg"

        shutil.copy2(
            os.path.join(source_path, filename),
            os.path.join(dest_path, new_name)
        )
        image_times.append((ns, seconds))

    # Сортируем и сохраняем временные метки
    if image_times:
        image_times.sort()
        with open(times_file_path, "w") as f:
            for ns, sec in image_times:
                f.write(f"{ns} {sec:.9f}\n")
    else:
        print(f"Предупреждение: Для камеры {camera_name} не найдено изображений")


def convert_imu_units(row):
    """Конвертирует сырые IMU данные в физические единицы"""
    try:
        # Конвертация гироскопа: mrad/s -> rad/s
        gyro_x = float(row['xgyro']) / 1000.0
        gyro_y = float(row['ygyro']) / 1000.0
        gyro_z = float(row['zgyro']) / 1000.0

        # Конвертация акселерометра: mG -> m/s² (1G = 9.80665 м/с²)
        accel_x = float(row['xacc']) * 0.00980665
        accel_y = float(row['yacc']) * 0.00980665
        accel_z = float(row['zacc']) * 0.00980665

        return gyro_x, gyro_y, gyro_z, accel_x, accel_y, accel_z
    except KeyError as e:
        print(f"Ошибка: Отсутствует ключ в данных IMU - {e}")
        return None
    except ValueError as e:
        print(f"Ошибка преобразования IMU данных: {e}")
        return None


def process_imu_data(input_path, paths):
    """Обрабатывает и сохраняет IMU данные"""
    csv_path = os.path.join(input_path, "file.csv")
    if not os.path.exists(csv_path):
        print(f"Ошибка: IMU файл {csv_path} не найден")
        return

    imu_records = []

    with open(csv_path, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                # Парсим время из CSV
                dt = datetime.strptime(row['datetime'], "%Y-%m-%d %H:%M:%S.%f")
                ns = datetime_to_nanoseconds(dt)

                # Конвертируем единицы измерения
                converted = convert_imu_units(row)
                if converted is None:
                    continue

                gyro_x, gyro_y, gyro_z, accel_x, accel_y, accel_z = converted
                imu_records.append((ns, gyro_x, gyro_y, gyro_z, accel_x, accel_y, accel_z))
            except ValueError as e:
                print(f"Ошибка парсинга времени IMU: {e}")

    # Сортируем записи по времени
    if imu_records:
        imu_records.sort(key=lambda x: x[0])

        # Сохраняем для обеих камер
        for cam in ["cam0", "cam1"]:
            imu_path = os.path.join(paths[cam], "imu.txt")
            with open(imu_path, "w") as f:
                for record in imu_records:
                    f.write(f"{record[0]} {record[1]} {record[2]} {record[3]} "
                            f"{record[4]} {record[5]} {record[6]}\n")
    else:
        print("Предупреждение: Не найдено записей IMU для обработки")


def create_euroc_structure(input_path, output_path):
    """Основная функция для создания структуры Euroc MAV"""
    # Создаем структуру папок в выходной директории
    paths = create_directory_structure(output_path)

    # Пишем конфигурационные файлы
    write_camera_configs(paths)
    write_msuroc_configs(paths)
    write_camchain_config(paths)

    # Обрабатываем изображения из входной директории
    process_camera_images(input_path, paths, "cam0", "frames1")
    process_camera_images(input_path, paths, "cam1", "frames2")

    # Обрабатываем IMU данные из входной директории
    process_imu_data(input_path, paths)

def main():
    input_path = 'msuroc_raw'
    output_path = 'msuroc'

    create_euroc_structure(input_path, output_path)
    print("Конвертация в формат Euroc MAV успешно завершена!")

if __name__ == "__main__":
    main()