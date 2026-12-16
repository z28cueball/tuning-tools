#!/usr/bin/env python3
# make_diagrams.py - draws the four audio-chain block diagrams (letter landscape PDF + PNG).
# run (needs matplotlib): python3 diagrams/src/make_diagrams.py   -> writes the four -detailed PDFs into diagrams/
import textwrap, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
W, H = 11.0, 8.5
BOX_X, BOX_W, BOX_H = 0.35, 2.85, 0.44
TAG_X, CTL_X, TXT_X, RIGHT = 3.45, 4.25, 6.55, 10.75

def wrap(s, n): return textwrap.wrap(s, n, break_on_hyphens=False) or [""]

class L:  # layout parameters that change with font size
    pass

def setfs(fs):
    L.FS = fs; L.LH = fs / 72 * 1.25
    L.CTL_CH = int(33 * 7.6 / fs); L.TXT_CH = int(73 * 7.6 / fs)

def block_h(rows):
    h = 0
    for tag, ctl, txt in rows:
        h += max(len(wrap(ctl, L.CTL_CH)), len(wrap(txt, L.TXT_CH))) * L.LH + 0.04
    return h

def tag_box(ax, x, y, tag):
    styles = {"FIXED": ("white", "black"), "ADJUSTED": ("black", "white"), "TEST": ("white", "black")}
    fc, tc = styles[tag]
    ax.add_patch(Rectangle((x, y - L.LH * 0.85), 0.72, L.LH * 0.95, facecolor=fc, edgecolor="black",
                           linewidth=0.9, linestyle="-" if tag != "TEST" else (0, (2, 1.2))))
    ax.text(x + 0.36, y - L.LH * 0.38, tag, ha="center", va="center", fontsize=L.FS - 0.8,
            color=tc, fontweight="bold")

def layout(stages, conns, top, bottom):
    hs = [block_h(r) for r in conns]
    edge = BOX_H / 2 + 0.16
    seps = [max(hs[i] / 2 + hs[i + 1] / 2 + 0.12, BOX_H + 0.30) for i in range(len(conns) - 1)]
    total = edge + max(hs[0] / 2, 0) + sum(seps) + max(hs[-1] / 2, 0) + edge
    total = max(total, 2 * edge + sum(seps) + 0.0)
    return hs, seps, edge, (top - bottom) - (2 * edge + BOX_H + sum(seps) + 0.0)

