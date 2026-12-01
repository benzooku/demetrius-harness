#!/usr/bin/env python3
"""Extrahiert Module + Teilleistungen aus einem KIT-Modulhandbuch-PDF.

Erzeugt <outdir>/modules.json, <outdir>/teilleistungen.json, <outdir>/text.txt
und druckt die Verifikationszahlen (LP-Crosscheck, LV-/Pruefungszaehlung).

Usage:
    python3 extract_modulhandbuch.py <pdf> <outdir> [--struct-pages 15-23]

Die Parser-Fallen (jede hat im Einsatz echte Fehlzaehlungen produziert) sind
in SKILL.md unter "Extraktions-Pipeline" dokumentiert. Kurzfassung:
  - Abschnitt 4: Modulueberschrift "4.N Modul: Name [M-...]", Name/Kennung
    duerfen ueber Zeilenumbrueche laufen.
  - Abschnitt 5: JEDE Teilleistung steht zweimal im Text (echte Ueberschrift
    "5.N Teilleistung: ..." UND Seitenkopf nach <<<PAGE>>>). Nur die NUMMERIERTE
    Variante ist die Ueberschrift.
  - LV-Bloecke haben IMMER eine "N SWS"-Zeile, Pruefungsbloecke NIE.
  - Die LV-Sektion endet am naechsten FELD-Label, nicht am anderen Abschnitts-Label.
"""
import json
import os
import re
import sys


def cl(s):
    return re.sub(r"\s+", " ", s or "").strip()


HEAD_NOISE = re.compile(
    r"^\s*(5 TEILLEISTUNGEN|Teilleistung: |Informatik Bachelor|Modulhandbuch mit Stand|"
    r"Teilleistungsart|Prüfungsleistung|Studienleistung|Leistungspunkte|Notenskala|Turnus|Version|"
    r"Verantwortung|Einrichtung|Bestandteil von|Erfolgskontrolle|Voraussetzungen|"
    r"Qualifikationsziele|Inhalt|Anmerkungen|Arbeitsaufwand|Legende:|Modellierte Voraussetzungen)")


