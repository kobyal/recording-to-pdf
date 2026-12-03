#!/bin/zsh
# record a live Zoom meeting in one command (macOS): new folder, two audio tracks, window frames, silent-Zoom alarm.
#   zoom_record.sh start [--lang he] [--root ~/Documents/r2r-work] [--no-mic] [--obs [--force]]   # once you are in the meeting
#   zoom_record.sh check [rec_dir]     # health check; default: the latest recording
#   zoom_record.sh watch [rec_dir]     # the silent-Zoom alarm loop (start runs it in the background)
#   zoom_record.sh stop  [rec_dir]     # stop the recorders, write zoom.wav / mic.wav / audio.wav (runs by itself at meeting end)
# Two tracks, no OBS (default since 2.12.2026, when an OBS recording held only the user's mic): lib/zoom_audio.swift
# records the Zoom app's own audio, i.e. the others, to zoom.f32; ffmpeg records the mic, i.e. you, to mic.aac.
# Kept apart, so your own voice can never make a dead Zoom track look healthy.
# watch measures the last 60 s of the Zoom track every 30 s while the meeting runs. Silent for a minute (or "Join audio")
# -> macOS notification + one email to R2R_ALERT_TO (set it in ~/.config/r2r/alert.env), again after 10 min of silence.
# --no-mic: on speakers the mic also hears Zoom, so other people come out twice; use it then (your own voice is lost).
# --obs: also run OBS (R2R profile: Zoom audio + mic + Zoom video in one mp4) next to the two tracks. It replaces
#   OBS's R2R profile and scene, and refuses while OBS is running (it may be recording) unless --force.
# --app <bundle id>: record that app instead of Zoom, with no meeting check and no window frames (tests).
# Needs Screen Recording (+ Microphone) permission for the shell running this.
H=${0:A:h}; PY=${H:h}/.venv/bin/python; O=~/Library/Application\ Support/obs-studio
cmd=${1:-start}; shift; lang=""; root=~/Documents/r2r-work; mic=true; force=0; obs=0; app=""
while (( $# )); do case $1 in --lang) lang=$2; shift 2;; --root) root=$2; shift 2;; --no-mic) mic=false; shift;;
  --force) force=1; shift;; --obs) obs=1; shift;; --app) app=$2; shift 2;; *) R=$1; shift;; esac; done
[[ -r ~/.config/r2r/alert.env ]] && source ~/.config/r2r/alert.env   # private: R2R_ALERT_TO=a@x,b@y (never in this repo)
SILENT_DB=${R2R_SILENT_DB:--50}     # Zoom track peak below this for a whole window = nobody heard
EVERY=${R2R_WATCH_SECS:-30}        # watch cadence; each check looks at the last WINDOW seconds
WINDOW=${R2R_WINDOW_SECS:-60}

