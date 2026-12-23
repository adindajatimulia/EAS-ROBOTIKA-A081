
import cv2
import numpy as np
import time
import os
import queue
import threading

import pyttsx3
from ultralytics import YOLO
from insightface.app import FaceAnalysis

# =====================================================
# 1. PENGATURAN
# =====================================================

CAMERA_INDEX = 0

FRAME_WIDTH = 960
FRAME_HEIGHT = 540

USE_SERIAL = False
SERIAL_PORT = "COM11"
SERIAL_BAUDRATE = 115200

YOLO_MODEL = "yolov8n.pt"
OWNER_FILE = "model_pemilik.npy"

FACE_THRESHOLD = 0.45

NEAR_LIMIT = 0.65
MID_LIMIT = 0.35

SEARCHING_OWNER_TIMEOUT = 10

SAPAAN_PEMILIK = (
    "Halo Dinda, apa kabar? "
    "Ada yang bisa aku bantu hari ini?"
)

# =====================================================
# 2. SERIAL MOTOR
# =====================================================

ser = None

if USE_SERIAL:
    import serial

    try:
        ser = serial.Serial(
            SERIAL_PORT,
            SERIAL_BAUDRATE,
            timeout=1
        )

        time.sleep(2)
        print("Motor berhasil terhubung")

    except Exception as e:
        print("Serial error:", e)
        ser = None


def kirim_motor(kode):
    if ser is not None:
        try:
            ser.write(kode.encode())
        except Exception as e:
            print("Motor error:", e)


# Kode motor:
# 1 = MAJU
# 2 = BELOK KIRI
# 3 = BELOK KANAN
# 4 = MUNDUR
# 0 = BERHENTI

# =====================================================
# 3. LOAD YOLO
# =====================================================

print("Memuat YOLO...")

model_yolo = YOLO(YOLO_MODEL)

print("YOLO siap")

# =====================================================
# 4. LOAD INSIGHTFACE
# =====================================================

print("Memuat InsightFace...")

app = FaceAnalysis(
    name="buffalo_l",
    providers=["CPUExecutionProvider"]
)

app.prepare(
    ctx_id=-1,
    det_size=(640, 640)
)

print("InsightFace siap")

# =====================================================
# 5. LOAD WAJAH PEMILIK
# =====================================================

if not os.path.exists(OWNER_FILE):
    raise FileNotFoundError(
        "model_pemilik.npy tidak ditemukan. "
        "Jalankan training_wajah.py terlebih dahulu."
    )

data_pemilik = np.load(
    OWNER_FILE
).astype(np.float32).flatten()

norm = np.linalg.norm(data_pemilik)

if norm == 0:
    raise ValueError("Data wajah pemilik tidak valid")

data_pemilik = data_pemilik / norm

print("Data wajah Dinda berhasil dimuat")

# =====================================================
# 6. TEXT TO SPEECH
# =====================================================

antrian_suara = queue.Queue()


def jalankan_suara():

    suara = None

    try:
        suara = pyttsx3.init()

        suara.setProperty("rate", 145)
        suara.setProperty("volume", 1.0)

        while True:

            teks = antrian_suara.get()

            if teks is None:
                break

            print("ROBOT BERBICARA:", teks)

            suara.say(teks)
            suara.runAndWait()

    except Exception as e:
        print("Error suara:", e)

    finally:
        if suara is not None:
            try:
                suara.stop()
            except Exception:
                pass


thread_suara = threading.Thread(
    target=jalankan_suara,
    daemon=True
)

thread_suara.start()


def bicara(teks):
    antrian_suara.put(teks)


# =====================================================
# 7. STATUS ROBOT
# =====================================================

sudah_menyapa_awal = False

pemilik_pernah_ditemukan = False

waktu_mulai_cari = None

posisi_kamu = "TIDAK TERDETEKSI"
jarak_kamu = "TIDAK TERDETEKSI"
gerak_robot = "BERHENTI"

# =====================================================
# 8. TERJEMAHAN OBJEK
# =====================================================

TERJEMAHAN_OBJEK = {
    "chair": "KURSI",
    "couch": "SOFA",
    "dining table": "MEJA",
    "bed": "KASUR",
    "potted plant": "TANAMAN",
    "bench": "BANGKU",
    "suitcase": "KOPER",
    "bottle": "BOTOL",
    "cup": "GELAS",
    "cell phone": "HP",
    "laptop": "LAPTOP",
    "backpack": "TAS",
    "handbag": "TAS TANGAN"
}

OBJEK_RINTANGAN = {
    "chair",
    "couch",
    "dining table",
    "bed",
    "potted plant",
    "bench",
    "suitcase"
}

# =====================================================
# 9. HITUNG POSISI PEMILIK
# =====================================================

def hitung_posisi(x1, x2, lebar_frame):

    tengah = (x1 + x2) / 2

    rasio = tengah / lebar_frame

    if rasio < 0.35:
        return "KIRI"

    elif rasio > 0.65:
        return "KANAN"

    return "TENGAH"


