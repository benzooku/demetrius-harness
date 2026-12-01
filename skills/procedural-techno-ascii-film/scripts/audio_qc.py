#!/usr/bin/env python3
"""
audio_qc.py — measurement toolkit for procedurally generated audio.

Everything here is measurable. No taste judgements, no guessing.
Used to (a) verify technical correctness and (b) derive musical decisions
from numbers (spectral balance, source masking, dynamic contour).

Usage:
    python3 audio_qc.py <file> [--sections "0:3.2:intro,6.4:25.6:drop"]
                          [--genre schranz|techno]

Reports:
  technical   sample peak, TRUE (inter-sample) peak, samples at full scale,
              integrated LUFS + LRA (via ffmpeg ebur128), crest factor, DC
  musical     detected tempo, spectral band shares, spectral tilt vs a
              pink-noise reference, stereo correlation, MONO SUM LOSS,
              timbre novelty per bar, per-section RMS/crest/peak
  genre       with --genre, PASS/OUT for each metric against that genre's
              target bands. This is a separate axis from the checks above:
              a track can be technically flawless and still be the wrong
              genre, so measure the axis that matches the brief.
"""
import numpy as np, wave, sys, math, os

# Genre target bands -- a SEPARATE axis from the correctness checks below.
# A track can pass every correctness check and still be the wrong genre.
# Crest factor shows the inversion most clearly: a clean modern master sits
# at 9-13 dB, a crushed hardcore master wants 5-8 dB. Optimising toward
# "clean and professional" numbers is how a track measures perfectly and
# still gets rejected as the wrong genre.
GENRE_TARGETS = {
    "schranz": {
        "crest_db":   (5.0, 8.0,    "crest factor (dB) - loud, dense, not dead"),
        "hf12_pct":   (12.0, 22.0,  "HF > 12 kHz (%) - air and shimmer"),
        "hat_onsets": (10.0, 16.0,  "hat onsets/bar - real articulation"),
        "fill_pct":   (55.0, 75.0,  "16th-slot fill (%) - driving pattern"),
        "noise_db":   (-30.0, -20.0, "noise floor rel peak (dB) - dirt under mix"),
        "harm_pct":   (58.0, 70.0,  "low-end harmonic ratio (%) - driven kick/bass"),
    },
    "techno": {
        "crest_db":   (9.0, 13.0,   "crest factor (dB) - clean, not squashed"),
        "hf12_pct":   (2.0, 6.0,    "HF > 12 kHz (%) - restrained air"),
        "hat_onsets": (6.0, 9.0,    "hat onsets/bar - steady, not busy"),
        "fill_pct":   (30.0, 50.0,  "16th-slot fill (%)"),
        "noise_db":   (-45.0, -35.0, "noise floor rel peak (dB) - clean"),
        "harm_pct":   (45.0, 55.0,  "low-end harmonic ratio (%) - moderate drive"),
    },
}

def load(path):
    """
    Load audio to float32 [-1, 1] as (n, channels).
    WAV via the stdlib; anything else (mp3/m4a/flac/ogg) via ffmpeg,
    so the tool works on the deliverable you actually ship, not just
    the intermediate WAV.
    """
    if path.lower().endswith(".wav"):
        w = wave.open(path, "rb")
        ch, sr, n = w.getnchannels(), w.getframerate(), w.getnframes()
        raw = np.frombuffer(w.readframes(n), dtype=np.int16)
        if w.getsampwidth() == 1:
            raw = (raw.astype(np.int16) - 128) * 256
        d = raw.astype(np.float32) / 32768.0
        return d.reshape(-1, ch), sr
    import subprocess, tempfile
    with tempfile.NamedTemporaryFile(suffix=".f32le", delete=False) as tmp:
        raw_path = tmp.name
    try:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", path,
             "-f", "f32le", "-acodec", "pcm_f32le", raw_path],
            check=True)
        data = np.fromfile(raw_path, dtype=np.float32)
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a:0",
             "-show_entries", "stream=sample_rate,channels",
             "-of", "csv=p=0", path],
            capture_output=True, text=True).stdout.strip()
        parts = [p for p in probe.split(",") if p]
        sr = int(parts[0]) if parts else 44100
        ch = int(parts[1]) if len(parts) > 1 else 2
        return data.reshape(-1, ch), sr
    finally:
        try:
            os.unlink(raw_path)
        except OSError:
            pass

