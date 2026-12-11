# make_tables.py - builds mmdvm-tx-tables.pdf: ExtAudioBoost and TXAudioGain lookup tables.
# run (needs matplotlib): python3 diagrams/src/make_tables.py   -> writes mmdvm-tx-tables.pdf in the repository folder
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
W, H = 11, 8.5
fig = plt.figure(figsize=(W, H)); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
ax.text(W/2, H-0.5, "MMDVM node: TX lookup tables", fontsize=19, fontweight="bold", ha="center", va="top")
ax.text(W/2, H-0.95, "Order per node: tune FMTXLevel (MMDVMCal null) > look up ExtAudioBoost > look up starting TXAudioGain\n> trim TXAudioGain with the meter or the stepper until the 1004 Hz reference tone reads 2.414 kHz (MMDVM-TX-steps.txt steps 4-12)", fontsize=11.5, ha="center", va="top", color="0.2")
def table(y, title, header, rows, colw):
    x0 = (W - sum(colw)) / 2
    ax.text(W/2, y, title, fontsize=14, fontweight="bold", ha="center", va="bottom")
    y -= 0.15; rh = 0.42
    allrows = [header] + rows
    for r, row in enumerate(allrows):
        x = x0
        for c, cell in enumerate(row):
            ax.add_patch(plt.Rectangle((x, y - rh), colw[c], rh, facecolor="0.88" if r == 0 else "white", edgecolor="black", lw=1.2))
            ax.text(x + colw[c]/2, y - rh/2, cell, fontsize=12, ha="center", va="center", fontweight="bold" if r == 0 else "normal", family="monospace" if (r > 0 and c > 0) or (r > 0 and c == 0 and title.startswith("2")) else None)
            x += colw[c]
        y -= rh
    return y
y = table(H-1.8, "1. ExtAudioBoost (from the FMTXLevel result)", ["FMTXLevel result (%)", "Enter in MMDVM.ini [FM]"],
          [["50.0 or more", "ExtAudioBoost=2"], ["33.5 - 49.9", "ExtAudioBoost=3"], ["24.9 - 33.4", "ExtAudioBoost=4"], ["20.2 - 24.8", "ExtAudioBoost=5"], ["below 20.2", "ExtAudioBoost=5 **"]], [2.9, 3.6])
y = table(y-0.65, "2. Starting TXAudioGain (from ExtAudioBoost and target), then trim with the meter", ["ExtAudioBoost", "Wide, 4.0 kHz", "Narrow, 2.5 kHz *"],
          [["2", "TXAudioGain=0.538", "TXAudioGain=0.516"], ["3", "TXAudioGain=0.359", "TXAudioGain=0.344"], ["4", "TXAudioGain=0.269", "TXAudioGain=0.258"], ["5", "TXAudioGain=0.215", "TXAudioGain=0.206"]], [1.8, 2.9, 2.9])
ax.text(W/2, 0.95, "* Narrow 2.5 kHz is every MMDVM node now (446.325, 147.42, 444.0, 145.13).\n** Below 20.2 the board TX pot is too hot for FM; no clean setting exists. Fix is the pot, on site.\nTXAudioGain goes in MMDVM.ini [FM Network]. ExtAudioBoost=1 is never used.\nAll four boards run firmware 1a3b2ec, so no x3 adjustment applies.", fontsize=11, color="0.2", ha="center", va="top", linespacing=1.5)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
fig.savefig(os.path.join(OUT, "mmdvm-tx-tables.pdf")); fig.savefig(os.path.join(OUT, "mmdvm-tx-tables.png"), dpi=100)
