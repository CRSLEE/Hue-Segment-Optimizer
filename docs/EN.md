![Hue Segment Optimizer](channels.svg)

# Hue Segment Optimizer

[German guide](../README.md) · [Hardware results](RESULTS.md) · [Contributing](../CONTRIBUTING.md)

A Hue Flux can expose fewer streaming channels than the number of segments it reports. This tool tests virtual positions in a separate Entertainment area. On one uncut 3 m Flux with a standard Bridge V2 it increased the number of independently controlled channels from three to seven. Other hardware and firmware may differ.

Use the color test to identify merged zones, then watch a continuous warm light sweep. The sweep compensates for unequal segment widths using the reported logical pixel counts. It fills in three seconds, holds for two and recedes in three. The tool does not address individual LEDs.

## Quick start

1. Pair the strip with the bridge in the Hue app. Create an Entertainment area containing only that strip. Stop Hue Sync, effects and dynamic scenes.
2. Install Python 3.11 or later. Download and extract the repository or clone it, then open a terminal at its root.
3. Run the commands for your platform. You can skip the pip step for positioning and REST-only tests.

**Windows PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe hue_flux.py
```

**Linux / macOS**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python hue_flux.py
```

4. Enter your bridge IPv4 address. On first use, press the physical bridge button, then press Enter. Prompts are in German. Select your strip and area by **number**.
5. Type **PRESET** to test the measured coordinates. If an improvement is found, type **BEHALTEN** to keep the new area, or press Enter to discard it. If needed, rerun with **DEEP**.
6. Type **TEST** to check each channel for five seconds, then all channels together and the REST palette where supported. **LAUF** loops until **Ctrl+C**. Let the program finish closing the stream and requesting the previous static state.

| Command | Purpose |
| --- | --- |
| PRESET | One measured pair of positions |
| SCAN | Up to ten symmetric placements |
| DEEP / DEEP500 | Up to 250 / 500 adaptive trials, several minutes |
| REST | Five colors at a shared brightness for five seconds |
| TEST / LAUF | Color diagnostics / continuous sweep |

For unattended playback after pairing, replace the example IP and exact area name. Use the virtual environment Python executable.

```bash
python hue_flux.py --bridge 192.0.2.10 --area "My Flux" --reverse
```

Omit `--reverse` for the other direction. You can set `HUE_BRIDGE` instead of passing the IP. Only single-strip areas are supported. Avoid changing the optimized positions in the Hue app. Keep your original area for screen sync.

## Privacy and recovery

Pair on a trusted LAN. The script pins the bridge certificate on first REST contact. Credentials are stored in plaintext in `%LOCALAPPDATA%\.hue-flux` or `~/.hue-flux`. Never share them. If the certificate changes, verify the device before pairing again with `--pair`.

Allow local TCP 443 and UDP 2100 for streaming. Do not expose the bridge to the internet. A failed connection or force quit can prevent state restoration or leave a temporary Flux Deep / Flux Scan area behind. Check the Hue app and remove only unwanted test areas. The program does not modify existing area layouts.

Independent community project, not affiliated with Signify. [MIT license](../LICENSE).
