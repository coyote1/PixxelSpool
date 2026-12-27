# NFC readers

[Back to the README](../README.md) · [Deutsch](readers.de.md)

Bambu Lab spools carry a MIFARE Classic tag (13.56 MHz) on the side, usually under the logo. Hold that spot against
the reader. To start, an inexpensive USB reader is enough.

| Reader | Connection | Status | Example |
| --- | --- | --- | --- |
| ACS ACR1252U (NFC Reader III) | USB | tested | [Amazon](https://www.amazon.de/dp/B01KIKBYAG) |
| ACS ACR122U | USB | tested | [Amazon](https://www.amazon.de/dp/B00GYPIZG6) |
| PN532 board with USB-C ("PN532 V2.0 USB-C") | USB (serial) | tested | [Amazon](https://www.amazon.de/dp/B0H3GKGDRG) |
| ACS ACR1552U | USB | should work | – |
| PN532 module V3 (Elechouse, Hailege …) | GPIO (I2C), Pi only | tested | – |

The links are examples (Amazon Germany) of what we tested, without affiliate codes. Not suitable: readers that "type"
a number like a keyboard, and 125 kHz readers. Tested another reader? Please tell us in an issue.

<details>
<summary><b>PN532 switches and wiring</b></summary>

**PN532 board with USB-C:** switches to HSU/UART (usually both OFF). PixxelSpool finds the port by itself (setting
`pn532_port` to force one). In the Home Assistant app, choose the port in the options instead.

**PN532 module V3 on the Pi:** switches to I2C (**1 = ON, 2 = OFF**), four female-to-female jumper wires, then
reboot once after installing.

| PN532 | Raspberry Pi |
| --- | --- |
| VCC | 3.3 V (pin 1) |
| GND | GND (pin 6) |
| SDA | GPIO 2 / SDA (pin 3) |
| SCL | GPIO 3 / SCL (pin 5) |

</details>

## Wireless reader

An ESP32 with a PN532 that reads the tag and sends it to PixxelSpool over Wi-Fi, with every version. The
[build page](https://pixxelhoff.github.io/PixxelSpool/reader/) offers three ways to build it: **little soldering**,
**compact** (Seeed XIAO ESP32-C3, our recommendation) or **with battery** as a handheld reader, each with parts list,
wiring and a print sheet. A little soldering is always needed: the PN532 comes without soldered pins.

Install the firmware from the browser under **Options › Devices and connections › NFC reader › Install firmware** (Chrome or Edge on a
computer), then pair it with the 6-digit code from **Pair a device**. Later updates come over Wi-Fi. If the
reader keeps dropping out, PixxelSpool shows "Loose contact", and **Wiring test** on the reader's page beeps at every
dropout while you move the wires. Details: [`firmware/esphome-reader`](../firmware/esphome-reader/README.md).
