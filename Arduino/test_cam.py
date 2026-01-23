import cv2
import serial
import time
from collections import defaultdict
from ultralytics import YOLO
from datetime import datetime

# 1. 모델 설정
MODEL_PATH = r"C:/ESG_Project2/Arduino/best.pt"
model = YOLO(MODEL_PATH)

# 2. Arduino 연결 (포트 번호 확인)
try:
    ser = serial.Serial("COM5", 9600, timeout=1)
    time.sleep(2)
    print("아두이노 연결 성공!")
except Exception as e:
    print(f"아두이노 연결 실패: {e}")
    ser = None

# [핵심] 전역 설정
ALARM_MODE_MANUAL = True 
last_signal = b'O' 

# 3. 웹캠 실행
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

# 4. 색상 정의
COLOR_SEARCH  = (80, 80, 80)
COLOR_NORMAL  = (255, 0, 0)
COLOR_WARNING = (0, 0, 255)
COLOR_TOTAL   = (60, 20, 220)

CLASS_COLORS = {
    "Normal Solar Panel": (255, 0, 0),
    "Snow": (255, 255, 0),
    "Structural Damage": (128, 0, 128),
    "Surface Contaminant": (0, 165, 255),
    "Anomaly Solar Panel": (255, 0, 255)
}

try:
    while True:
        success, frame = cap.read()
        if not success: continue

        results = model(frame, conf=0.25, verbose=False)
        r = results[0]

        signal = b'O' 
        status_msg = "SEARCHING..."
        status_color = COLOR_SEARCH

        total_count = 0
        class_counts = defaultdict(int)
        has_normal = False
        has_anomaly = False

        if r.boxes is not None and len(r.boxes) > 0:
            total_count = len(r.boxes)
            for box in r.boxes:
                cls_id = int(box.cls[0])
                class_name = model.names[cls_id]
                class_counts[class_name] += 1
                # 모델 클래스 번호가 1번이 Normal인지 확인 필요 (보통 0번이나 다른 번호일 수 있음)
                if class_name == "Normal Solar Panel": 
                    has_normal = True
                else: 
                    has_anomaly = True

            # --- [관리자 제어 로직] ---
            current_hour = datetime.now().hour
            is_daytime = 7 <= current_hour < 20

            if has_anomaly:
                if is_daytime and ALARM_MODE_MANUAL:
                    signal = b'R'  # 소리 + 빨간불
                    status_msg = "WARNING (ALARM ON)"
                else:
                    signal = b'M'  # 무음 빨간불
                    status_msg = "WARNING (MUTE MODE)"
                status_color = COLOR_WARNING
            elif has_normal:
                signal = b'B'
                status_msg = "NORMAL"
                status_color = COLOR_NORMAL

        # 신호가 바뀌었을 때만 아두이노 전송
        if ser and signal != last_signal:
            ser.write(signal)
            last_signal = signal

        # =========================
        # 화면 출력 (수정된 시각화)
        # =========================
        annotated = r.plot()
        
        # 1. 우측 상단 알람 스위치 상태 표시 (배경 상자를 넣어 더 잘보이게)
        sw_text = f"ALARM SW: {'ON' if ALARM_MODE_MANUAL else 'OFF'}"
        sw_color = (0, 255, 0) if ALARM_MODE_MANUAL else (0, 0, 255)
        # 텍스트 가독성을 위해 위치를 (400, 40) 정도로 고정
        cv2.putText(annotated, sw_text, (400, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, sw_color, 2)

        # 2. 상태 메시지 및 카운트
        cv2.putText(annotated, status_msg, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, status_color, 3)
        cv2.putText(annotated, f"TOTAL: {total_count}", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 1, COLOR_TOTAL, 2)

        y_offset = 110
        for cls_name, count in class_counts.items():
            color = CLASS_COLORS.get(cls_name, (255, 255, 255))
            cv2.putText(annotated, f"{cls_name}: {count}", (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
            y_offset += 30

        cv2.imshow("Solar Panel Monitor", annotated)
        
        # 키 입력 감지
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'): 
            break
        elif key == ord('a'): 
            ALARM_MODE_MANUAL = not ALARM_MODE_MANUAL
            print(f">> 알람 스위치 토글: {ALARM_MODE_MANUAL}")

finally:
    if ser and ser.is_open:
        ser.write(b'O')
        ser.close()
    cap.release()
    cv2.destroyAllWindows()