import cv2

for i in range(10):
    cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)

    if cap.isOpened():
        ret, frame = cap.read()

        if ret:
            print(f"Kamera index {i}: TERDETEKSI")
            cv2.imshow(f"Kamera Index {i}", frame)
            cv2.waitKey(1500)
            cv2.destroyAllWindows()
        else:
            print(f"Kamera index {i}: terbuka, tetapi tidak ada frame")

        cap.release()