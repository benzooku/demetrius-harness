---
name: procedural-techno-ascii-film
description: "Use to generate and QC audio; ASCII film pipeline inside."
version: 2.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [music, audio, mastering, qc, ascii, video, numpy, ffmpeg, generative]
    related_skills: [creative/ascii-video, creative/songwriting-and-ai-music, media/songsee]
---

# Procedural audio + ASCII film

Generate a track from arithmetic only (no samples, no licensed assets),
master it, verify it by measurement, and optionally render an
audio-reactive ASCII music video of it.

## When to Use

- "Generate a track / loop from scratch", "something from nothing"
- Mastering or QC'ing audio you cannot hear (you have no audio input)
- An audio-reactive ASCII music video, visualiser, or terminal-art film

Deep recipes: `references/audio-qc-methodology.md` (measurement, calibration,
genre target tables) and `references/generative-synthesis-recipes.md` (the
DSP code patterns). Renderer internals — grid system, palettes, effect
catalog, scene composition, shaders — live in the `creative/ascii-video`
skill; do not duplicate them here.

## The contract that governs everything

**You have no audio input. You cannot hear what you make.**

- Never claim to have listened. When asked, say so plainly, then verify by
  measurement and report numbers instead of taste judgements.
- **A human ear is the arbiter of genre and feel. Your metrics are a proxy
  for technical correctness, not for identity.** A track can be flawless by
  every number and still be the wrong genre. When a listener says the
  numbers are fine but the track is not what they asked for, the track is
  wrong — re-target, do not defend the metrics.
- Measure the property the brief asked for, not the property that is easy
  to measure. "Technically clean" and "the right sound" are different axes.

## Pipeline

    SYNTHESISE → MASTER → MEASURE → (RENDER ASCII FILM) → ENCODE → VERIFY FILE

Run measurement at every stage boundary. The instrument must exist before
the third attempt, not after — symptoms and root causes look identical
until you measure.

---

## Stage 1 — Synthesise

Always-on rules for every voice and every layer:

1. **Normalise every noise-based impulse response.** Its DC gain equals the
   sum of its taps, which for a decaying-noise IR is tens of dB. An
   unnormalised reverb IR made the wet signal ~31 dB hotter than the dry,
   crushed the crest factor, and flattened the entire dynamic contour —
   three unrelated-looking musical bugs, one missing line.
   `ir /= np.sum(ir)`
2. **Oversample every waveshaper.** Naive `saw()` and naive `tanh()`
   generate content above Nyquist that folds back down as aliasing, which
   inflates the true peak far above the sample peak and puts ultrasonic
   garbage in the top octave. Generate oscillators and run saturation 4x
   oversampled, brickwall above Nyquist, then decimate.
3. **Saturation amount is not saturation technique.** Fixing the aliasing
   while *reducing the drive* deletes the grit along with the garbage.
   Keep the oversampling AND increase the drive; asymmetric clipping
   (even harmonics) sounds grittier than symmetric.
4. **Sidechain the lead as well as the bass**, from a kick-transient
   envelope, not from the raw kick signal.
5. **Watch sub stacking.** A kick with a 40 Hz sub, a dedicated sub layer
   at 41 Hz, and a bass fundamental at 43.7 Hz all pile into the same
   octave. Cut the dedicated sub and high-pass the bass above it.
6. **Per-section RMS, not just per-track loudness.** A breakdown sitting
   less than 1 dB below the drop is not a breakdown. Automate section gain
   so the build ramps into the drop and the break drops out of it.

Recipes, code patterns and the sidechain/envelope construction:
`references/generative-synthesis-recipes.md`.

## Stage 2 — Master

1. **Oversample every waveshaper, and run the limiter LAST.** Nothing may
   touch the signal after it. Saturation placed after the limiter undoes
   the limiter: those stages are not oversampled, they generate harmonics
   above Nyquist that alias back down and push the true peak straight back
   over 0 dBFS.
2. **Limit on the true peak, not the sample peak.** Measure the peak in an
   oversampled domain and apply gain per sample there.
3. **Leave headroom.** Master to a target integrated LUFS with a true-peak
   ceiling, then let the lossy encode eat the rest.
4. **Keep the low end mono.** A club PA is often mono. Derive width from
   the finished mix (not from stems — rebuilding from stems silently drops
   reverb tails and pads), apply it only above ~2.5 kHz, and scale the side
   signal to a target side/mid energy *ratio* rather than a fixed gain.
5. **Measure the lossy encode, not the source.** MP3 and AAC add their own
   inter-sample overshoot, and it varies with bitrate. Verify the file you
   ship.

## Stage 3 — Measure

