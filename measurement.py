import csv
from pathlib import Path

import cv2
import numpy as np

from rectification import rectify_pair
from disparity import StereoProcessor, reconstruct


# Bagian tubuh yang tidak masuk rekaman (perkiraan pengguna).
MISSING_SUBJECT_HEIGHT_CM = 20.0

# Rentang kerja realistis untuk setup pengukuran ini, satuan cm.
MIN_DEPTH_CM = 70.0
MAX_DEPTH_CM = 1000.0
MIN_DISPARITY = -64.0


def _dominant_depth_cloud(points_3d, disparity, roi, min_points=30):
    """
    Pilih cluster disparity paling dominan di dalam ROI.
    Ini mencegah piksel background dengan kedalaman berbeda memperbesar
    rentang XYZ secara tidak wajar.
    """
    x, y, w, h = map(int, roi)
    image_h, image_w = disparity.shape

    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(image_w, x + w)
    y1 = min(image_h, y + h)

    if x1 <= x0 or y1 <= y0:
        return None

    d = disparity[y0:y1, x0:x1]
    p = points_3d[y0:y1, x0:x1]

    valid = (
        (d > MIN_DISPARITY)       # membuang sentinel invalid (-65)
        & (d < -0.5)              # pasangan yang benar harus disparity negatif
        & np.isfinite(p).all(axis=2)
        & (p[:, :, 2] > MIN_DEPTH_CM)
        & (p[:, :, 2] < MAX_DEPTH_CM)
    )

    if np.count_nonzero(valid) < min_points:
        return None

    ds = d[valid]
    pts = p[valid]

    # Histogram 1 px dengan pusat bin pada bilangan bulat (-28, -25, dst.).
    bins = np.arange(MIN_DISPARITY - 0.5, 0.5, 1.0)
    counts, edges = np.histogram(ds, bins=bins)

    if counts.size == 0 or int(counts.max()) == 0:
        return None

    mode_index = int(np.argmax(counts))
    dominant_disparity = float(
        (edges[mode_index] + edges[mode_index + 1]) / 2.0
    )

    # Toleransi sekitar 6% dari disparity dominan, minimal 1.25 px.
    tolerance_px = max(1.25, abs(dominant_disparity) * 0.06)
    inlier_mask = np.abs(ds - dominant_disparity) <= tolerance_px
    foreground = pts[inlier_mask]
    foreground_disparity = ds[inlier_mask]

    if len(foreground) < min_points:
        return None

    # Hindari hasil ketika ROI didominasi background atau titik acak.
    if len(foreground) < 0.10 * len(pts):
        return None

    return {
        "points": foreground,
        "disparities": foreground_disparity,
        "median_depth_cm": float(np.median(foreground[:, 2])),
        "median_disparity_px": float(np.median(foreground_disparity)),
        "dominant_disparity_px": dominant_disparity,
        "tolerance_px": float(tolerance_px),
        "valid_points": int(len(foreground)),
        "valid_roi_points": int(len(pts)),
    }


def _measure_object(points_3d, disparity, roi):
    """
    Ukur lebar dan tinggi benda dari cluster 3D dominan.
    Kedalaman benda tidak dihitung dan tidak ditampilkan.
    """
    cluster = _dominant_depth_cloud(
        points_3d, disparity, roi, min_points=30
    )
    if cluster is None:
        return None

    pts = cluster["points"]

    # Persentil 2-98 mengurangi outlier namun mempertahankan hampir seluruh
    # permukaan benda yang terpilih.
    low = np.percentile(pts[:, :2], 2, axis=0)
    high = np.percentile(pts[:, :2], 98, axis=0)
    spans = np.abs(high - low)

    return {
        "width_cm": float(spans[0]),
        "height_cm": float(spans[1]),
        **cluster,
    }


def _measure_person(
    points_3d,
    disparity,
    roi,
    correction_cm=MISSING_SUBJECT_HEIGHT_CM,
):
    """
    Tinggi yang terlihat dihitung dari titik 3D dominan pada ROI.
    Koreksi bagian kaki yang terpotong ditambahkan setelahnya.
    """
    cluster = _dominant_depth_cloud(
        points_3d, disparity, roi, min_points=100
    )
    if cluster is None:
        return None

    pts = cluster["points"]
    y_low, y_high = np.percentile(pts[:, 1], [2, 98])
    visible_height = float(abs(y_high - y_low))

    return {
        "visible_height_cm": visible_height,
        "height_cm": visible_height + float(correction_cm),
        "correction_cm": float(correction_cm),
        **cluster,
    }


