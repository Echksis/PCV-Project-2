# Stereo Vision Measurement System

## Demo Video
[[https://github.com/Echksis/PCV-Project-2/issues/1#issue-6846710535](https://github.com/Echksis/PCV-Project-2/issues/1)](https://github.com/Echksis/PCV-Project-2/issues/1)

Program ini mengukur tinggi subjek dan dimensi objek dari dua video stereo dengan OpenCV dan NumPy.

## Struktur

- `main.py`: menu utama.
- `camera_manager.py`: setup kamera dan rekaman otomatis.
- `calibration.py`: pencarian chessboard, ekstraksi pose, dan kalibrasi stereo.
- `rectification.py`: rectifikasi dan garis epipolar.
- `disparity.py`: StereoSGBM dan reproyeksi 3D.
- `measurement.py`: pengukuran manual titik dan ROI.
- `evaluation.py`: perbandingan ukuran aktual dan galat.
- `config/`: pengaturan dan file kalibrasi.
- `calibration_data/`, `recordings/`, `results/`: data dan hasil.

## Instalasi

```powershell
cd "stereo_vision_project"
py -m pip install -r requirements.txt
```

## Menjalankan

```powershell
cd "stereo_vision_project"
py main.py
```

## 1. Camera Setup

Masukkan indeks kamera kiri dan kanan. Indeks tidak boleh sama. Program memeriksa koneksi, resolusi, dan memastikan resolusi kedua kamera seragam.

## 2. Chessboard untuk satu orang

1. Ukur sisi kotak chessboard dalam cm.
2. Masukkan jumlah **inner corners**, bukan jumlah kotak.
3. Contoh papan 10 x 7 kotak: kolom = 9, baris = 6.
4. Pilih countdown, misalnya 10 detik, dan durasi rekaman, misalnya 60 detik.
5. Setelah tombol dijalankan, pergi ke depan kamera.
6. Gerakkan chessboard ke berbagai posisi, jarak, dan rotasi. Tidak perlu menekan tombol S.
7. Program merekam kedua video, mendeteksi papan, dan memilih pasangan dengan variasi posisi yang cukup.

Minimal diperlukan 8 pasangan valid. Rekomendasi: 15-25 pasangan yang benar-benar bervariasi. Jumlah pasangan bukan jaminan kalibrasi akurat. Program membaca kedua kamera secara paralel untuk mengurangi selisih waktu pembacaan.

`expected_baseline_cm` pada `config/settings.json` adalah jarak fisik antarkamera. Isi sesuai hasil pengukuran rig. Program akan menolak menyimpan kalibrasi jika baseline hasil jauh berbeda (>50%) agar parameter yang jelas salah tidak dipakai di Menu 3/4.

**Penting:** kamera kiri dan kanan harus tetap pada posisi yang sama selama kalibrasi dan pengukuran. Pastikan kamera yang dimasukkan sebagai indeks kiri memang berada di sisi kiri saat dilihat dari arah subjek. Jangan mengubah resolusi setelah kalibrasi. Program menolak video pengukuran yang resolusinya tidak sama dengan resolusi kalibrasi.

Setelah kalibrasi, periksa nilai baseline dan reprojection error. Baseline harus masuk akal sesuai jarak fisik antar-kamera; jika nilainya tidak masuk akal atau hasil rectification tidak sejajar, ulangi proses kalibrasi dengan pose chessboard yang lebih bervariasi.

## 3. Stereo Rectification

Jalankan hanya setelah Menu 2 menghasilkan baseline yang mendekati jarak fisik antarkamera dan reprojection error yang rendah. Jika tampilan rectified menjadi hitam/tertarik ekstrem, jangan lanjut ke pengukuran; ulangi kalibrasi dan periksa data pasangan.

Program membuat peta rectifikasi dari parameter kalibrasi dan menampilkan:

- gambar kiri dan kanan mentah;
- gambar kiri dan kanan rectified;
- garis horizontal hijau sebagai bukti epipolar.

Screenshot disimpan ke `results/images/`.

## 4. Rekaman dan pengukuran subjek

Menu 4 dapat menggunakan rekaman stereo yang sudah ada, sehingga tidak perlu merekam ulang selama file video kiri/kanan dan kalibrasi masih tersedia.

Mode pengukuran menggunakan pendekatan semi-otomatis:
- **Manusia:** dideteksi otomatis menggunakan HOG person detector.
- **Benda:** dipilih manual oleh pengguna pada frame yang dijeda.
- **Dimensi benda:** dihitung dari titik 3D hasil stereo di dalam ROI yang dipilih.

Kontrol saat video diputar:
- `p`: jeda video dan buka pemilihan ROI benda pada gambar kamera kiri.
- Tarik kotak mengelilingi benda saja, lalu tekan `Enter` atau `Space` untuk mengonfirmasi ROI.
- Setelah pemilihan, tekan `r` untuk melanjutkan, `p` untuk memilih ulang benda, atau `q` untuk selesai.
- `q`: keluar dari pemutaran video.

Kotak yang dipilih pada kamera kiri digunakan untuk mengambil titik 3D dari hasil pencocokan stereo kiri-kanan. Tidak perlu menggambar kotak kedua pada kamera kanan. Usahakan ROI hanya mencakup benda, tidak termasuk tangan atau latar belakang.

Ukuran lebar, tinggi, dan kedalaman merupakan estimasi rentang koordinat X, Y, dan Z dari titik stereo valid dalam ROI. Estimasi kedalaman dapat kurang akurat jika permukaan samping benda tidak terlihat oleh kedua kamera, atau jika ROI masih mencakup tangan/latar.

Hasil tersimpan ke `results/csv/measurement.csv`.

## 5. Evaluasi

Masukkan ukuran asli yang diukur dengan penggaris atau alat ukur manual:

- tinggi subjek;
- lebar objek;
- tinggi objek;
- kedalaman objek.

Program menghitung:

- Absolute Error = `|hasil - aktual|`
- Percentage Error = `Absolute Error / aktual * 100`

Hasil ringkasan disimpan ke `results/csv/evaluation.csv`.

## Parameter penting

- `numDisparities`: kelipatan 16 dan default 128.
- `blockSize`: ganjil, minimal 3, default 5.
- StereoSGBM membuat disparity. Nilai disparity positif digunakan untuk reproyeksi.
- `cv2.reprojectImageTo3D()` mengubah disparity menjadi koordinat X, Y, Z dalam satuan yang ditentukan matriks Q. Skala fisik berasal dari `square_cm` chessboard.
- Pengukuran memakai Euclidean 3D untuk titik dan persentil/median untuk ROI.

## Troubleshooting

- Kamera tidak terbuka: ganti indeks kamera dan tutup aplikasi lain yang memakai kamera.
- Resolusi berbeda: gunakan resolusi yang didukung kedua kamera.
- Pasangan chessboard kurang dari 8: rekam ulang dengan pencahayaan lebih baik dan variasi pose.
- Disparity hilang: kurangi cahaya backlight, dekatkan objek, tambahkan tekstur, dan pilih ROI yang rapat.
- Video tidak sinkron: jangan mengubah kamera atau resolusi setelah kalibrasi.


## Menu 4 — Pengukuran Otomatis

Menu 4 sekarang berjalan tanpa menggambar ROI dan tanpa memilih titik dengan mouse.
Program memproses video stereo, mendeteksi orang berdiri menggunakan HOG person detector
(OpenCV), lalu mendeteksi papan berpola chessboard menggunakan `findChessboardCorners`.
Hasil yang berhasil dideteksi disimpan ke `results/csv/measurement.csv`.

**Catatan penting:**
- Agar dimensi objek terukur otomatis pada versi ini, objek yang dipegang harus berupa
  papan chessboard kalibrasi yang sama, dengan pola inner corners dan ukuran kotak
  sesuai pengaturan Menu 2. Dimensi papan dihitung dari jumlah kotak pola.
- Deteksi tinggi tubuh menggunakan bounding box HOG; hasilnya perlu divalidasi terhadap
  pengukuran manual karena HOG dapat gagal mendeteksi tubuh jika terhalang, terlalu kecil,
  atau pencahayaan buruk.
- Kedalaman/ketebalan fisik papan tidak dapat disimpulkan dari pola papan datar; kolom
  `object_depth_cm` diisi 0.0 sebagai ketebalan yang tidak diukur, bukan hasil pengukuran.
- Menu 4 tetap memerlukan video kiri dan kanan yang merekam adegan yang sama secara
  bersamaan, resolusi sama dengan kalibrasi, dan kamera tidak berubah posisi sejak Menu 2.
- Kalibrasi `.npz` dan `.yaml` yang sudah ada dipertahankan dalam paket. Video rekaman dan
  gambar ekstraksi kalibrasi tidak disertakan agar ZIP lebih kecil.
