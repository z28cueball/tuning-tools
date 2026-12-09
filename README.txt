README - analog audio-level calibration kit (tools, tones and step files)

What is in it
  QUICK-REFERENCE.txt   one short line per step for all four chains
  MMDVM-TX-steps.txt    steps for the MMDVM analog FM nodes, transmit side
  MMDVM-RX-steps.txt    steps for the MMDVM analog FM nodes, receive side
  USB-TX-steps.txt      steps for the simpleusb (HamVOIP) analog FM nodes, transmit side
  USB-RX-steps.txt      steps for the simpleusb (HamVOIP) analog FM nodes, receive side
  mmdvm-tx-tables.pdf   table 1 = ExtAudioBoost from the FMTXLevel result, table 2 = starting TXAudioGain
  diagrams/             eight audio-chain block diagrams (PDF): mmdvm-tx-chain, mmdvm-rx-chain, usb-tx-chain,
                        usb-rx-chain, each as a simple overview and a -detailed version
  tools/                hamvoip_step_tones.sh, make_step_tones.py, make_ref_tone.py, two_tone_calc.py,
                        two_tone_read.py, usrp_level_stepper.py, usrp_pcap_level.py
  tones/                reference tones and two-tone files (1004 Hz, 5795 / 9271 / 9600 peak), plus
                        tones/steps-wide/ and tones/steps-narrow/ (stepped tones for hamvoip_step_tones.sh)

Get it onto a Pi, and update it later
  First time:   git clone https://github.com/z28cueball/tuning-tools.git        (public repository)
  Later:        cd <clone folder>           (<clone folder> = the folder git clone created)
                git pull
  The tools find the tones relative to their own location, so the clone can be anywhere and the tools can be run from any folder.
  Asterisk needs the full path of a tone file (without .sln), for example <clone folder>/tones/ref-wide-1004Hz-5795.
  Asterisk must be able to read the clone folder; which user Asterisk runs as on HamVOIP 2022 is unverified.

Secrets
  Nothing in this repository is a password, key, token or node configuration. Do not add config files, grab archives,
  passwords or tokens to it (this repository is public).

Background processes
  None of the tools leaves anything running after it finishes (Python may leave __pycache__ folders, which .gitignore excludes from git). hamvoip_step_tones.sh does not drop or relink links; it prints those commands.
