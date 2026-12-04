#!/usr/bin/env bash
# Public Sub Scanner control — start/stop the watcher and run one-shot commands.
#
#   subscan start       start auto polling in the background (collect+test+export+push)
#   subscan stop        stop it
#   subscan status      is it running?
#   subscan help        show commands
#
#   v2sync start        backward-compatible alias for subscan start
#   v2sync stop         stop it
#   v2sync restart      stop, then start
#   v2sync status       is it running? pid, uptime, command
#   v2sync logs         last 40 log lines       (v2sync logs 100 for more)
#   v2sync tail         follow the log          (Ctrl-C leaves it running)
#   v2sync once        run the pipeline ONCE right now (alias: v2once)
#   v2sync sync        same thing; add --force to ignore per-group intervals
#   v2sync push         publish subs/ to GitHub once
#   v2sync export       rebuild subs/ only
#   v2sync stats        what is stored per group
#   v2sync activity     freshness of every channel
#   v2sync test GROUP   re-test one group
#   v2sync github       pull the repo subs + channel counts
#   v2sync watch        run the watcher in the foreground (Ctrl-C to stop)
#
# Process matching is done with fixed strings anchored at the start of the
# command line, never `pkill -f` — the invoking shell can never match them.
set -u
umask 077

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$PROJ/venv/bin/python"
[ -x "$PY" ] || PY="$PROJ/.venv/bin/python"
RUN="$PROJ/run_sync.py"
PIDFILE="$PROJ/state/watch.pid"
LOG="$PROJ/logs/watch.log"
WATCH_ARGS="$PY $RUN watch"          # anchored prefix of the watcher's cmdline
XRAY_TMP_PREFIX="$PROJ/.xray-test-"

mkdir -p "$PROJ/state" "$PROJ/logs"

# Fail loudly (and usefully) instead of dumping a ModuleNotFoundError traceback.
# Checked with PYTHONPATH stripped so a leaked PYTHONPATH can't fake a pass.
require_deps() {
  if ! env -u PYTHONPATH -u PYTHONHOME "$PY" -c "import requests, telethon, socks" 2>/dev/null; then
    echo "missing packages in the project venv ($PY)."
    echo "fix:  env -u PYTHONPATH $PY -m pip install -r $PROJ/requirements.txt"
    return 1
  fi
  return 0
}

# pid of the watcher, or empty. Prefers the pidfile, falls back to a scan.
watch_pid() {
  local pid args
  pid=$(cat "$PIDFILE" 2>/dev/null || true)
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    args=$(ps -o args= -p "$pid" 2>/dev/null || true)
    case "$args" in
      "$WATCH_ARGS"*) printf '%s' "$pid"; return 0 ;;
    esac
  fi
  while read -r pid args; do
    case "$args" in
      "$WATCH_ARGS"*) printf '%s' "$pid"; return 0 ;;
    esac
  done < <(ps -eo pid=,args= 2>/dev/null)
  return 1
}

show_status() {
  local pid
  if pid=$(watch_pid); then
    echo "watcher: RUNNING  (pid $pid)"
    ps -o pid,etime,%cpu,%mem,cmd -p "$pid" 2>/dev/null | tail -1 | sed 's/^/  /'
    echo "  log: $LOG"
    echo "  stop: v2sync stop"
    return 0
  fi
  echo "watcher: stopped"
  return 1
}

