"""Cleanup Mode-A nested payload from 2026-08-14 13:07Z tick.

Run once: drop the corrupted entry, append a corrected one with the
flat-payload convention (Mode C direct constructor). The original
id+ts are preserved on the rewritten event.

Usage: PYTHONPATH=src python3 scripts/cleanup_mode_a_2026-08-14.py
"""
import sys, json
sys.path.insert(0, "src")
from trading.audit import Event, append, _day_path

DAY = "2026-08-14"
path = _day_path(DAY)
print(f"Working on: {path}")

kept = []
broken = []
with open(path, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        obj = json.loads(line)
        if obj.get("kind") == "note" and isinstance(obj.get("payload", {}).get("payload"), dict):
            broken.append(obj)
            continue
        kept.append(line)

print(f"Kept {len(kept)} events; dropped {len(broken)} Mode-A nested note(s):")
for b in broken:
    print(f"  id={b['id']} ts={b['ts']}")

with open(path, "w", encoding="utf-8") as f:
    for line in kept:
        f.write(line + "\n")

for b in broken:
    nested_payload = b["payload"]["payload"]
    ev = Event(
        ts=b["ts"],
        kind=b["kind"],
        id=b["id"],
        payload=nested_payload,
    )
    append(ev)
    print(f"  rewrote: id={ev.id} kind={ev.kind} payload_keys={list(ev.payload.keys())}")

print("\nLast 3 lines after cleanup:")
with open(path, "r") as f:
    tail = f.readlines()[-3:]
for ln in tail:
    obj = json.loads(ln)
    nested = isinstance(obj.get("payload", {}).get("payload"), dict) if obj["kind"] == "note" else False
    print(f"  {obj['kind']:15} id={obj['id']} nested={nested} keys={list(obj['payload'].keys())[:5]}...")
