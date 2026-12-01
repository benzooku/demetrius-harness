#!/usr/bin/env python3
"""
Road-vehicle fuel consumption simulator over a real route.

Fetches route geometry from OSRM and per-edge road attributes from Valhalla, then
integrates a road-load + gearbox + engine-efficiency model in the time domain.

All distances internally in metres. --speeds takes DASH (speedometer) readings;
road speed is derived from the tyre rolling diameter.

Usage:
  python3 fuel_model.py --from "48.1925,7.8151" --to "49.0367,8.4399" \
      --mass 1000 --cda 0.66 --crr 0.012 --power 44 --torque 116 \
      --tyre 195/45/16 --stock-tyre 185/60/15 \
      --speeds 130,120,110,100,90,80 --fuel-price 1.80 --actual-fuel-price 2.10 \
      --traffic-gap 6.0 --cache ./routecache

  # tyre inflation sweep at a fixed dash speed (Crr and rolling radius both
  # follow the pressure):
  python3 fuel_model.py --from ... --to ... \
      --pressure-sweep 1.6,1.8,2.0,2.1,2.4,2.6 --speeds 130 \
      --fuel-price 1.80 --cache ./routecache
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import time
import urllib.request

UA = {"User-Agent": "fuel-model/1.0"}
G_ACC = 9.81
RHO = 1.20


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
                os.makedirs(os.path.dirname(cache) or ".", exist_ok=True)
                with open(cache, "w") as fh:
                    json.dump(data, fh)
            return data
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"fetch failed: {url}: {last}")


def post_json(url, payload, cache=None, tries=3):
    if cache and os.path.exists(cache):
        with open(cache) as fh:
            return json.load(fh)
    last = None
    body = json.dumps(payload).encode()
    for i in range(tries):
        try:
            req = urllib.request.Request(
                url, data=body, headers={**UA, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.load(resp)
            if cache:
                os.makedirs(os.path.dirname(cache) or ".", exist_ok=True)
                with open(cache, "w") as fh:
                    json.dump(data, fh)
            return data
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"post failed: {url}: {last}")


def parse_ll(text):
    """'lat,lon' -> (lat, lon)."""
    lat, lon = text.split(",")
    return float(lat), float(lon)


def tyre_dia_mm(spec):
    """'195/45/16' -> rolling diameter in mm."""
    w, a, r = spec.split("/")
    return int(r) * 25.4 + 2 * int(w) * int(a) / 100.0


def crr_from_pressure(p_bar, crr_ref=0.012, p_ref=2.1, f_hyst=0.32,
                      p_opt=2.4, rise=0.037):
    """Rolling resistance coefficient against inflation pressure.

    Rolling resistance force is near-linear in 1/p with a pressure-independent
    floor, so a fraction f_hyst of Crr follows 1/p. Above p_opt the contact
    patch shrinks, conformity loss grows and Crr rises again.

    Calibrated so that -0.5 bar from p_ref gives about +10% Crr, which
    reproduces the DOE rule of thumb (0.2% of fuel economy per psi below the
    recommended pressure). See references/tyre-pressure-and-crr.md.
    """
    base = 0.68 + f_hyst * p_ref / p_bar
    return crr_ref * (base + max(0.0, p_bar - p_opt) * rise)


def deflection_mm(p_bar, load_n=2500.0, k0=200.0, p_ref=2.1):
    """Tyre deflection in mm. k0 is vertical stiffness in N/mm at p_ref."""
    return load_n / (k0 * (p_bar / p_ref) ** 0.85)


# ------------------------------------------------------------------ routing
def build_route(lat1, lon1, lat2, lon2, cache):
    key = f"{lat1},{lon1};{lat2},{lon2}".replace(",", "_").replace(";", "_")
    osrm = http_json(
        f"https://router.project-osrm.org/route/v1/driving/"
        f"{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson&steps=true",
        cache=os.path.join(cache, f"osrm_{key}.json") if cache else None)
    route = osrm["routes"][0]
    geom = route["geometry"]["coordinates"]
    total_m = route["distance"]

    trace = [{"lat": p[1], "lon": p[0]} for p in geom[::8]]
    vh = post_json(
        "https://valhalla1.openstreetmap.de/trace_attributes",
        {"shape": trace, "costing": "auto",
         "filters": {"attributes": ["edge.length", "grade", "edge.speed"]}},
        cache=os.path.join(cache, f"vh_{key}.json") if cache else None)

    edges = []
    cum = 0.0
    for e in vh.get("edges", []):
        ln_km = e.get("length", 0.0)
        sl = e.get("speed_limit")
        limit = sl if isinstance(sl, int) and sl > 0 else None   # "unlimited" -> None
        cls = e.get("road_class") or ""
        edges.append({"s": cum, "l": ln_km * 1000.0,
                      "grade": e.get("weighted_grade", 0.0),
                      "limit": limit,
                      "motor": ("motorway" in cls or "trunk" in cls)})
        cum += ln_km * 1000.0

    step = 50.0
    pts = []
    for i in range(int(total_m / step)):
        s = i * step
        for e in edges:
            if e["s"] <= s < e["s"] + e["l"]:
                pts.append({"s": s, "grade": e["grade"], "limit": e["limit"],
                            "motor": e["motor"]})
                break
    if not pts:
        raise RuntimeError("route sampling produced no points")

    raw = [p["grade"] for p in pts]
    win = 10
    smooth = []
    for i in range(len(raw)):
        lo, hi = max(0, i - win), min(len(raw), i + win + 1)
        smooth.append(sum(raw[lo:hi]) / (hi - lo))
    for i, p in enumerate(pts):
        p["grade"] = max(-0.045, min(0.045, smooth[i]))

    idx = [i for i, p in enumerate(pts) if p["motor"]]
    return pts, total_m, (idx[0], idx[-1])


# --------------------------------------------------------------- powertrain
class Vehicle:
    def __init__(self, mass, cda, crr, power_kw, torque_nm, torque_rpm,
                 gears, final, tyre_mm, stock_mm, eta_dt=0.88, aux_kw=1.0,
                 lhv=42.5):
        self.m, self.cda, self.crr = mass, cda, crr
        self.pmax, self.eta_dt, self.aux, self.lhv = power_kw, eta_dt, aux_kw, lhv
        self.gears, self.final = gears, final
        self.r_w = tyre_mm / 2000.0
        self.speedo = stock_mm / tyre_mm          # dash reads high by this factor
        self.torque_curve = self._curve(torque_nm, torque_rpm, power_kw)

    @staticmethod
    def _curve(t_peak, r_peak, p_kw):
        shape = [(800, .72), (1200, .85), (1600, .93), (2000, .97), (2400, .99),
                 (2800, 1.0), (r_peak, 1.0), (r_peak + 400, .98),
                 (r_peak + 900, .94), (r_peak + 1500, .89), (6200, .72)]
        pts = []
        for rpm, f in shape:
            t = min(t_peak * f, p_kw * 9549.0 / rpm)
            pts.append((rpm, t))
        return pts

    def torque(self, rpm):
        c = self.torque_curve
        if rpm <= c[0][0]:
            return c[0][1]
        if rpm >= c[-1][0]:
            return c[-1][1]
        for (r0, t0), (r1, t1) in zip(c, c[1:]):
            if rpm <= r1:
                return t0 + (t1 - t0) * (rpm - r0) / (r1 - r0)

    def rpm(self, v, gi):
        return v / (2 * math.pi * self.r_w) * self.gears[gi] * self.final * 60

    def avail_kw(self, rpm):
        return self.torque(rpm) * rpm / 9549.0

    def gear(self, v):
        for gi in range(len(self.gears) - 1, -1, -1):
            if self.rpm(v, gi) >= 1450:
                return gi
        return 0

    def eta(self, p_out, rpm):
        avail = self.avail_kw(rpm)
        if avail <= 0.1:
            return 0.0
        load = max(0.0, min(1.05, p_out / avail))
        e = 0.285 * (1 - 1.15 * (load - 0.62) ** 2)
        if rpm < 1600:
            e *= 0.90
        if rpm > 5000:
            e *= 0.96
        return max(e, 0.05)

    def lph(self, p_eng, rpm):
        e = self.eta(p_eng, rpm)
        return 0.0 if e <= 0 else p_eng / e / self.lhv * 3600.0 / 1000.0

    def road_speed(self, dash_kmh):
        return dash_kmh / self.speedo / 3.6


def at(pts, s):
    return pts[min(int(s / 50.0), len(pts) - 1)]


# ------------------------------------------------------------------ driving
def city_fuel(pts, car, i0, i1):
    """Local/urban legs: posted speed, a stop every ~350 m."""
    fuel = dist = 0.0
    for a, b in ((0, i0), (i1, len(pts) - 1)):
        s, v, next_stop = a * 50.0, 0.0, a * 50.0 + 350.0
        while s < b * 50.0:
            p = at(pts, s)
            lim = p["limit"]
            tgt = (lim / 3.6) if lim else 13.9
            if s >= next_stop:
                tgt = 0.0
                next_stop += 350.0
            a_acc = max(-3.0, min(1.6, (tgt - v) / 1.0))
            gi = car.gear(v) if v > 1 else 0
            rpm = car.rpm(v, gi)
            f = 0.5 * RHO * car.cda * v * v + car.crr * car.m * G_ACC \
                + car.m * G_ACC * p["grade"] + car.m * a_acc
            pmax = car.avail_kw(rpm) * car.eta_dt
            if f * v > pmax * 1000.0 and v > 0.5:
                fmax = pmax * 1000.0 / max(v, 0.1)
                a_acc = (fmax - 0.5 * RHO * car.cda * v * v - car.crr * car.m * G_ACC
                         - car.m * G_ACC * p["grade"]) / car.m
                f = 0.5 * RHO * car.cda * v * v + car.crr * car.m * G_ACC \
                    + car.m * G_ACC * p["grade"] + car.m * a_acc
            if f < 0:
                f = 0.0
            pe = f * v / 1000.0 / car.eta_dt + car.aux
            fuel += car.lph(pe, rpm) * 0.2 / 3600.0
            v = max(0.0, v + a_acc * 0.2)
            s += v * 0.2
            dist += v * 0.2
    return fuel, dist


def make_traffic(seed, gap_m, v_lo, v_hi, s_from, s_to):
    rng = random.Random(seed)
    out = []
    s = s_from + rng.uniform(0.5, gap_m / 1000.0) * 1000.0
    while s < s_to:
        out.append({"s0": s, "v": rng.uniform(v_lo, v_hi) / 3.6})
        s += rng.uniform(gap_m * 0.55, gap_m * 1.6)
    return out


def sim_motorway(pts, car, i0, i1, dash_kmh, trucks=None, patience=20.0,
                 draft=0.0):
    v_target = car.road_speed(dash_kmh)
    s, s_end, dt = i0 * 50.0, i1 * 50.0, 0.2
    v = t = fuel = 0.0
    hard = 0.0
    state, wait, ov_truck, follow_truck = "cruise", 0.0, None, None
    n_ov = 0
    trucks = sorted(trucks, key=lambda x: x["s0"]) if trucks else []
    TL, MD = 18.0, 22.0
    guard = 0
    while s < s_end and guard < 400000:
        guard += 1
        p = at(pts, s)
        limit = (p["limit"] / 3.6) if p["limit"] else 1e9
        tgt = min(v_target, limit)
        drafting = False
        behind = None
        for tr in trucks:
            tr_s = tr["s0"] + tr["v"] * t          # obstacle moves with time
            if tr_s > s:
                d = tr_s - s
                if d < 800:
                    behind = (tr, tr_s, d)
                    break
        if ov_truck is not None:
            tr_s = ov_truck["s0"] + ov_truck["v"] * t
            if s > tr_s + TL + MD:
                ov_truck, state = None, "cruise"
                tgt = min(v_target, limit)
            else:
                tgt = min(limit, v_target + 6.0)
        elif behind is not None:
            tr, tr_s, d = behind
            if v_target > tr["v"] + 2.0:
                if d < 350:
                    if state != "follow" or follow_truck is not tr:
                        state, wait, follow_truck = "follow", 0.0, tr
                    wait += dt
                    if wait > patience and d < 120:
                        state, ov_truck, n_ov = "overtake", tr, n_ov + 1
                        tgt = min(limit, v_target + 6.0)
                    else:
                        tgt = min(limit, tr["v"] + (0.5 if d > MD + 15 else -0.5))
                        drafting = d < 80
                else:
                    tgt = min(v_target, limit)
                    if state == "follow":
                        state, wait, follow_truck = "cruise", 0.0, None
            else:
                if d < 300:
                    tgt = min(limit, tr["v"] + (0.5 if d > MD + 15 else -0.5))
                    drafting = d < 80
                    if state != "follow":
                        state, wait, follow_truck = "follow", 0.0, tr
                else:
                    tgt = min(v_target, limit)
                    if state == "follow":
                        state, wait, follow_truck = "cruise", 0.0, None
        else:
            if state == "follow":
                state, wait, follow_truck = "cruise", 0.0, None

        a_acc = max(-3.0, min(2.5, (tgt - v) / 1.2))
        gi = car.gear(v) if v > 1 else 0
        rpm = car.rpm(v, gi)
        f_aero = 0.5 * RHO * car.cda * v * v
        if drafting and draft > 0:
            f_aero *= (1 - draft)
        f_roll = car.crr * car.m * G_ACC
        f_grad = car.m * G_ACC * p["grade"]
        f_need = f_aero + f_roll + f_grad + car.m * a_acc
        pmax = car.avail_kw(rpm) * car.eta_dt
        if f_need * v > pmax * 1000.0 and v > 0.5:
            fmax = pmax * 1000.0 / max(v, 0.1)
            a_acc = (fmax - f_aero - f_roll - f_grad) / car.m
            f_need = f_aero + f_roll + f_grad + car.m * a_acc
        if f_need < 0:
            f_need = 0.0
        pe = f_need * v / 1000.0 / car.eta_dt + car.aux
        lph = car.lph(pe, rpm)
        fuel += lph * dt / 3600.0
        if a_acc > 0.8:
            hard += lph * dt / 3600.0
        v = max(0.0, v + a_acc * dt)
        s += v * dt
        t += dt
    return {"fuel": fuel, "hard": hard, "min": t / 60.0, "overtakes": n_ov,
            "km": (s - i0 * 50.0) / 1000.0}


# --------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", required=True, help="lat,lon")
    ap.add_argument("--to", dest="dst", required=True, help="lat,lon")
    ap.add_argument("--mass", type=float, default=1000.0)
    ap.add_argument("--cda", type=float, default=0.66)
    ap.add_argument("--crr", type=float, default=0.012)
    ap.add_argument("--power", type=float, default=44.0)
    ap.add_argument("--torque", type=float, default=116.0)
    ap.add_argument("--torque-rpm", type=float, default=3800.0)
    ap.add_argument("--gears", default="3.42,1.97,1.40,1.03,0.82")
    ap.add_argument("--final", type=float, default=3.92)
    ap.add_argument("--tyre", default="195/45/16")
    ap.add_argument("--stock-tyre", default="185/60/15")
    ap.add_argument("--tyre-pressure", type=float, default=None,
                    help="inflation pressure in bar; when set, Crr is derived "
                         "from it via crr_from_pressure and the rolling radius "
                         "is corrected for deflection")
    ap.add_argument("--pressure-sweep", default=None,
                    help="comma-separated pressures in bar; prints the trip cost "
                         "at each instead of a speed sweep")
    ap.add_argument("--speeds", default="130,120,110,100,90,80")
    ap.add_argument("--fuel-price", type=float, default=1.80)
    ap.add_argument("--actual-fuel-price", type=float, default=None)
    ap.add_argument("--traffic-gap", type=float, default=0.0,
                    help="mean metres between trucks; 0 disables traffic")
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--cache", default=None)
    args = ap.parse_args()

    lat1, lon1 = parse_ll(args.src)
    lat2, lon2 = parse_ll(args.dst)
    pts, total_m, (i0, i1) = build_route(lat1, lon1, lat2, lon2, args.cache)

    def make_car(crr, tyre_mm, stock_mm):
        return Vehicle(args.mass, args.cda, crr, args.power, args.torque,
                       args.torque_rpm, [float(x) for x in args.gears.split(",")],
                       args.final, tyre_mm, stock_mm)

    speeds = [float(x) for x in args.speeds.split(",")]
    tyre_nom = tyre_dia_mm(args.tyre)
    stock_nom = tyre_dia_mm(args.stock_tyre)

    if args.pressure_sweep:
        # The speedometer is calibrated to the stock tyre at the placard
        # pressure, so the stock rolling radius is a constant. The fitted
        # tyre's radius shrinks with deflection and grows as pressure rises.
        stock_eff = stock_nom - 2 * deflection_mm(2.1)
        press = [float(x) for x in args.pressure_sweep.split(",")]
        dash = speeds[0]
        results = []
        for p in press:
            crr = crr_from_pressure(p)
            tyre_eff = tyre_nom - 2 * deflection_mm(p)
            c = make_car(crr, tyre_eff, stock_eff)
            cl, _ = city_fuel(pts, c, i0, i1)
            r = sim_motorway(pts, c, i0, i1, dash)
            results.append((p, crr, c, r["fuel"] + cl))
        ref_p = 2.1 if any(abs(p - 2.1) < 1e-9 for p, _, _, _ in results) else press[0]
        ref_t = next(t for p, _, _, t in results if abs(p - ref_p) < 1e-9)
        print(f"\npressure sweep at dash {dash:.0f} km/h (delta vs {ref_p:.1f} bar)")
        print(f"{'bar':>5} {'Crr':>8} {'speedo':>8} {'road km/h':>9} "
              f"{'trip L':>8} {'EUR':>8} {'delta':>8}")
        for p, crr, c, trip in results:
            print(f"{p:5.2f} {crr:8.5f} {((c.speedo-1)*100):7.2f}% "
                  f"{dash/c.speedo:9.1f} {trip:8.2f} {trip*args.fuel_price:8.2f} "
                  f"{(trip-ref_t)*args.fuel_price:+8.2f}")
        return

    tyre_eff = tyre_nom
    stock_eff = stock_nom
    if args.tyre_pressure:
        args.crr = crr_from_pressure(args.tyre_pressure)
        tyre_eff = tyre_nom - 2 * deflection_mm(args.tyre_pressure)
        stock_eff = stock_nom - 2 * deflection_mm(2.1)
        print(f"tyre pressure {args.tyre_pressure:.2f} bar -> Crr {args.crr:.5f} "
              f"(deflection-corrected rolling radii)")

    car = make_car(args.crr, tyre_eff, stock_eff)

    city_l, city_km = city_fuel(pts, car, i0, i1)

    print(f"route {total_m/1000:.1f} km | motorway {i0*0.05:.1f}->{i1*0.05:.1f} km "
          f"({(i1-i0)*50/1000:.1f} km) | local {city_km/1000:.1f} km "
          f"| city fuel {city_l:.2f} L ({city_l/city_km*100:.2f} L/100km)")
    print(f"speedo: dash reads {((car.speedo-1)*100):+.1f}% high "
          f"(dash 130 = road {130/car.speedo:.1f} km/h)")

    rows = []
    for dash in speeds:
        if args.traffic_gap > 0:
            agg = {"fuel": 0.0, "min": 0.0, "hard": 0.0, "ov": 0.0}
            for sd in range(args.seeds):
                tr = make_traffic(sd, args.traffic_gap, 82, 92, i0 * 50.0, i1 * 50.0)
                r = sim_motorway(pts, car, i0, i1, dash, trucks=tr)
                for k in agg:
                    agg[k] += r[k]
            for k in agg:
                agg[k] /= args.seeds
        else:
            r = sim_motorway(pts, car, i0, i1, dash)
            agg = {"fuel": r["fuel"], "min": r["min"], "hard": r["hard"], "ov": r["overtakes"]}
        trip = agg["fuel"] + city_l
        rows.append((dash, trip, agg["min"], agg["hard"], agg["ov"]))

    base = rows[0][1]
    p2 = args.actual_fuel_price
    print(f"\n{'dash':>5} {'road km/h':>9} {'trip L':>8} {'EUR@' + str(args.fuel_price):>9} "
          f"{'EUR@' + str(p2):>9} {'save':>8} {'min':>6}")
    for dash, trip, mins, hard, ov in rows:
        e1 = trip * args.fuel_price
        e2 = trip * p2 if p2 else float("nan")
        print(f"{dash:5.0f} {dash/car.speedo:9.1f} {trip:8.2f} {e1:9.2f} {e2:9.2f} "
              f"{(trip-base)*args.fuel_price:8.2f} {mins:6.1f}")


if __name__ == "__main__":
    main()
