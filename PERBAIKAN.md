# Catatan perbaikan versi ini

- Folder video rekaman kalibrasi sengaja dikosongkan agar ZIP ringan.
- Pasangan gambar ekstraksi lama dan file kalibrasi lama juga dihapus agar tidak tercampur/terpakai tanpa sengaja.
- Pembacaan kamera kiri dan kanan dilakukan paralel untuk mengurangi selisih waktu pembacaan. Ini bukan hardware trigger; sinkronisasi sempurna tetap memerlukan kamera dengan trigger bersama.
- Ditambahkan pemeriksaan baseline terhadap `expected_baseline_cm` di `config/settings.json`. Dengan rig sekitar 11 cm, nilai kalibrasi yang jauh berbeda akan ditolak dan tidak menimpa file kalibrasi valid.
- README diperjelas tentang ukuran papan di frame dan variasi pose.

Setelah mengekstrak ZIP, jalankan Menu 1 untuk memastikan kamera dan resolusi, kemudian Menu 2 untuk merekam kalibrasi baru. Menu 3/4 baru digunakan setelah baseline hasil mendekati jarak fisik dan rectification tampak wajar.