obs_config() {  # OBS overwrites its config on exit, so only call this with OBS closed
  local uuid=$(swift -e 'import ApplicationServices; print(CFUUIDCreateString(nil, CGDisplayCreateUUIDFromDisplayID(CGMainDisplayID())!.takeRetainedValue())!)' 2>/dev/null)
  mkdir -p "$O/basic/profiles/R2R" "$O/basic/scenes"
  for f in global.ini user.ini; do [[ -s "$O/$f" ]] || print "[General]\nFirstRun=true\nLastVersion=537001986\nEnableAutoUpdates=false" > "$O/$f"
    grep -q '^\[Basic\]' "$O/$f" || print "\n[Basic]\nProfile=R2R\nProfileDir=R2R\nSceneCollection=R2R\nSceneCollectionFile=R2R\nConfigOnNewProfile=false" >> "$O/$f"; done
  cat > "$O/basic/profiles/R2R/basic.ini" <<EOF
[General]
Name=R2R

[Output]
Mode=Simple

[SimpleOutput]
FilePath=$R
RecFormat2=fragmented_mp4
RecQuality=Small
RecEncoder=apple_h264
RecAudioEncoder=aac
ABitrate=160
FileNameWithoutSpace=true

[Video]
BaseCX=1920
BaseCY=1080
OutputCX=1920
OutputCY=1080
FPSType=1
FPSInt=5

[Audio]
SampleRate=48000
ChannelSetup=Stereo
EOF
  # Zoom app audio (others) + default mic (you: Zoom's output never contains your own voice) + Zoom app video, fitted to 1080p
  cat > "$O/basic/scenes/R2R.json" <<EOF
{"name": "R2R", "current_scene": "Zoom", "current_program_scene": "Zoom", "scene_order": [{"name": "Zoom"}],
 "sources": [
  {"id": "scene", "versioned_id": "scene", "name": "Zoom", "uuid": "11111111-1111-4111-8111-111111111111",
   "settings": {"id_counter": 3, "items": [
     {"name": "Zoom video", "source_uuid": "44444444-4444-4444-8444-444444444444", "visible": true, "id": 3,
      "bounds_type": 2, "bounds": {"x": 1920.0, "y": 1080.0}, "bounds_align": 0, "pos": {"x": 0.0, "y": 0.0}},
     {"name": "Zoom audio", "source_uuid": "22222222-2222-4222-8222-222222222222", "visible": true, "id": 1},
     {"name": "Mic", "source_uuid": "33333333-3333-4333-8333-333333333333", "visible": true, "id": 2}]}},
  {"id": "screen_capture", "versioned_id": "screen_capture", "name": "Zoom video", "uuid": "44444444-4444-4444-8444-444444444444",
   "settings": {"type": 2, "application": "us.zoom.xos", "display_uuid": "$uuid", "show_cursor": false, "hide_obs": true}},
  {"id": "sck_audio_capture", "versioned_id": "sck_audio_capture", "name": "Zoom audio", "uuid": "22222222-2222-4222-8222-222222222222",
   "settings": {"type": 1, "application": "us.zoom.xos"}},
  {"id": "coreaudio_input_capture", "versioned_id": "coreaudio_input_capture", "name": "Mic", "uuid": "33333333-3333-4333-8333-333333333333", "muted": $( [[ $mic == true ]] && echo false || echo true ),
   "settings": {"device_id": "default"}}]}
EOF
}

epoch() { perl -MTime::HiRes=time -e 'printf "%.3f", time' }

tracks_start() {  # Zoom app audio via ScreenCaptureKit + default mic via ffmpeg, each in its own growing file
  local bin=${H:h}/.build/zoom_audio
  if [[ ! -x $bin || $H/zoom_audio.swift -nt $bin ]]; then mkdir -p ${bin:h}; swiftc -O $H/zoom_audio.swift -o $bin || return 1; fi
  : > $R/pids
  print "zoom $(epoch)" > $R/tracks.txt
  nohup $bin $R/zoom.f32 ${app:-us.zoom.xos} > $R/audio_zoom.log 2>&1 &; print $! >> $R/pids
  # a sleeping display stops ScreenCaptureKit (2.12: no Zoom track with the screen locked at night): keep it awake
  # for as long as the Zoom recorder runs (the screen may stay locked; that is fine)
  caffeinate -u -t 5 &; nohup caffeinate -d -i -w $(tail -1 $R/pids) > /dev/null 2>&1 &
  if [[ $mic == true ]]; then  # ADTS, not mp4: readable while it grows. Wall-clock stamps + async resampling fill any
    print "mic $(epoch)" >> $R/tracks.txt   # dropped input with silence, so mic.aac keeps time with zoom.f32
    nohup ffmpeg -hide_banner -loglevel error -use_wallclock_as_timestamps 1 -f avfoundation -i ":default" \
      -af aresample=async=1:first_pts=0 -ac 1 -ar 48000 -c:a aac -b:a 96k -f adts $R/mic.aac > $R/mic.log 2>&1 &
    print $! >> $R/pids; fi
}

