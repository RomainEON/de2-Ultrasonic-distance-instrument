"""
Ultrasonic Distance Measurement Module with Visual and Audio Feedback (MicroPython).

This script continuously measures the distance to an obstacle using an HC-SR04
ultrasonic sensor. It displays proximity intensity as a bar graph on a MAX7219
LED matrix, emits an audible alert whose repetition rate increases as the
obstacle gets closer, and allows toggling the display unit between centimeters
and inches via a push button. Additionally, an SH1106 OLED display shows the
measured distance in centimeters or inches depending on the active mode, and
flashes a warning symbol (a triangle with an exclamation mark accompanied by
the text "Warning") whenever the obstacle moves below a minimum distance threshold.
"""

from led_matrix import Max7219Matrix
from ultrasonic import HCSR04
from button import DebouncedButton
from buzzer import PassiveBuzzer
from machine import I2C, Pin
from sh1106 import SH1106_I2C
import time
import math

# ==============================================================================
# Hardware and Logic Configuration Constants
# ==============================================================================
DISTANCE_MIN = 3        # Minimum reliable detection distance in cm (dead zone)
MAX_VALUE = 100         # Maximum considered range (100 cm) and bar graph full scale
BUZZER_PIN = 3          # GPIO pin connected to the passive buzzer
DEFAULT_DURATION = 80   # Base duration (in ms) used to calculate beep intervals
WARNING_DISTANCE = 10   # Minimum distance threshold in cm below which the OLED warning symbol starts blinking

# ==============================================================================
# Global State Variables
# ==============================================================================
# Interrupt flag indicating a button press event
button_pressed = False

# Global state variable to toggle the blinking warning icon
blink_state = True


def draw_warning(oled, x, y):
    """
    Draw a warning triangle with an exclamation mark inside on the OLED buffer.

    :param oled: Instance of SH1106_I2C display.
    :param x: Top-left X coordinate of the warning icon bounding box (15x14 px).
    :param y: Top-left Y coordinate of the warning icon bounding box.
    """
    # Outer triangle edges (15px wide, 14px high)
    oled.line(x + 7, y, x, y + 13, 1)           # Left slope
    oled.line(x + 7, y, x + 14, y + 13, 1)      # Right slope
    oled.line(x, y + 13, x + 14, y + 13, 1)     # Base line

    # Exclamation mark centered inside the triangle
    oled.vline(x + 7, y + 4, 5, 1)              # Vertical bar
    oled.pixel(x + 7, y + 11, 1)                # Bottom dot


def update_oled(oled, distance_cm, cm_mode):
    """
    Update the SH1106 OLED screen with the measured distance and proximity warning.

    Displays the formatted distance in centimeters or inches according to `cm_mode`.
    If the distance falls below DISTANCE_MIN, flashes a warning triangle and the
    "Warning" label on the lower section of the display.

    :param oled: Instance of SH1106_I2C display.
    :param distance_cm: Raw measured distance in centimeters (or < 0 on timeout).
    :param cm_mode: Boolean flag (True for 'cm', False for 'in').
    """
    global blink_state

    # Clear the frame buffer before redrawing
    oled.fill(0)

    # Header title and separator line
    oled.text("Distance Sensor", 0, 0)
    oled.hline(0, 10, 128, 1)

    if distance_cm >= DISTANCE_MIN:
        # Convert distance if inch mode is active
        display_dist = distance_cm if cm_mode else distance_cm * 0.394
        unit = "cm" if cm_mode else "in"

        # Render current distance value and active unit
        oled.text(f"Dist: {display_dist:.0f} {unit}", 0, 20)

        # Check if obstacle is closer than the minimum safe threshold
        if distance_cm < WARNING_DISTANCE:
            # Toggle visibility on each refresh cycle to create a blinking effect
            if blink_state:
                draw_warning(oled, 10, 42)
                oled.text("Warning", 32, 46)
            blink_state = not blink_state
        else:
            # Reset blink state so the warning appears immediately when triggered
            blink_state = True

    # Push the updated buffer to the SH1106 screen
    oled.show()


def button_handler():
    """
    Event handler (callback) triggered when the push button is pressed.

    Sets a global flag processed synchronously in the main loop to avoid
    blocking operations or race conditions within the interrupt context.
    """
    #print("Button pressed")
    global button_pressed
    button_pressed = True


def main():
    """
    Main application entry point.

    Initializes the hardware peripherals and debounced button, runs the
    continuous acquisition and feedback loop (LED matrix, OLED, buzzer,
    serial console), and ensures proper hardware cleanup upon program termination.
    """
    print("Press Ctrl+C to stop.")

    global button_pressed

    # Hardware Peripheral Initialization
    b = PassiveBuzzer(BUZZER_PIN)
    sensor = HCSR04(trigger_pin=14, echo_pin=15, echo_timeout_us=10000)
    matrix = Max7219Matrix(num_matrices=1, spi_id=0, sck_pin=18, mosi_pin=19, cs_pin=17, brightness=4)
    i2c = I2C(0, sda=Pin(4), scl=Pin(5), freq=400_000)
    oled = SH1106_I2C(i2c)

    # Initialize debounced push button on GPIO pin 2
    button = DebouncedButton(2, button_handler)
    # Initial display unit mode: True for centimeters (cm), False for inches (in)
    cm_mode = True

    try:
        while True:
            distance = sensor.distance_cm()
            # Verify echo validity (a negative value indicates an echo timeout)
            if distance >= DISTANCE_MIN:
                # Compute bar graph level (inversely proportional to distance)
                v = MAX_VALUE - math.floor(distance)
                matrix.show_bar(v, max_value=MAX_VALUE)

                # Trigger audio alert if the obstacle is within the 100 cm detection range
                if distance <= MAX_VALUE:
                    # Modulate beep timing in 10 cm steps (closer object yields faster beeps)
                    t = DEFAULT_DURATION * math.floor((distance // 10) + 1)
                    b.beep(duration_ms=t, pause_ms=t)

                # Process button press event to toggle measurement units
                if button_pressed:
                    button_pressed = False
                    cm_mode = not cm_mode

                # Format and print the measured distance to the serial console
                print("Distace: ", end="")
                if not cm_mode:
                    # Convert centimeters to inches (1 cm ≈ 0.394 in)
                    distance *= 0.394

                print(f"{distance:.0f} "
                      f"{'cm' if cm_mode else 'in'}")

                # Refresh the SH1106 OLED display with current distance and warning state
                update_oled(oled, distance if sensor.distance_cm() >= 0 else -1, cm_mode)

                # Short delay to stabilize display refresh and sensor readings
                time.sleep_ms(80)

            else:
                # Handle out-of-range or lost echo: clear the LED matrix bar graph
                print("TimeOut")
                matrix.show_bar(0, max_value=MAX_VALUE)
                b.stop()

            # Global loop delay between measurement cycles to reduce CPU load and false echoes
            time.sleep_ms(100)

    except KeyboardInterrupt:
        # Graceful shutdown on manual interrupt (Ctrl+C): turn off all peripherals
        print("\nProgram stopped. Exiting...")
        matrix.clear()
        b.deinit()
        oled.fill(0)
        oled.show()


if __name__ == "__main__":
    main()