# =====================================================
# 10. HITUNG JARAK RELATIF
# =====================================================

def hitung_jarak(y1, y2, tinggi_frame):

    tinggi_orang = y2 - y1

    rasio = tinggi_orang / tinggi_frame

    if rasio >= NEAR_LIMIT:
        return "DEKAT"

    elif rasio >= MID_LIMIT:
        return "SEDANG"

    return "JAUH"


# =====================================================
# 11. DETEKSI RINTANGAN SEDERHANA
# =====================================================

def analisis_rintangan(
    daftar_objek,
    lebar_frame,
    tinggi_frame
):

    depan = False
    kiri = False
    kanan = False

    for obj in daftar_objek:

        if obj["nama"] not in OBJEK_RINTANGAN:
            continue

        x1, y1, x2, y2 = obj["box"]

        tengah_x = (x1 + x2) / 2
        tengah_y = (y1 + y2) / 2

        if tengah_y < tinggi_frame * 0.45:
            continue

        if tengah_x < lebar_frame * 0.40:
            kiri = True

        elif tengah_x > lebar_frame * 0.60:
            kanan = True

        else:
            depan = True

    return depan, kiri, kanan


# =====================================================
# 12. TAMPILAN INFORMASI UTAMA
# =====================================================

def tampilkan_informasi(
    frame,
    posisi,
    jarak,
    gerakan
):

    # HANYA ADA TIGA INFORMASI DI LAYAR.
    # Tidak ada MODE, FOLLOWING, POS, atau DIST.

    cv2.rectangle(
        frame,
        (10, 10),
        (650, 120),
        (0, 0, 0),
        -1
    )

    cv2.putText(
        frame,
        "POSISI KAMU: " + posisi,
        (25, 43),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (255, 255, 255),
        2
    )

    cv2.putText(
        frame,
        "JARAK KAMU: " + jarak,
        (25, 78),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (255, 255, 255),
        2
    )

    cv2.putText(
        frame,
        "GERAK ROBOT: " + gerakan,
        (25, 113),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (255, 255, 255),
        2
    )


# =====================================================
# 13. BUKA KAMERA
# =====================================================

kamera = cv2.VideoCapture(CAMERA_INDEX)

kamera.set(
    cv2.CAP_PROP_FRAME_WIDTH,
    FRAME_WIDTH
)

kamera.set(
    cv2.CAP_PROP_FRAME_HEIGHT,
    FRAME_HEIGHT
)

if not kamera.isOpened():
    raise RuntimeError("Kamera tidak dapat dibuka")

print("ROBOT SIAP")
print("Tekan Q untuk keluar")

# =====================================================
# 14. PROGRAM UTAMA
# =====================================================

