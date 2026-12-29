"""Hue Segment Optimizer. Python 3.11+. Run with --help for options."""
import argparse
import ipaddress
import asyncio
import hashlib
import http.client
import json
import os
from pathlib import Path
import ssl
import sys
import time
import uuid
import random

HOST: str
FILE: Path
ROOT = "/clip/v2/resource/"


def request(method, path, creds, body=None):
    # Lokales Bridge-Zertifikat beim ersten Kontakt merken.
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    conn = http.client.HTTPSConnection(HOST, timeout=6, context=ctx)
    try:
        conn.connect()
        pin = hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest()
        if creds.setdefault("pin", pin) != pin:
            raise RuntimeError("Bridge-Zertifikat geändert. Zuerst IP und Bridge prüfen!")
        headers = {"Content-Type": "application/json"}
        if "username" in creds:
            headers["hue-application-key"] = creds["username"]
        conn.request(method, path, json.dumps(body) if body else None, headers)
        res = conn.getresponse()
        if res.status in (401, 403):
            raise RuntimeError("Zugriff verweigert. Bei ungültigem Schlüssel mit --pair neu koppeln.")
        if not 200 <= res.status < 300:
            try:
                reason = json.loads(res.read())["errors"][0]["description"]
            except (ValueError, KeyError, TypeError, IndexError):
                reason = res.reason
            raise RuntimeError(f"HTTP {res.status} bei {method} {path}: {reason}")
        raw = res.read()
        if method == "DELETE" and not raw:
            return []
        data = json.loads(raw)
        if path == "/api":
            return data[0]
        if data.get("errors"):
            raise RuntimeError(str(data["errors"][0].get("description", "Hue-Fehler")))
        return data["data"]
    finally:
        conn.close()


