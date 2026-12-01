# Generative synthesis recipes

Code-level patterns for the synthesis stage of `procedural-techno-ascii-film`.
The SKILL.md holds the rules; this file holds the implementations that
satisfy them.

## Numerics traps

- `min(1.0, array)` raises `ValueError` on arrays. Use `np.minimum`.
- An `add_at(buf, sig, pos)`-style helper takes the position as its THIRD
  argument. Passing a gain there silently piles every note at the same
  timestamp and the mix collapses into one blob. Always compute the
  position from a musical grid: `t0 + step_index * step`.
- scipy is often absent. Implement filters directly: one-pole, biquad loop,
  or FFT convolution. An FFT-based low-pass beats a Python recursion loop
  by orders of magnitude.

## Oversampling and saturation

Naive `saw()` and naive `tanh()` both generate content above Nyquist.
That content folds back down as aliasing, which inflates the true peak far
above the sample peak and puts ultrasonic garbage in the top octave.

    def oversample(x, f=4):
        n = len(x); N = n * f
        X = np.fft.rfft(x)
        Y = np.zeros(N // 2 + 1, dtype=complex)
        Y[:len(X)] = X * f      # the * f is REQUIRED: irfft normalises by 1/N
        return np.fft.irfft(Y, N)

Two ways to get this wrong:
- `Y[::f] = X` zero-stuffs in the wrong direction. Use `Y[:len(X)] = X * f`.
- Omitting `* f` scales amplitude by 1/f, and a 4x error also silently
  flattens your saturation: `tanh(drive * x/4)` is nearly linear. You get
  a track that is both quiet and clean, and the cause is invisible.

Anti-alias filtering must be a brickwall, not a gentle one-pole:

    def brick_lp(x, sr, cutoff):
        X = np.fft.rfft(x); freqs = np.fft.rfftfreq(len(x), 1/sr)
        # raised-cosine transition band around the cutoff, then zero above
        X[freqs > cutoff] = 0
        return np.fft.irfft(X, len(x))

With the oversampling in place, the saturation drive is a musical choice,
not a safety limit. Use drive 4–8 with asymmetry — asymmetric clipping
generates even harmonics and sounds grittier than symmetric clipping. Add
bitcrush (quantise to a low bit depth) for extra dirt that costs nothing
in the top octave.

## Impulse responses

A decaying-noise IR has a DC gain equal to the SUM OF ITS TAPS. For a
typical IR that is tens of dB. The wet signal arrives 30 dB hotter than
the dry, the master saturates, the crest factor collapses, and the whole
dynamic contour flattens.

    ir = rng.uniform(-1, 1, ir_len) * np.exp(-np.arange(ir_len) / tau)
    ir[0] += 1.0
    ir /= np.sum(ir)          # unity DC gain. Never skip this.

Normalise EVERY convolution IR, not just reverbs.

## DC blocking

Detuned saws carry a DC offset. Without a blocker the waveform sits off
centre, the scope overlay drifts, and headroom is wasted.

    def dc_block(x, sr, fc=18.0):
        a = math.exp(-2*math.pi*fc/sr)
        y = np.empty_like(x); y[0] = x[0]
        for i in range(1, len(x)):
            y[i] = x[i] - x[i-1] + a*y[i-1]
        return y

## Sidechain

Build an envelope from the kick transients and duck both bass AND lead
with it. Ducking only the bass leaves the lead floating on top of the
pumping.

    kick_env = np.zeros_like(buf)
    for t in kick_times:
        i = int(t * sr)
        j = min(len(kick_env), i + int(0.25 * sr))
        kick_env[i:j] = np.maximum(kick_env[i:j], np.linspace(1, 0, j - i))
    duck = 1.0 - 0.85 * kick_env ** 0.6
    bass *= duck; lead *= duck

## Hi-hats

Build hats in two bands so they have both weight and air: a body band
(~6–9.5 kHz) and an air band (~10.5–19 kHz), each with its own envelope.
A single bright band sounds like a hiss; a single body band sounds like
a thud.

Articulation comes from the pattern, not the spectrum: a driving 16th-note
pattern with accents, ghosts, and offbeat open hats. Give each hat a
distinct transient rather than reusing one sample shape at different
gains, or the pattern reads as a single continuous buzz.

Measure the result with the hat-action metric (11–18 kHz band): count
distinct onsets per bar and the fraction of 16th slots containing one.

## Sub stacking

A kick with a 40 Hz sub, a dedicated sub layer at 41 Hz, and a bass
fundamental at 43.7 Hz all land in the same octave and pile up — measured
as +9 dB over reference in the 120–300 Hz band. Cut the dedicated sub
layer and high-pass the bass above the kick's sub region.

    bass = brick_hp(bass, 38.0)     # keep one sub, not three
    sub_layer *= 0.40

## Master chain order

The limiter must be the LAST thing that touches the signal.

    mix -> oversampled saturation -> sidechain -> reverb (normalised IR)
        -> DC block -> width (HF only) -> limiter (oversampled) -> normalise

Saturation placed after the limiter generates harmonics above Nyquist that
alias back down and push the true peak straight back over 0 dBFS. When
that happens the limiter did its job and was then undone — move it to the
end and make every waveshaper before it oversampled.

## Stereo width

Derive width from the FINISHED mix, not from individual stems — rebuilding
stereo from stems silently drops pads and reverb tails. Use a zero-padded
delay (never `np.roll`, which wraps the end of the file into the first few
milliseconds), apply it only to high frequencies, and scale the side
signal to a target side/mid energy RATIO. A delayed difference of a
broadband signal has far less energy than the original, so a fixed gain
produces an essentially mono result.

    mid = (L + R) / 2
    side = np.concatenate([np.zeros(delay), L[:len(L)-delay] - R[:len(R)-delay]])
    side = brick_hp(side, 2500.0)
    side *= target_side_ratio / (rms(side) + 1e-12)
    out = np.stack([mid + side, mid - side], axis=1)

## Arrangement and dynamic contour

Sections must differ by several dB, not by fractions of one.

| Section | Role | Level vs drop |
|---|---|---|
| intro | atmosphere, no drums | -10 dB |
| build | rising, sparse then dense | ramps -8 -> -2 dB |
| drop | full energy | 0 dB |
| break | stripped back | -8 to -10 dB |
| outro | decay | -12 dB |

Verify with per-section RMS. If the break sits less than 1 dB under the
drop it is not a break — drop the pad gain, thin the drums, or automate
the section gain.

## Verification checklist

After every change:

- [ ] Per-section RMS relative to the drop
- [ ] Band split of consecutive bars (identical neighbours = placement bug)
- [ ] True peak, samples at full scale, crest factor
- [ ] DC offset
- [ ] Timbre novelty per bar (flat = one loop forever)
- [ ] True peak of the LOSSY encode, not just the WAV
