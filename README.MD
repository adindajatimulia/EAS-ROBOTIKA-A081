# SMART AUTONOMOUS HUMAN FOLLOWING ROBOT

## Penjelasan Dashboard dan Status Sistem

Dashboard merupakan tampilan informasi yang digunakan untuk memantau kondisi dan aktivitas Smart Autonomous Human Following Robot secara real-time. Dashboard menampilkan mode operasi, status robot, perintah motor, posisi pemilik, estimasi jarak, serta kondisi rintangan di sekitar robot.

### 1. MODE: FOLLOWING

Menunjukkan bahwa robot berhasil mengenali pemilik (Dinda) dan sedang berada dalam mode mengikuti pemilik.

Mode ini aktif ketika sistem pengenalan wajah berhasil mencocokkan wajah yang terdeteksi dengan data wajah pemilik yang telah tersimpan.

### 2. STATUS: BERHENTI - PEMILIK DEKAT

Menunjukkan bahwa pemilik berada terlalu dekat dengan robot sehingga robot diperintahkan untuk berhenti.

Status ini bertujuan menjaga jarak antara robot dan pemilik agar robot tidak bergerak terlalu dekat.

### 3. CMD: 0

CMD (Command) menunjukkan kode perintah yang dikirimkan oleh sistem kepada motor robot.

Berikut daftar kode perintah motor:

| Kode | Perintah | Fungsi |
|---|---|---|
| 0 | STOP | Menghentikan pergerakan robot |
| 1 | FORWARD | Menggerakkan robot maju |
| 2 | TURN LEFT | Mengarahkan robot ke kiri |
| 3 | TURN RIGHT | Mengarahkan robot ke kanan |
| 4 | BACKWARD | Menggerakkan robot mundur |

### 4. POSISI: CENTER

Menunjukkan posisi pemilik berdasarkan letak bounding box manusia pada tampilan kamera.

Sistem membagi posisi pemilik menjadi tiga bagian:

- **LEFT:** Pemilik terdeteksi di sebelah kiri kamera.
- **CENTER:** Pemilik terdeteksi di bagian tengah kamera.
- **RIGHT:** Pemilik terdeteksi di sebelah kanan kamera.

Informasi posisi ini digunakan sebagai dasar penentuan arah pergerakan robot ketika mengikuti pemilik.

### 5. JARAK: NEAR

Menunjukkan estimasi jarak antara robot dan pemilik berdasarkan tinggi bounding box manusia yang terdeteksi oleh YOLOv8.

Sistem membagi estimasi jarak menjadi tiga kategori:

- **FAR:** Pemilik berada pada kategori jarak jauh.
- **MEDIUM:** Pemilik berada pada kategori jarak sedang.
- **NEAR:** Pemilik berada pada kategori jarak dekat.

Pada program, kategori NEAR ditentukan ketika tinggi bounding box manusia mencapai minimal 65% dari tinggi frame kamera.

### 6. OBSTACLE - DEPAN: TIDAK

Menunjukkan kondisi jalur depan robot berdasarkan hasil deteksi objek menggunakan YOLOv8.

- **YA:** Sistem mendeteksi objek yang berpotensi menjadi rintangan di bagian depan.
- **TIDAK:** Sistem tidak mendeteksi objek yang dikategorikan sebagai rintangan di bagian depan.

Informasi ini digunakan untuk membantu robot menentukan apakah pergerakan maju dapat dilanjutkan atau perlu dilakukan penghindaran rintangan.

### 7. KIRI: AMAN | KANAN: AMAN

Menunjukkan hasil analisis visual terhadap jalur alternatif di sebelah kiri dan kanan robot.

- **KIRI: AMAN** berarti tidak ditemukan objek yang dikategorikan sebagai rintangan di area kiri.
- **KANAN: AMAN** berarti tidak ditemukan objek yang dikategorikan sebagai rintangan di area kanan.

Apabila salah satu jalur terhalang, robot dapat mempertimbangkan jalur alternatif lainnya.

**Catatan:** Status AMAN merupakan estimasi berdasarkan deteksi visual YOLOv8, bukan hasil pengukuran jarak menggunakan sensor fisik.

---

## Contoh Pembacaan Dashboard

Apabila dashboard menampilkan:

```text
SMART AUTONOMOUS HUMAN FOLLOWING ROBOT

MODE: FOLLOWING
STATUS: BERHENTI - PEMILIK DEKAT

CMD: 0
POSISI: CENTER
JARAK: NEAR

OBSTACLE - DEPAN: TIDAK
KIRI: AMAN
KANAN: AMAN
```

Maka dapat disimpulkan bahwa:

1. Robot berhasil mengenali Dinda sebagai pemilik.
2. Robot berada dalam mode mengikuti pemilik.
3. Dinda terdeteksi di bagian tengah kamera.
4. Estimasi jarak Dinda berada dalam kategori dekat.
5. Robot memberikan perintah STOP karena pemilik terlalu dekat.
6. Tidak ditemukan rintangan yang dikategorikan sebagai penghalang di bagian depan.
7. Jalur kiri dan kanan terindikasi aman berdasarkan deteksi visual.

Dengan demikian, robot berada dalam kondisi berhenti sementara untuk mempertahankan jarak aman dengan pemilik.

---

## Kesimpulan

Dashboard Smart Autonomous Human Following Robot berfungsi sebagai media pemantauan sistem yang menampilkan hasil deteksi manusia, pengenalan wajah, estimasi jarak, penentuan posisi pemilik, keputusan pergerakan motor, serta deteksi rintangan.

Seluruh informasi tersebut diperbarui secara real-time untuk mendukung proses pengambilan keputusan robot dalam mengikuti pemilik dan menghindari rintangan.