The QC script lives at `scripts/audio_qc.py` and runs against the file you
actually ship (WAV via the stdlib; MP3/M4A/FLAC via ffmpeg).

    python3 scripts/audio_qc.py <file> --sections "0:3.2:intro,6.4:25.6:drop"
    python3 scripts/audio_qc.py <file> --genre schranz      # pass/fail vs targets

Always-on rules:

1. **Measure true peak in FLOAT.** Resample to 192 kHz with soxr and read
   the peak from a `f32le` dump. A 16-bit measurement chain clips the very
   peaks you are trying to measure, so the file looks fine when it is not.
2. **Calibrate the method before trusting it.** A true square wave should
   show ~+0.7 dB of inter-sample overshoot (Gibbs). If your tool shows
   0.00 dB on a square wave, the tool is lying. Cross-check every
   measurement against a known reference signal, and build the control
   signal properly — a `sin()` labelled "square wave" is not a square wave.
3. **Spectral reference = pink noise, not an invented curve.** Integrate
   each band's expected share from the 1/f density and normalise the
   reference to sum to 1. Self-check: feed the reference back through the
   comparison and every band must return ~0.00 dB. An invented reference
   curve reports a well-balanced track as 12 dB too dark and sends you
   chasing a non-problem.
4. **Crest factor is the fastest "is this squashed flat?" check — but the
   target is genre-dependent.** 9–13 dB is a clean modern master; 5–8 dB
   is a crushed hardcore master. Both extremes are wrong. See the target
   table in `references/audio-qc-methodology.md`.
5. **Measure correlation AND mono-sum loss.** Correlation alone is not
   enough: a track can correlate at 0.0 (phase-inverted noise, not width)
   and still pass a naive "wide?" test. Mono-sum loss under 1 dB is the
   real mono-safety test.
6. **Measure hats in the 11–18 kHz band.** 6–16 kHz picks up saturation
   harmonics from bass and riff and reports the same fill for a bass-only
   stem as for a drums-only stem. At 11–18 kHz the separation is ~47x.
7. **Check which stem owns the top.** If the riff carries more energy in
   the hat band than the drums do, the riff is masking the hats. Fix the
   balance at the source instead of boosting the hat and hoping.
8. **A measurement that returns the same number for every input is
   broken, not informative.** Sanity-check each metric against a case
   where you know the answer.

Full methodology, calibration procedure and the genre target tables:
`references/audio-qc-methodology.md`.

## Stage 4 — Render the ASCII film

Renderer internals (grids, palettes, effect catalog, scene protocol,
shaders, tonemapping) belong to the `creative/ascii-video` skill. This
pipeline adds only what is specific to it:

- **Features come from the finished master.** STFT via `sliding_window_view`
  + hanning + rfft; bands sub/low/mid/hi/air; beats from spectral flux vs
  a moving average with a refractory period.
- **The scope overlay must show the CURRENT waveform window** (a ±0.125 s
  slice), not the whole track — a whole-track scope is a flat line and
  reads as a bug.
- **Order-dependent state blocks parallel rendering.** Peak-hold meters must
  have their envelope precomputed up front so every frame is independent.
  Then `multiprocessing.get_context("fork").Pool(3)` + `imap` over frame
  indices, writing raw RGB into `ffmpeg -f rawvideo -i -`. The parent owns
  the pipe; workers return `(frame, bytes)`.
- **Render test frames before the full run** (`--test 12,27.5,35`). A bad
  scene costs 8 minutes to redo; a test frame costs 2 seconds.

## Stage 5 — Encode and verify the file

1. **Size budget.** A 1080p CRF-19 master of 51 s lands ~120 MB. Produce
   720p CRF 26 (~14 MB) and 540p CRF 30 (~6 MB) with `-movflags +faststart`.
2. **Give the lossy audio path headroom.** AAC's overshoot on a dense,
   loud master is significant and non-deterministic across bitrates.
   Attenuate the source going into the encode and MEASURE THE FINISHED FILE.
3. **Verify the encoded artifact, not the renderer.** Extract frames with
   `ffmpeg -ss <t> -vframes 1` and look at them. Extract the audio and
   re-run the true-peak measurement on the shipped file.

## Quality gate

Before declaring done, all of these must hold on the file you are shipping:

- [ ] True peak below 0 dBFS, verified by the float soxr path on the
      shipped file (not the source)
- [ ] Zero samples at full scale
- [ ] Crest factor inside the genre's target band, not merely "high"
- [ ] Mono-sum loss under 1 dB
- [ ] Every section's RMS relative to the drop matches its intended role
- [ ] Spectral tilt within a couple of dB of the pink-noise reference
- [ ] The human who asked for it agrees it is the genre they asked for

The last box is the one no metric can tick. Ask.