stop() {  # end the recorders (kill -9 if one hangs: raw PCM loses nothing), OBS if it ran, then write the wavs
  [[ -s $R/pids ]] || { print "no recorders listed in $R/pids"; return 1 }
  local p=$(cat $R/pids); kill -INT ${=p} 2>/dev/null; sleep 2; kill -9 ${=p} 2>/dev/null; rm -f $R/pids
  [[ -s $R/wincap.pid ]] && (( $(cat $R/wincap.pid) != PPID )) && kill $(cat $R/wincap.pid) 2>/dev/null
  [[ -s $R/watch.pid ]] && (( $(cat $R/watch.pid) != PPID && $(cat $R/watch.pid) != $$ )) && kill $(cat $R/watch.pid) 2>/dev/null
  if [[ -e $R/obs ]] && pgrep -q -x OBS; then   # --obs only: OBS asks "quit while recording?", so TERM after 10 s
    osascript -e 'quit app "OBS"' 2>/dev/null &; for i in {1..10}; do pgrep -q -x OBS || break; sleep 1; done; pkill -TERM -x OBS; fi
  [[ -s $R/zoom.f32 ]] || { print "stopped $(date +%T); no Zoom audio"; return 1 }
  ffmpeg -v error -f f32le -ar 48000 -ac 1 -i $R/zoom.f32 -ar 16000 -ac 1 -y $R/zoom.wav
  if [[ -s $R/mic.aac ]]; then
    ffmpeg -v error -i $R/mic.aac -ar 16000 -ac 1 -y $R/mic.wav
    # audio.wav for r2r asr: both tracks, the later one delayed by its start offset
    local tz=$(awk '/^zoom/{print $2}' $R/tracks.txt) tm=$(awk '/^mic/{print $2}' $R/tracks.txt)
    local d=$(( ${tm:-0} - ${tz:-0} )) ms; ms=$(printf %.0f $(( 1000 * (d < 0 ? -d : d) )))
    local fz="[0]anull[a]" fm="[1]anull[b]"; (( d > 0 )) && fm="[1]adelay=${ms}:all=1[b]"; (( d < 0 )) && fz="[0]adelay=${ms}:all=1[a]"
    ffmpeg -v error -i $R/zoom.wav -i $R/mic.wav -filter_complex "$fz;$fm;[a][b]amix=inputs=2:duration=longest:normalize=0" -ar 16000 -ac 1 -y $R/audio.wav
  else cp $R/zoom.wav $R/audio.wav; fi
  local peak=$(ffmpeg -i $R/zoom.wav -af volumedetect -f null - 2>&1 | awk '/max_volume/{print $5}')
  print "stopped $(date +%T); Zoom audio $(( $(stat -f %z $R/zoom.f32) / 192000 )) s (peak ${peak:-?} dB) -> zoom.wav$( [[ -s $R/mic.wav ]] && echo ', mic.wav') + audio.wav"
  [[ -s $R/alerts.log ]] && print "silent-Zoom alerts during the meeting:" && sed 's/^/  /' $R/alerts.log
}

ocr_frame() {  # text Vision reads in the newest window frame
  local ocr=${H:h}/.build/zoom_ocr last=$(ls -t $R/win 2>/dev/null | head -1)
  if [[ ! -x $ocr || $H/zoom_ocr.swift -nt $ocr ]]; then mkdir -p ${ocr:h}; swiftc -O $H/zoom_ocr.swift -o $ocr 2>/dev/null; fi
  [[ -x $ocr && -n $last ]] && $ocr $R/win/$last 2>/dev/null
}

