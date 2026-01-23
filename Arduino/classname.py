from ultralytics import YOLO
import os

# 1. 학습된 모델 로드 (본인의 모델 파일 경로로 수정하세요)
current_dir = os.path.dirname(os.path.abspath(__file__))
model_path = os.path.join(current_dir, 'best.pt')
model = YOLO(model_path)

# 2. 클래스 이름 확인
class_names = model.names

print("--- [학습된 클래스 정보] ---")
for index, name in class_names.items():
    print(f"인덱스 {index}: {name}")

# 전체 클래스 개수 확인
print(f"\n총 클래스 개수: {len(class_names)}")