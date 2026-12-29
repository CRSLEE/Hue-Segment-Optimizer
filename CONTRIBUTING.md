# Share a measurement or a fix

[Open an issue](https://github.com/CRSLEE/Hue-Segment-Optimizer/issues/new) in English or German. Reports where the preset did **not** improve the layout are useful too.

## Measurement template / Messprotokoll

- Strip model, length, cuts or extensions / Modell, Länge und Änderungen
- Bridge type and firmware, if known / Bridge und Firmware
- Logical pixels, segment lengths / Pixel und Segmentlängen
- Channels before and after / Kanäle vorher und nachher
- Method and virtual XYZ endpoints / Suchmodus und virtuelle Endpunkte
- Visible result of TEST / Beobachtung beim Farbtest

Do not post key files, API headers, IP addresses, device identifiers, private room names or unredacted logs. Use synthetic fixtures in tests. Report security issues privately to the maintainer instead of publishing credentials.

## Development

From the repository root with Python 3.11 or newer:

```bash
python -m unittest discover -s tests -v
python hue_flux.py --help
```

The tests use simulated responses and no network. For pull requests describe the change, add a regression test, and distinguish hardware results from simulated tests. Preserve the single-device checks and the rule that only the newly created temporary area may be changed or removed.