def draw(fname, title, subtitle, stages, conns, notes):
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
    ax.text(0.35, H - 0.35, title, fontsize=14, fontweight="bold", va="top")
    sub = wrap(subtitle, 165)
    for k, l in enumerate(sub):
        ax.text(0.35, H - 0.64 - k * 0.15, l, fontsize=8.3, va="top")
    yh = H - 0.70 - len(sub) * 0.15 - 0.08
    for fs in (7.6, 7.3, 7.0, 6.7, 6.4):
        setfs(fs)
        note_lines = []
        for n in notes: note_lines += [("- " if i == 0 else "  ") + l for i, l in enumerate(wrap(n, int(158 * 7.6 / fs)))]
        legend = ("Legend: boxes are audio stages; signal flows top to bottom. FIXED = set to a known value to match software levels/formats, then left alone. "
                  "ADJUSTED = set by measurement, per node. TEST = test file or program used at that point (not a setting). "
                  "quick-ref/ and how-to/ have the steps for each chain (same file names and step numbers).")
        leg_lines = wrap(legend, int(175 * 7.6 / fs))
        bottom = 0.25 + (len(note_lines) + len(leg_lines) + 1.3) * L.LH + 0.15
        top = yh - 0.25
        hs = [block_h(r) for r in conns]
        # gap centres: first gap at least box+arrow below top, then spaced so blocks never overlap
        g = [top - (BOX_H + 0.14)]
        g[0] = min(g[0], top - hs[0] / 2)
        for i in range(1, len(conns)):
            g.append(g[-1] - max(hs[i - 1] / 2 + hs[i] / 2 + 0.10, BOX_H + 0.26))
        last_box_bottom = g[-1] - max(hs[-1] / 2, BOX_H / 2 + 0.17) - BOX_H / 2 - 0.0
        if g[-1] - (BOX_H + 0.14) >= bottom and g[-1] - hs[-1] / 2 >= bottom:
            break
    slack = (g[-1] - max(BOX_H + 0.14, hs[-1] / 2)) - bottom
    if slack > 0 and len(conns) > 1:
        add = min(slack * 0.9 / (len(conns) - 1), 0.6)
        g = [gi - i * add for i, gi in enumerate(g)]
    # box centres
    cs = [g[0] + BOX_H / 2 + 0.13]
    for i in range(1, len(conns)):
        cs.append((g[i - 1] + g[i]) / 2)
    cs.append(g[-1] - BOX_H / 2 - 0.13)
    # header
    ax.text(TAG_X, yh, "Type", fontsize=L.FS, fontweight="bold", va="top")
    ax.text(CTL_X, yh, "Control (where it is set)", fontsize=L.FS, fontweight="bold", va="top")
    ax.text(TXT_X, yh, "How it is set (step numbers = quick-ref / how-to), test file / program", fontsize=L.FS, fontweight="bold", va="top")
    ax.plot([TAG_X, RIGHT], [yh - 0.16, yh - 0.16], color="black", lw=0.6)
    for (name, sub2), cy in zip(stages, cs):
        ax.add_patch(Rectangle((BOX_X, cy - BOX_H / 2), BOX_W, BOX_H, facecolor="white", edgecolor="black", lw=1.4))
        ax.text(BOX_X + 0.08, cy + 0.10, name, fontsize=8.4, fontweight="bold", va="center")
        for k, l in enumerate(wrap(sub2, 50)[:2]):
            ax.text(BOX_X + 0.08, cy - 0.055 - k * 0.11, l, fontsize=6.6, va="center")
    ax_x = BOX_X + BOX_W / 2
    for i, rows in enumerate(conns):
        y1 = cs[i] - BOX_H / 2; y2 = cs[i + 1] + BOX_H / 2
        ax.add_patch(FancyArrowPatch((ax_x, y1), (ax_x, y2), arrowstyle="-|>", mutation_scale=12, lw=1.4, color="black", shrinkA=0, shrinkB=0))
        gy = g[i]; bh = hs[i]
        ax.plot([ax_x, TAG_X - 0.10], [gy, gy], color="black", lw=0.6)
        ax.plot([TAG_X - 0.10, TAG_X - 0.10], [gy - bh / 2 + 0.03, gy + bh / 2 - 0.01], color="black", lw=1.0)
        ty = gy + bh / 2
        for tag, ctl, txt in rows:
            cl, tl = wrap(ctl, L.CTL_CH), wrap(txt, L.TXT_CH)
            n = max(len(cl), len(tl))
            tag_box(ax, TAG_X, ty, tag)
            for k, l in enumerate(cl):
                ax.text(CTL_X, ty - k * L.LH, l, fontsize=L.FS, fontweight="bold", va="top")
            for k, l in enumerate(tl):
                ax.text(TXT_X, ty - k * L.LH, l, fontsize=L.FS, va="top")
            ty -= n * L.LH + 0.04
    yy = bottom - 0.10
    ax.plot([0.35, RIGHT], [yy + 0.06, yy + 0.06], color="black", lw=0.6)
    ax.text(0.35, yy, "Notes", fontsize=L.FS, fontweight="bold", va="top"); yy -= L.LH
    for l in note_lines:
        ax.text(0.35, yy, l, fontsize=L.FS, va="top"); yy -= L.LH
    yy -= L.LH * 0.3
    for l in leg_lines:
        ax.text(0.35, yy, l, fontsize=L.FS - 0.2, va="top", style="italic"); yy -= L.LH
    pdf = os.path.join(OUT, fname + "-detailed.pdf")
    fig.savefig(pdf); fig.savefig(os.path.join(OUT, fname + "-detailed.png"), dpi=110)
    plt.close(fig)
    print("wrote", pdf, "font", L.FS, "fits", cs[-1] - BOX_H / 2 >= bottom - 0.01)

