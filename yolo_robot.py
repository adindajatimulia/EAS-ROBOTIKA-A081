
# ============================================================
# ROBOT BELA NEGARA BNU GEN 2
# SMART AUTONOMOUS HUMAN FOLLOWING ROBOT
#
# PYTHON + YOLO + INSIGHTFACE + OPENCV + PYTTSX3 + ESP32
# ============================================================

import os
import time
import queue
import threading

import cv2
import numpy as np
import serial
import pyttsx3

from insightface.app import FaceAnalysis
from ultralytics import YOLO


# ============================================================
# 1. PENGATURAN
# ============================================================

CAMERA_INDEX = 0

USE_SERIAL = True
PORT = "COM3"
BAUDRATE = 115200

YOLO_MODEL = "yolov8n.pt"
FACE_MODEL = "buffalo_l"
OWNER_FACE_FILE = "model_pemilik.npy"

OWNER_NAME = "Dinda"

OWNER_GREETING = (
    "Hello Dinda! How are you? "
    "Is there anything I can help you with today?"
)

YOLO_CONFIDENCE = 0.45
FACE_THRESHOLD = 0.45

LEFT_LIMIT = 0.35
RIGHT_LIMIT = 0.65

NEAR_LIMIT = 0.80
MID_LIMIT = 0.50

SEARCHING_OWNER_TIMEOUT = 10.0

FRAME_WIDTH = 960
FRAME_HEIGHT = 540

# Jeda pengiriman heartbeat ke ESP32
HEARTBEAT_INTERVAL = 0.20

# Objek yang diperlakukan sebagai rintangan
OBSTACLE_CLASSES = {
    "bed",
    "bottle",
    "cell phone",
    "chair",
    "dining table",
    "couch",
    "potted plant",
    "suitcase",
    "backpack",
    "tv",
    "refrigerator",
    "microwave",
}


# ============================================================
# 2. VALIDASI WAJAH PEMILIK
# ============================================================

print("=" * 60)
print("SMART AUTONOMOUS HUMAN FOLLOWING ROBOT")
print("=" * 60)

if not os.path.exists(OWNER_FACE_FILE):
    raise SystemExit(
        f"File {OWNER_FACE_FILE} tidak ditemukan. "
        "Jalankan training_pemilik.py terlebih dahulu."
    )

data_pemilik = np.asarray(
    np.load(OWNER_FACE_FILE),
    dtype=np.float32
)

data_pemilik = np.squeeze(data_pemilik)

if data_pemilik.ndim != 1:
    raise SystemExit("Format embedding wajah tidak valid.")

norm = np.linalg.norm(data_pemilik)

if norm == 0:
    raise SystemExit("Embedding wajah tidak valid.")

data_pemilik /= norm

print("Data wajah pemilik berhasil dimuat.")


# ============================================================
# 3. MEMUAT MODEL YOLO
# ============================================================

print("Memuat model YOLO...")

model_yolo = YOLO(YOLO_MODEL)

print("YOLO berhasil dimuat.")


# ============================================================
# 4. MEMUAT INSIGHTFACE
# ============================================================

print("Memuat model InsightFace...")

face_app = FaceAnalysis(
    name=FACE_MODEL,
    providers=["CPUExecutionProvider"]
)

face_app.prepare(
    ctx_id=-1,
    det_size=(640, 640)
)

print("InsightFace berhasil dimuat.")


# ============================================================
# 5. SISTEM SUARA
# ============================================================

antrian_suara = queue.Queue()


def jalankan_suara():

    suara = None

    try:

        suara = pyttsx3.init()

        suara.setProperty("rate", 150)
        suara.setProperty("volume", 1.0)

        voices = suara.getProperty("voices")

        for voice in voices:

            info = (
                str(voice.name) +
                " " +
                str(voice.id)
            ).lower()

            if any(
                kata in info
                for kata in ("english", "en-us", "en-gb")
            ):

                suara.setProperty("voice", voice.id)
                break

        while True:

            teks = antrian_suara.get()

            try:

                if teks is None:
                    break

                print("ROBOT BERBICARA:", teks)

                suara.say(teks)
                suara.runAndWait()

            finally:
                antrian_suara.task_done()

    except Exception as exc:

        print("Kesalahan sistem suara:", exc)

    finally:

        if suara is not None:
            suara.stop()


thread_suara = threading.Thread(
    target=jalankan_suara,
    daemon=True
)

