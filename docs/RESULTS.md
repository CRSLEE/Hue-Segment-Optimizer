# From three channels to seven

[Deutsch](../README.md) · [English](EN.md)

![Three channel groupings for 18 logical pixels](channels.svg)

## Hardware / Versuchsaufbau

| Item | Observed value |
| --- | --- |
| Light | Philips Hue Flux, uncut 3 m, model 929004610402 |
| Bridge | Hue Bridge V2, white square model |
| Area | One strip, screen configuration for scans |
| Gradient API | 18 logical pixels, 5 color points, segmented palette visually confirmed |
| Entertainment | 7 reported segments, configurable = false, max_segments = 10 |
| Firmware | Not recorded |

## Measurements / Messwerte

The same strip and controller were used throughout. Each row lists the number of logical pixels assigned to each channel in strip order. The graphic shows rows 1, 3 and 5.

| Configuration | Channels | Pixels per channel |
| --- | ---: | --- |
| Horizontal in app | 3 | 7 · 9 · 2 |
| Vertical in app | 3 | 2 · 9 · 7 |
| Symmetric scan | 5 | 4 · 3 · 4 · 3 · 4 |
| Adaptive search, attempt 57 | 6 | Not recorded |
| Adaptive search, attempt 89 | 7 | 2 · 2 · 3 · 4 · 3 · 2 · 2 |

The original run found seven channels at attempt 89. The public version tries those coordinates first. New searches are randomized and may end differently. The bridge reported seven distinct channel IDs. The owner also ran the color test and continuous animation on the physical strip. No photometric measurements were taken.

## Reproduction / Nachstellen

Select the strip, choose its single-device area and type **PRESET**. These are virtual room coordinates, not mounting distances.

| Layout | Start (x, y, z) | End (x, y, z) |
| --- | --- | --- |
| 5 channels | (-1, 1, 1) | (1, -1, -1) |
| 7 channels | (0.629, 0.279, 0.806) | (-0.942, -0.380, -0.566) |

For a successful reproduction, verify that each channel contains one distinct segment. Run **TEST** and observe both ends as well as the center. The five-point REST palette at the end is a separate comparison.

| Channel | Segment | Logical pixels, inclusive | Estimated length |
| ---: | ---: | --- | ---: |
| 0 | 0 | 0–1 | 33.3 cm |
| 1 | 1 | 2–3 | 33.3 cm |
| 2 | 2 | 4–6 | 50.0 cm |
| 3 | 3 | 7–10 | 66.7 cm |
| 4 | 4 | 11–13 | 50.0 cm |
| 5 | 5 | 14–15 | 33.3 cm |
| 6 | 6 | 16–17 | 33.3 cm |

Lengths assume equal pixel spacing. The reported maximum of ten is not evidence that ten channels are available.

## Method / Methode

The program reads entertainment services and maps channel members back to segment indices. It writes two virtual anchor points to a new area and reads back the grouping calculated by the bridge. It rejects missing or duplicate segment assignments and foreign devices. More channels rank first. For ties, a smaller sum of squared pixel counts favors more even widths.

**DEEP** varies the six coordinates independently, sampling new diagonals and refining promising candidates. It stops at one channel per reported segment or at the search budget. This is a heuristic, not a proof of the best possible layout.

## Background

- [Philips Hue developer portal](https://developers.meethue.com/) — Hue API and Entertainment resources.
- [Hue Entertainment Python client](https://github.com/music-assistant/hue-entertainment) — streaming transport.
- [Prior community report](https://www.reddit.com/r/Hue/comments/1y9n9aq/) — another user also reported seven channels for an isolated Flux and merging in mixed areas.