F, A, T = "FIXED", "ADJUSTED", "TEST"
SRC = "Source: an HT 1000 Hz tone on the input frequency with the receiver's PL; its deviation D is read with the meter"

# ---------------- MMDVM RX ----------------
draw("mmdvm-rx-chain", "MMDVM-equipped node: receive chain (RF to HamVOIP)",
     "Tuned with quick-ref/3-MMDVM-RX.txt (how-to/3-MMDVM-RX.txt). Narrow 2.5 kHz or wide 4.0 kHz per the radio. Reference: 9600 peak at 1004 Hz = target deviation. Firmware 1a3b2ec / MMDVMHost 05b10ac code read.",
     [("Radio receiver", "discriminator audio, flat"),
      ("MMDVM board, RX side", "RX pot, 12-bit ADC (+/-2048), CLIP LED"),
      ("MMDVM firmware, FM", "RXLevel scale/unscale, blanking, COS or CTCSS gate, bandpass, /3 to 8 kHz, 12-bit clamp"),
      ("MMDVMHost [FM] RX (FMControl)", "/2048 x RXAudioGain, de-emphasis, 300-2700 Hz bandpass"),
      ("MMDVMHost [FM Network] USRP out", "float x 32767 to int16, no clamp (wraps)"),
      ("HamVOIP chan_usrp", "USRP/<MMDVMHost IP>:<LocalPort>:<GatewayPort>"),
      ("app_rpt node", "conference: links, local TX"),
      ("Test node 1990 (same Pi)", "monitor link; USRP to 127.0.0.1:34090")],
     [[(A, "Board RX pot (hardware, on site)", "Only if the CLIP LED lights or the level is out of RXAudioGain's reach. " + SRC + "."),
       (F, "Radio discriminator level and wiring", "Radio programming, not touched.")],
      [(F, "RXLevel  [Modem]", "Unchanged (digital modes). FM multiplies by it and divides by it again, so it cancels."),
       (F, "MaxDevLevel=0  [FM]", "REQUIRED before receive work (step 1): blanking off. Any other value replaces loud samples with a bleep, also toward HamVOIP."),
       (F, "AccessMode  [FM]", "Unchanged. A CTCSS AccessMode needs the PL on the test tone.")],
      [(F, "Firmware constants, serial link", "Bandpass, /3 downsample, 12-bit clamp; packed 12-bit samples to the Pi. Nothing to set.")],
      [(A, "RXAudioGain  [FM Network]", "Until the test node's tone-amp = D x K (how-to/TABLES.txt, K TABLE; 3856 narrow / 2410 wide with DeEmphasis=1). Linear, within 1 %."),
       (F, "DeEmphasis=1  [FM Network]", "Left at 1; it decides K."),
       (F, "300-2700 Hz bandpass", "MMDVMHost constant (removes CTCSS). Nothing to set.")],
      [(F, "USRP format and ports", "int16 little-endian, 8 kHz, 160 samples per packet; ports unchanged.")],
      [(F, "chan_usrp", "Copies audio, no gain. Nothing to set.")],
      [(F, "Node-to-node link gain", "Unity. Unlink other receivers the node monitors before reading (they add to the conference)."),
       (T, "tools/usrp_testnode.sh, tools/usrp_pcap_level.py", "Test node 1990 is monitor-linked to the node; the reader on 127.0.0.1:34090 prints tone-amp per second (steps 3 and 5).")]],
     ["Firmware local repeat (LinkMode=0): ADC, x RFAudioBoost (whole number), bandpass, + CTCSS, x FMTXLevel, DAC; it never passes HamVOIP. Set with quick-ref/6-MMDVM-LOCAL-REPEAT.txt. LinkMode=1 turns it off without changing the network reading.",
      "A radio that repeats internally, or a simplex node: no local repeat in this chain.",
      "app_rpt duplex 0 / 1: while a node's own receiver is active, no network audio goes to its transmitter (receiver priority)."])

