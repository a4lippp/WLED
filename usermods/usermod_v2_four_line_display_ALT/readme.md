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
| Case button 0 | D3 | 0 |
| Case button 1 | D0 | 16 |
| Case button 2 | D6 | 12 |
| Case button 3 | D7 | 13 |

Connect each button between its GPIO and GND. D3, D6, and D7 use internal
pull-ups; D0/GPIO16 needs an external 10 kOhm pull-up to 3.3 V. They control
the display and media only: D3 changes display page, D0 sends Previous, D6 sends
Play/Pause (short press) or toggles display sleep (long press), and D7 sends
Next. The usermod debounces input in its normal loop and does not issue WLED
LED actions. GPIO0 is a boot-strap pin, so do not hold D3 while powering on or
resetting the board; firmware waits five seconds after setup before reading it.
If D6 or D7 is assigned as a WLED button, the usermod reads it and suppresses
the default WLED action while its display is active. Pins allocated to another
function are skipped.

The pages are WLED status, PC hardware status, media status, and clock. The
default Auto mode switches between WLED status and a clock while waiting for
the PC, and rotates through the available pages when telemetry is present.
The four configurable metric rows can show CPU, GPU, RAM, FPS, media, clock/IP,
or nothing, with optional compact progress bars.

PC data arrives over the configured UDP port (default 4210). CPU and memory
load are provided by the companion Windows bridge; GPU load is shown when
`nvidia-smi` is installed. The bridge sends FPS as unavailable by default
because Windows does not expose a generic game-FPS counter; the firmware
accepts a numeric `fps` field from a compatible status sender. Windows apps
that publish a Global System Media Transport Controls session can provide
their title, artist, and playback state. Availability depends on the media app
and its Windows integration.

### Windows PC bridge

The companion app polls Windows media sessions and sends compact status
packets to the controller. It listens for button commands on UDP port 4211.
Install Python 3.10+ and the pinned dependencies, then run:

```powershell
cd usermods\usermod_v2_four_line_display_ALT\pc_bridge
py -m pip install -r requirements.txt
py pc_bridge.py --esp-ip 192.168.1.10 --udp-port 4210
```

Replace the example address with the controller's IP. Set `--udp-port` to
match the usermod's `udpPort` setting. Allow UDP port 4211 through the PC
firewall on the local network if button commands are not received. The bridge
does not store Wi-Fi credentials or contact an external service.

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

* `enabled`, `type`, `displayMode`, `contrast`, `flip`, `refreshRate-ms`,
  `screenTimeOutSec`, and `i2c-freq-kHz` - core display configuration
* `uiStyle` - SmallOLED Bars, Compact Text, or WLED Classic
* `defaultPage` - Auto, PC HW Info, Media Player, WLED Status, or Clock
* `line1Metric` through `line4Metric` - CPU, GPU, RAM, FPS, Media, Clock/IP,
  or None
* `showBars` - show compact metric bars where applicable
* `udpPort` - PC telemetry UDP port, default 4210
* `sleepMode`, `clockMode`, and `showSeconds` - display sleep and legacy clock
  behavior

The ESP8266 loop skips display work while LEDs are updating and redraws only at
the configured interval. UDP parsing is bounded and display text uses
fixed-size buffers to avoid repeated heap allocations in the update path.