def _choose_roi(title, image):
    print(title)
    print("Tarik kotak rapat pada objek, lalu tekan ENTER/SPACE.")
    print("Tekan C atau ESC untuk membatalkan.")

    roi = cv2.selectROI(
        title,
        image,
        showCrosshair=True,
        fromCenter=False,
    )
    cv2.destroyWindow(title)

    if roi[2] < 3 or roi[3] < 3:
        return None

    return tuple(int(v) for v in roi)


def process_video(
    left_video,
    right_video,
    calibration,
    output_csv,
    actual_subject=None,
    actual_object=None,
    num_disparities=64,
    block_size=5,
    board_cols=9,
    board_rows=6,
    square_cm=2.5,
    missing_subject_height_cm=MISSING_SUBJECT_HEIGHT_CM,
):
    """
    Mengukur video stereo lama tanpa merekam ulang.

    Hasil:
      - tinggi orang = tinggi terlihat + koreksi bagian terpotong
      - lebar benda
      - tinggi benda
    """
    left_cap = cv2.VideoCapture(str(left_video))
    right_cap = cv2.VideoCapture(str(right_video))

    if not left_cap.isOpened() or not right_cap.isOpened():
        left_cap.release()
        right_cap.release()
        raise RuntimeError("Video kiri/kanan tidak dapat dibuka.")

    try:
        count_l = int(left_cap.get(cv2.CAP_PROP_FRAME_COUNT))
        count_r = int(right_cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if count_l <= 0 or count_r <= 0:
            raise RuntimeError("Video tidak memiliki frame.")

        frame_index = min(count_l, count_r) // 2
        left_cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        right_cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)

        ok_l, left_raw = left_cap.read()
        ok_r, right_raw = right_cap.read()
        if not ok_l or not ok_r:
            raise RuntimeError("Gagal mengambil frame tengah video.")

        expected = (
            int(calibration["image_height"]),
            int(calibration["image_width"]),
        )
        if (
            left_raw.shape[:2] != expected
            or right_raw.shape[:2] != expected
        ):
            raise RuntimeError(
                "Resolusi video tidak sesuai kalibrasi {}x{}.".format(
                    expected[1], expected[0]
                )
            )

        left, right = rectify_pair(left_raw, right_raw, calibration)

        # Tampilkan pasangan frame yang sudah memakai kalibrasi hasil revisi.
        preview = np.hstack((left, right))
        cv2.putText(
            preview,
            "RECTIFIED FRAME - KIRI | KANAN",
            (12, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 255),
            2,
        )
        cv2.imshow("Cek pasangan frame stereo", preview)
        print("\nFrame tengah video ditampilkan.")
        print("Pastikan orang dan papan terlihat pada kedua gambar.")
        print("Tekan tombol apa saja untuk lanjut, ESC untuk batal.")
        key = cv2.waitKey(0) & 0xFF
        cv2.destroyWindow("Cek pasangan frame stereo")
        if key == 27:
            print("Pengukuran dibatalkan.")
            return

        person_roi = _choose_roi(
            "Pilih ORANG: kepala sampai batas tubuh yang terlihat",
            left,
        )
        if person_roi is None:
            print("ROI orang dibatalkan.")
            return

        object_roi = _choose_roi(
            "Pilih PAPAN: batas luar papan saja, hindari tangan",
            left,
        )
        if object_roi is None:
            print("ROI benda dibatalkan.")
            return

        # Matcher mencari disparity negatif sesuai arah baseline pada Q.
        processor = StereoProcessor(
            num_disparities=64,
            block_size=block_size,
            min_disparity=-64,
        )
        disparity, disparity_view = processor.compute(left, right)

        # Jangan membalik tanda disparity: matriks Q baru sudah sesuai.
        points_3d = reconstruct(disparity, calibration)

        subject = _measure_person(
            points_3d,
            disparity,
            person_roi,
            correction_cm=missing_subject_height_cm,
        )
        obj = _measure_object(points_3d, disparity, object_roi)

        valid_mask = (disparity > MIN_DISPARITY) & (disparity < -0.5)
        valid_ratio = 100.0 * np.count_nonzero(valid_mask) / disparity.size
        print(
            "\nDisparity negatif valid seluruh gambar: {:.1f}%".format(
                valid_ratio
            )
        )

        headers = [
            "frame",
            "timestamp_s",
            "subject_visible_height_cm",
            "subject_correction_cm",
            "subject_height_cm",
            "object_width_cm",
            "object_height_cm",
            "subject_median_depth_cm",
            "object_median_depth_cm",
            "subject_median_disparity_px",
            "object_median_disparity_px",
            "subject_valid_points",
            "object_valid_points",
        ]
        row = {key: "" for key in headers}
        row["frame"] = frame_index

        fps = left_cap.get(cv2.CAP_PROP_FPS)
        timestamp = frame_index / fps if fps > 0 else 0.0
        row["timestamp_s"] = "{:.3f}".format(timestamp)

        if subject is not None:
            row.update({
                "subject_visible_height_cm": "{:.2f}".format(
                    subject["visible_height_cm"]
                ),
                "subject_correction_cm": "{:.2f}".format(
                    subject["correction_cm"]
                ),
                "subject_height_cm": "{:.2f}".format(
                    subject["height_cm"]
                ),
                "subject_median_depth_cm": "{:.2f}".format(
                    subject["median_depth_cm"]
                ),
                "subject_median_disparity_px": "{:.2f}".format(
                    subject["median_disparity_px"]
                ),
                "subject_valid_points": subject["valid_points"],
            })

            print("\n===== HASIL ORANG =====")
            print(
                "Tinggi terlihat : {:.2f} cm".format(
                    subject["visible_height_cm"]
                )
            )
            print(
                "Koreksi         : +{:.2f} cm".format(
                    subject["correction_cm"]
                )
            )
            print(
                "Estimasi tinggi : {:.2f} cm".format(
                    subject["height_cm"]
                )
            )
            print(
                "Disparity median: {:.2f} px".format(
                    subject["median_disparity_px"]
                )
            )
            print(
                "Kedalaman median: {:.2f} cm".format(
                    subject["median_depth_cm"]
                )
            )
            print(
                "Titik terpilih  : {}".format(subject["valid_points"])
            )
        else:
            print(
                "\nOrang belum terukur. Pastikan ROI hanya mencakup tubuh "
                "yang terlihat dan tidak terlalu banyak background."
            )

        if obj is not None:
            row.update({
                "object_width_cm": "{:.2f}".format(obj["width_cm"]),
                "object_height_cm": "{:.2f}".format(obj["height_cm"]),
                "object_median_depth_cm": "{:.2f}".format(
                    obj["median_depth_cm"]
                ),
                "object_median_disparity_px": "{:.2f}".format(
                    obj["median_disparity_px"]
                ),
                "object_valid_points": obj["valid_points"],
            })

            print("\n===== HASIL BENDA =====")
            print(
                "Lebar benda  : {:.2f} cm".format(obj["width_cm"])
            )
            print(
                "Tinggi benda : {:.2f} cm".format(obj["height_cm"])
            )
            print(
                "Titik terpilih: {}".format(obj["valid_points"])
            )
        else:
            print(
                "\nBenda belum terukur. Pilih papan saja dan hindari tangan "
                "serta background."
            )

        csv_path = Path(output_csv)
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            if subject is not None or obj is not None:
                writer.writerow(row)

        result = left.copy()
        x, y, w, h = person_roi
        cv2.rectangle(result, (x, y), (x + w, y + h), (255, 140, 0), 2)
        x, y, w, h = object_roi
        cv2.rectangle(result, (x, y), (x + w, y + h), (0, 255, 0), 2)

        cv2.imshow("ROI pengukuran (biru=orang, hijau=benda)", result)
        cv2.imshow("Disparity negatif", disparity_view)
        print("\nCSV:", csv_path.resolve())
        print("Tekan tombol apa saja untuk menutup hasil.")
        cv2.waitKey(0)

    finally:
        left_cap.release()
        right_cap.release()
        cv2.destroyAllWindows()
