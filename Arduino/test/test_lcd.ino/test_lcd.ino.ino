#include <Wire.h> 
#include <LiquidCrystal_I2C.h>


// I2C LCD 설정 (주소 0x27 또는 0x3F)
LiquidCrystal_I2C lcd(0x27, 16, 2);

// --- 핀 설정 (기존 유지) ---
const int LED_RED = 13;

const int LED_BLUE = 12;
const int BUZZER = 8;

char mode = 'O'; 
unsigned long prevMillis = 0;
bool ledState = LOW;
const int interval = 200;

void setup() {
  Serial.begin(9600);
  pinMode(LED_RED, OUTPUT); 
  pinMode(LED_BLUE, OUTPUT); 
  pinMode(BUZZER, OUTPUT);

  // LCD 초기화
  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print("Solar System");
  lcd.setCursor(0, 1);
  lcd.print("Ready...");
  delay(1000);
  lcd.clear();
}

void loop() {
  if (Serial.available() > 0) {
    char cmd = Serial.read();
    
    // R(주간이상), M(야간이상), B(정상), O(끔)
    if (cmd == 'R' || cmd == 'M' || cmd == 'B' || cmd == 'O') {
      mode = cmd;
      
      // 상태 변경 시 초기화
      digitalWrite(LED_RED, LOW); 
      digitalWrite(LED_BLUE, LOW); 
      noTone(BUZZER);
      
      // LCD 상태 표시
      lcd.clear();
      lcd.setCursor(0, 0);
      lcd.print("Status:");
      lcd.setCursor(0, 1);

      if (mode == 'B') {
        digitalWrite(LED_BLUE, HIGH);
        lcd.print("NORMAL");
      } 
      else if (mode == 'R') {
        lcd.print("WARNING (DAY)");
      } 
      else if (mode == 'M') {
        lcd.print("WARNING (NIGHT)");
      } 
      else if (mode == 'O') {
        lcd.print("NO OBJECT");
      }
    }
    while(Serial.available() > 0) Serial.read();
  }

  // --- 이상 감지(R 또는 M) 깜빡임 로직 (기존 유지) ---
  if (mode == 'R' || mode == 'M') {
    unsigned long currentMillis = millis();
    if (currentMillis - prevMillis >= interval) {
      prevMillis = currentMillis;
      ledState = !ledState;
      digitalWrite(LED_RED, ledState);
      
      // R일 때만 부저 울림, M일 때는 LED만 깜빡임
      if (mode == 'R' && ledState) {
        tone(BUZZER, 1000); 
      } else {
        noTone(BUZZER);
      }
    }
  }
}
