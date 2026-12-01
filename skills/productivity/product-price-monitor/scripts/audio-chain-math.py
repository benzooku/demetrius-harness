#!/usr/bin/env python3
"""Audio chain arithmetic for DAC / headphone-amp recommendations.

Computes, for a given headphone and a given source (onboard codec or
external DAC/amp):

  * the output-impedance divider loss between source and headphone
  * the maximum SPL the source can reach into that headphone
  * the source's noise floor expressed as an SPL, comparable against the
    headphone's own self-noise
  * how SNR degrades when the OS volume slider attenuates digitally
    *before* the converter (it does not scale the analog noise floor)

Use it to decide what an external unit actually buys, and to sanity-check a
claim before making it. A recommendation that says "this fixes the bass" when
the computed divider loss is 0.2 dB is a claim the user can disprove by
listening.

Usage:
    python3 audio-chain-math.py --hp-impedance 93.2 --hp-sensitivity 96 \
        --src-zout 2 --src-vrms 1.1 --src-snr 97 --label "ALC887 onboard"

    python3 audio-chain-math.py --hp-impedance 93.2 --hp-sensitivity 96 \
        --src-zout 1 --src-vrms 2.1 --src-snr 124 --label "JM6 Pro"

Read --src-zout and --src-vrms off the source's own datasheet. Do not use a
class average: the same codec can expose a 2 ohm amplified output and a
200 ohm line output, and guessing flips the conclusion.
"""

from __future__ import annotations

import argparse
import math


def spl_from_mw(sensitivity_db_per_mw: float, milliwatts: float) -> float:
    """SPL in dB for a power in mW into a headphone of the given sensitivity."""
    return sensitivity_db_per_mw + 10.0 * math.log10(milliwatts)


def mw_from_spl(sensitivity_db_per_mw: float, spl: float) -> float:
    """Power in mW needed to reach a target SPL."""
    return 10.0 ** ((spl - sensitivity_db_per_mw) / 10.0)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hp-impedance", type=float, required=True,
                    help="headphone impedance in ohm (use the measured value, not the nominal class)")
    ap.add_argument("--hp-sensitivity", type=float, required=True,
                    help="headphone sensitivity in dB/mW")
    ap.add_argument("--src-zout", type=float, required=True,
                    help="source output impedance in ohm, from the source's datasheet")
    ap.add_argument("--src-vrms", type=float, required=True,
                    help="source full-scale output voltage in Vrms")
    ap.add_argument("--src-snr", type=float, required=True,
                    help="source SNR / dynamic range in dB")
    ap.add_argument("--hp-self-noise", type=float, default=0.0,
                    help="headphone self-noise in dB SPL (default 0, typical closed-back dynamic)")
    ap.add_argument("--label", default="source", help="name for the source")
    args = ap.parse_args()

    r_hp = args.hp_impedance
    sens = args.hp_sensitivity

    # --- divider -------------------------------------------------------
    gain = r_hp / (r_hp + args.src_zout)
    loss_db = 20.0 * math.log10(gain)
    v_at_hp = args.src_vrms * gain
    mw_max = (v_at_hp ** 2) / r_hp * 1000.0
    spl_max = spl_from_mw(sens, mw_max)

    # --- noise floor ---------------------------------------------------
    v_noise = args.src_vrms / (10.0 ** (args.src_snr / 20.0))
    mw_noise = (v_noise ** 2) / r_hp * 1000.0
    spl_noise = spl_from_mw(sens, mw_noise)
    above_self_noise = spl_noise - args.hp_self_noise

    print(f"=== {args.label} -> headphone "
          f"({r_hp} ohm, {sens} dB/mW) ===")
    print(f"divider loss ({args.src_zout} ohm source impedance) : {loss_db:+.2f} dB")
    print(f"voltage at earcup                                  : {v_at_hp:.3f} Vrms")
    print(f"power into load                                   : {mw_max:.2f} mW")
    print(f"maximum SPL                                       : {spl_max:.1f} dB SPL")
    print(f"noise floor                                       : {spl_noise:.1f} dB SPL")
    print(f"  relative to headphone self-noise ({args.hp_self_noise:.0f} dB SPL)  : "
          f"{above_self_noise:+.1f} dB")
    if above_self_noise > 0:
        print("  -> above the headphone's own noise, so faintly audible in a quiet room")
    else:
        print("  -> below the headphone's own noise, inaudible at any level")

    # --- digital volume attenuation ------------------------------------
    print()
    print("OS slider attenuating digitally BEFORE the converter")
    print("(signal is scaled down, analog noise floor is not):")
    print(f"  {'slider':>8} {'attenuation':>12} {'signal SPL':>11} {'SNR':>8}")
    for pct in (100, 70, 50, 30, 20, 10):
        atten = 20.0 * math.log10(pct / 100.0)
        print(f"  {pct:>7}% {atten:>11.1f} dB {spl_max + atten:>10.1f} "
              f"{args.src_snr + atten:>8.1f}")
    print()
    print("  SNR loss equals the attenuation. Drivers that route the slider")
    print("  through the codec's analog mixer preserve SNR instead; test by")
    print("  playing a quiet passage at a low slider position and listening for hiss.")

    # --- what a target SPL needs ---------------------------------------
    print()
    print("Voltage required at the earcup for target SPLs:")
    for target in (90, 100, 110, 115):
        mw = mw_from_spl(sens, target)
        v = math.sqrt(mw * 1e-3 * r_hp)
        reachable = "reachable" if v <= v_at_hp else "NOT reachable"
        print(f"  {target} dB SPL -> {v:.2f} Vrms  ({reachable})")


if __name__ == "__main__":
    main()