alert() {  # $1 short title, $2 text: notification now + one mail to R2R_ALERT_TO (comma-separated)
  set -- "${R2R_ALERT_TAG}$1" "$2"   # R2R_ALERT_TAG="TEST " marks test alerts
  print "$(date '+%F %T') $1: $2" >> $R/alerts.log
  [[ ${R2R_ALERT_NOTIFY:-1} == 1 ]] && osascript -e 'on run argv' -e 'display notification (item 2 of argv) with title (item 1 of argv) sound name "Basso"' -e 'end run' "$1" "$2" 2>/dev/null
  [[ -n $R2R_ALERT_TO && ${R2R_ALERT_MAIL:-1} == 1 ]] || return 0
  mkdir -p $R/scratch
  python3 - $R/scratch/alert.eml "$1" "$2" "$R" "$R2R_ALERT_TO" "${R2R_ALERT_FROM:-me}" <<'EOF'
import sys, time
from email.message import EmailMessage
path, title, text, rec, to, frm = sys.argv[1:7]
m = EmailMessage()
m["To"] = to; m["Subject"] = f"R2R {time.strftime('%H:%M')}: {title}"
if frm != "me": m["From"] = frm
m.set_content(f"{text}\n\nRecording folder: {rec}\n\nWhat to do now, in the Zoom meeting window:\n"
              "- \"Join audio\" button bottom-left -> Join with Computer Audio.\n"
              "- Audio menu (^ next to the mic) -> Speaker: pick the device you hear on, and turn OFF \"Personalized audio\" if it is on.\n"
              "- Check the meeting volume is not at zero.\n"
              "Health check: zoom_record.sh check\n")
open(path, "wb").write(bytes(m))
EOF
  ( cd $R/scratch && gws gmail users messages send --params '{"userId":"me"}' --upload alert.eml --upload-content-type message/rfc822 ) \
    >> $R/watch.log 2>&1 && print "$(date +%T) alert mailed to $R2R_ALERT_TO" >> $R/watch.log || print "$(date +%T) alert mail FAILED" >> $R/watch.log
}

watch() {  # every $EVERY s while the Zoom recorder runs: did the Zoom track (the others) carry any sound in the last $WINDOW s?
  print $$ > $R/watch.pid
  local quiet=0 last=0 size lv peak secs grew micdb seen why extra ms
  sleep $(( WINDOW - EVERY ))
  while sleep $EVERY; [[ -s $R/pids ]] && kill -0 $(head -1 $R/pids) 2>/dev/null; do
    # meeting over (the stop is a few seconds away): no alarm for the silence after it
    [[ -n $R2R_ASSUME_MEETING ]] || pgrep -q -x CptHost || pgrep -q -x aomhost || swift $H/zoom_window.swift 2>/dev/null | grep -q '^MEETING 1' || break
    size=$(stat -f %z $R/zoom.f32 2>/dev/null || echo 0); grew=$(( (size - last) / 192000 )); last=$size
    lv=($(python3 $H/zoom_level.py $R/zoom.f32 $(( size > WINDOW * 192000 ? size - WINDOW * 192000 : 0 )) $size 2>/dev/null))
    peak=${lv[1]:--inf}; secs=${lv[3]:-0}
    micdb=""; if [[ -s $R/mic.aac ]]; then   # ~12 kB per second of 96 kbit/s AAC; ffmpeg resyncs on the ADTS frames
      ms=$(stat -f %z $R/mic.aac)
      micdb=$(tail -c $(( ms < WINDOW * 12000 ? ms : WINDOW * 12000 )) $R/mic.aac | ffmpeg -f aac -i - -af volumedetect -f null - 2>&1 | awk '/max_volume/{print $5}'); fi
    seen=$(ocr_frame); why=""; extra=""
    if print -r -- $seen | grep -q -i -E 'join audio|connecting ?to audio'; then why="Zoom shows \"Join audio\": it is not connected to audio, so the others are NOT being recorded."
    elif (( grew < EVERY / 2 )); then why="the Zoom track wrote only ${grew}s of audio in the last ${EVERY}s (the Zoom recorder is stuck)."
    elif [[ $peak == -inf ]] || (( ${peak%.*} < SILENT_DB )); then why="the Zoom track (the other participants) has been silent for $(( WINDOW + quiet * EVERY )) s (peak $peak dB)."; fi
    print -r -- $seen | grep -q -i -E 'personali[sz]ed audio[^a-z]*on' && extra=" Zoom shows \"Personalized audio: on\" (on 2.12 the others went unrecorded with it on): turn it off."
    [[ -n $why && -n $micdb && $micdb != -inf ]] && (( ${micdb%.*} > -35 )) && extra+=" Your mic is picking you up (peak $micdb dB), so only your side is being recorded."
    print "$(date +%T) zoom peak ${peak} dB over the last ${secs}s, mic peak ${micdb:-none} dB${why:+ - ALARM: $why}" >> $R/watch.log
    if [[ -n $why ]]; then quiet=$((quiet+1))
      # at once, then a reminder once it has been silent 10 min
      (( quiet == 1 || quiet == 1 + 540 / EVERY )) && alert "Zoom recording: others not heard" "$why$extra"
    else
      (( quiet )) && { print "$(date '+%F %T') Zoom audio back after ${quiet} silent check(s)" >> $R/alerts.log
        [[ ${R2R_ALERT_NOTIFY:-1} == 1 ]] && osascript -e 'display notification "Zoom audio is back in the recording" with title "Zoom recording OK"' 2>/dev/null; }
      quiet=0; fi
  done
  print "$(date +%T) watch: recorder stopped, watch ends" >> $R/watch.log
}

