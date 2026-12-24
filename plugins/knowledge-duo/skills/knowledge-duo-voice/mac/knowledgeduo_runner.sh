#!/usr/bin/env bash
# knowledgeduo_runner.sh - lets Claude run the VOICE step for KnowledgeDuo on this Mac without you typing it.
# Start it once in Terminal and leave it open:
#     cd ~/knowledge-duo/_scripts/voice && bash knowledgeduo_runner.sh
# It is self-contained: it needs nothing outside this folder.
# Runs ONLY the two whitelisted steps below, with the Gemini keys already in your shell:
# GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_API_KEY_3, GEMINI_API_KEY_4 (any that are set, in that order).
# Keys never leave this Mac and are never written to a job or a log. Stop it any time with Ctrl+C.
#   job file content (one line), dropped in jobs/<name>.job:
#     voice    episodes/<ep> [--force]                 one request for the whole script (lines.json has engine: block)
#     voice    episodes/<ep> [line ids...] [--force]   line-by-line fallback
#     audition episodes/<ep> <line id>
# Drawing and mixing the video happen on Claude's side, so there is no render job here.
cd "$(dirname "$0")"; mkdir -p jobs/done episodes
export PYTHONUNBUFFERED=1
KEYVARS=(GEMINI_API_KEY GEMINI_API_KEY_2 GEMINI_API_KEY_3 GEMINI_API_KEY_4)
NK=0; for V in "${KEYVARS[@]}"; do [ -n "${!V:-}" ] && NK=$((NK+1)); done
echo "knowledgeduo_runner: $NK Gemini key(s) found in this Terminal"
[ "$NK" = 0 ] && echo "WARNING: no GEMINI_API_KEY set (voice jobs will fail). Run: source ~/.zshrc"
echo "knowledgeduo_runner: watching $(pwd)/jobs  (Ctrl+C to stop)"
# how many requested lines are still missing (ids given: not made since START; no ids: not present)
todo() { python3 - "$@" <<'PY'
import json,os,sys
ep,start=sys.argv[1],float(sys.argv[2]); ids=sys.argv[3:]
d=json.load(open(os.path.join(ep,"lines.json"),encoding="utf-8"))
want=ids or [l["id"] for l in d["lines"]]
def ok(i):
    p=os.path.join(ep,"voice",i+".wav")
    return os.path.exists(p) and (not ids or os.path.getmtime(p)>=start)
print(sum(1 for i in want if not ok(i)))
PY
}
while true; do
  for J in jobs/*.job; do
    [ -e "$J" ] || continue
    N=$(basename "$J" .job); LOG="jobs/$N.log"; rm -f "jobs/$N.ok" "jobs/$N.fail"
    read -r CMD EP A3 REST < "$J" || true
    echo "[$(date '+%H:%M:%S')] job $N: $CMD $EP $A3 $REST"
    OK=1; : > "$LOG"
    if ! [[ "$EP" =~ ^episodes/[A-Za-z0-9_]+$ ]] || [ ! -f "$EP/lines.json" ]; then echo "bad episode path: $EP" > "$LOG"; OK=0
    else case "$CMD" in
      voice)
        ENGINE=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]+'/lines.json',encoding='utf-8')).get('engine',''))" "$EP" 2>/dev/null)
        if [ "$ENGINE" = block ]; then
          # one request for the whole script; done when voice_block/full.wav exists (and is new, with --force)
          FULL="$EP/voice_block/full.wav"; FORCEARG=""; [[ " $A3 $REST " == *" --force "* ]] && FORCEARG="--force"
          START=$(date +%s); K=0
          fresh() { [ -f "$FULL" ] || return 1; [ -z "$FORCEARG" ] && return 0; M=$(stat -f %m "$FULL" 2>/dev/null || stat -c %Y "$FULL"); [ "$M" -ge "$START" ]; }
          for V in "${KEYVARS[@]}"; do
            [ -n "${!V:-}" ] || continue; K=$((K+1))
            fresh && break
            echo "--- key $K ---" >> "$LOG"
            GEMINI_API_KEY="${!V}" python3 gemini_block.py --episode "$EP" $FORCEARG >> "$LOG" 2>&1 || true
          done
          if fresh; then echo "block voice ready: $FULL" >> "$LOG"; else echo "block voice NOT made" >> "$LOG"; OK=0; fi
        else
        ARGS=(); IDS=(); for X in $A3 $REST; do [[ "$X" =~ ^([A-Za-z0-9]+|--force)$ ]] && ARGS+=("$X"); [[ "$X" =~ ^[A-Za-z0-9]+$ ]] && IDS+=("$X"); done
        START=$(date +%s); K=0
        for V in "${KEYVARS[@]}"; do
          [ -n "${!V:-}" ] || continue; K=$((K+1))
          [ "$(todo "$EP" "$START" "${IDS[@]}")" = "0" ] && break
          echo "--- key $K ---" >> "$LOG"
          GEMINI_API_KEY="${!V}" PU_MAX_429=3 python3 knowledgeduo_voice.py --episode "$EP" "${ARGS[@]}" >> "$LOG" 2>&1 || true
        done
        LEFT=$(todo "$EP" "$START" "${IDS[@]}"); echo "lines still missing: $LEFT" >> "$LOG"
        [ "$LEFT" = "0" ] || OK=0
        fi ;;
      audition)
        if ! [[ "$A3" =~ ^[A-Za-z0-9]+$ ]]; then echo "bad line id: $A3" > "$LOG"; OK=0
        else DONE=0
          for V in "${KEYVARS[@]}"; do
            [ -n "${!V:-}" ] || continue
            if GEMINI_API_KEY="${!V}" PU_MAX_429=3 python3 knowledgeduo_voice.py --episode "$EP" --audition "$A3" >> "$LOG" 2>&1; then DONE=1; break; fi
          done
          [ $DONE = 1 ] || OK=0; fi ;;
      *) echo "unknown command: $CMD" > "$LOG"; OK=0 ;;
    esac; fi
    grep -v -i "api_key\|key=" "$LOG" > "$LOG.tmp" 2>/dev/null; mv "$LOG.tmp" "$LOG"
    mv "$J" jobs/done/; [ $OK = 1 ] && touch "jobs/$N.ok" || touch "jobs/$N.fail"
    echo "[$(date '+%H:%M:%S')] job $N: $([ $OK = 1 ] && echo done || echo FAILED - see $LOG)"
  done
  sleep 5
done
