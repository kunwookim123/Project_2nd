import cv2
import serial
import time
from collections import defaultdict
from ultralytics import YOLO
import os
from datetime import datetime

# 1. 모델 설정 (기존 틀 유지)
current_dir = os.path.dirname(os.path.abspath(__file__))
# 모델 경로와 이미지 경로는 사용자 환경에 맞춰 확인하세요.
MODEL_PATH = r"C:/ESG_Project2/Arduino/best.pt"
model = YOLO(MODEL_PATH)

# 2. Arduino 연결
try:
    ser = serial.Serial("COM5", 9600, timeout=1)
    time.sleep(2)
    print("아두이노 연결 성공!")
except Exception as e:
    print(f"아두이노 연결 실패: {e}")
    ser = None

# 3. 테스트 이미지 경로
IMAGE_PATH = r"C:/ESG_Project2/Arduino/1.jpg"

# [핵심] 관리자 수동 알람 스위치 및 설정 (실시간 코드와 동일하게 설정)
ALARM_MODE_MANUAL = True 
last_signal = b'None' 

# 실시간 코드에서 사용하는 색상 정의 그대로 이식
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

def detect_image_and_alert(image_path):
    global ALARM_MODE_MANUAL, last_signal
    
    frame = cv2.imread(image_path)
    if frame is None:
        print("이미지를 찾을 수 없습니다.")
        return

    while True:
        results = model(frame, conf=0.25, verbose=False)
        r = results[0]

        # 초기값 설정 (실시간 코드 색상 적용)
        signal = b'O'
        status_msg = "SEARCHING..."
        status_color = COLOR_SEARCH

        total_count = 0
        class_counts = defaultdict(int)
        has_normal = False
        has_anomaly = False

        # 탐지 결과 분석
        if r.boxes is not None and len(r.boxes) > 0:
            total_count = len(r.boxes)
            for box in r.boxes:
                class_id = int(box.cls[0])
                class_name = model.names[class_id]
                class_counts[class_name] += 1
                if class_name == "Normal Solar Panel":
                    has_normal = True
                else:
                    has_anomaly = True

            # --- [관리자 제어 및 시간대 로직] ---
            current_hour = datetime.now().hour
            is_daytime = 7 <= current_hour < 20

            if has_anomaly:
                if is_daytime and ALARM_MODE_MANUAL:
                    signal = b'R'
                    status_msg = "WARNING (ALARM ON)"
                else:
                    signal = b'M'
                    status_msg = "WARNING (MUTE MODE)" # 실시간 코드 메시지로 통일
                status_color = COLOR_WARNING
            elif has_normal:
                signal = b'B'
                status_msg = "NORMAL"
                status_color = COLOR_NORMAL

        # Arduino 전송 (신호가 바뀌었을 때만)
        if ser and signal != last_signal:
            ser.write(signal)
            last_signal = signal
            print(f">> 아두이노 신호 전송: {signal.decode()}")

        # --- 화면 표시 (실시간 코드 UI 스타일로 완전 통일) ---
        annotated = r.plot()
        
        # 1. 우측 상단 알람 스위치 상태 표시
        sw_text = f"ALARM SW: {'ON' if ALARM_MODE_MANUAL else 'OFF'}"
        sw_color = (0, 255, 0) if ALARM_MODE_MANUAL else (0, 0, 255)
        # 실시간 코드와 동일한 좌표(400, 40) 및 폰트 크기 적용
        cv2.putText(annotated, sw_text, (400, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, sw_color, 2)

        # 2. 상태 메시지 및 카운트 (실시간 코드와 색상/위치 통일)
        cv2.putText(annotated, status_msg, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, status_color, 3)
        cv2.putText(annotated, f"TOTAL: {total_count}", (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 1, COLOR_TOTAL, 2)

        # 3. 클래스별 상세 카운트 (실시간 코드의 CLASS_COLORS 적용)
        y_offset = 110
        for cls_name, count in class_counts.items():
            color = CLASS_COLORS.get(cls_name, (255, 255, 255))
            cv2.putText(annotated, f"{cls_name}: {count}", (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
            y_offset += 30

        cv2.imshow("Solar Panel Detection", annotated)
        
        # 키 입력 대기
        key = cv2.waitKey(1) & 0xFF
        
        if key == ord('a'): # a키를 누르면 토글
            ALARM_MODE_MANUAL = not ALARM_MODE_MANUAL
            last_signal = b'None' 
            print(f">> 알람 스위치 토글: {ALARM_MODE_MANUAL}")
        
        elif key == ord('q') or key == 27: # q나 ESC를 누르면 종료
            break

# 실행
try:
    detect_image_and_alert(IMAGE_PATH)
finally:
    # 종료 시 신호 초기화 및 연결 닫기
    if ser:
        ser.write(b'O')
        ser.close()
    cv2.destroyAllWindows()