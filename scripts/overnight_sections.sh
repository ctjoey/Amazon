#!/bin/bash
# Runs the section search quietly once an hour until 7:00 AM Eastern (owner's quiet hours are
# 11 PM - 7 AM: keep searching, but no messages). Started by the 10:14 PM scheduled run with
#   setsid nohup scripts/overnight_sections.sh >/dev/null 2>&1 &
# Each batch is committed and pushed, so the 7:14 AM run can summarize the night.
cd "$(dirname "$0")/.." || exit 1
LOG=results_pending/overnight.log
END=$(TZ=America/New_York date -d 'tomorrow 07:00' +%s)
[ "$(TZ=America/New_York date +%H)" -lt 7 ] && END=$(TZ=America/New_York date -d 'today 07:00' +%s)
echo "$(date -u) overnight search started; stops at $(date -u -d @"$END")" >> "$LOG"
while true; do
  sleep 3600
  [ "$(date +%s)" -ge "$END" ] && break
  git pull -q origin main
  python -m sourcing sections --run 4 2>&1 | grep -v "checked [0-9]*/\|Keepa: looked up" >> "$LOG"
  git add results_pending
  git commit -qm "Section search: overnight batch

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_015bXqR26cGPHMB3kBVutJGy" && git push -q origin main
  python -m sourcing sections --list | tail -1 | grep -q '^0 of' && break
done
echo "$(date -u) overnight search finished" >> "$LOG"
git add results_pending && git commit -qm "Section search: overnight log

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_015bXqR26cGPHMB3kBVutJGy" && git push -q origin main
