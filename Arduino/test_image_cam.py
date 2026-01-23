import cv2
import serial
import time
import os
import glob
from collections import defaultdict
from ultralytics import YOLO
from datetime import datetime

# 1. 초기 설정 및 모델 로드
current_dir = os.path.dirname(os.path.abspath(__file__))
model_path = os.path.join(current_dir, 'best.pt')
model = YOLO(model_path)

last_status = None 
ALARM_MODE_MANUAL = True  # 관리자 수동 알람 스위치 기본값

# 2. 아두이노 연결
def connect_arduino(port='COM5', baudrate=9600):
    try:
        ser = serial.Serial(port, baudrate, timeout=1)
        time.sleep(2) 
        print(f"✅ 아두이노 연결 성공! (COM5)")
        return ser
    except Exception as e:
        print(f"❌ 아두이노 연결 실패: {e}")
        return None

# 3. 날짜별 로그 저장
def save_log(status_msg, source_name):
    log_dir = os.path.join(current_dir, "logs")
    if not os.path.exists(log_dir):
        os.makedirs(log_dir)
    date_str = time.strftime('%Y-%m-%d') 
    filename = f"solar_log_{date_str}.txt"
    log_file_path = os.path.join(log_dir, filename)
    timestamp = time.strftime('%Y-%m-%d %H:%M:%S')
    log_entry = f"[{timestamp}] 소스: {source_name} | 결과: {status_msg}\n"
    try:
        with open(log_file_path, "a", encoding="utf-8") as f:
            f.write(log_entry)
    except:
        pass

