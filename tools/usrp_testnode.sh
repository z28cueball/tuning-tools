#!/bin/bash
# usrp_testnode.sh - adds or removes the receive-calibration test node 1990 on this HamVOIP Pi (run as root).
# Node 1990 and UDP ports 34090/32090 are invented for this test (check that no rpt.conf on the Pi already uses them).
# add:    writes tools/usrp_testnode.rpt to /etc/asterisk/custom/rpt.conf (rpt.conf includes that file at its
#         end, inside [nodes]), then "rpt reload", then lists the local nodes (1990 must be listed).
# remove: deletes /etc/asterisk/custom/rpt.conf (only if it is this test node's file), then "rpt reload".
# Nothing is left running by this script. Node 1990 stays part of Asterisk until "remove".
ETC=${ETC:-/etc/asterisk}
CUSTOM=$ETC/custom/rpt.conf
SRC="$(dirname "$(readlink -f "$0")")/usrp_testnode.rpt"

check_rpt_conf() {
  local last
  last=$(awk '/^\[/{c=$0} /^#includeifexists[ \t]+custom\/rpt.conf/{print c; exit}' "$ETC/rpt.conf")
  if [ "$last" != "[nodes]" ]; then
    echo "STOP: $ETC/rpt.conf has no '#includeifexists custom/rpt.conf' line inside [nodes]. Nothing changed."
    exit 1
  fi
}

case "$1" in
  add)
    check_rpt_conf
    if [ -e "$CUSTOM" ] && ! cmp -s "$CUSTOM" "$SRC"; then
      echo "STOP: $CUSTOM already exists with other contents. Nothing changed."
      exit 1
    fi
    mkdir -p "$ETC/custom"
    cp "$SRC" "$CUSTOM"
    asterisk -rx "rpt reload"
    sleep 5
    asterisk -rx "rpt localnodes"
    ;;
  remove)
    if [ ! -e "$CUSTOM" ]; then
      echo "$CUSTOM does not exist. Nothing changed."
      exit 0
    fi
    if ! cmp -s "$CUSTOM" "$SRC"; then
      echo "STOP: $CUSTOM is not the test node file. Nothing changed."
      exit 1
    fi
    rm "$CUSTOM"
    asterisk -rx "rpt reload"
    sleep 5
    asterisk -rx "rpt localnodes"
    ;;
  *)
    echo "usage: usrp_testnode.sh add | remove   (run as root on the HamVOIP Pi)"
    exit 1
    ;;
esac