thread_suara.start()


def bicara(teks):

    antrian_suara.put(teks)


# ============================================================
# 6. KONEKSI ESP32
# ============================================================

ser = None

perintah_sebelumnya = None
waktu_kirim_terakhir = 0

serial_fault = False


def kirim_perintah(kode):

    global perintah_sebelumnya
    global waktu_kirim_terakhir
    global serial_fault

    kode = str(kode)

    sekarang = time.monotonic()

    # Kirim perintah jika berubah atau heartbeat sudah waktunya.
    perlu_kirim = (
        kode != perintah_sebelumnya
        or sekarang - waktu_kirim_terakhir >= HEARTBEAT_INTERVAL
    )

    if not perlu_kirim:
        return True

    if USE_SERIAL:

        if ser is None or not ser.is_open:
            serial_fault = True
            return False

        try:

            ser.write(kode.encode("ascii"))
            ser.flush()

            perintah_sebelumnya = kode
            waktu_kirim_terakhir = sekarang

            if kode != "0":
                print("PERINTAH MOTOR:", kode)

            return True

        except serial.SerialException as exc:

            print("ERROR SERIAL:", exc)

            serial_fault = True
            return False

    else:

        perintah_sebelumnya = kode
        waktu_kirim_terakhir = sekarang

        print("SIMULASI MOTOR:", kode)

        return True


if USE_SERIAL:

    try:

        print("Menghubungkan ke ESP32:", PORT)

        ser = serial.Serial(
            port=PORT,
            baudrate=BAUDRATE,
            timeout=1,
            write_timeout=2,
            xonxoff=False,
            rtscts=False,
            dsrdtr=False
        )

        # ESP32 dapat melakukan reset ketika Serial dibuka.
        time.sleep(2)

        ser.reset_input_buffer()
        ser.reset_output_buffer()

        perintah_sebelumnya = None

        if not kirim_perintah("0"):
            raise serial.SerialException(
                "Gagal mengirim perintah STOP."
            )

        print("ESP32 BERHASIL TERHUBUNG!")

    except serial.SerialException as exc:

        if ser is not None and ser.is_open:
            ser.close()

        raise SystemExit(
            f"Gagal membuka {PORT}: {exc}\n"
            "Periksa kabel USB, COM port, dan Serial Monitor."
        )

else:

    print("DEMO MODE: motor tidak aktif.")


# ============================================================
# 7. FUNGSI POSISI PEMILIK
# ============================================================

def tentukan_posisi(x_center, lebar_frame):

    rasio = x_center / max(lebar_frame, 1)

    if rasio < LEFT_LIMIT:
        return "LEFT"

    if rasio > RIGHT_LIMIT:
        return "RIGHT"

    return "CENTER"


# ============================================================
# 8. ESTIMASI JARAK
# ============================================================

def estimasi_jarak(tinggi_box, tinggi_frame):

    rasio = tinggi_box / max(tinggi_frame, 1)

    if rasio >= NEAR_LIMIT:
        return "NEAR"

    if rasio >= MID_LIMIT:
        return "MEDIUM"

    return "FAR"


# ============================================================
# 9. MENGHUBUNGKAN WAJAH DENGAN MANUSIA
# ============================================================

def titik_wajah_di_dalam_box(face, person_box):

    fx1, fy1, fx2, fy2 = map(int, face.bbox)

    px1, py1, px2, py2 = person_box

    face_x = (fx1 + fx2) // 2
    face_y = (fy1 + fy2) // 2

    return (
        px1 <= face_x <= px2
        and py1 <= face_y <= py2
    )


# ============================================================
# 10. ANALISIS RINTANGAN
# ============================================================

def analisis_rintangan(
    daftar_objek,
    lebar_frame,
    tinggi_frame
):

    front_blocked = False
    left_blocked = False
    right_blocked = False

    for objek in daftar_objek:

        if objek["nama"] not in OBSTACLE_CLASSES:
            continue

        x1, y1, x2, y2 = objek["box"]

        cx = ((x1 + x2) / 2) / max(lebar_frame, 1)
        cy = ((y1 + y2) / 2) / max(tinggi_frame, 1)

        # Pertimbangkan objek pada area bawah frame.
        if cy < 0.40:
            continue

        if 0.35 <= cx <= 0.65:

            front_blocked = True

        elif cx < 0.35:

            left_blocked = True

        else:

            right_blocked = True

    return (
        front_blocked,
        left_blocked,
        right_blocked
    )


