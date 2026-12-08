# I2C 4 Line Display Usermod

This usermod provides a four-line status display for SSD1306 and compatible
128x32 or 128x64 OLEDs. On the supplied 128x64 profile, the main view shows
Wi-Fi status and SSID, IP address, the effect and palette in rotation, and
power, brightness, nightlight, and time. The network overlay shows connection
details. When screen sleep is enabled, the display can show a clock instead of
turning off; configure NTP and the time zone in WLED for a valid clock.

The implementation follows the WLED [4LineDisplay guide](https://mm.kno.wled.ge/usermods/4LineDisplay/)
and the upstream [MoonModules/WLED-MM](https://github.com/MoonModules/WLED-MM)
adaptation while using WLED's standard usermod and button APIs.

## Wemos D1 Mini wiring

The supplied build profile targets a 4 MB Wemos D1 Mini with DIO flash:

| Device | D1 Mini pin | GPIO |
|---|---|---:|
| OLED SDA | D2 | 4 |
| OLED SCL | D1 | 5 |
| Button 0 | D3 | 0 |
| Button 1 | D5 | 14 |
| Button 2 | D6 | 12 |
| Button 3 | D7 | 13 |

Connect each button between its GPIO and GND. The profile configures them as
WLED push buttons, which are active LOW and use the ESP8266 internal pull-ups.
GPIO0 is a boot-strap pin: do not hold its button while powering on or resetting
the board. WLED samples buttons from its normal main loop after firmware setup.
If an existing `cfg.json` has button settings, configure these four pins under
WLED's Hardware settings; saved hardware settings take precedence over build
defaults.

## Build profile

Copy `platformio_override.ini.sample` to `platformio_override.ini` in the
repository root. It enables this usermod and selects SSD1306 128x64, I2C pins
SDA=4/SCL=5, the three button pins, 4 MB flash, and DIO mode. It contains no
network credentials.

This compact profile keeps core LED control, Wi-Fi, the web UI/WebSockets,
OTA, and this display usermod. To reduce flash and RAM use, it disables Alexa,
Hue Sync, IR, MQTT, Adalight, Loxone, ESP-NOW, 2D/particle effects, PixelForge,
Improv Wi-Fi scanning, and the default AudioReactive usermod. Use the standard
`nodemcuv2` profile if those features are needed.

A prebuilt image for this 4 MB ESP8266 profile is available at
[`firmware/nodemcuv2_4line_display_compact.bin`](firmware/nodemcuv2_4line_display_compact.bin).
Install it through the device's `/update` page; do not use it on other targets.

## Configuration

These settings are available under **Config > Usermods > 4LineDisplay** and are
stored in `cfg.json`:

* `enabled` - enable or disable the usermod
* `type` - display type; select SSD1306 128x64 for the supplied profile
* `displayMode` - Dark Mode (normal OLED polarity) or Light Mode (inverse text)
* `refreshRate-ms` - refresh interval, clamped to 250-5000 ms on ESP8266
* `screenTimeOutSec`, `sleepMode`, `clockMode`, and `showSeconds` - screen
  saver and clock behavior
* `contrast`, `flip`, and `i2c-freq-kHz` - display configuration

The ESP8266 loop skips display work while LEDs are updating and redraws only at
the configured interval. Display text uses fixed-size buffers to avoid repeated
heap allocations in the update path.