try:

    while True:

        ret, frame = kamera.read()

        if not ret:
            print("Kamera gagal membaca gambar")
            break

        frame = cv2.resize(
            frame,
            (FRAME_WIDTH, FRAME_HEIGHT)
        )

        tinggi_frame, lebar_frame = frame.shape[:2]

        # ---------------------------------------------
        # RESET STATUS SETIAP FRAME
        # ---------------------------------------------

        posisi_kamu = "TIDAK TERDETEKSI"
        jarak_kamu = "TIDAK TERDETEKSI"
        gerak_robot = "BERHENTI"

        pemilik_dikenali = False
        box_pemilik = None

        daftar_objek = []

        # ---------------------------------------------
        # DETEKSI OBJEK YOLO
        # ---------------------------------------------

        hasil = model_yolo(
            frame,
            conf=0.40,
            verbose=False
        )

        for result in hasil:

            for box in result.boxes:

                x1, y1, x2, y2 = map(
                    int,
                    box.xyxy[0].tolist()
                )

                kelas_id = int(box.cls[0])

                nama = model_yolo.names[kelas_id]

                confidence = float(box.conf[0])

                daftar_objek.append({
                    "nama": nama,
                    "box": (x1, y1, x2, y2),
                    "confidence": confidence
                })

        # ---------------------------------------------
        # DETEKSI WAJAH
        # ---------------------------------------------

        wajah_list = app.get(frame)

        # ---------------------------------------------
        # COCOKKAN WAJAH DENGAN DATA DINDA
        # ---------------------------------------------

        for obj in daftar_objek:

            if obj["nama"] != "person":
                continue

            x1, y1, x2, y2 = obj["box"]

            orang_ini_pemilik = False

            for wajah in wajah_list:

                fx1, fy1, fx2, fy2 = map(
                    int,
                    wajah.bbox
                )

                tengah_x = (fx1 + fx2) / 2
                tengah_y = (fy1 + fy2) / 2

                # Wajah harus berada dalam kotak orang

                if not (
                    x1 <= tengah_x <= x2
                    and y1 <= tengah_y <= y2
                ):
                    continue

                embedding = np.asarray(
                    wajah.normed_embedding,
                    dtype=np.float32
                )

                similarity = float(
                    np.dot(
                        embedding,
                        data_pemilik
                    )
                )

                if similarity >= FACE_THRESHOLD:

                    orang_ini_pemilik = True
                    pemilik_dikenali = True

                    box_pemilik = (
                        x1, y1, x2, y2
                    )

                    cv2.rectangle(
                        frame,
                        (fx1, fy1),
                        (fx2, fy2),
                        (0, 255, 0),
                        2
                    )

                    cv2.putText(
                        frame,
                        "DINDA - PEMILIK",
                        (fx1, max(20, fy1 - 10)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (0, 255, 0),
                        2
                    )

                    break

            # -----------------------------------------
            # KOTAK ORANG
            # -----------------------------------------

            if orang_ini_pemilik:

                warna = (0, 255, 0)
                label = "DINDA - PEMILIK"

            else:

                warna = (0, 0, 255)
                label = "ORANG ASING"

            cv2.rectangle(
                frame,
                (x1, y1),
                (x2, y2),
                warna,
                2
            )

            cv2.putText(
                frame,
                label,
                (x1, max(20, y1 - 10)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                warna,
                2
            )

        # ---------------------------------------------
        # TAMPILKAN OBJEK LAIN
        # ---------------------------------------------

        for obj in daftar_objek:

            nama = obj["nama"]

            if nama == "person":
                continue

            x1, y1, x2, y2 = obj["box"]

            confidence = obj["confidence"]

            label = TERJEMAHAN_OBJEK.get(
                nama,
                nama.upper()
            )

            cv2.rectangle(
                frame,
                (x1, y1),
                (x2, y2),
                (0, 165, 255),
                2
            )

            cv2.putText(
                frame,
                f"{label} {confidence:.2f}",
                (x1, max(20, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 165, 255),
                2
            )

        # ---------------------------------------------
        # JIKA DINDA DIKENALI
        # ---------------------------------------------

        if pemilik_dikenali:

            pemilik_pernah_ditemukan = True

            waktu_mulai_cari = None

            # Sapaan hanya satu kali selama program hidup

            if not sudah_menyapa_awal:

                bicara(SAPAAN_PEMILIK)

                sudah_menyapa_awal = True

            # -----------------------------------------
            # HITUNG POSISI DAN JARAK
            # -----------------------------------------

            x1, y1, x2, y2 = box_pemilik

            posisi_kamu = hitung_posisi(
                x1,
                x2,
                lebar_frame
            )

            jarak_kamu = hitung_jarak(
                y1,
                y2,
                tinggi_frame
            )

            # -----------------------------------------
            # CEK RINTANGAN
            # -----------------------------------------

            depan, kiri, kanan = analisis_rintangan(
                daftar_objek,
                lebar_frame,
                tinggi_frame
            )

            # -----------------------------------------
            # TENTUKAN GERAK ROBOT
            # -----------------------------------------

            if depan:

                if not kiri:

                    gerak_robot = "BELOK KIRI"
                    kirim_motor("2")

                elif not kanan:

                    gerak_robot = "BELOK KANAN"
                    kirim_motor("3")

                else:

                    gerak_robot = "BERHENTI"
                    kirim_motor("0")

            elif jarak_kamu == "DEKAT":

                gerak_robot = "BERHENTI"
                kirim_motor("0")

            elif posisi_kamu == "KIRI":

                gerak_robot = "BELOK KIRI"
                kirim_motor("2")

            elif posisi_kamu == "KANAN":

                gerak_robot = "BELOK KANAN"
                kirim_motor("3")

            else:

                gerak_robot = "MAJU"
                kirim_motor("1")

        # ---------------------------------------------
        # JIKA DINDA TIDAK DIKENALI
        # ---------------------------------------------

        else:

            gerak_robot = "BERHENTI"

            kirim_motor("0")

            if pemilik_pernah_ditemukan:

                if waktu_mulai_cari is None:
                    waktu_mulai_cari = time.time()

                durasi_hilang = (
                    time.time() - waktu_mulai_cari
                )

                if durasi_hilang > SEARCHING_OWNER_TIMEOUT:
                    print("Pemilik belum ditemukan")

            # Tidak ada suara untuk orang asing

        # ---------------------------------------------
        # UPDATE TAMPILAN SETIAP FRAME
        # ---------------------------------------------

        tampilkan_informasi(
            frame,
            posisi_kamu,
            jarak_kamu,
            gerak_robot
        )

        cv2.imshow(
            "SMART HUMAN FOLLOWING ROBOT",
            frame
        )

        # ---------------------------------------------
        # TOMBOL KELUAR
        # ---------------------------------------------

        tombol = cv2.waitKey(1) & 0xFF

        if tombol == ord("q"):
            break

finally:

    kirim_motor("0")

    if ser is not None:
        ser.close()

    kamera.release()

    cv2.destroyAllWindows()

    antrian_suara.put(None)

    thread_suara.join(timeout=3)

    print("PROGRAM SELESAI")