# 4. 프레임 처리 (사용자님 틀 유지 + 로직 보정)
def process_frame(frame, source_name, ser):
    global last_status, ALARM_MODE_MANUAL
    
    # ✅ conf 0.15로 조정 및 imgsz=640 추가 (작은 패널 탐지 강화)
    results = model(frame, conf=0.15, imgsz=640, verbose=False)
    r = results[0]
    
    signal, status_msg, color = 'O', "No Object Detected", (80, 80, 80)
    total_count = 0
    class_counts = defaultdict(int)
    has_normal = False
    has_anomaly = False

    CLASS_COLORS = {
        "Normal Solar Panel": (255, 0, 0), "Snow": (255, 255, 0),
        "Structural Damage": (128, 0, 128), "Surface Contaminant": (0, 165, 255),
        "Anomaly Solar Panel": (255, 0, 255)
    }

    if r.boxes is not None and len(r.boxes) > 0:
        total_count = len(r.boxes) # ✅ 모든 객체 TOTAL 포함
        for box in r.boxes:
            class_id = int(box.cls[0])
            class_name = model.names[class_id]
            class_counts[class_name] += 1
            
            # ✅ 알려주신 인덱스 기준 판정
            if class_id == 1: # Normal
                has_normal = True
            else: # 0, 2, 3, 4 (Anomaly, Snow, Damage, Contaminant)
                has_anomaly = True

        # 시간대 체크
        current_hour = datetime.now().hour
        is_daytime = 7 <= current_hour < 20

        if has_anomaly:
            if is_daytime and ALARM_MODE_MANUAL:
                signal, status_msg = 'R', "WARNING (ALARM ON)"
            else:
                signal, status_msg = 'M', "WARNING (SILENT)"
            color = (0, 0, 255)
        elif has_normal:
            signal, status_msg, color = 'B', "NORMAL", (255, 0, 0)

    # 상태 변화 시에만 신호 전송
    if status_msg != last_status:
        save_log(status_msg, source_name)
        if ser: ser.write(signal.encode())
        last_status = status_msg

    # --- UI 그리기 ---
    ann_frame = r.plot(labels=True) 

    if ALARM_MODE_MANUAL:
        sw_text, sw_color = "ALARM SW: ON", (0, 255, 0)
    else:
        sw_text, sw_color = "ALARM SW: OFF", (0, 0, 255)

    cv2.putText(ann_frame, sw_text, (380, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, sw_color, 2)
    cv2.putText(ann_frame, status_msg, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 3)
    cv2.putText(ann_frame, f"TOTAL: {total_count}", (20, 85), cv2.FONT_HERSHEY_SIMPLEX, 1, (60, 20, 220), 4)

    y_offset = 130
    for cls_name, count in class_counts.items():
        c = CLASS_COLORS.get(cls_name, (255, 255, 255))
        cv2.putText(ann_frame, f"{cls_name}: {count}", (20, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.7, c, 2)
        y_offset += 35

    return ann_frame

# 5. 메인 루프 (사용자님 틀 유지)
def main():
    global last_status, ALARM_MODE_MANUAL
    ser = connect_arduino()

    while True:
        print("\n" + "="*45)
        print(" [ 태양광 패널 이상 탐지 통합 시스템 ] ")
        print(" 1. 실시간 캠 / 2. 개별 분석 / 3. 연속 분석 / q. 종료")
        print("="*45)
        choice = input("선택: ").strip().lower()

        if choice == '1':
            cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            last_status = None
            while True:
                ret, frame = cap.read()
                if not ret: break
                cv2.imshow("Solar Monitor", process_frame(frame, "Live", ser))
                key = cv2.waitKey(1) & 0xFF
                if key == ord('a'): ALARM_MODE_MANUAL = not ALARM_MODE_MANUAL
                elif key == ord('m'): 
                    if ser: ser.write(b'O'); break
                elif key == ord('q'): 
                    if ser: ser.write(b'O'); cap.release(); cv2.destroyAllWindows(); return
            cap.release(); cv2.destroyAllWindows()

        elif choice == '2':
            img_name = input("파일명: ").strip()
            paths = [os.path.join(current_dir, img_name), os.path.join(current_dir, "data", img_name)]
            frame = next((cv2.imread(p) for p in paths if os.path.exists(p)), None)
            if frame is not None:
                last_status = None
                while True:
                    cv2.imshow(f"Result: {img_name}", process_frame(frame, img_name, ser))
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord('a'): ALARM_MODE_MANUAL = not ALARM_MODE_MANUAL
                    if key != 255 and key != ord('a'): break
                if ser: ser.write(b'O')
                cv2.destroyAllWindows()
            else: print("❌ 파일을 찾을 수 없습니다.")

        elif choice == '3':
            data_p = os.path.join(current_dir, "data")
            search_p = data_p if os.path.exists(data_p) else current_dir
            img_list = []
            for ext in ["*.jpg", "*.jpeg", "*.png"]:
                img_list.extend(glob.glob(os.path.join(search_p, ext)))
            
            if not img_list:
                print("❌ 분석할 이미지가 없습니다."); continue

            idx = 0
            while True:
                path = img_list[idx]
                last_status = None
                img = cv2.imread(path)
                
                while True:
                    cv2.imshow("Batch Analysis (Nav: ArrowKeys, 'a': Alarm, 'm': Menu)", process_frame(img, os.path.basename(path), ser))
                    key = cv2.waitKeyEx(30)
                    
                    if key == ord('a'): ALARM_MODE_MANUAL = not ALARM_MODE_MANUAL
                    elif key == ord('m'): 
                        if ser: ser.write(b'O'); cv2.destroyAllWindows(); break
                    elif key == ord('q'): 
                        if ser: ser.write(b'O'); cv2.destroyAllWindows(); return
                    elif key in [2424832, 65361, 2]: # 왼쪽
                        idx = (idx - 1) % len(img_list); break
                    elif key in [2555904, 65363, 3]: # 오른쪽
                        idx = (idx + 1) % len(img_list); break
                if key == ord('m'): break
            if ser: ser.write(b'O')

        elif choice == 'q':
            if ser: ser.write(b'O'); break

    if ser: ser.close()

if __name__ == "__main__":
    main()