check() {  # frames growing, recorders running, and the Zoom track (the others, never the mic) carrying speech
  local ok=1 n=$(ls $R/win 2>/dev/null | wc -l | tr -d ' ')
  local last=$(ls -t $R/win 2>/dev/null | head -1); local age=$(( $(date +%s) - $(stat -f %m $R/win/$last 2>/dev/null || echo 0) ))
  print "folder:  $R"
  if [[ -e $R/app ]]; then print "frames:  skipped (--app $(cat $R/app))"
  elif pgrep -q -f zoom_wincap.sh && (( age < 15 )); then print "frames:  OK  $n saved, last ${age}s ago"
  else local since="none yet"; (( n )) && since="last ${age}s ago"; print "frames:  FAIL  $n saved, $since, capture loop $(pgrep -q -f zoom_wincap.sh && echo running || echo stopped)"; ok=0
    tail -3 $R/wincap.log 2>/dev/null | sed 's/^/         /'; fi
  # Zoom not connected to audio plays nothing: only the mic gets recorded and a mixed speech check still passes (2.12 15:38)
  local seen=$(ocr_frame)
  if print -r -- $seen | grep -q -i -E 'join audio|connecting ?to audio'; then
    print "zoom:    FAIL  Zoom shows \"Join audio\": it isn't connected to audio, so the others are NOT recorded. Click Join audio → Computer audio."; ok=0
  elif print -r -- $seen | grep -q -i -E 'personali[sz]ed audio[^a-z]*on'; then
    print "zoom:    WARN  \"Personalized audio: on\" (2.12 15:38 recorded only the mic with it on): turn it off if others' voices aren't heard"; fi
  local w=$R/scratch/probe.wav; mkdir -p $R/scratch
  local alive=0; [[ -s $R/pids ]] && kill -0 $(head -1 $R/pids) 2>/dev/null && alive=1
  local secs=$(( $(stat -f %z $R/zoom.f32 2>/dev/null || echo 0) / 192000 ))
  if (( ! alive )); then print "rec:     FAIL  Zoom audio recorder not running"; ok=0
  elif (( secs == 0 )); then print "rec:     FAIL  recorder running but nothing written (stale recorder holding the capture?)"; ok=0; tail -2 $R/audio_zoom.log
  else print "rec:     OK  zoom.f32 (the others), ${secs}s$( [[ -s $R/mic.aac ]] && print ", mic.aac (you) $(( $(stat -f %z $R/mic.aac) / 12000 ))s")"
    ffmpeg -v quiet -f f32le -ar 48000 -ac 1 -sseof -30 -i $R/zoom.f32 -ac 1 -ar 16000 -y $w 2>/dev/null; fi
  if [[ -e $R/obs ]]; then local rec=$(ls -t $R/*.mp4(N) 2>/dev/null | head -1)
    pgrep -q -x OBS && [[ -n $rec ]] && print "obs:     OK  ${rec:t} (extra copy)" || print "obs:     WARN  --obs given but OBS isn't recording (the two tracks above still are)"; fi
  if [[ -s $R/watch.pid ]] && kill -0 $(cat $R/watch.pid) 2>/dev/null; then print "watch:   OK  silent-Zoom alarm running ($(grep -c . $R/alerts.log 2>/dev/null || echo 0) alert(s) so far; R2R_ALERT_TO=${R2R_ALERT_TO:-none})"
  else print "watch:   FAIL  silent-Zoom alarm not running: zsh $0 watch $R &"; ok=0; fi
  if (( alive && secs )); then
    local mean=$(ffmpeg -i $w -af volumedetect -f null - 2>&1 | awk '/mean_volume/{print $5}')
    local model=mlx-community/whisper-large-v3-turbo; [[ $lang == he ]] && model=mlx-community/ivrit-ai-whisper-large-v3-turbo-mlx
    local text=$($PY -c "import sys,mlx_whisper;r=mlx_whisper.transcribe(sys.argv[1],path_or_hf_repo=sys.argv[2],language=sys.argv[3] or None,condition_on_previous_text=False);print(r['text'].strip())" $w $model "$lang" 2>/dev/null | tail -1)
    local words=$(print -r -- $text | wc -w | tr -d ' ')
    if [[ -z $mean || $mean == -inf ]] || (( ${mean%.*} < -38 )) || (( words < 8 )); then
      print "others:  FAIL?  Zoom track mean ${mean:-?} dB, $words words in the last 30 s (silence, or nobody else talking?)"; ok=0
    else print "others:  OK  Zoom track mean $mean dB, $words words"; fi
    print "heard:   \"${text[1,160]}\""
  fi
  (( ok )) && print "HEALTH OK" || print "HEALTH PROBLEM"
}

if [[ $cmd == (check|stop|watch) ]]; then R=${R:-$(cat $root/CURRENT 2>/dev/null)}; [[ -d $R ]] || { print "no recording folder"; exit 1 }; $cmd; exit; fi
[[ $cmd == start ]] || { print "usage: zoom_record.sh start|check|watch|stop"; exit 2 }

if [[ -z $app ]]; then
  pgrep -q -x CptHost || pgrep -q -x aomhost || swift $H/zoom_window.swift 2>/dev/null | grep -q '^MEETING 1' || { print "No Zoom meeting running (no CptHost, no Zoom Meeting window). Join the meeting first."; exit 1 }
fi
R=$root/zoom-$(date +%Y%m%d-%H%M); [[ -n $app ]] && R=$root/test-$(date +%Y%m%d-%H%M%S); mkdir -p $R/win $R/scratch; print $R > $root/CURRENT
[[ -n $app ]] && print $app > $R/app
# a recorder left from an earlier meeting holds the capture and the new one writes nothing: clear them first
pkill -9 -f "${H:h}/.build/zoom_audio" 2>/dev/null; pkill -f "$H/zoom_wincap.sh" 2>/dev/null; pkill -f "zoom_record.sh watch" 2>/dev/null
if (( obs )); then
  open -Ra OBS 2>/dev/null || { print "--obs: OBS is not installed"; exit 1 }
  if pgrep -q -x OBS && (( ! force )); then print "OBS is already running and may be recording: quitting it would lose that file. Stop it yourself, or pass --force."; exit 1; fi
  if pgrep -q -x OBS; then osascript -e 'quit app "OBS"' 2>/dev/null; for i in {1..10}; do pgrep -q -x OBS || break; sleep 1; done; pkill -x OBS; sleep 1; fi
  rm -rf "$O/.sentinel"; obs_config; : > $R/obs
  open -a OBS --args --profile R2R --collection R2R --startrecording --minimize-to-tray
fi
tracks_start || { print "could not build lib/zoom_audio.swift"; exit 1 }
print "recording Zoom audio (the others) -> zoom.f32$( [[ $mic == true ]] && echo ', mic (you) -> mic.aac')$( (( obs )) && echo ', plus OBS')"
[[ -z $app ]] && { nohup zsh $H/zoom_wincap.sh $R/scratch $R > /dev/null 2>&1 &; print $! > $R/wincap.pid }
nohup zsh $0 watch $R > /dev/null 2>&1 &
[[ -n $R2R_ALERT_TO ]] || print "note: R2R_ALERT_TO is not set - a silent Zoom track only raises a notification, no email"
print "recording into $R; checking in 35 s..."
sleep 35; check
