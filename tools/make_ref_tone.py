#!/usr/bin/env python3
# make_ref_tone.py - write a 16-bit signed little-endian 8 kHz mono .sln tone file
# usage: python3 make_ref_tone.py <amplitude_peak> <freq_hz> <seconds> <outfile.sln>
# example: python3 make_ref_tone.py 5795 1004 30 ref-wide-1004Hz-5795.sln
import sys, math, struct
amp = float(sys.argv[1]); f = float(sys.argv[2]); secs = float(sys.argv[3]); out = sys.argv[4]
n = int(8000 * secs)
with open(out, "wb") as fh:
    fh.write(b"".join(struct.pack("<h", int(round(amp * math.sin(2 * math.pi * f * i / 8000.0)))) for i in range(n)))
print(out, "peak", amp, "Hz", f, "samples", n)