do_start() {
  local pid
  if pid=$(watch_pid); then
    echo "already running (pid $pid) — use 'v2sync restart' to bounce it"
    return 0
  fi
  [ -x "$PY" ] || { echo "missing interpreter: $PY"; return 1; }
  require_deps || return 1
  cd "$PROJ" || return 1
  rm -f "$PIDFILE"

  touch "$LOG"
  chmod 600 "$LOG"

  # setsid => own session/process group (stop takes the whole tree down);
  # nohup => survives the terminal that launched it. Log is appended so
  # earlier runs stay readable.
  echo "----- $(date '+%Y-%m-%d %H:%M:%S') v2sync start -----" >> "$LOG"
  # env/setsid/nohup exec in place, so the final cmdline stays
  # "<venv>/python run_sync.py watch ..." (that is what watch_pid() matches)
  # and PYTHONPATH/PYTHONHOME from this shell cannot leak into the watcher.
  env -u PYTHONPATH -u PYTHONHOME setsid nohup "$PY" "$RUN" watch --tick 1800 --push-interval 1800 >>"$LOG" 2>&1 &
  sleep 1.5
  pid=$(watch_pid || true)
  if [ -z "$pid" ]; then
    echo "failed to start — last log lines:"
    tail -10 "$LOG"
    return 1
  fi
  echo "$pid" > "$PIDFILE"
  echo "watcher: STARTED  (pid $pid)"
  echo "  collecting from every group, honouring per-group intervals,"
  echo "  collecting and pushing new subs to GitHub every 30 minutes."
  echo "  logs: v2sync logs      stop: v2sync stop"
}

do_stop() {
  local pid pgid mypgid args p
  if ! pid=$(watch_pid); then
    rm -f "$PIDFILE"
    echo "watcher: already stopped"
    return 0
  fi
  pgid=$(ps -o pgid= -p "$pid" 2>/dev/null | tr -d ' ')
  mypgid=$(ps -o pgid= -p $$ | tr -d ' ')

  # 1. transient children (xray processes spawned by the tester)
  pkill -TERM -P "$pid" 2>/dev/null || true
  # 2. the watcher: whole group only if that group is not ours
  if [ -n "$pgid" ] && [ "$pgid" != "$mypgid" ]; then
    kill -TERM "-$pgid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
  else
    kill -TERM "$pid" 2>/dev/null || true
  fi
  # 3. wait for it to go
  local i=0
  while [ $i -lt 10 ] && kill -0 "$pid" 2>/dev/null; do sleep 0.5; i=$((i+1)); done
  if kill -0 "$pid" 2>/dev/null; then
    pkill -KILL -P "$pid" 2>/dev/null || true
    if [ -n "$pgid" ] && [ "$pgid" != "$mypgid" ]; then
      kill -KILL "-$pgid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
    else
      kill -KILL "$pid" 2>/dev/null || true
    fi
    sleep 0.5
  fi
  # 4. sweep orphaned *test* xray only (anchored — v2rayN's own xray never matches)
  while read -r p args; do
    case "$args" in
      "$XRAY_TMP_PREFIX"*) kill -TERM "$p" 2>/dev/null || true ;;
    esac
  done < <(ps -eo pid=,args= 2>/dev/null)

  rm -f "$PIDFILE"
  if watch_pid >/dev/null 2>&1; then
    echo "watcher: STOP FAILED (still running)"
    return 1
  fi
  echo "watcher: STOPPED"
}

case "${1:-help}" in
  start)   do_start ;;
  stop)    do_stop ;;
  restart) do_stop || exit 1; sleep 1; do_start ;;
  status|st) show_status ;;
  logs|log)
    n="${2:-40}"
    [ -f "$LOG" ] && tail -n "$n" "$LOG" || echo "no log yet — start the watcher first" ;;
  tail)
    [ -f "$LOG" ] && tail -n 100 -f "$LOG" || echo "no log yet — start the watcher first" ;;
  watch)
    cd "$PROJ" && exec env -u PYTHONPATH -u PYTHONHOME "$PY" "$RUN" watch --tick 1800 --push-interval 1800 ;;
  sync|once|export|stats|activity|github|test|push|gui)
    cd "$PROJ" || exit 1
    require_deps || exit 1
    cmd="$1"
    [ "$cmd" = "once" ] && cmd="sync"     # `v2sync once` == `run_sync.py sync`
    extra=("${@:2}")
    exec env -u PYTHONPATH -u PYTHONHOME "$PY" "$RUN" "$cmd" ${extra[@]+"${extra[@]}"} ;;
  help|-h|--help)
    awk 'NR==1{next} /^#/{sub(/^# ?/,""); print; next} {exit}' "$0" ;;
  *)
    echo "unknown command: $1  (try: v2sync help)"
    exit 2 ;;
esac