# ============================================================
# 11. FUNGSI TULISAN DASHBOARD
# ============================================================

def gambar_teks(
    frame,
    teks,
    posisi,
    warna=(255, 255, 255),
    skala=0.6,
    tebal=2
):

    cv2.putText(
        frame,
        teks,
        posisi,
        cv2.FONT_HERSHEY_SIMPLEX,
        skala,
        warna,
        tebal,
        cv2.LINE_AA
    )


# ============================================================
# 12. DASHBOARD ROBOT
# ============================================================

def gambar_dashboard(
    frame,
    mode,
    status,
    keputusan,
    posisi,
    jarak,
    front,
    left,
    right
):

    tinggi, lebar = frame.shape[:2]

    overlay = frame.copy()

    cv2.rectangle(
        overlay,
        (0, 0),
        (lebar, 112),
        (20, 20, 20),
        -1
    )

    cv2.addWeighted(
        overlay,
        0.72,
        frame,
        0.28,
        0,
        frame
    )

    gambar_teks(
        frame,
        "SMART AUTONOMOUS HUMAN FOLLOWING ROBOT",
        (15, 25),
        (0, 255, 255),
        0.65,
        2
    )

    gambar_teks(
        frame,
        f"MODE: {mode} | STATUS: {status}",
        (15, 53),
        (255, 255, 255),
        0.52,
        2
    )

    gambar_teks(
        frame,
        f"MOTOR: {keputusan} | OWNER: {posisi} | DISTANCE: {jarak}",
        (15, 80),
        (255, 255, 255),
        0.50,
        2
    )

    gambar_teks(
        frame,
        f"OBSTACLE FRONT:{front} LEFT:{left} RIGHT:{right}",
        (15, tinggi - 18),
        (0, 200, 255),
        0.48,
        1
    )


# ============================================================
# 13. MEMBUKA KAMERA
# ============================================================

print("Membuka kamera...")

cap = cv2.VideoCapture(
    CAMERA_INDEX,
    cv2.CAP_DSHOW
)

if not cap.isOpened():

    if ser is not None:
        kirim_perintah("0")
        ser.close()

    raise SystemExit("Kamera gagal dibuka.")

cap.set(
    cv2.CAP_PROP_FRAME_WIDTH,
    FRAME_WIDTH
)

cap.set(
    cv2.CAP_PROP_FRAME_HEIGHT,
    FRAME_HEIGHT
)

NAMA_WINDOW = "BNU GEN 2 - HUMAN FOLLOWING"

cv2.namedWindow(
    NAMA_WINDOW,
    cv2.WINDOW_NORMAL
)

cv2.resizeWindow(
    NAMA_WINDOW,
    FRAME_WIDTH,
    FRAME_HEIGHT
)


# ============================================================
# 14. VARIABEL SISTEM
# ============================================================

mode_robot = "MONITORING"

pernah_menyapa_pemilik = False

pemilik_terlihat_frame_lalu = False

waktu_mulai_cari = None

# Setelah wajah tidak terdeteksi, robot berhenti.
# Tidak ada gerakan pencarian otomatis.


# ============================================================
# 15. PROGRAM UTAMA
# ============================================================

