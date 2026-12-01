# Audio QC methodology

Depth for the measurement stage of `procedural-techno-ascii-film`. The
SKILL.md holds the always-on rules; this file holds the how-to, the
calibration procedure, and the target tables.

## Why a tool, not a glance

You cannot hear the output, so eyeballing numbers is not verification.
Symptoms and root causes of audio defects look identical until you
measure: an unnormalised reverb IR, a missing DC blocker, and an
over-driven master all present as "the mix sounds flat". Build the
measurement instrument BEFORE the third attempt.

`scripts/audio_qc.py` implements everything below. Run it on the file you
actually ship — it loads WAV through the stdlib and MP3/M4A/FLAC/OGG
through ffmpeg, so a lossy deliverable can be measured directly.

    python3 scripts/audio_qc.py <file>
    python3 scripts/audio_qc.py <file> --sections "0:3.2:intro,6.4:25.6:drop"
    python3 scripts/audio_qc.py <file> --genre schranz

## Calibration comes first

An uncalibrated measurement tool is worse than no tool: it produces
confident numbers that are wrong, and you will optimise against them.

**True-peak method.** Resample to 192 kHz with soxr and read the peak from
a float dump:

    ffmpeg -v error -y -i in.wav -af aresample=192000:resampler=soxr \
      -f f32le -ac 2 out.raw
    # then: 20*log10(abs(out).max())

Two failure modes:
- Use `-f f32le`, NOT `pcm_s16le`. The 16-bit chain clips the very peaks
  you are measuring, so the file looks clean when it is not.
- The FFT-based in-process estimator must multiply the spectrum by the
  oversampling factor (`irfft` normalises by 1/N). Without the `* over`
  factor the amplitude is wrong by a factor of `over`.

**Calibration signals.** Every measurement needs a case where you know the
answer in advance:

| Measurement | Calibration signal | Expected |
|---|---|---|
| True peak | true square wave (alternating samples, NOT `sin()`) | ~+0.7 dB overshoot |
| True peak | pure sine at -1 dBFS | ~-1 dBFS, no overshoot |
| Peak metering | sine at known amplitude | matches within 0.1 dB |
| Band spectrum | single sine in one band | that band only, ~100% |
| LUFS | sine at known level | tracks the level |
| Timing | click track at known BPM | detected BPM matches |

If a tool reports the same number for every input, it is broken, not
informative. Cross-check any two tools against each other on the same
file; disagreement means one of them needs recalibrating.

**Spectral-reference self-check.** Whatever reference curve you use, feed
it back through the comparison. Every band must return ~0.00 dB. This
catches an invented or mis-normalised reference immediately.

## Genre target tables

Correctness targets and genre targets are different axes. A mastered
track can pass every correctness check and still be the wrong genre.

### Correctness (applies to every genre)

| Metric | Target | Why |
|---|---|---|
| True peak | < 0 dBFS (typically -1.0 to -1.5) | inter-sample overshoot is what clips in playback and in lossy encodes |
| Samples at full scale | 0 | anything else is hard clipping |
| Mono-sum loss | < 1.0 dB | a mono PA collapses phase-cancelled content |
| Spectral tilt vs pink noise | within ±3 dB per band | gross tilt means a broken mix, not a style |
| Section RMS vs drop | build ramps up; break ≥ 4 dB under | a break that is 0.5 dB under the drop is not a break |
| DC offset | < 0.001 | detuned saws without a DC blocker push the waveform off centre |

### Genre feel

**Schranz / hardcore** (150 BPM, dirty):

| Metric | Target | Reads as |
|---|---|---|
| Crest factor | 5–8 dB | loud and dense but not dead |
| HF > 12 kHz | 12–22% | air and shimmer |
| Hat onsets per bar | 10–16 | real articulation |
| 16th-slot fill | 55–75% | a driving pattern |
| Noise floor (rel. peak) | -30 to -20 dB | dirt riding under the mix |
| Low-end harmonic ratio | 58–70% | driven kick/bass |

**Clean modern techno**:

| Metric | Target |
|---|---|
| Crest factor | 9–13 dB |
| HF > 12 kHz | 2–6% |
| Hat onsets per bar | 6–9 |
| Noise floor | below -35 dB |
| Low-end harmonic ratio | 45–55% |

Note the inversion: the genre that needs MORE dirt wants a LOWER crest
factor and MORE high-frequency content. Optimising toward "clean and
professional" numbers produces the wrong genre, which is exactly how a
track can measure perfectly and still be rejected.

## Metric traps

**Wrong band for hats.** 6–16 kHz picks up saturation harmonics from the
bass and riff, so the metric reports the same fill for a bass-only stem as
for a drums-only stem. 11–18 kHz separates cleanly (drums carry ~47x the
energy there).

**Masking.** If the riff carries more energy in the hat band than the
drums do, the hats are masked and no amount of hat gain fixes it. Compare
stem energies in the band, then rebalance at the source.

**"Dirty" is not "broken".** A track can score high dirt numbers purely
from continuous aliased buzz in the top octave — the hat onset count in
that case is near zero. Onsets per bar distinguishes real articulation from
buzz. Dirt and correctness are independent axes; aim for both.

**Spectral flatness** is near 0 for tonal material and near 1 for white
noise. It is a diagnostic, not a target.

**Timbre novelty** (spectral flux per bar) shows whether the arrangement
moves. A good track has low novelty in the intro and break and high
novelty in the drops; a flat line means one loop for 50 seconds, which is
the single most "generated"-sounding artefact.

## Pattern variation

A single looping bass/riff pattern for the whole track is what makes
generated music sound generated, and it is visible in the measurements as
a flat novelty curve and identical band splits between neighbouring bars.
Give the riff call/response phrasing and vary the bass pattern every four
bars. Verify by checking that neighbouring bars differ — if a bar's band
split matches its neighbour's exactly, that is a placement bug, not a
style choice.

## Investigating a defect

1. **Suspect the observation method first.** A constant number across
   inputs, an implausibly clean reading, or two tools disagreeing all
   point at the instrument.
2. **Reproduce with a minimal signal.** Synthesise one voice alone and
   measure it. If a single kick alone fails, the bug is in the voice, not
   the master chain.
3. **Check the ordering of the chain.** Every waveshaper oversampled, and
   the limiter last. Saturation after the limiter undoes the limiter.
4. **Check DC gain of every convolution.** `ir /= np.sum(ir)`.
5. **Look for a single root cause behind several symptoms.** One missing
   normalisation line produced three unrelated-looking musical problems.
   If three things are wrong, suspect one thing.

## Shipping

- Verify the ENCODED file. MP3 and AAC add inter-sample overshoot on
  their own, and AAC's varies with bitrate — the same dense master
  measured +0.67 dBFS at 128k, +4.55 at 192k, +1.10 at 256k.
- Measure the MP4's audio track, not just the WAV you muxed into it.
- Keep the QC script with the deliverable so the numbers can be
  re-derived later.
