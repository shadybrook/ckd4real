#!/usr/bin/env bash
# All closed-loop campaigns in order, unattended (about 5.5 h on 4 cores). Resumes: finished flights are skipped. --push commits each set.
cd "$(dirname "$0")"
for set in shadow exam attack vertical control bias bias_control attack_lost; do
  ../.venv/bin/python campaign.py --set $set
  if [ "${1:-}" = --push ]; then
    git add ../results/closed_loop/$set && git commit -qm "gnss-denied: S1 closed loop, flights of set '$set'

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01YZTstWK3WK3txtK7fVgcjB" -- ../results/closed_loop/$set && git push -q origin s1/closed-loop
  fi
done
echo ALL SETS FINISHED
