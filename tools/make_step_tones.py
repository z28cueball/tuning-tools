#!/usr/bin/env python3
"""make_step_tones.py - write a ladder of 1004 Hz test-tone files (16-bit signed little-endian,
8 kHz, mono, .sln) in fine amplitude steps around a Bessel-null amplitude.

usage: python3 make_step_tones.py <wide|narrow> [--step-db 0.25] [--span-db 3] [--secs 6]
                                  [--freq 1004] [--center <peak>] [--outdir <folder>]

Convention: a 1004 Hz tone at 9600 peak = the node's target deviation (wide/unknown 4.0 kHz, 446.325
narrow 2.5 kHz). The null tone is 5795 peak (wide) or 9271 peak (narrow): 9600 x 2.405 x 1004 / target.
Files are written at null_amp x 10^(k x step_db / 20) for k = -N .. +N, N = span_db / step_db.
File name: step-<wide|narrow>_<NN>_<m|p><dB offset from the null amplitude>dB_<peak>.sln
  e.g. step-wide_01_m3.00dB_4103.sln (m = below the null amplitude, p = above). The peak is the
  last field; hamvoip_step_tones.sh reads it from the name.
Default output folders: ../tones/steps-wide/ and ../tones/steps-narrow/ (next to tools/).
Second pass: --center <the peak where you saw the null> --step-db 0.05 --span-db 0.5 --outdir <new folder>
(--center moves the ladder; the null amplitude used by the gain formula in the playing script stays 5795/9271).
"""
import argparse, math, os, struct

NULL = {"wide": 5795, "narrow": 9271}    # 9600 x 2.405 x 1004 / 4000, and / 2500 (matches tones/ref-*.sln)

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("kind", choices=["wide", "narrow"])
ap.add_argument("--step-db", type=float, default=0.25, help="step size in dB (default 0.25)")
ap.add_argument("--span-db", type=float, default=3.0, help="+/- range in dB around the centre (default 3)")
ap.add_argument("--secs", type=float, default=6.0, help="length of each file in seconds (default 6)")
ap.add_argument("--freq", type=float, default=1004.0, help="tone Hz (default 1004)")
ap.add_argument("--center", type=float, default=0.0, help="centre peak amplitude (default = the null amplitude)")
ap.add_argument("--outdir", default="", help="output folder (default ../tones/steps-<kind> next to tools/)")
a = ap.parse_args()

center = a.center or NULL[a.kind]
outdir = a.outdir or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tones", "steps-" + a.kind)
os.makedirs(outdir, exist_ok=True)
n_side = int(round(a.span_db / a.step_db))
n = int(round(8000 * a.secs))
for i, k in enumerate(range(-n_side, n_side + 1), start=1):
    db = k * a.step_db
    amp = center * 10 ** (db / 20.0)
    peak = int(round(amp))
    name = "step-%s_%02d_%s%.2fdB_%d.sln" % (a.kind, i, "m" if db < 0 else "p", abs(db), peak)
    with open(os.path.join(outdir, name), "wb") as fh:
        fh.write(b"".join(struct.pack("<h", int(round(peak * math.sin(2 * math.pi * a.freq * j / 8000.0)))) for j in range(n)))
    print(name)
print("wrote %d files in %s (centre %.0f, %.2f dB steps, +/-%.2f dB, %.1f s each)" % (2 * n_side + 1, os.path.normpath(outdir), center, a.step_db, a.span_db, a.secs))