# ---------------- MMDVM TX ----------------
draw("mmdvm-tx-chain", "MMDVM-equipped node: transmit chain (HamVOIP to RF)",
     "Tuned with quick-ref/1-MMDVM-TX.txt (how-to/1-MMDVM-TX.txt). Narrow 2.5 kHz or wide 4.0 kHz per the radio. Reference: 9600 peak = target deviation; the carrier null is 2.414 kHz for 1004 Hz.",
     [("app_rpt node", "network / link audio; test tones injected here"),
      ("HamVOIP chan_usrp", "sends only while the node's TX is keyed"),
      ("MMDVMHost [FM Network] USRP in", "int16 / 65536 to float"),
      ("MMDVMHost [FM] TX (FMControl)", "x TXAudioGain, pre-emphasis, 12-bit pack, no clamp (wraps)"),
      ("MMDVM firmware, FM", "x3 upsample, x ExtAudioBoost, bandpass, + CTCSS, x FMTXLevel"),
      ("MMDVM board, TX side", "12-bit DAC (clean clamp), TX pot"),
      ("Radio transmitter", "flat modulator input"),
      ("On air", "the meter reads the deviation")],
     [[(T, "Tone files", "Two-tone files (steps 5-6), the null file and the ladders (step 7), the 9600 file (steps 8-9). duplex 1/2: rpt localplay; duplex 0: drop links, rpt playback, relink."),
       (F, "Link gain", "Unity; nothing to set.")],
      [(F, "chan_usrp, USRP ports", "Copies audio, no gain. Ports unchanged.")],
      [(A, "TXAudioGain  [FM Network]", "Start from mmdvm-tx-tables.pdf table 2; trim until the null file reads 2.414 kHz (step 7); the 9600 file then reads the target (step 8)."),
       (F, "PreEmphasis=1  [FM Network]", "Confirmed by the two-tone check (2016/504 ratio about 4.1, step 6).")],
      [(F, "12-bit packed samples (serial)", "Wraps above full scale; ExtAudioBoost keeps the clean DAC clip below it."),
       (A, "ExtAudioBoost  [FM]", "From the FMTXLevel result (mmdvm-tx-tables.pdf table 1: 2 to 5).")],
      [(A, "FMTXLevel  [Modem]", "MMDVMCal FM step (12.5 kHz step plays about 1043.5 Hz, 20 kHz step plays 1600 Hz) raised to the Bessel carrier null (step 2). Explicit line after TXLevel."),
       (A, "CTCSSLevel  [FM]", "0 while tuning, exactly one line; then set and checked on the meter's PL value (step 9)."),
       (F, "TXLevel [Modem], CW ID / ack levels [FM]", "Unchanged (digital modes).")],
      [(F, "Board TX pot (hardware)", "Left as set for DMR. On site only if FMTXLevel comes out under 20.2 % (table 1).")],
      [(F, "Radio deviation settings", "Radio programming, not touched (flat input)."),
       (T, "tools/test_deviation_meter.py", "Bessel null (step 2), the two tones (step 5), the null and 9600 files (steps 7-8), PL deviation (step 9).")]],
     ["Firmware local repeat (LinkMode=0) joins inside the firmware (x RFAudioBoost), then shares the bandpass, CTCSS and FMTXLevel stages.",
      "A radio that repeats internally sets its own repeat deviation, outside this chain.",
      "Receiver priority: on duplex 0/1 nodes nothing reaches this chain while that node's own receiver is active."])

