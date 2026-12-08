#include <Arduino.h>
#include <math.h>

// pin base
// kiri depan
#define pwmR1 3
#define pwmL1 2

// Roda kiri belakang (Roda 4)
#define pwmR2 5
#define pwmL2 4

// Roda kanan depan (Roda 1)
#define pwmR3 8
#define pwmL3 9

// Roda kiri belakang (Roda 3)
#define pwmR4 11
#define pwmL4 10

static const uint32_t COMMAND_TIMEOUT_MS = 500;
static const int MAX_PWM = 255;
static const size_t SERIAL_COMMAND_BUFFER_SIZE = 8;

uint32_t last_command_ms = 0;
bool command_received = false;
char serial_command_buffer[SERIAL_COMMAND_BUFFER_SIZE];
size_t serial_command_length = 0;
bool serial_command_overflow = false;

void stopMotors() {
  analogWrite(pwmR1, 0);
  analogWrite(pwmL1, 0);
  analogWrite(pwmR2, 0);
  analogWrite(pwmL2, 0);
  analogWrite(pwmR3, 0);
  analogWrite(pwmL3, 0);
  analogWrite(pwmR4, 0);
  analogWrite(pwmL4, 0);

void gerakMotorVersi(
    int pwmR, int pwmL, int enR, int enL, int pwmValue) {
  pwmValue = constrain(pwmValue, -MAX_PWM, MAX_PWM);
  if (pwmValue == 0) {
    analogWrite(pwmR, 0);
    analogWrite(pwmL, 0);
    digitalWrite(enR, LOW);
    digitalWrite(enL, LOW);
    return;
  }

  digitalWrite(enR, HIGH);
  digitalWrite(enL, HIGH);
  if (pwmValue > 0) {
    analogWrite(pwmR, 0);
    analogWrite(pwmL, pwmValue);
  } else {
    analogWrite(pwmR, -pwmValue);
    analogWrite(pwmL, 0);
  }
}

void kinematikaGerak(int X, int Y, int W){
  int motor1 = - (sin(radians(45)) * X) + (cos(radians(45)) * Y) + (W);
  int motor2 = + (sin(radians(135)) * X) - (cos(radians(135)) * Y) - (W);
  int motor3 = - (sin(radians(225)) * X) - (cos(radians(225)) * Y) + (W);
  int motor4 = + (sin(radians(315)) * X) + (cos(radians(315)) * Y) - (W);

  motor1 = constrain(motor1, -255, 255);
  motor2 = constrain(motor2, -255, 255);
  motor3 = constrain(motor3, -255, 255);
  motor4 = constrain(motor4, -255, 255);

  gerakMotorVersi(pwmR3, pwmL3, true, motor1); // kiri depan
  gerakMotorVersi(pwmR1, pwmL1, false,  motor2); // kanan depan
  gerakMotorVersi(pwmR4, pwmL4, true, motor3); // kiri belakang  (diubah)
  gerakMotorVersi(pwmR2, pwmL2, false,  motor4); // kanan belakang (diubah)
}

void rejectCommand() {
  command_received = false;
  stopMotors();
}

void processSerialCommand() {
  if (serial_command_overflow) {
    rejectCommand();
    return;
  }

  if (serial_command_length > 0 &&
      serial_command_buffer[serial_command_length - 1] == '\r') {
    serial_command_length--;
  }
  if (serial_command_length == 0) {
    rejectCommand();
    return;
  }

  size_t index = 0;
  bool negative = false;
  if (serial_command_buffer[index] == '-') {
    negative = true;
    index++;
  }
  if (index == serial_command_length) {
    rejectCommand();
    return;
  }

  int value = 0;
  for (; index < serial_command_length; index++) {
    const char digit = serial_command_buffer[index];
    if (digit < '0' || digit > '9') {
      rejectCommand();
      return;
    }

    value = value * 10 + (digit - '0');
    if (value > MAX_PWM) {
      rejectCommand();
      return;
    }
  }
  if (negative) {
    value = -value;
  }

  last_command_ms = millis();
  command_received = true;
  kinematikaGerak(value, 0, 0);
}

void readSerialCommands() {
  while (Serial.available() > 0) {
    const char incoming = static_cast<char>(Serial.read());
    if (incoming == '\n') {
      serial_command_buffer[serial_command_length] = '\0';
      processSerialCommand();
      serial_command_length = 0;
      serial_command_overflow = false;
      continue;
    }

    if (serial_command_length < SERIAL_COMMAND_BUFFER_SIZE - 1) {
      serial_command_buffer[serial_command_length++] = incoming;
    } else {
      serial_command_overflow = true;
    }
  }
}

void setup() {
  pinMode(pwmR1, OUTPUT);
  pinMode(pwmL1, OUTPUT);
  pinMode(enR1, OUTPUT);
  pinMode(enL1, OUTPUT);
  pinMode(pwmR2, OUTPUT);
  pinMode(pwmL2, OUTPUT);
  pinMode(enR2, OUTPUT);
  pinMode(enL2, OUTPUT);
  pinMode(pwmR3, OUTPUT);
  pinMode(pwmL3, OUTPUT);
  pinMode(enR3, OUTPUT);
  pinMode(enL3, OUTPUT);
  pinMode(pwmR4, OUTPUT);
  pinMode(pwmL4, OUTPUT);
  pinMode(enR4, OUTPUT);
  pinMode(enL4, OUTPUT);
  stopMotors();
  Serial.begin(115200);
}

void loop() {
  readSerialCommands();

  if (!command_received ||
      static_cast<uint32_t>(millis() - last_command_ms) >
          COMMAND_TIMEOUT_MS) {
    stopMotors();
  }
}
