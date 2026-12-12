#!/usr/bin/env python3
# two_tone_calc.py - frequency response of every emphasis/filter stage at the two-tone
# check frequencies, computed from the coefficients in the source (cited per stage).
# usage: python3 two_tone_calc.py            (prints the tables used in BASELINE.md 2.1)
import cmath, math
F_LO, F_HI, F_REF = 504.0, 2016.0, 1004.0

def zinv(f, fs): return cmath.exp(-2j*math.pi*f/fs)
def poly(c, z): return sum(ci*z**i for i, ci in enumerate(c))
def db(x): return 20*math.log10(abs(x))

# MMDVMHost FMControl.cpp:51-57 (05b10ac and 45e651c identical); IIRDirectForm1Filter.cpp
def host_pre(f):
    z = zinv(f, 8000); return (8.315375384336983 - 7.03334621603483*z)/(1 + 0.282029168302153*z)
def host_de(f):
    z = zinv(f, 8000); return 10**(8/20)*(0.07708787090460224*(1+z))/(1 - 0.8458242581907955*z)
def host_bp(f):
    z = zinv(f, 8000); g = 10**(2/20); h = 1
    for b, a in [((0.29495028,0,-0.29495028),(1,-0.61384624,-0.057158668)),
                 ((1,2,1),(1,0.9946123,0.6050482)),((1,-2,1),(1,-1.8414584,0.8804949))]:
        h *= g*poly(b, z)/poly(a, z)
    return h
# MMDVM firmware FMBandpass.cpp (24 kHz), used for TX (m_filter) and RX (m_dsFilter)
FWBP = [(724,1448,724,-37895,21352),(32768,0,-32768,-50339,19052),(32768,-65536,32768,-64075,31460)]
def fw_bp(f):
    z = zinv(f, 24000); h = 1
    for b0,b1,b2,a1,a2 in FWBP: h *= (b0+b1*z+b2*z*z)/(32768+a1*z+a2*z*z)
    return h
# chan_simpleusb.c (HamVOIP archive): preemph :785-801, deemph :769-783, lpass :727-747,
# hpass :805-818, hpass6 :749-763, TX 6x hold+lpass :2657-2676, RX lpass+decimate :2945-2963
H_LP = [103,136,148,74,-113,-395,-694,-881,-801,-331,573,1836,3265,4589,5525,5864,5525,
        4589,3265,1836,573,-331,-801,-881,-694,-395,-113,74,148,136,103]
def lpass48(f):
    z = zinv(f, 48000); return poly(H_LP, z)/32768
def su_pre(f):
    z = zinv(f, 8000); return (17610 - 17610*z)/13404
def su_de(f):
    z = zinv(f, 8000); return (6878*3/32768)/(1 - (25889/32768)*z)
def su_hpass(f):
    z = zinv(f, 8000)
    return poly([1,-3,3,-1], z)/1.280673652/poly([1,-2.5161440793,2.1305919790,-0.5999763543], z)
def su_hpass6(f):
    z = zinv(f, 8000)
    return poly([1,-6,15,-20,15,-6,1], z)/1.745882764/poly(
        [1,-4.8664511065,9.9896695552,-11.0685981760,6.9905126572,-2.3932556573,0.3491861578], z)
def su_tx_hold(f):   # one 8 kHz sample repeated 6x into the 48 kHz FIR = zero-order hold
    z = zinv(f, 48000); return sum(z**k for k in range(6))/6 * 6  # 6 copies, FIR DC gain applies per copy
# Ideal radio-side 750 us emphasis, for the "radio adds its own emphasis" rows [inference: standard 750 us]
TAU = 750e-6
def r_pre(f): return complex(1, 2*math.pi*f*TAU)
def r_de(f):  return 1/complex(1, 2*math.pi*f*TAU)

def ratio(fn): return db(fn(F_HI)) - db(fn(F_LO))
def show(name, fn):
    print("  %-58s %+7.2f %+7.2f %+7.2f   2016-vs-504: %+6.2f dB" % (name, db(fn(F_LO)), db(fn(F_REF)), db(fn(F_HI)), ratio(fn)))

if __name__ == "__main__":
    print("dB at %.0f / %.0f / %.0f Hz" % (F_LO, F_REF, F_HI))
    print("Single stages:")
    show("MMDVMHost PreEmphasis (DC-normalized)", host_pre)
    show("MMDVMHost DeEmphasis incl. +8 dB", host_de)
    show("MMDVMHost 300-2700 bandpass incl. 3x+2 dB", host_bp)
    show("MMDVM firmware bandpass (24 kHz)", fw_bp)
    show("simpleusb preemphasis", su_pre)
    show("simpleusb deemphasis", su_de)
    show("simpleusb plfilter hpass (3-pole)", su_hpass)
    show("simpleusb hpass6 (plfilter+deemph)", su_hpass6)
    show("simpleusb lpass FIR at 48 kHz", lpass48)
    show("simpleusb TX 6x hold + FIR", lambda f: su_tx_hold(f)*lpass48(f)/6)
    show("ideal 750 us pre-emphasis (radio)", r_pre)
    print("TX chains (HamVOIP sample -> modulator input), relative response:")
    mm = lambda f: fw_bp(f)
    show("MMDVM, PreEmphasis=0, radio flat", mm)
    show("MMDVM, PreEmphasis=1, radio flat  (expected)", lambda f: host_pre(f)*mm(f))
    show("MMDVM, PreEmphasis=1, radio adds 750us (double)", lambda f: host_pre(f)*mm(f)*r_pre(f))
    show("MMDVM, PreEmphasis=0, radio adds 750us", lambda f: mm(f)*r_pre(f))
    us = lambda f: su_tx_hold(f)*lpass48(f)/6
    show("USB, preemphasis=no, radio flat", us)
    show("USB, preemphasis=yes, radio flat", lambda f: su_pre(f)*us(f))
    show("USB, preemphasis=yes, radio mic path (double)", lambda f: su_pre(f)*us(f)*r_pre(f))
    show("USB, preemphasis=no, radio mic path", lambda f: us(f)*r_pre(f))
    print("RX chains (source with 750us pre-emphasis -> HamVOIP), relative response:")
    src = r_pre
    rmm = lambda f: fw_bp(f)*host_bp(f)
    show("MMDVM, DeEmphasis=1, discriminator flat (expected)", lambda f: src(f)*rmm(f)*host_de(f))
    show("MMDVM, DeEmphasis=0, discriminator flat", lambda f: src(f)*rmm(f))
    show("MMDVM, DeEmphasis=1, radio already de-emph (double)", lambda f: src(f)*rmm(f)*host_de(f)*r_de(f))
    show("MMDVM, DeEmphasis=0, radio already de-emph", lambda f: src(f)*rmm(f)*r_de(f))
    for pl in (False, True):
        for de in (False, True):
            def chain(f, pl=pl, de=de):
                h = src(f)*lpass48(f)
                if pl and de: h *= su_de(f)*su_hpass6(f)
                elif de: h *= su_de(f)
                elif pl: h *= su_hpass(f)
                return h
            show("USB plfilter=%s deemph=%s, flat disc." % ('yes' if pl else 'no', 'yes' if de else 'no'), chain)
            show("USB plfilter=%s deemph=%s, radio de-emph" % ('yes' if pl else 'no', 'yes' if de else 'no'), lambda f, c=chain: c(f)*r_de(f))
