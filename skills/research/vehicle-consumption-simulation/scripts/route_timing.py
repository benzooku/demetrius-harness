>#!/usr/bin/env python3
"""
Multi-leg route timing and fuel estimate over a real road network.

Routes a list of waypoints with OSRM, validates every road leg against its
great-circle distance, and turns the result into a calendar estimate for a
solo driver or a two-driver crew. Legs that no car can cross are declared as
sea legs and costed separately (routing engines refuse them).

Usage:
  python3 route_timing.py --waypoints "Karlsruhe:49.0069,8.4037" "Istanbul:41.0082,28.9784"
  python3 route_timing.py --waypoints-file route.json --sea-leg "Yokohama>Seattle"
  python3 route_timing.py --waypoints-file route.json --consumption 14.5 --tank 80 --price 1.85

The waypoints file is JSON: a list of {"name","lat","lon"} or of [name,lat,lon].
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
import urllib.request

UA = {"User-Agent": "route-timing/1.0"}
SEA_KMH = 19 * 1.852        # 19 knots, typical car-carrier / ferry service speed


# ----------------------------------------------------------------- fetching
def http_json(url, cache=None, tries=3):
    if cache and os.path.exists(cache):
        with open(cache) as fh:
            return json.load(fh)
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.load(resp)
            if cache:
                parent = os.path.dirname(cache)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with open(cache, "w") as fh:
                    json.dump(data, fh)
            return data
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"fetch failed: {url}: {last}")


def route_leg(a, b, cache=None):
    """OSRM leg -> (km, hours). duration uses posted limits, so it is free-flow."""
    url = (f"http://router.project-osrm.org/route/v1/driving/"
           f"{a[2]},{a[1]};{b[2]},{b[1]}?overview=false")
    key = f"osrm_{a[0]}--{b[0]}".replace("/", "_")
    path = os.path.join(cache, key + ".json") if cache else None
    data = http_json(url, path)
    r = data["routes"][0]
    return r["distance"] / 1000.0, r["duration"] / 3600.0


# -------------------------------------------------------------------- geo
def haversine(a, b):
    """(lat,lon) pairs -> great-circle km."""
    (la1, lo1), (la2, lo2) = a, b
    p1, p2 = math.radians(la1), math.radians(la2)
    dp = p2 - p1
    dl = math.radians(lo2 - lo1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))


def parse_wp(text):
    """'Name:lat,lon' -> (name, lat, lon)."""
    name, _, coords = text.partition(":")
    if not coords:
        raise SystemExit(f"waypoint needs lat,lon: {text!r}")
    lat, lon = (float(x) for x in coords.split(","))
    return name.strip(), lat, lon


def load_waypoints(args):
    wps = []
    if args.waypoints_file:
        with open(args.waypoints_file) as fh:
            data = json.load(fh)
        for item in data:
            if isinstance(item, dict):
                wps.append((str(item["name"]), float(item["lat"]), float(item["lon"])))
            else:
                name, lat, lon = item
                wps.append((str(name), float(lat), float(lon)))
    for text in args.waypoints or []:
        wps.append(parse_wp(text))
    if len(wps) < 2:
        raise SystemExit("need at least two waypoints")
    return wps


# -------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--waypoints", nargs="+", help="Name:lat,lon pairs")
    ap.add_argument("--waypoints-file", help="JSON waypoint list")
    ap.add_argument("--sea-leg", action="append", default=[],
                    help="'From>To' marks a leg no car can cross (carrier/ferry)")
    ap.add_argument("--cache", default=None)
    ap.add_argument("--sea-factor", type=float, default=1.25,
                    help="sea distance as a multiple of great-circle")
    ap.add_argument("--consumption", type=float, default=None, help="L/100km")
    ap.add_argument("--tank", type=float, default=80.0, help="fuel tank litres")
    ap.add_argument("--price", type=float, default=1.85, help="EUR per litre")
    ap.add_argument("--borders", type=int, default=0, help="land border crossings")
    ap.add_argument("--border-hours", type=float, default=4.0)
    ap.add_argument("--fuel-stop-min", type=float, default=12.0)
    ap.add_argument("--port-days", type=float, default=3.0, help="port slack per sea leg")
    ap.add_argument("--overhead-factor", type=float, default=1.15,
                    help="inflation of free-flow road hours for traffic and stops")
    ap.add_argument("--hours-per-day", default="9,12,14,16")
    args = ap.parse_args()

    wps = load_waypoints(args)
    sea_set = set(args.sea_leg)

    road_km = road_h = 0.0
    sea_km = sea_h = 0.0
    rows = []
    failed = []

    for a, b in zip(wps, wps[1:]):
        gc = haversine((a[1], a[2]), (b[1], b[2]))
        if f"{a[0]}>{b[0]}" in sea_set:
            km = gc * args.sea_factor
            h = km / SEA_KMH
            sea_km += km
            sea_h += h
            rows.append((a[0], b[0], "sea", km, h, None))
            continue
        try:
            km, h = route_leg(a, b, args.cache)
        except Exception as exc:  # noqa: BLE001
            failed.append((a[0], b[0], str(exc)))
            rows.append((a[0], b[0], "FAIL", 0.0, 0.0, None))
            continue
        road_km += km
        road_h += h
        ratio = km / gc if gc > 0 else float("inf")
        rows.append((a[0], b[0], "road", km, h, ratio))

    print(f"{'leg':<46}{'kind':<6}{'km':>9}{'h':>7}{'gc ratio':>10}  flag")
    for a, b, kind, km, h, ratio in rows:
        flag = ""
        if ratio is not None:
            if ratio < 1.15:
                flag = "IMPOSSIBLE (< 1.15): re-route"
            elif ratio > 3.5:
                flag = "long detour (> 3.5): check alignment"
        rs = f"{ratio:.2f}" if ratio is not None else "-"
        print(f"{a + ' -> ' + b:<46}{kind:<6}{km:>9,.0f}{h:>7.1f}{rs:>10}  {flag}")

    if failed:
        print(f"\n{len(failed)} leg(s) failed to route and are EXCLUDED from totals:")
        for a, b, err in failed:
            print(f"  {a} -> {b}: {err}")

    print(f"\nroad {road_km:,.0f} km / {road_h:,.0f} h free-flow "
          f"(blended {road_km / road_h if road_h else 0:.0f} km/h)")
    if sea_km:
        print(f"sea  {sea_km:,.0f} km / {sea_h / 24:.1f} d sailing at 19 knots")
    print(f"total {road_km + sea_km:,.0f} km")

    fuel_h = 0.0
    if args.consumption:
        rng = args.tank / args.consumption * 100.0
        stops = road_km / rng if rng > 0 else 0.0
        litres = road_km / 100.0 * args.consumption
        fuel_h = stops * args.fuel_stop_min / 60.0
        print(f"\nfuel {litres:,.0f} L -> EUR {litres * args.price:,.0f} @ {args.price}/L"
              f" | range {rng:.0f} km -> {stops:.0f} stops")

    logistics_h = fuel_h + args.borders * args.border_hours
    hpds = [float(x) for x in args.hours_per_day.split(",") if x.strip()]
    print(f"\ncalendar (road hours inflated {args.overhead_factor:.2f}x for traffic/stops; "
          f"logistics {logistics_h:.0f} h; port slack {args.port_days:.1f} d)")
    print(f"{'h/day':>7}{'drive d':>9}{'calendar d':>13}")
    for hpd in hpds:
        drive_days = road_h * args.overhead_factor / hpd
        cal = drive_days + logistics_h / 24.0 + sea_h / 24.0 + args.port_days
        print(f"{hpd:>7.0f}{drive_days:>9.0f}{cal:>13.0f}")

    print("\nnot modelled: weather closures, visa and permit lead times, breakdowns, "
          "and any crossing still marked FAIL above")


if __name__ == "__main__":
    main()