def extract_text(pdf, out):
    import pymupdf
    doc = pymupdf.open(pdf)
    parts = []
    for i, page in enumerate(doc):
        parts.append(f"<<<PAGE {i + 1}>>>\n" + page.get_text())
    with open(os.path.join(out, "text.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    return doc.page_count, "\n".join(parts)


def parse_modules(full):
    heads = [(m.start(), m.group(0)) for m in re.finditer(r"^4\.\d+ Modul: ", full, re.M)]
    LAB = ["Verantwortung", "Einrichtung", "Bestandteil von", "Voraussetzung für",
           "Leistungspunkte", "Notenskala", "Turnus", "Dauer", "Sprache", "Level", "Version"]
    SEC = ["Erfolgskontrolle(n)", "Voraussetzungen", "Qualifikationsziele", "Inhalt",
           "Zusammensetzung der Modulnote", "Anmerkungen", "Arbeitsaufwand", "Empfehlungen"]
    out = []
    for i, (pos, _) in enumerate(heads):
        seg = full[pos:(heads[i + 1][0] if i + 1 < len(heads) else len(full))]
        head = seg[:240].replace("\n", " ")
        num = re.match(r"^(4\.\d+)", head).group(1)
        mid = re.search(r"\[(M-\s?[A-Z]+-\s?\d+)\]", head)
        name = head.split("Modul: ", 1)[1]
        name = name[:name.rfind("[")].strip().rstrip("-").strip()
        rec = {"num": num, "name": re.sub(r"\s+", " ", name),
               "id": re.sub(r"\s+", "", mid.group(1)) if mid else None}
        hdr = seg.split("Pflichtbestandteile", 1)[0]
        for k in LAB:
            j = hdr.find(k + "\n")
            if j < 0:
                j = hdr.find(k + ":")
            if j < 0:
                continue
            val = hdr[j + len(k):]
            nx = re.search(r"\n(Verantwortung|Einrichtung|Bestandteil von|Voraussetzung für|"
                           r"Leistungspunkte|Notenskala|Turnus|Dauer|Sprache|Level|Version|Kennung)", val)
            rec[k] = cl(val[:nx.start()] if nx else val).strip(":").strip()
        for k in SEC:
            j = seg.find("\n" + k + "\n")
            if j < 0:
                rec[k] = None
                continue
            s = seg[j + len(k) + 2:]
            nx = re.search(r"\n(Leistungspunkte|Pflichtbestandteile|<<<PAGE|Verantwortung|"
                           r"Einrichtung|Bestandteil von|Voraussetzung für|"
                           r"Erfolgskontrolle\(n\)|Voraussetzungen|Qualifikationsziele|Inhalt|"
                           r"Zusammensetzung der Modulnote|Anmerkungen|Arbeitsaufwand|Empfehlungen)\b", s)
            rec[k] = cl(s[:nx.start()] if nx else s)
        tlpart = seg.split("Pflichtbestandteile", 1)[1] if "Pflichtbestandteile" in seg else ""
        rec["Teilleistungen"] = [
            {"id": m.group(1), "raw": cl(m.group(2))}
            for m in re.finditer(r"\n(T-[A-Z]+-\d+)\n(.{0,200}?)(?=\nT-[A-Z]+-\d+\n|\n<<<PAGE|"
                                 r"\nErfolgskontrolle|\nVoraussetzungen|\nQualifikationsziele|\nInhalt)",
                                 tlpart, re.S)]
        out.append(rec)
    return out


def parse_blocks(segment, pruefung=False):
    """LV-Block: Sem\\nNr\\nName\\nN SWS\\nTyp\\nDoz. Pruefungsblock: Sem\\nNr\\nName\\nDoz.

    Die SWS-Zeile ist der Diskriminator: ein LV-Block hat sie IMMER, ein
    Pruefungsblock NIE. Ohne sie werden Pruefungsbloecke als LVs gezaehlt.
    """
    blocks = []
    lines = segment.split("\n")
    i = 0
    while i < len(lines):
        m = re.match(r"^(WS \d{2}/\d{2}|SS \d{4})$", lines[i].strip())
        if not m:
            i += 1
            continue
        sem = m.group(1)
        if i + 2 >= len(lines):
            break
        lvid, name = lines[i + 1].strip(), lines[i + 2].strip()
        if not re.match(r"^\d{7}$", lvid):
            i += 1
            continue
        j = i + 3
        sws = ""
        if j < len(lines):
            sm = re.match(r"^(\d+ SWS)$", lines[j].strip())
            if sm:
                sws, j = sm.group(1), j + 1
        rest = []
        while j < len(lines):
            if re.match(r"^(WS \d{2}/\d{2}|SS \d{4})$", lines[j].strip()):
                break
            rest.append(lines[j])
            j += 1
        rest = [re.sub(r"<<<PAGE \d+>>>", " ", ln) for ln in rest]
        rest = [ln for ln in rest if not HEAD_NOISE.match(ln)]
        if pruefung and not sws:
            blocks.append({"sem": sem, "id": lvid, "name": name, "sws": "—",
                           "typ": "—", "doz": cl(" ".join(rest)) or "—"})
            i = j
            continue
        if not sws:
            i += 1
            continue
        typ_lines, doz_lines = [], []
        TYPE_RE = re.compile(r"\((V|Ü|S|HS|Ü\+P|SE|PR)\)|[🗣🖥🧩🗙]|Präsenz|Online|gemischt")
        for ln in rest:
            if not typ_lines and TYPE_RE.search(ln):
                typ_lines.append(ln)
            elif typ_lines:
                doz_lines.append(ln)
        blocks.append({"sem": sem, "id": lvid, "name": name, "sws": sws,
                       "typ": cl(" ".join(typ_lines)) or "—", "doz": cl(" ".join(doz_lines)) or "—"})
        i = j
    return blocks


def parse_teilleistungen(full):
    i5 = full.find("5 Teilleistungen")
    sec = full[i5:] if i5 > 0 else ""
    markers = []
    for m in re.finditer(r"\d+\.\d+\s+Teilleistung: ", sec):
        p = m.start()
        nb = re.search(r"\[(T-\s?[A-Z]+-\s?\d+)\]", sec[p:p + 300])
        if not nb:
            continue
        title = cl(sec[p + len(re.search(r"\d+\.\d+\s+", sec[p:]).group(0)) + len("Teilleistung: "):
                       p + nb.start()])
        if not title or len(title) > 150:
            continue
        markers.append((p, title, re.sub(r"\s+", "", nb.group(1))))

    out = {}
    for i, (prev, title, tid) in enumerate(markers):
        nxt = markers[i + 1][0] if i + 1 < len(markers) else len(sec)
        body = sec[prev:nxt]

        def g(label, n=700):
            mm = re.search(rf"\n{re.escape(label)}\n(.{{0,{n}}}?)(?=\n[A-ZÄÖÜ][^\n]*\n|\n<<<PAGE)", body, re.S)
            return cl(mm.group(1)) if mm else None

        def seg_of(lbl):
            j = body.find("\n" + lbl + "\n")
            if j < 0:
                return ""
            s = body[j + len(lbl) + 2:]
            end = len(s)
            for marker in ("\nLegende:", "\nErfolgskontrolle(n)", "\nVoraussetzungen",
                           "\nQualifikationsziele", "\nArbeitsaufwand", "\nAnmerkungen",
                           "\nZusammensetzung der Modulnote"):
                k = s.find(marker)
                if k >= 0:
                    end = min(end, k)
            return s[:end]

        out[tid] = {"title": title, "art": g("Teilleistungsart", 60), "lp": g("Leistungspunkte", 20),
                    "turnus": g("Turnus", 40), "ek": g("Erfolgskontrolle(n)", 800),
                    "voraussetzungen": g("Voraussetzungen", 500),
                    "lvs": parse_blocks(seg_of("Lehrveranstaltungen")),
                    "pruef": parse_blocks(seg_of("Prüfungsveranstaltungen"), pruefung=True)}
    return out


def parse_struct(full, first=15, last=23):
    """Strukturtabellen (Abschnitt 3). Textreihenfolge: Kennung -> Name -> Sprache -> Turnus -> LP."""
    pages = re.split(r"<<<PAGE (\d+)>>>", full)
    pd = {}
    for i in range(1, len(pages), 2):
        pd[int(pages[i])] = pages[i + 1]
    struct = "".join(f"<<<P{p}>>>\n{pd[p]}\n" for p in range(first, last + 1))
    starts = [(m.start(), m.group(1)) for m in re.finditer(r"(M-[A-Z]+-\d{6})\n", struct)]
    TURN = r"(WS\+SS|SS\+WS|Jährlich|jährlich|Unregelm\.|s\. Anm\.|Einmalig|WS|SS)"
    out = {}
    for idx, (pos, mid) in enumerate(starts):
        chunk = struct[pos:(starts[idx + 1][0] if idx + 1 < len(starts) else len(struct))]
        lp_m = re.search(r"(\d+) LP\b", chunk)
        if not lp_m:
            continue
        body = chunk[:lp_m.start()][len(mid):]
        lang_m = re.search(r"\b(DE/EN/FR|DE/EN|DE|EN)\b", body)
        lang = lang_m.group(1) if lang_m else None
        after = body[lang_m.end():] if lang_m else body
        turn_m = re.search(TURN, after)
        turn = turn_m.group(1) if turn_m else None
        name_part = body[:lang_m.start()] if lang_m else (body[:turn_m.start()] if turn_m else body)
        name = re.sub(r"\n?<<<P\d+>>>.*$", "", name_part, flags=re.S)
        name = re.sub(r"Die Erstverwendung.*", "", name, flags=re.S)
        name = re.sub(r"\s+", " ", name).strip(" \n|")
        if not name or len(name) > 90:
            continue
        out[mid] = {"name": name, "lang": lang, "turnus": turn, "lp": int(lp_m.group(1))}
    return out


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    pdf, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    pages, full = extract_text(pdf, out)

    mods = parse_modules(full)
    tls = parse_teilleistungen(full)
    struct = parse_struct(full)

    json.dump(mods, open(f"{out}/modules.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(tls, open(f"{out}/teilleistungen.json", "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(struct, open(f"{out}/struktur.json", "w", encoding="utf-8"), ensure_ascii=False)

    print(f"PDF-Seiten: {pages}")
    print(f"Module: {len(mods)} | ohne ID: {[r['num'] for r in mods if not r['id']]}")
    print(f"Teilleistungen: {len(tls)}")
    missing = [(m["id"], t["id"]) for m in mods for t in m["Teilleistungen"] if t["id"] not in tls]
    print(f"Modul-TLs ohne Detaildaten: {len(missing)} {missing[:5]}")

    by_id = {m["id"]: m for m in mods}
    bad = []
    for mid, r in struct.items():
        m = by_id.get(mid)
        if not m:
            continue
        mlp = (m.get("Leistungspunkte") or "").replace(" LP", "").strip()
        if mlp.isdigit() and int(mlp) != r["lp"]:
            bad.append((mid, r["lp"], int(mlp)))
    print(f"LP-Mismatches Modulseite vs. Strukturtabelle: {len(bad)} {bad[:5]}")

    i5 = full.find("5 Teilleistungen")
    sec = full[i5:] if i5 > 0 else ""
    raw_lv = len(re.findall(r"(?:WS|SS) \d{2}/\d{2}\n\d{7}\n[^\n]+\n\d+ SWS\n", sec))
    par_lv = sum(1 for v in tls.values() for l in v["lvs"])
    print(f"LV-Bloecke: Rohtext {raw_lv} | geparst {par_lv} "
          f"{'OK' if raw_lv == par_lv else '!! MISMATCH'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