def true_peak_estimate(x, sr, over=8):
    """Inter-sample peak via spectral interpolation (8x)."""
    n = len(x)
    N = n * over
    X = np.fft.rfft(x)
    Y = np.zeros(N // 2 + 1, dtype=complex)
    Y[:len(X)] = X * over
    y = np.fft.irfft(Y, N)
    return float(np.abs(y).max())

def stft(x, sr, win=2048, hop=512):
    w = np.hanning(win)
    frames = np.lib.stride_tricks.sliding_window_view(x, win)[::hop]
    return np.abs(np.fft.rfft(frames * w, axis=1)), np.fft.rfftfreq(win, 1 / sr)

def band_energy(spec, freqs, lo, hi):
    m = (freqs >= lo) & (freqs < hi)
    return spec[:, m].sum(axis=1)

def ffmpeg_loudness(path):
    """
    Authoritative loudness via ffmpeg ebur128.
    ebur128 prints the label on one line and the value on the next,
    so track the section rather than searching each line independently.
    """
    import subprocess, re
    cmd = ["ffmpeg", "-v", "info", "-i", path, "-af", "ebur128=peak=true",
           "-f", "null", "-"]
    out = subprocess.run(cmd, capture_output=True, text=True).stderr
    i = m = tp = None
    mode = None
    for line in out.splitlines():
        if "Integrated loudness:" in line:
            mode = "i"
        elif "Loudness range:" in line:
            mode = "lra"
        elif "True peak:" in line:
            mode = "tp"
        else:
            r = re.search(r"^\s*(?:I|LRA|Peak):\s*(-?[\d.]+)", line)
            if r and mode == "i":
                i = float(r.group(1)); mode = None
            elif r and mode == "lra":
                m = float(r.group(1)); mode = None
            elif r and mode == "tp":
                tp = float(r.group(1)); mode = None
    return i, m, tp

def rms_db(x):
    return 20 * math.log10(max(np.sqrt(np.mean(x ** 2)), 1e-12))

def crest_factor_db(x):
    pk = np.max(np.abs(x))
    r = np.sqrt(np.mean(x ** 2))
    return 20 * math.log10(pk / max(r, 1e-12))

def spectral_flatness(spec):
    """Wiener entropy in 0..1. 1 = white noise, 0 = pure tone."""
    g = np.log(spec + 1e-10)
    gm = np.exp(np.mean(g, axis=1))
    am = np.mean(spec, axis=1)
    return float(np.mean(gm / np.maximum(am, 1e-12)))

def spectral_centroid(spec, freqs):
    tot = spec.sum(axis=1) + 1e-12
    return (spec * freqs[None, :]).sum(axis=1) / tot

def onset_strength(spec, sr, hop=512):
    return np.maximum(0, np.diff(spec, axis=0)).sum(axis=1)

def detect_beats(x, sr, bpm_hint=None):
    """Onset-based beat tracking with a tempo prior via autocorrelation."""
    spec, freqs = stft(x, sr, hop=512)
    o = onset_strength(spec, sr)
    o = o - o.mean()
    o[o < 0] = 0
    ac = np.correlate(o, o, mode="full")[len(o) - 1:]
    sr_hop = sr / 512
    if bpm_hint:
        target = int(round(60 / bpm_hint * sr_hop))
        lo, hi = int(target * 0.75), int(target * 1.33)
        best = lo + int(np.argmax(ac[lo:hi]))
    else:
        best = int(np.argmax(ac[int(sr_hop * 0.3):int(sr_hop * 1.2)])) + int(sr_hop * 0.3)
    period = best / sr_hop
    return 60 / period, best, sr_hop

def stereo_metrics(d):
    L, R = d[:, 0], d[:, 1]
    mid, side = (L + R) / 2, (L - R) / 2
    return {
        "correlation": float(np.corrcoef(L, R)[0, 1]),
        "mid_side_db": 20 * math.log10(
            max(np.sqrt(np.mean(mid ** 2)), 1e-12) /
            max(np.sqrt(np.mean(side ** 2)), 1e-12)),
        "side_pct": float(np.sqrt(np.mean(side ** 2)) /
                          np.sqrt(np.mean(L ** 2 + R ** 2)) * 100),
    }

def mono_compatibility(d):
    """
    How much energy is LOST when the track is summed to mono.
    A mono-safe club track loses very little. Large loss = phase
    problems that will collapse on a mono PA.
    """
    L, R = d[:, 0], d[:, 1]
    mono = (L + R) / 2
    l_rms = np.sqrt(np.mean(L ** 2))
    m_rms = np.sqrt(np.mean(mono ** 2))
    return {
        "loss_db": 20 * math.log10(l_rms / max(m_rms, 1e-12)),
        "mono_pct": float(m_rms / max(l_rms, 1e-12) * 100),
    }

def section_rms(d, sr, sections):
    mono = d.mean(axis=1)
    out = []
    for a, b, name in sections:
        seg = mono[int(a * sr):int(b * sr)]
        out.append({"name": name, "start": a, "end": b,
                    "rms_db": round(rms_db(seg), 2),
                    "crest_db": round(crest_factor_db(seg), 2),
                    "peak_db": round(20 * math.log10(max(np.max(np.abs(seg)), 1e-12)), 2)})
    return out

def spectral_profile(d, sr):
    mono = d.mean(axis=1)
    spec, freqs = stft(mono, sr)
    bands = [(20, 60), (60, 120), (120, 300), (300, 800), (800, 2000),
             (2000, 5000), (5000, 10000), (10000, 16000), (16000, 22050)]
    tot = spec.sum() + 1e-12
    return [(f"{lo}-{hi}", spec[:, (freqs >= lo) & (freqs < hi)].sum() / tot * 100)
            for lo, hi in bands]

def spectral_vs_reference(spec, freqs):
    """
    Compare the track's spectral tilt against PINK NOISE.

    Pink noise (energy density falling 3 dB per octave) is a physically
    grounded reference rather than an invented curve: a well-balanced
    mastered track should sit close to it through the mids. Each band's
    expected share of total energy is integrated from the 1/f density and
    normalised to sum to 1 (0 dB). Negative delta = darker than reference.

    SANITY CHECK: feed the reference curve back through this function and
    every band must return ~0.00 dB.
    """
    bands = [(20, 60), (60, 120), (120, 300), (300, 800), (800, 2000),
             (2000, 5000), (5000, 10000), (10000, 16000), (16000, 22050)]
    ref_energy = []
    for lo, hi in bands:
        fc = math.sqrt(lo * hi)
        ref_energy.append((hi - lo) * (1.0 / fc))
    ref_tot = sum(ref_energy)
    out = []
    for (lo, hi), re in zip(bands, ref_energy):
        m = (freqs >= lo) & (freqs < hi)
        share = spec[:, m].sum() / (spec.sum() + 1e-12)
        track_db = 10 * math.log10(max(share, 1e-12))
        ref_db = 10 * math.log10(re / ref_tot)
        out.append((f"{lo}-{hi}", track_db - ref_db))
    return out

def spectral_novelty(d, sr, bpm=150):
    """
    Spectral flux per bar — how much the timbre MOVES.
    A track with low novelty is static (one loop forever); high novelty
    in the right places means arrangement and timbre changes register.
    """
    mono = d.mean(axis=1)
    spec, freqs = stft(mono, sr, hop=512)
    flux = np.maximum(0, np.diff(spec, axis=0)).sum(axis=1)
    slot = int(sr / 512 / (bpm / 60 * 4))
    per_bar = []
    bar_slots = slot * 16
    for b in range(len(flux) // bar_slots):
        per_bar.append(float(np.mean(flux[b * bar_slots:(b + 1) * bar_slots])))
    return per_bar

def transient_analysis(d, sr):
    """Attack sharpness: how fast the signal rises at note onsets."""
    mono = d.mean(axis=1)
    spec, freqs = stft(mono, sr)
    hp = spec.copy()
    hp[:, freqs < 2000] = 0
    env = np.sqrt((hp ** 2).sum(axis=1))
    env = np.convolve(env, np.ones(3) / 3, mode="same")
    ratios = []
    for i in range(2, len(env) - 2):
        if env[i] > env[i - 1] * 1.8 and env[i] > env[i - 2] * 2.5:
            j = min(len(env), i + int(0.05 * sr / 512))
            ratios.append(env[i] / (np.mean(env[i:j]) + 1e-9))
    return float(np.mean(ratios)) if ratios else 0.0

def hi_hat_action(d, sr, bpm=150, band=(11000, 18000)):
    """
    Hi-hat ACTION: how busy is the hat band?

    Counts distinct onsets in the hat band per 16th-note slot and reports
    what fraction of slots contain an onset. A driving schranz pattern
    fills most slots; a sparse or static pattern fills few.

    BAND CHOICE MATTERS: 6-16 kHz picks up saturation harmonics from the
    bass and riff, so the metric reports the same "fill" for a bass-only
    stem as for a drums-only stem. 11-18 kHz separates cleanly -- on
    isolated stems the drums carried ~47x more energy there than the bass.
    Use that band when measuring hats specifically.
    Returns (onsets_per_bar, slot_fill_pct, mean_gap_ms).
    """
    mono = d.mean(axis=1)
    spec, freqs = stft(mono, sr, win=1024, hop=256)
    m = (freqs >= band[0]) & (freqs < band[1])
    env = np.sqrt((spec[:, m] ** 2).sum(axis=1))
    env = np.convolve(env, np.ones(3) / 3, mode="same")
    # onset: local rise
    onsets = []
    for i in range(1, len(env) - 1):
        if env[i] > env[i - 1] * 1.6 and env[i] > env[i - 2] * 2.0:
            if not onsets or (i - onsets[-1]) > 3:
                onsets.append(i)
    sr_hop = sr / 256
    slot = 60 / bpm / 4
    slot_hop = slot * sr_hop
    n_slots = len(env) / slot_hop
    fill = len(onsets) / max(1.0, n_slots) * 100
    gaps = np.diff(onsets) / sr_hop * 1000 if len(onsets) > 1 else np.array([0.0])
    return len(onsets) / max(1.0, n_slots / 16), fill, float(np.mean(gaps))

def distortion_ratio(d, sr, f0=45.0):
    """
    How distorted is the low end?

    Sums energy at the HARMONIC series of f0 (2f0, 3f0, 4f0, 5f0) versus
    the energy in the fundamental region. Clean synth = almost nothing
    above the fundamental; a driven, saturated kick/bass has strong
    harmonic content. This is a measurable proxy for "dirty".
    """
    mono = d.mean(axis=1)
    spec, freqs = stft(mono, sr, win=8192, hop=4096)
    tot = spec.sum() + 1e-12
    fund = spec[:, (freqs >= f0 * 0.85) & (freqs < f0 * 1.15)].sum()
    harm = 0.0
    for k in range(2, 9):
        m = (freqs >= f0 * k * 0.97) & (freqs < f0 * k * 1.03)
        if m.any():
            harm += float(spec[:, m].sum())
    return float(harm / (fund + harm + 1e-12))

def noise_floor_db(d, sr):
    """
    The floor between hits. A clean mix has a very low floor; a dirty
    one has noise/breath riding under everything. Measured as the 5th
    percentile frame RMS relative to the 95th.
    """
    mono = d.mean(axis=1)
    win = int(sr * 0.02)
    n = len(mono) // win
    frames = np.array([np.sqrt(np.mean(mono[i * win:(i + 1) * win] ** 2))
                       for i in range(n)])
    p5 = np.percentile(frames, 5)
    p95 = np.percentile(frames, 95)
    return 20 * math.log10(max(p5, 1e-12) / max(p95, 1e-12))

def genre_report(d, sr, genre, spec=None, freqs=None):
    """
    Compare the measured track against a genre's target bands.

    Prints PASS / OUT per metric. This is deliberately a SEPARATE axis from
    the correctness checks: a track can be technically flawless and still
    fail every band here, which is exactly the failure mode where every
    number looked right and the genre was wrong.
    """
    if genre not in GENRE_TARGETS:
        return None
    if spec is None:
        spec, freqs = stft(d.mean(axis=1), sr)
    mono = d.mean(axis=1)
    o_bar, fill, _gap = hi_hat_action(d, sr)
    vals = {
        "crest_db":   crest_factor_db(mono),
        "hf12_pct":   spec[:, freqs >= 12000].sum() / (spec.sum() + 1e-12) * 100,
        "hat_onsets": o_bar,
        "fill_pct":   fill,
        "noise_db":   noise_floor_db(d, sr),
        "harm_pct":   distortion_ratio(d, sr) * 100,
    }
    print(f"\n  GENRE TARGETS [{genre}]")
    n_fail = 0
    for key, (lo, hi, label) in GENRE_TARGETS[genre].items():
        v = vals[key]
        ok = lo <= v <= hi
        n_fail += 0 if ok else 1
        print(f"    {'PASS' if ok else 'OUT '} {label:<42} {v:7.2f}  (target {lo}..{hi})")
    if n_fail:
        print(f"    -> {n_fail} metric(s) outside the '{genre}' target")
    else:
        print(f"    -> all metrics inside the '{genre}' target")
    return n_fail


def report(path, sections=None, genre=None):
    d, sr = load(path)
    mono = d.mean(axis=1)
    print("=" * 74)
    print("AUDIO QC:", path)
    print("=" * 74)
    print(f"  duration      {len(mono)/sr:.2f}s   {sr} Hz   {d.shape[1]}ch")

    tp = true_peak_estimate(mono, sr)
    print(f"  sample peak   {20*math.log10(np.max(np.abs(d))):+.2f} dBFS")
    print(f"  TRUE peak     {20*math.log10(tp):+.2f} dBFS   (inter-sample, 8x spectral)")
    over = (np.abs(mono) >= 32767/32768).sum()
    print(f"  samples @fs   {over}  ({over/mono.size*100:.4f}%)")
    li, lra, ftp = ffmpeg_loudness(path)
    if li is not None:
        print(f"  integrated    {li:.1f} LUFS   LRA {lra:.1f} LU   "
              f"(ffmpeg ebur128 true peak {ftp:+.2f} dBFS)")
    print(f"  crest factor  {crest_factor_db(mono):.2f} dB   "
          f"(target is genre-dependent: clean 9-13, hardcore 5-8 -- see --genre)")
    print(f"  DC offset     {mono.mean():+.6f}")

    bpm, period_hops, sr_hop = detect_beats(mono, sr, bpm_hint=150)
    print(f"  tempo         {bpm:.2f} BPM (autocorr, prior 150)  period={period_hops/sr_hop*1000:.1f} ms")

    spec, freqs = stft(mono, sr)
    print("\n  SPECTRUM (% of total energy)")
    for k, v in spectral_profile(d, sr):
        print(f"    {k:>12} Hz  {v:5.1f}%  {'#' * int(v / 1.5)}")

    print(f"\n  spectral flatness  {spectral_flatness(spec):.5f}")
    print(f"  centroid           {np.mean(spectral_centroid(spec, freqs)):,.0f} Hz")
    print(f"  attack sharpness   {transient_analysis(d, sr):.2f} x")

    print("\n  SPECTRAL TILT vs pink-noise reference (dB; 0 = matches)")
    for k, v in spectral_vs_reference(spec, freqs):
        flag = ""
        if v < -4: flag = "  <- darker than reference"
        elif v > 4: flag = "  <- brighter than reference"
        print(f"    {k:>12} Hz  {v:+6.2f}{flag}")

    if d.shape[1] == 2:
        st = stereo_metrics(d)
        print(f"\n  STEREO  correlation {st['correlation']:+.3f}   "
              f"mid/side {st['mid_side_db']:+.1f} dB   side {st['side_pct']:.1f}%")
        mc = mono_compatibility(d)
        flag = "" if mc["loss_db"] < 1.5 else "   <- PHASE PROBLEM"
        print(f"  MONO SUM loses {mc['loss_db']:.2f} dB "
              f"({mc['mono_pct']:.1f}% of L retained){flag}")

    nov = spectral_novelty(d, sr)
    if nov:
        n = np.array(nov)
        print(f"\n  TIMBRE NOVELTY per bar: min {n.min():.1f} max {n.max():.1f} "
              f"mean {n.mean():.1f}  ratio {n.max()/max(n.min(),1e-9):.1f}x")
        print("    " + " ".join(f"{v:5.1f}" for v in n[:16]))
        print("    " + " ".join(f"{v:5.1f}" for v in n[16:32]))

    # ---- DIRTYNESS / ACTION (genre feel, still measurable) ----
    o_bar, fill, gap = hi_hat_action(d, sr)
    dr = distortion_ratio(d, sr)
    nf = noise_floor_db(d, sr)
    hf12 = spec[:, freqs >= 12000].sum() / (spec.sum() + 1e-12) * 100
    print("\n  DIRTY / ACTION")
    print(f"    hat onsets/bar {o_bar:5.1f}   16th-slot fill {fill:5.1f}%   "
          f"mean gap {gap:6.1f} ms")
    print(f"    low-end harmonic ratio {dr*100:5.2f}%  (distortion proxy)")
    print(f"    noise floor      {nf:7.2f} dB rel peak  (dirt riding under)")
    print(f"    HF > 12 kHz      {hf12:5.2f}%  (air / shimmer)")
    print(f"    crest factor     {crest_factor_db(mono):5.2f} dB  "
          f"(schranz target 5-8: loud and dense, not dead)")

    if sections:
        print("\n  SECTIONS")
        secs = section_rms(d, sr, sections)
        base = max(s["rms_db"] for s in secs)
        for s in secs:
            rel = s["rms_db"] - base
            print(f"    {s['name']:<10} {s['start']:5.1f}-{s['end']:5.1f}s  "
                  f"rms {s['rms_db']:7.2f} dB  ({rel:+5.2f} vs loudest)  "
                  f"crest {s['crest_db']:5.2f}  peak {s['peak_db']:+6.2f}")
    if genre:
        genre_report(d, sr, genre, spec=spec, freqs=freqs)
    print()

if __name__ == "__main__":
    path = sys.argv[1]
    sections = None
    if "--sections" in sys.argv:
        raw = sys.argv[sys.argv.index("--sections") + 1]
        sections = []
        for part in raw.split(","):
            a, b, name = part.split(":")
            sections.append((float(a), float(b), name))
    genre = None
    if "--genre" in sys.argv:
        genre = sys.argv[sys.argv.index("--genre") + 1].lower()
        if genre not in GENRE_TARGETS:
            print(f"unknown genre '{genre}'. known: "
                  f"{', '.join(sorted(GENRE_TARGETS))}")
            sys.exit(2)
    report(path, sections, genre)