# ---------------- USB RX ----------------
draw("usb-rx-chain", "USB audio interface node: receive chain (RF to HamVOIP)",
     "Tuned with quick-ref/4-USB-RX.txt (test node) or quick-ref/5-RX-RATIO.txt (input/output ratio). chan_simpleusb. Narrow 2.5 kHz or wide 4.0 kHz per the radio.",
     [("Radio receiver", "discriminator (flat) or speaker / accessory audio"),
      ("USB sound fob (CM1xx)", "mic input, Mic Boost (rxboost), capture volume, ADC 48 kHz"),
      ("chan_simpleusb RX DSP", "FIR /6 to 8 kHz, deemphasis, plfilter, x rxvoiceadj"),
      ("app_rpt node", "conference: links, local TX (duplex=2 repeat)"),
      ("Test node 1990 / own TX", "monitor link to the reader; or the output read on air")],
     [[(F, "Radio output level; COS / CTCSS lines", "Radio programming and wiring, not touched. Where the radio decodes CTCSS the source must carry the tone."),
       (A, "rxboost  (Mic Boost, 20 dB)", "simpleusb.conf: 1 = attenuator out, 0 = in. Set 0 if the receiver is too hot at a low rxmixerset; Asterisk restart."),
       (A, "rxmixerset  (ALSA Mic Capture Volume)", "simpleusb-tune-menu (1, 2, W, 0). Test node: until tone-amp = D x K (K TABLE). Ratio: until output/input = the ratio (RATIO TABLE). Within 2 %.")],
      [(F, "Decimating FIR", "48 to 8 kHz. Constant.")],
      [(F, "deemphasis  [usbX] simpleusb.conf", "Per radio wiring, left alone; it decides K (yes: 2408 wide / 3853 narrow; no: 2400 / 3840)."),
       (F, "plfilter", "Unchanged (300 Hz high-pass)."),
       (F, "DTMF detection", "Mutes DTMF digits (chan_simpleusb / app_rpt), so DTMF can't be the tone source.")],
      [(F, "Link gain; HamVOIP repeat (duplex=2)", "Unity; nothing to set. Repeat level follows from RX and TX calibration."),
       (T, "Test node / meter", "Test node: tools/usrp_testnode.sh + tools/usrp_pcap_level.py. Ratio: meter on the input, then the output.")]],
     ["A remote receive-only node heard through another node's monitor link: test it on its own (unlink it there).",
      "chan_simpleusb has no limiter. 1750 Hz readings depend on the radio's audio type, so 1750 Hz uses the ratio method."])

# ---------------- USB TX ----------------
draw("usb-tx-chain", "USB audio interface node: transmit chain (HamVOIP to RF)",
     "Tuned with quick-ref/2-USB-TX.txt (how-to/2-USB-TX.txt). Narrow 2.5 kHz or wide 4.0 kHz per the radio. Reference: 9600 peak = target deviation; the null file reads 2.414 kHz.",
     [("app_rpt node", "link audio and own RX (duplex=2 repeat); test tones here"),
      ("chan_simpleusb TX DSP", "x1.09375, x txdsplvl/999, preemphasis, 6x hold + FIR to 48 kHz"),
      ("USB sound fob (CM1xx)", "DAC, Speaker volume: left txmixaset, right txmixbset"),
      ("Radio transmitter", "TX audio input (flat or mic path); radio adds CTCSS"),
      ("On air", "the meter reads the deviation")],
     [[(T, "Tone files", "rpt localplay <node> <file>: two-tone files (step 1), the null file (steps 3-4), the 9600 file (step 5)."),
       (F, "Link / repeat gain", "Unity; nothing to set.")],
      [(A, "txdsplvl  [tune file]", "Linear cut (999 = none). Trims the null file to 2.414 kHz after the mixer (step 4)."),
       (F, "preemphasis  [usbX] simpleusb.conf", "Set by the two-tone check (step 2): 2016/504 ratio about 3.4 (yes) or 3.5 (no, radio pre-emphasizes)."),
       (F, "x1.09375, upsampling FIR, tx_audio_level_method", "Constants / unchanged.")],
      [(A, "txmixaset or txmixbset (the output wired to the radio)", "simpleusb-tune-menu 3 or 4: until the null file reads 2.414 to 2.65 kHz (step 3); W, then 0.")],
      [(F, "Radio deviation, limiter, CTCSS", "Radio programming. CTCSS can't be switched off remotely; the meter reads the tone through it."),
       (T, "tools/test_deviation_meter.py", "Two tones, null file, 9600 file (steps 1-5).")]],
     ["HamVOIP does the local repeat on duplex=2 nodes: the node's own receive audio enters at app_rpt at unity.",
      "Out of gain range (every reading low by the same fraction at 999 / 999): accept it; the null-file reading / 2.414 is the receive ratio for quick-ref/5-RX-RATIO.txt.",
      "A mixer value near the bottom of its range moves about 1.9 dB per step, so txdsplvl does the fine trim."])