def login(pair=False):
    if FILE.exists() and not pair:
        return json.loads(FILE.read_text(encoding="utf-8"))
    creds = {}
    input("Jetzt die große Taste der Hue Bridge kurz drücken, dann hier Enter ... ")
    for _ in range(12):
        reply = request("POST", "/api", creds, {
            "devicetype": "fluxlauflicht#python", "generateclientkey": True})
        if "success" in reply:
            for key in ("username", "clientkey"):
                creds[key] = reply["success"][key]
            FILE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            tmp = FILE.with_suffix("." + uuid.uuid4().hex + ".tmp")
            with os.fdopen(os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
                json.dump(creds, f)
            tmp.replace(FILE)
            print("Gekoppelt. Private Schlüsseldatei nicht weitergeben:", FILE)
            return creds
        if reply["error"]["type"] != 101:
            raise RuntimeError("Kopplung abgelehnt, Hue-Fehler " + str(reply["error"]["type"]))
        time.sleep(1)
    raise RuntimeError("Tastendruck nicht erkannt. Bitte erneut starten.")


def choose(items, label):
    for i, (name, _) in enumerate(items, 1):
        print(f"{i:2}. {name}")
    while True:
        s = input(label + " (Nummer, Enter beendet): ").strip()
        if not s:
            sys.exit(0)
        if s.isdecimal() and 1 <= int(s) <= len(items):
            return items[int(s)-1][1]


def channels(area, services):
    # Nur eindeutige Kanäle desselben Geräts. Segmentindex statt Raumposition.
    pairs = []
    for ch in area.get("channels", []):
        members = ch.get("members", [])
        if not members or any(m["service"]["rid"] not in services for m in members):
            return []
        pairs.append((min(m["index"] for m in members), ch["channel_id"]))
    return [cid for _, cid in sorted(pairs)]


def widths_for(area, ids, services):
    sizes = {}
    for ch in area["channels"]:
        try:
            sizes[ch["channel_id"]] = sum(services[m["service"]["rid"]][m["index"]]["length"]
                                          for m in ch["members"])
        except (IndexError, KeyError, TypeError):
            return [1] * len(ids)
    return [max(1, sizes[c]) for c in ids]


def levels(t, widths):
    # 3 s füllen, 2 s halten, 3 s zurück. Sanfte Überlappung an den Grenzen.
    phase = t % 8
    edge = min(phase / 3, 1, (8 - phase) / 3) * sum(widths)
    start, values = 0, []
    for i, width in enumerate(widths):
        left = start - (0.25 * width if i else 0)
        start += width
        right = start + (0.25 * width if i+1 < len(widths) else 0)
        x = max(0, min(1, (edge-left)/(right-left)))
        values.append(x*x*(3-2*x))
    return values


def mapping(area, ids, services):
    for location in area.get("locations", {}).get("service_locations", []):
        print("Positionspunkte des Strips:", location.get("positions", []))
    print("Zuordnung laut Bridge (alle Nummern ab 0):")
    seen = set()
    for cid in ids:
        ch = next(c for c in area["channels"] if c["channel_id"] == cid)
        parts = []
        for member in sorted(ch["members"], key=lambda m: m["index"]):
            rid, i = member["service"]["rid"], member["index"]
            seen.add((rid, i))
            label = f"Segment {i}"
            if 0 <= i < len(services[rid]):
                seg = services[rid][i]
                start = seg["start"]
                label += f" (Pixel {start}-{start + seg['length'] - 1})"
            parts.append(label)
        print(f"  Kanal {cid} -> " + ", ".join(parts), "| XYZ:", ch.get("position", "?"))
    missing = [i for rid, segs in services.items() for i in range(len(segs))
               if (rid, i) not in seen]
    if missing:
        print("Keinem Kanal ausdrücklich zugeordnet:", missing)


CONFIG = "entertainment_configuration"


def score(area, services):
    ids = channels(area, services)
    if not ids or len(ids) != len(set(ids)):
        return (0, 0)
    sizes, indices = [], []
    for ch in area["channels"]:
        pixels = 0
        for m in ch["members"]:
            rid, i = m["service"]["rid"], m["index"]
            if not 0 <= i < len(services[rid]):
                return (0, 0)
            indices.append((rid, i))
            pixels += services[rid][i]["length"]
        sizes.append(pixels)
    expected = [(rid, i) for rid, segs in services.items() for i in range(len(segs))]
    if sorted(indices) != sorted(expected):
        return (0, 0)
    return (len(ids), -sum(s*s for s in sizes))


PRESET = (0.629, 0.279, 0.806, -0.942, -0.38, -0.566)
WINNER = (-1, 1, 1, 1, -1, -1)


def candidate(trials, seen, rng):
    """Sechs Koordinaten. Abwechselnd neue Diagonalen und lokale Verfeinerung."""
    if not seen:
        return PRESET
    if WINNER not in seen:
        return WINNER
    # Zunächst beide Endpunkte separat nach innen verschieben.
    for step in (0.25, 0.55, 0.1):
        for i in range(6):
            point = list(WINNER)
            point[i] *= 1-step
            if tuple(point) not in seen:
                return tuple(point)
    ranked = sorted(trials, key=lambda x: x[0], reverse=True)
    for _ in range(150):
        if rng.random() < 0.38:
            signs = [rng.choice((-1, 1)) for _ in range(3)]
            p = [s * rng.uniform(.32, 1) for s in signs + [-v for v in signs]]
            if rng.random() < .4:
                p[rng.randrange(6)] = rng.uniform(-1, 1)
        else:
            p = list(rng.choice(ranked[:8])[1])
            scale = rng.choice((.06, .15, .32, .65))
            for i in rng.sample(range(6), rng.randint(1, 6)):
                p[i] += rng.uniform(-scale, scale)
        p = tuple(round(max(-1, min(1, v)), 3) for v in p)
        if p not in seen and sum((a-b)**2 for a,b in zip(p[:3],p[3:])) >= 2.25:
            return p
    raise RuntimeError("Keine neue Position gefunden.")


def scan(creds, original, services, limit=0):
    refs = {m["service"]["rid"] for c in original["channels"] for m in c["members"]}
    if len(refs) != 1:
        raise RuntimeError("Für SCAN genau einen Entertainment-Dienst auswählen.")
    rid = refs.pop()
    services = {rid: services[rid]}
    target = len(services[rid])
    if target < 2:
        raise RuntimeError("Keine auswertbare Segmentliste.")
    base = score(original, services)
    if base[0] == target:
        print("Bereits ein eigener Kanal je Segment. Für das Lauflicht LAUF wählen.")
        return None
    before = request("GET", ROOT+CONFIG, creds)
    if limit:
        # Vergleiche mit der besten bereits gespeicherten Zuordnung dieses Strips.
        base = max([base] + [score(a, services) for a in before])
        print(f"Beste bestehende Zuordnung: {base[0]} von {target} Kanälen")
        if base[0] == target:
            print("Alle Segmente sind schon getrennt. Diesen Bereich direkt auswählen.")
            return None
    if any(a.get("status") == "active" for a in before):
        raise RuntimeError("Zuerst Hue Sync beenden.")
    name = ("Flux Deep " if limit else "Flux Scan ") + uuid.uuid4().hex[:6]
    print(f"Erstelle separaten Bereich '{name}'. Bestehende Bereiche bleiben unverändert.")
    print("Ohne BEHALTEN wird der neue Bereich nach dem Vergleich wieder entfernt.")
    def locations(vector):
        positions = [dict(zip("xyz", p)) for p in (vector[:3], vector[3:])]
        return {"service_locations": [{"service": {"rid": rid, "rtype": "entertainment"},
                                       "positions": positions}]}
    vectors = [(1,0,0), (1,1,1), (1,-1,1), (1,1,-1), (1,-1,-1),
               (1,1,0), (1,0,1), (0,1,1), (0,1,0), (0,0,1)]
    vectors = [PRESET] if limit else [tuple(-x for x in v)+v for v in vectors]
    body = {"metadata": {"name": name}, "configuration_type": "screen",
            "locations": locations(vectors[0])}
    created = request("POST", ROOT+CONFIG, creds, body)
    new_id = next((r["rid"] for r in created if r.get("rtype") == CONFIG), None)
    if not new_id or new_id in {a["id"] for a in before}:
        raise RuntimeError(f"Neue ID unklar. In der App nach '{name}' sehen.")
    path = ROOT+CONFIG+"/"+new_id

    def own():
        area = request("GET", path, creds)[0]
        loc = area.get("locations", {}).get("service_locations", [])
        if (area["id"] != new_id or area.get("metadata", {}).get("name") != name
                or area.get("status") != "inactive" or len(loc) != 1
                or loc[0]["service"]["rid"] != rid):
            raise RuntimeError("Testbereich verändert oder aktiv. Keine weiteren Änderungen.")
        return area

    def measure(vector, update):
        if update:
            own()
            request("PUT", path, creds, {"locations": locations(vector)})
        time.sleep(1.0 if limit else 0.65)
        area = own()
        pts = area["locations"]["service_locations"][0].get("positions", [])
        desired = locations(vector)["service_locations"][0]["positions"]
        if len(pts) != 2 or any(abs(p[k]-q[k]) > 0.02 for p,q in zip(pts,desired) for k in "xyz"):
            print("Abweichende Positionsrückmeldung:", pts)
            return (0, 0), area
        rank = score(area, services)
        if limit and rank[0] and rank > best:
            # Eine kurzzeitig veraltete Kanalzuordnung nicht als Rekord werten.
            time.sleep(.45)
            area = own()
            rank = score(area, services)
        return rank, area

    keep = False
    try:
        best, chosen = (0, 0), None
        trials, seen, rng = [], set(), random.Random()
        total = limit or len(vectors)
        for i in range(total):
            vector = candidate(trials, seen, rng) if limit else vectors[i]
            seen.add(vector)
            rank, area = measure(vector, i > 0)
            trials.append((rank, vector))
            if not limit or i == 0 or rank > best or (i+1) % 10 == 0:
                print(f"[{i+1}/{total}] {rank[0]} Kanäle | Bisher maximal {max(best, rank)[0]}",
                      flush=True)
            if rank > best:
                best, chosen = rank, vector
                print("Beste Endpunkte:", chosen[:3], "->", chosen[3:], flush=True)
            if best[0] == target:
                break
        if chosen is None:
            print("Keine vollständige Zuordnung bestätigt.")
            return None
        check, area = measure(chosen, chosen != vector)
        if check != best:
            raise RuntimeError("Kanalzuordnung bei Kontrollmessung nicht stabil.")
        print(f"Vergleichswert: {base[0]} | Beste Messung: {best[0]} von {target} Kanälen")
        mapping(area, channels(area, services), services)
        if best <= base:
            print("Keine Verbesserung bei Kanalzahl oder gleichmäßigerer Pixelverteilung.")
            return None
        if input("Neuen Bereich für weitere Tests speichern? BEHALTEN oder Enter: ").strip().upper() == "BEHALTEN":
            keep = True
            print("Gespeichert:", name)
            return area
    finally:
        if not keep:
            try:
                own()
                request("DELETE", path, creds)
                print("Temporären Bereich entfernt:", name)
            except Exception:
                print("Aufräumen nicht bestätigt. Bitte in der Hue-App prüfen:", name)
                raise


COLORS = [("Rot", (32000, 0, 0)), ("Grün", (0, 32000, 0)), ("Blau", (0, 0, 32000)),
          ("Gelb", (30000, 25000, 0)), ("Violett", (20000, 0, 30000)),
          ("Türkis", (0, 27000, 26000)), ("Orange", (32000, 9500, 0))]


async def diagnose(session, command, ids):
    for i in range(len(ids)+1):
        frame, labels = [], []
        for j, cid in enumerate(ids):
            name, rgb = COLORS[j % len(COLORS)] if j == i or i == len(ids) else ("aus", (0, 0, 0))
            labels.append(f"Kanal {cid} {name}")
            frame.append(command(channel_id=cid, red=rgb[0], green=rgb[1], blue=rgb[2]))
        print(f"Test {i+1} (5 s): " + " | ".join(labels), flush=True)
        end = time.monotonic() + 5
        while time.monotonic() < end:
            session.send(frame)
            await asyncio.sleep(1/30)


def palette():
    xy = [(0.68, 0.31), (0.20, 0.69), (0.155, 0.06), (0.445, 0.515), (0.32, 0.15)]
    return {"on": {"on": True}, "dimming": {"brightness": 45},
            "gradient": {"mode": "segmented_palette",
                         "points": [{"color": {"xy": {"x": x, "y": y}}} for x, y in xy]}}


async def animate(creds, area, ids, diagnostic, widths):
    from hue_entertainment import EntertainmentSession, LightColorCommand
    session = EntertainmentSession(HOST, creds["username"], creds["clientkey"])
    try:
        await session.start(area["id"])
        if diagnostic:
            await diagnose(session, LightColorCommand, ids)
            return
        print("Lauflicht aktiv. Zum Beenden einmal Strg+C drücken.", flush=True)
        start = time.monotonic()
        while True:
            frame = []
            for cid, v in zip(ids, levels(time.monotonic()-start, widths)):
                frame.append(LightColorCommand(channel_id=cid, red=int(26000*v),
                             green=int(16000*v), blue=int(7000*v)))
            session.send(frame)
            await asyncio.sleep(1/30)
    finally:
        await session.aclose()


def snapshot(light):
    state = {"on": {"on": light["on"]["on"]}}
    if "dimming" in light:
        state["dimming"] = {"brightness": light["dimming"]["brightness"]}
    grad = light.get("gradient", {})
    mirek = light.get("color_temperature", {}).get("mirek")
    if len(grad.get("points", [])) >= 2:
        state["gradient"] = {k: grad[k] for k in ("points", "mode") if k in grad}
    elif mirek:
        state["color_temperature"] = {"mirek": mirek}
    elif "color" in light:
        state["color"] = {"xy": light["color"]["xy"]}
    return state


def main():
    global HOST, FILE
    parser = argparse.ArgumentParser(description="Hue Segment Optimizer (interactive, German prompts)")
    parser.add_argument("--bridge", default=os.environ.get("HUE_BRIDGE"), help="Bridge IPv4 address or set HUE_BRIDGE")
    parser.add_argument("--pair", action="store_true", help="Pair again and replace local credentials")
    parser.add_argument("--reverse", action="store_true", help="Reverse animation order")
    parser.add_argument("--area", help="Run continuously in this existing, single-strip area")
    args = parser.parse_args()
    try:
        HOST = str(ipaddress.IPv4Address(args.bridge or input("Hue Bridge IPv4: ").strip()))
    except ValueError:
        parser.error("Invalid IPv4 address")
    FILE = Path(os.getenv("LOCALAPPDATA") or Path.home()) / ".hue-flux" / (HOST + ".json")
    print("Hue Segment Optimizer | Bridge", HOST)
    creds = login(args.pair)
    def get(resource):
        return request("GET", ROOT+resource, creds)
    devices = {d["id"]: d for d in get("device")}
    options = []
    for light in get("light"):
        if "gradient" not in light:
            continue
        dev = devices[light["owner"]["rid"]]
        product = dev["product_data"]
        label = f'{dev["metadata"]["name"]} | {product["product_name"]} ({product["model_id"]})'
        options.append((label, light))
    if not options:
        return print("Keine Gradient-Leuchten gefunden. Hue-App und Firmware prüfen.")
    configs = get("entertainment_configuration")
    direct = args.area is not None
    if direct:
        matches = [a for a in configs if (a.get("metadata", {}).get("name") or a.get("name")) == args.area]
        if len(matches) != 1:
            return print("Bereich nicht eindeutig gefunden.")
        target = matches[0]
        owners = {e["id"]: e.get("owner", {}).get("rid") for e in get("entertainment")}
        refs = {owners.get(m["service"]["rid"]) for c in target["channels"] for m in c["members"]}
        options = [(label, l) for label,l in options if refs == {l["owner"]["rid"]}]
        if len(options) != 1:
            return print("Bereich muss genau einen Gradient-Strip enthalten.")
        light = options[0][1]
    else:
        light = choose(options, "Flux auswählen")
    grad = light["gradient"]
    print("Farbpunkte:", grad.get("points_capable"), "| Pixel:", grad.get("pixel_count"))
    print("Modi:", grad.get("mode_values", []))
    print("Effekte:", light.get("effects_v2", {}).get("action", {}).get("effect_values")
          or light.get("effects", {}).get("effect_values", []))
    services = {}
    for ent in get("entertainment"):
        if ent.get("owner", {}).get("rid") == light["owner"]["rid"]:
            services[ent["id"]] = ent.get("segments", {}).get("segments", [])
            print("Segmentdaten:", ent.get("segments", "nicht gemeldet"))
    areas = []
    for area in configs:
        ids = channels(area, services)
        if ids:
            name = area.get("metadata", {}).get("name") or area.get("name", "Flux")
            print(f"{name}: {len(ids)} unabhängige Kanäle, Reihenfolge {ids}")
            if len(ids) >= 1:
                areas.append((name, (area, ids)))
    if not areas:
        return print("Kein eigener Entertainment-Bereich gefunden. In der Hue-App "
                     "einen Entertainment-Bereich nur mit diesem Flux anlegen und erneut starten. "
                     "Bei nur einem Kanal ist kein räumliches Lauflicht möglich.")
    if direct:
        area = target
        ids = channels(area, services)
        if len(ids) < 2 or score(area, services)[0] != len(ids):
            return print("Segmentzuordnung unvollständig. Bitte interaktiv prüfen.")
        print("Automatisch gewählt:", args.area)
    else:
        area, ids = areas[0][1] if len(areas)==1 else choose(areas, "Bereich")
    if args.reverse:
        ids.reverse()
    mapping(area, ids, services)
    if direct:
        action = "LAUF"
    else:
        print("PRESET = erfolgreiche 3-m-Koordinaten in einem temporären Bereich testen")
        print("DEEP = bis 250 Positionen | DEEP500 = bis 500 (jeweils neuer temporärer Bereich)")
        print("SCAN = eigenen temporären Bereich anlegen und bis zu 10 Positionen vergleichen")
        print("TEST = Farbdiagnose | LAUF = Dauerbetrieb | REST = nur fünf Farben")
        action = input("Auswahl, Enter beendet: ").strip().upper()
    if action in ("PRESET", "SCAN", "DEEP", "DEEP500"):
        area = scan(creds, area, services, {"PRESET": 1, "SCAN": 0, "DEEP": 250, "DEEP500": 500}[action])
        if not area:
            return
        ids = channels(area, services)
        if args.reverse:
            ids.reverse()
        action = input("Jetzt TEST, LAUF oder REST? Enter beendet: ").strip().upper()
    if action not in ("TEST", "LAUF", "REST"):
        return
    if action == "LAUF" and len(ids) < 2:
        return print("Bitte zuerst PRESET versuchen.")
    if action != "REST":
        try:
            import hue_entertainment
        except ImportError:
            return print("Für den Test zuerst installieren: python -m pip install hue-entertainment==0.6.2")
    path = "light/" + light["id"]
    current = get(path)[0]
    configs = get("entertainment_configuration")
    fresh = next((a for a in configs if a["id"] == area["id"]), {})
    if (any(a.get("status") == "active" for a in configs)
            or fresh.get("status") != "inactive" or fresh.get("channels") != area["channels"]):
        return print("Hue Sync aktiv oder Bereich verändert. Bitte prüfen und erneut starten.")
    if (current.get("dynamics", {}).get("status") == "dynamic_palette"
            or current.get("effects", {}).get("status") not in (None, "no_effect")):
        return print("Bitte laufende Effekte und dynamische Szenen zuerst beenden.")
    old = snapshot(current)
    def idle():
        for _ in range(12):
            time.sleep(0.3)
            if (get(path)[0].get("mode") != "streaming" and
                    not any(a.get("status") == "active" for a in get("entertainment_configuration"))):
                return True
        return False
    try:
        if action != "REST":
            asyncio.run(animate(creds, fresh, ids, action == "TEST", widths_for(fresh, ids, services)))
        if action != "LAUF":
            if grad.get("points_capable", 0) < 5 or "segmented_palette" not in grad.get("mode_values", []):
                print("Fünf segmentierte Farbpunkte werden nicht unterstützt.")
            elif idle():
                print("REST (5 s): Rot | Grün | Blau | Gelb | Violett bei 45 %", flush=True)
                request("PUT", ROOT+path, creds, palette())
                time.sleep(1)
                result = get(path)[0].get("gradient", {})
                print("Bridge meldet:", result.get("mode"), "| Farbpunkte:", len(result.get("points", [])))
                time.sleep(4)
            else:
                print("Streaming aktiv, REST-Test übersprungen.")
    finally:
        if not idle():
            print("Stream noch aktiv. Bitte Hue Sync und Lichtzustand in der App prüfen.")
        else:
            request("PUT", ROOT+path, creds, old)
            print("Vorherigen Lichtzustand wieder angefordert.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("Beendet.")
    except Exception as exc:
        print("Fehler:", type(exc).__name__, str(exc) if isinstance(exc, (RuntimeError, OSError, KeyError)) else "")
        print("Bridge (TCP 443), bei Streaming auch UDP 2100 und Hue-App prüfen.")
        sys.exit(1)
