
import cv2
import os
import numpy as np
from insightface.app import FaceAnalysis

# Memanggil model AI
app = FaceAnalysis(
    name="buffalo_l",
    providers=["CPUExecutionProvider"]
)

app.prepare(ctx_id=0, det_size=(640, 640))

folder = "dataset/pemilik"

embeddings = []

print("Mulai memproses foto wajah...")

for nama_file in os.listdir(folder):

    if not nama_file.lower().endswith((".jpg", ".jpeg", ".png")):
        continue

    path = os.path.join(folder, nama_file)
    img = cv2.imread(path)

    if img is None:
        print("Foto gagal dibaca:", nama_file)
        continue

    faces = app.get(img)

    if len(faces) == 0:
        print("Wajah tidak ditemukan:", nama_file)
        continue

    # Ambil wajah terbesar
    face = max(
        faces,
        key=lambda f: (
            (f.bbox[2] - f.bbox[0]) *
            (f.bbox[3] - f.bbox[1])
        )
    )

    embeddings.append(face.normed_embedding)

    print("Berhasil:", nama_file)

# Membuat data identitas pemilik
if len(embeddings) > 0:

    data_pemilik = np.mean(embeddings, axis=0)

    data_pemilik = data_pemilik / np.linalg.norm(data_pemilik)

    np.save("model_pemilik.npy", data_pemilik)

    print("\nPENDAFTARAN BERHASIL!")
    print("Foto berhasil diproses:", len(embeddings))
    print("Model disimpan: model_pemilik.npy")

else:
    print("Tidak ada wajah yang berhasil diproses.")