try:

    while True:

        success, frame = cap.read()

        if not success or frame is None:

            print("Kamera gagal membaca frame.")
            break

        tinggi_frame, lebar_frame = frame.shape[:2]

        sekarang = time.time()

        # -----------------------------------------------
        # A. YOLO DETECTION
        # -----------------------------------------------

        hasil_yolo = model_yolo.predict(
            frame,
            conf=YOLO_CONFIDENCE,
            verbose=False
        )

        daftar_manusia = []
        daftar_objek = []

        for hasil in hasil_yolo:

            if hasil.boxes is None:
                continue

            for box in hasil.boxes:

                x1, y1, x2, y2 = map(
                    int,
                    box.xyxy[0].tolist()
                )

                confidence = float(box.conf[0])

                class_id = int(box.cls[0])

                nama_objek = model_yolo.names[class_id]

                item = {
                    "box": (x1, y1, x2, y2),
                    "nama": nama_objek,
                    "confidence": confidence
                }

                if nama_objek == "person":

                    daftar_manusia.append(item)

                else:

                    daftar_objek.append(item)

        # -----------------------------------------------
        # B. FACE RECOGNITION
        # -----------------------------------------------

        faces = face_app.get(frame)

        pemilik_dikenali = False

        target_pemilik = None

        similarity_terbaik = -1.0

        for face in faces:

            embedding = face.normed_embedding

            if embedding is None:
                continue

            embedding = np.asarray(
                embedding,
                dtype=np.float32
            )

            n = np.linalg.norm(embedding)

            if n == 0:
                continue

            embedding = embedding / n

            similarity = float(
                np.dot(embedding, data_pemilik)
            )

            for manusia in daftar_manusia:

                if not titik_wajah_di_dalam_box(
                    face,
                    manusia["box"]
                ):
                    continue

                if (
                    similarity >= FACE_THRESHOLD
                    and similarity > similarity_terbaik
                ):

                    similarity_terbaik = similarity

                    target_pemilik = manusia

                    pemilik_dikenali = True

        # -----------------------------------------------
        # C. VISUALISASI MANUSIA
        # -----------------------------------------------

        for manusia in daftar_manusia:

            x1, y1, x2, y2 = manusia["box"]

            if manusia is target_pemilik:

                warna = (0, 255, 0)

                label = OWNER_NAME + " - OWNER"

            else:

                warna = (0, 0, 255)

                label = "UNKNOWN PERSON"

            cv2.rectangle(
                frame,
                (x1, y1),
                (x2, y2),
                warna,
                2
            )

            gambar_teks(
                frame,
                label,
                (x1, max(y1 - 10, 20)),
                warna,
                0.55,
                2
            )

        # -----------------------------------------------
        # D. VISUALISASI WAJAH
        # -----------------------------------------------

        for face in faces:

            fx1, fy1, fx2, fy2 = map(
                int,
                face.bbox
            )

            embedding = face.normed_embedding

            if embedding is None:
                continue

            embedding = np.asarray(
                embedding,
                dtype=np.float32
            )

            n = np.linalg.norm(embedding)

            if n == 0:
                continue

            similarity = float(
                np.dot(embedding / n, data_pemilik)
            )

            wajah_owner = similarity >= FACE_THRESHOLD

            warna = (
                (0, 255, 0)
                if wajah_owner
                else (0, 0, 255)
            )

            label = (
                f"OWNER {similarity:.2f}"
                if wajah_owner
                else f"UNKNOWN {similarity:.2f}"
            )

            cv2.rectangle(
                frame,
                (fx1, fy1),
                (fx2, fy2),
                warna,
                2
            )

            gambar_teks(
                frame,
                label,
                (fx1, max(fy1 - 8, 20)),
                warna,
                0.48,
                1
            )

        # -----------------------------------------------
        # E. VISUALISASI OBJEK
        # -----------------------------------------------

        for objek in daftar_objek:

            x1, y1, x2, y2 = objek["box"]

            nama = objek["nama"]

            if nama in OBSTACLE_CLASSES:

                warna = (0, 165, 255)

            else:

                warna = (180, 180, 180)

            cv2.rectangle(
                frame,
                (x1, y1),
                (x2, y2),
                warna,
                2
            )

            gambar_teks(
                frame,
                nama,
                (x1, max(y1 - 8, 20)),
                warna,
                0.48,
                1
            )

        # -----------------------------------------------
        # F. SAPAAN PEMILIK
        # -----------------------------------------------

        if pemilik_dikenali:

            if not pernah_menyapa_pemilik:

                bicara(OWNER_GREETING)

                pernah_menyapa_pemilik = True

                print("PEMILIK DIKENALI!")

            pemilik_terlihat_frame_lalu = True

            waktu_mulai_cari = None

        else:

            if pemilik_terlihat_frame_lalu:

                print("PEMILIK HILANG. ROBOT BERHENTI.")

                waktu_mulai_cari = sekarang

            pemilik_terlihat_frame_lalu = False

            if (
                waktu_mulai_cari is None
                and pernah_menyapa_pemilik
            ):

                waktu_mulai_cari = sekarang

        # -----------------------------------------------
        # G. POSISI DAN JARAK PEMILIK
        # -----------------------------------------------

        posisi_pemilik = "NOT DETECTED"

        jarak_pemilik = "UNKNOWN"

        if pemilik_dikenali and target_pemilik is not None:

            x1, y1, x2, y2 = target_pemilik["box"]

            x_center = (x1 + x2) // 2

            tinggi_box = y2 - y1

            posisi_pemilik = tentukan_posisi(
                x_center,
                lebar_frame
            )

            jarak_pemilik = estimasi_jarak(
                tinggi_box,
                tinggi_frame
            )

        # -----------------------------------------------
        # H. ANALISIS RINTANGAN
        # -----------------------------------------------

        front_blocked, left_blocked, right_blocked = (
            analisis_rintangan(
                daftar_objek,
                lebar_frame,
                tinggi_frame
            )
        )

        # -----------------------------------------------
        # I. KEPUTUSAN ROBOT
        # -----------------------------------------------

        keputusan = "0"

        status_dashboard = "BERHENTI"

        if pemilik_dikenali and target_pemilik is not None:

            # PEMILIK TERLALU DEKAT
            if jarak_pemilik == "NEAR":

                mode_robot = "FOLLOWING"

                keputusan = "0"

                status_dashboard = "PEMILIK TERLALU DEKAT"

            # ADA RINTANGAN DI DEPAN
            elif front_blocked:

                mode_robot = "OBSTACLE_AVOID"

                if not left_blocked and right_blocked:

                    keputusan = "2"

                    status_dashboard = "BELOK KIRI"

                elif not right_blocked and left_blocked:

                    keputusan = "3"

                    status_dashboard = "BELOK KANAN"

                elif not left_blocked and not right_blocked:

                    if posisi_pemilik == "RIGHT":

                        keputusan = "3"

                        status_dashboard = "RINTANGAN - KANAN"

                    else:

                        keputusan = "2"

                        status_dashboard = "RINTANGAN - KIRI"

                else:

                    keputusan = "0"

                    status_dashboard = "SEMUA JALUR TERHALANG"

            # JALUR DEPAN TIDAK TERHALANG
            else:

                mode_robot = "FOLLOWING"

                if posisi_pemilik == "LEFT":

                    keputusan = "2"

                    status_dashboard = "MENGIKUTI KE KIRI"

                elif posisi_pemilik == "RIGHT":

                    keputusan = "3"

                    status_dashboard = "MENGIKUTI KE KANAN"

                else:

                    keputusan = "1"

                    status_dashboard = "MENGIKUTI MAJU"

        else:

            keputusan = "0"

            if (
                pernah_menyapa_pemilik
                and waktu_mulai_cari is not None
            ):

                durasi = sekarang - waktu_mulai_cari

                if durasi <= SEARCHING_OWNER_TIMEOUT:

                    mode_robot = "SEARCHING_OWNER"

                    status_dashboard = "MENUNGGU PEMILIK"

                else:

                    mode_robot = "OWNER_LOST"

                    status_dashboard = "PEMILIK TIDAK DITEMUKAN"

            else:

                mode_robot = "MONITORING"

                status_dashboard = "MENUNGGU PEMILIK"

        # -----------------------------------------------
        # J. KIRIM PERINTAH KE ESP32
        # -----------------------------------------------

        if not kirim_perintah(keputusan):

            print("KONEKSI SERIAL TERPUTUS!")

            break

        # -----------------------------------------------
        # K. DASHBOARD
        # -----------------------------------------------

        gambar_dashboard(
            frame,
            mode_robot,
            status_dashboard,
            keputusan,
            posisi_pemilik,
            jarak_pemilik,
            "YA" if front_blocked else "TIDAK",
            "YA" if left_blocked else "TIDAK",
            "YA" if right_blocked else "TIDAK"
        )

        cv2.imshow(
            NAMA_WINDOW,
            frame
        )

        tombol = cv2.waitKey(1) & 0xFF

        if tombol == ord("q"):

            print("PROGRAM DIHENTIKAN.")

            break

# ============================================================
# 16. PEMBERSIHAN DAN STOP MOTOR
# ============================================================

finally:

    print("MENGHENTIKAN ROBOT...")

    try:

        if ser is not None and ser.is_open:

            ser.write(b"0")

            ser.flush()

            time.sleep(0.1)

            print("MOTOR STOP.")

    except Exception as exc:

        print("Gagal mengirim STOP:", exc)

    try:

        cap.release()

        cv2.destroyAllWindows()

    except Exception:
        pass

    if ser is not None:

        try:

            ser.close()

            print("SERIAL DITUTUP.")

        except Exception:
            pass

    try:

        antrian_suara.put(None)

        thread_suara.join(timeout=3)

    except Exception:
        pass

    print("PROGRAM ROBOT SELESAI.")
