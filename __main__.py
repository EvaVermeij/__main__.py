#!/usr/bin/python

# seven-segment module Main function
# Author: Eva vermeije avermeij@seattleu.edu   rey m ameyer5@seattleu.edu
#BOOTH

from traceback import print_exc
from sys import stdout
from os import path
from re import compile
from argparse import ArgumentParser
from time import sleep, monotonic
from gpiozero import Button, LED


from .display import *
from .clock import Clock



def main():
    clock = None
    channels_set = False
    clock_pattern = compile(r"([12]?)(\d):([0-5])(\d)")

    try:
        parser = ArgumentParser(description='Seven-Segment Clock Display')
        parser.add_argument('mode',
                            default='clock',
                            const='clock',
                            nargs='?',
                            choices=['clock', 'timer', 'stopwatch', 'freeform'],
                            help='list of modes (default: %(default)s)')
        parser.add_argument('-a',
                            '--alarm',
                            action='store',
                            help="Alarm time, H:MM format (24hr)")
        parser.add_argument('-m',
                            '--music',
                            action='store',
                            help="Music to play as alarm")
        parser.add_argument('-t',
                            '--timerstart',
                            action='store',
                            help="Timer start, MM:SS format")

        args = parser.parse_args()

        # Setup and Initialize the GPIO pins
        init_display(channels_set)
        led = LED(27)
        # button = Button(26, pull_up=None, active_state=False)
        button = Button(26)

        if args.mode == 'clock':
            alarm = None
            music_file = None
            if args.alarm is not None:
                m = clock_pattern.match(args.alarm)
                if m is None:
                    print(f"ERROR: Invalid alarm argument '{args.alarm}'. Must be 'H:MM'")
                else:
                    print(f"Alarm set to {args.alarm}")
                    alarm = args.alarm.replace(":", "")
                    if m.group(1) == '':
                        alarm = " " + alarm
                    if args.music is not None:
                        if path.isfile(args.music):
                            music_file = args.music
                        else:
                            print(f"ERROR: Cannot find '{args.music}' file")

            print("Running 'clock' mode ...")
            clock = Clock()
            clock.set_alarm(alarm)
            clock.set_music(music_file)
            clock.start()
            # Stay in 'clock' mode until Ctrl+c
            while True:
                sleep(1.0)

        elif args.mode == 'stopwatch':
            print("Running stopwatch mode ...")

            # Initial state
            state = 0
            start_time = 0
            elapsed_time = 0
            last_blink = monotonic()
            led_state = False
            button_was_pressed = False

            while True:
                current_time = monotonic()

                # Detect a new button press
                if button.is_pressed and not button_was_pressed:
                    button_was_pressed = True
                    print("Button is BLEHH")
                    if state == 0:
                        # State A -> Running
                        state = 1
                        start_time = current_time
                        last_blink = current_time

                    elif state == 1:
                        # Running -> Paused
                        elapsed_time = current_time - start_time
                        state = 2
                        led.on()

                    elif state == 2:
                        # Paused -> Reset
                        state = 0
                        elapsed_time = 0
                        led.off()

                # Wait for button release before accepting another press
                if not button.is_pressed:
                    button_was_pressed = False

                if state == 0:
                    # State A: Display 000.0, LED off
                    digits = "0000"
                    led.off()

                elif state == 1:
                    # State B: Count elapsed time
                    elapsed_time = current_time - start_time

                    tenths = int(elapsed_time * 10)
                    tenths = tenths % 10000

                    digits = f"{tenths:04d}"

                    # Blink LED every 0.5 seconds
                    if current_time - last_blink >= 0.5:
                        led_state = not led_state
                        led.value = led_state
                        last_blink = current_time

                elif state == 2:
                    # State C: Keep displaying stopped time
                    tenths = int(elapsed_time * 10)
                    tenths = tenths % 10000

                    digits = f"{tenths:04d}"
                    led.on()

                # Decimal point creates 000.0 display
                activate_displays(
                    digits,
                    decimal_point=[False, False, True, False]
                )

                sleep(0.01)

        elif args.mode == 'timer':

            print("Running timer mode ...")

            # Validate timer argument
            if args.timerstart is None:
                raise ValueError(
                    "Please provide a timer using --timerstart MM:SS"
                )

            timer_pattern = compile(r"^(\d{1,2}):([0-5]\d)$")
            m = timer_pattern.fullmatch(args.timerstart)

            if m is None:
                raise ValueError(
                    "Invalid timer. Use MM:SS (example: 05:30)"
                )

            minutes = int(m.group(1))
            seconds = int(m.group(2))

            total_seconds = minutes * 60 + seconds

            if total_seconds == 0:
                raise ValueError("Timer must be greater than 00:00")

            if total_seconds > 5999:
                raise ValueError("Timer cannot exceed 99:59")

            print(f"Timer started: {args.timerstart}")

            start_time = monotonic()
            last_colon_blink = monotonic()
            colon_state = True

            while True:
                current_time = monotonic()

                elapsed = current_time - start_time
                remaining = max(0, total_seconds - int(elapsed))

                if remaining == 0:
                    break

                # Convert remaining seconds into MM:SS
                minutes = remaining // 60
                seconds = remaining % 60

                digits = f"{minutes:02d}{seconds:02d}"

                # Blink colon every 0.5 seconds
                if current_time - last_colon_blink >= 0.5:
                    colon_state = not colon_state
                    last_colon_blink = current_time

                activate_displays(
                    digits,
                    set_colon=colon_state
                )

                sleep(0.01)

            # Timer finished
            print("Timer finished!")

            digits = "0000"
            led_state = False
            last_blink = monotonic()

            # Blink LED until button is pressed
            while not button.is_pressed:

                current_time = monotonic()

                if current_time - last_blink >= 0.5:
                    led_state = not led_state
                    led.value = led_state
                    last_blink = current_time

                activate_displays(
                    digits,
                    set_colon=True
                )

                sleep(0.01)

            # Stop LED when button is pressed
            led.off()
            print("Timer stopped.")

        else:   # args.mode == 'freeform'

            # Let user enter 4 characters
            string = input("Enter what you want the clock display to print: ")

            # Parse Clock entry
            m = clock_pattern.match(string)
            if m is None:
                pass
            elif m.group(1) == '2' and m.group(2) not in "0123":
                raise ValueError("Clock - Invalid entry")
            else:
                print("Valid clock entry")
                # Sets the Digits
                if m.group(1) == '':
                    digits = " "
                else:
                    digits = m.group(1)
                for i in range(2, 5):
                    digits += m.group(i)
                while True:
                    activate_displays(digits, set_colon=True)
            print("not a clock entry")

            # Parse number
            try:
                # noinspection PyUnusedLocal
                value = float(string)
                print("Valid number")
                # TODO: write your code here!
                # Watch for negative values, floating points...
            except ValueError:
                pass
                print("not a number")

            # Parse anything else
            valid_char = ''.join(list(SEGS_FOR_CHAR.keys())).replace("-", "\\-").replace("[","").replace("]","")
            print(valid_char)
            pattern = compile(
                rf"([{valid_char}])?(\.)?([{valid_char}])?(\.)?(:)?([{valid_char}])?(\.)?(')?([{valid_char}])?(\.)?")
            m = pattern.match(string)
            if m is None:
                pass
            elif m.groups() != (None, None, None, None, None, None, None, None, None, None):
                digit_group_indexes = [1, 3, 6, 9]
                dp_group_indexes = [2, 4, 7, 10]
                print(m.groups())
                digits = ""
                dp = [False] * 4
                for i in digit_group_indexes:
                    if m.group(i) is None:
                        digits += " "
                    else:
                        digits += m.group(i)
                dp_idx = 0
                for i in dp_group_indexes:
                    dp[dp_idx] = m.group(i) is not None
                    dp_idx += 1
                set_colon = m.group(5) is not None
                set_thousand = m.group(8) is not None
                while True:
                    activate_displays(digits, decimal_point=dp, set_colon=set_colon, set_thousand=set_thousand)

            digits = "-Err"
            print(f"Could not parse entry, showing: '{digits}'")
            while True:
                activate_displays(digits)

    except KeyboardInterrupt:
        if clock is not None:
            clock.stop()
        print("\b\b  \nCtrl+c pressed, exiting")
    except ValueError as e:
        print(e)
    except Exception:
        print("-" * 60)
        print_exc(file=stdout)
        print("-" * 60)
    finally:
        cleanup()


if __name__ == "__main__":
    main()


