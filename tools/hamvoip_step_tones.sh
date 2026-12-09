#!/bin/bash
# hamvoip_step_tones.sh - plays the stepped 1004 Hz tone files into one HamVOIP node, one after another,
# and prints for each step the TXAudioGain that would make the single null tone (5795 wide / 9271 narrow) null.
#
# Run it on the HamVOIP Pi that owns NODE. It starts no background process; after the last tone (or Ctrl-C)
# nothing is left running (a tone already queued in Asterisk may finish playing).
# It does NOT drop or relink anything. For duplex=0 nodes (METHOD=playback) it only PRINTS the drop and
# relink commands for you to run yourself.
#
# Formula (direction checked): deviation is proportional to INI_GAIN x tone peak.
#   At the step whose peak is STEP_AMP the carrier nulls, so INI_GAIN x STEP_AMP gives the null deviation.
#   The single null file (NULL_AMP peak) must give that same deviation, so NEW_GAIN x NULL_AMP = INI_GAIN x STEP_AMP:
#   NEW_GAIN = INI_GAIN x STEP_AMP / NULL_AMP.
#   Null at a step ABOVE the null amplitude means the node is too low, so the gain goes UP (and the reverse).
#   Example: INI_GAIN 0.538, null seen at 6887 (+1.50 dB) -> NEW_GAIN = 0.538 x 6887 / 5795 = 0.639.
# Make the files first with tools/make_step_tones.py (already made in tones/steps-wide and tones/steps-narrow).
#
# Paths: the step files are found relative to this script (tones/steps-wide or tones/steps-narrow next to tools/),
# so the script works from a git clone wherever it is put, run from any folder. To use another folder, set DIR.
# Asterisk is given the full absolute path of each file (without .sln). Asterisk must be able to read the clone
# folder and everything above it; which user Asterisk runs as on HamVOIP 2022 is unverified, so if Asterisk
# reports that it cannot open the file, check the read and execute permissions on the clone folder.

TARGET="${TARGET:-wide}"                                  # wide (or unknown) = 4.0 kHz target; narrow = 2.5 kHz target (446.325)
NODE="${NODE:-597862}"                                  # HamVOIP node that transmits (444.0 = 597862, 145.13 = 597860, 446.325 = 403983, 147.42 = 403984)
METHOD="${METHOD:-localplay}"                             # localplay for duplex=1 nodes (444.0, 145.13); playback for duplex=0 nodes (446.325, 147.42)
DIR="${DIR:-}"                                         # folder with the step files; empty = tones/steps-$TARGET next to this script's tools folder
NULL_AMP="${NULL_AMP:-}"                                    # peak of the single null tone; empty = 5795 for wide, 9271 for narrow
INI_GAIN="${INI_GAIN:-0.538}"                               # TXAudioGain currently in MMDVM.ini [FM Network] (invented example value)
PRE_GAIN="${PRE_GAIN:-4.948}"                               # MMDVMHost pre-emphasis gain at 1004 Hz; use 1 if PreEmphasis=0
PAUSE="${PAUSE:-3}"                                      # seconds of silence between tones
FIRST="${FIRST:-1}"                                      # first step number to play
LAST="${LAST:-99}"                                      # last step number to play

# find this script's folder as an absolute path (cd + pwd, works without readlink)
SCRIPT_DIR=$(cd "$(dirname "$0")" && pwd)

# fill in DIR and NULL_AMP from TARGET when they were left empty (an environment variable or an edit above wins)
if [ -z "$DIR" ]; then
  DIR="$SCRIPT_DIR/../tones/steps-$TARGET"
fi
if [ -z "$NULL_AMP" ]; then
  if [ "$TARGET" = narrow ]; then NULL_AMP=9271; else NULL_AMP=5795; fi
fi

# make DIR absolute (also resolves the ../ above); stop if the folder does not exist
if ! DIR=$(cd "$DIR" 2>/dev/null && pwd); then
  echo "step folder not found (DIR / TARGET): check DIR, or that tones/steps-$TARGET exists next to tools/"
  exit 1
fi

# stop with a message if there are no step files in DIR
if ! ls "$DIR"/step-*.sln > /dev/null 2>&1; then
  echo "no step-*.sln files in $DIR"
  exit 1
fi
echo "step files: $DIR   null amplitude: $NULL_AMP"

# for duplex=0 nodes, print the commands you must run yourself before and after (this script never runs them)
if [ "$METHOD" = playback ]; then
  echo "METHOD=playback: this script does NOT drop or relink. Run these yourself first and after:"
  case $NODE in
    403983) echo "  before: asterisk -rx \"rpt fun 403983 *76\""
            echo "  after:  asterisk -rx \"rpt fun 403983 *73597860\" and asterisk -rx \"rpt fun 403983 *73597862\"";;
    403984) echo "  before (on the 6m RX Pi): asterisk -rx \"rpt fun 403984 *76\""
            echo "  after (on the hub, node 403980): asterisk -rx \"rpt fun 403980 *73403984\"";;
    *)      echo "  drop the node's links before, relink them after (see MMDVM-TX-steps.txt)";;
  esac
fi

# play each step file in name order (names are zero-padded, so name order = amplitude order)
for F in "$DIR"/step-*.sln; do
  # the file name is step-<kind>_<number>_<dB>_<peak>.sln, so split it at the underscores
  IFS=_ read -r _ NUM _ PEAK <<< "$(basename "$F" .sln)"
  [ $((10#$NUM)) -lt $FIRST ] && continue
  [ $((10#$NUM)) -gt $LAST ] && break

  # length of the file in whole seconds: 16-bit samples at 8000 per second = 16000 bytes per second
  SECS=$(( ($(wc -c < "$F") + 15999) / 16000 ))

  # print step number, peak, dB from the null amplitude, equivalent TXAudioGain, and a 12-bit wrap check
  awk -v n="$NUM" -v p="$PEAK" -v na="$NULL_AMP" -v g="$INI_GAIN" -v pre="$PRE_GAIN" 'BEGIN{
    w = (p*g*pre/65536 >= 1) ? "  <-- WRAPS in MMDVMHost" : "";
    printf "step %s  peak %d  %+.2f dB  equivalent TXAudioGain %.3f%s\n", n, p, 20*log(p/na)/log(10), g*p/na, w }'

  # play it (path without .sln); the transmitter is keyed for SECS seconds
  asterisk -rx "rpt $METHOD $NODE ${F%.sln}"

  # wait for the tone to end, then the pause
  sleep $((SECS + PAUSE))
done
