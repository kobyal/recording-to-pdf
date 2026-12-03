// Record one app's audio (default Zoom, us.zoom.xos) to raw PCM with ScreenCaptureKit: the Mac recorder's Zoom track.
//   swift zoom_audio.swift <out.f32> [bundle id | all]     stops on SIGINT/SIGTERM. Needs Screen Recording permission.
import Foundation
import ScreenCaptureKit
import AVFoundation

let out = URL(fileURLWithPath: CommandLine.arguments[1])
let bundle = CommandLine.arguments.count > 2 ? CommandLine.arguments[2] : "us.zoom.xos"

// Raw mono float32 PCM at 48 kHz, appended as it arrives: the file grows every second and survives a crash.
// Convert: ffmpeg -f f32le -ar 48000 -ac 1 -i zoom.f32 zoom.m4a
// The file keeps wall-clock time from the capture start: a gap between buffers (an app that plays nothing may get
// no buffers) is written as zeros when the next buffer arrives, so the track lines up with the mic and the frames.
// A gap still open (nothing since) is simply not written yet: zoom_record.sh watch counts missing bytes as silence.
final class Rec: NSObject, SCStreamOutput {
  let fh: FileHandle; var n = 0; var last = Date(); var next: Double = -1; var padded = 0
  init(_ url: URL) throws { FileManager.default.createFile(atPath: url.path, contents: nil); fh = try FileHandle(forWritingTo: url) }
  func stream(_ s: SCStream, didOutputSampleBuffer b: CMSampleBuffer, of t: SCStreamOutputType) {
    guard t == .audio, b.isValid else { return }
    let pts = CMSampleBufferGetPresentationTimeStamp(b).seconds
    if next < 0 { next = startHost }                                  // capture start (host clock), set below
    if pts.isFinite && next > 0 {
      let gap = Int(((pts - next) * 48000).rounded())
      if gap > 480 && gap < 48000 * 3600 * 6 {                        // > 10 ms, < 6 h: pad with silence
        let z = [Float](repeating: 0, count: gap); z.withUnsafeBytes { fh.write(Data($0)) }; n += gap; padded += gap }
    }
    try? b.withAudioBufferList { abl, _ in
      let bufs = Array(abl); guard let b0 = bufs.first, let p0 = b0.mData else { return }
      let frames = Int(b0.mDataByteSize) / 4; let ch0 = p0.assumingMemoryBound(to: Float.self)
      var mono = [Float](repeating: 0, count: frames)
      if bufs.count > 1, let p1 = bufs[1].mData { let ch1 = p1.assumingMemoryBound(to: Float.self)
        for i in 0..<frames { mono[i] = (ch0[i] + ch1[i]) / 2 } } else { for i in 0..<frames { mono[i] = ch0[i] } }
      mono.withUnsafeBytes { fh.write(Data($0)) }; n += frames
      if pts.isFinite { next = pts + Double(frames) / 48000 }
    }
    if Date().timeIntervalSince(last) > 60 { last = Date(); FileHandle.standardError.write("\(last) \(n / 48000) s (\(padded / 48000) s padded)\n".data(using: .utf8)!) }
  }
}

var startHost: Double = 0
let rec = try Rec(out); var current: SCStream?
func log(_ m: String) { FileHandle.standardError.write("\(Date()) \(m)\n".data(using: .utf8)!) }
// With the display asleep ScreenCaptureKit lists no displays and nothing can be captured (2.12.2026, screen locked at
// night): wake it (caffeinate -u) and try again, for up to 20 min. If macOS stops the stream (display sleep, screen
// lock, Zoom restarting), start a new one the same way; the gap is padded with silence when audio comes back.
func wake() { let p = Process(); p.executableURL = URL(fileURLWithPath: "/usr/bin/caffeinate"); p.arguments = ["-u", "-t", "2"]; try? p.run() }
final class Watch: NSObject, SCStreamDelegate {
  func stream(_ s: SCStream, didStopWithError e: Error) { log("stream stopped: \(e) - restarting"); current = nil; Task { await begin() } }
}
let watcher = Watch()
func begin() async {
  var why = ""
  for attempt in 1...600 {
    do {
      let c = try await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: false)
      if let d = c.displays.first {
        var f: SCContentFilter?
        if bundle == "all" { f = SCContentFilter(display: d, excludingApplications: [], exceptingWindows: []) }  // everything the Mac plays
        else if let app = c.applications.first(where: { $0.bundleIdentifier == bundle }) {
          f = SCContentFilter(display: d, including: [app], exceptingWindows: []) }
        if let f = f {
          let cfg = SCStreamConfiguration(); cfg.capturesAudio = true; cfg.sampleRate = 48000; cfg.channelCount = 2
          cfg.width = 2; cfg.height = 2; cfg.minimumFrameInterval = CMTime(value: 1, timescale: 1)
          let s = SCStream(filter: f, configuration: cfg, delegate: watcher)
          try s.addStreamOutput(rec, type: .audio, sampleHandlerQueue: DispatchQueue(label: "a"))
          if startHost == 0 { startHost = CMClockGetTime(CMClockGetHostTimeClock()).seconds }
          try await s.startCapture(); current = s
          log("capturing \(bundle) -> \(out.path) at \(Date().timeIntervalSince1970)\(attempt > 1 ? " (attempt \(attempt): \(why))" : "")")
          return
        }
        why = "app \(bundle) not found"
        if attempt >= 15 { log(why); exit(1) }                       // no Zoom app after 30 s: give up
      } else { why = "no display (asleep?) - waking it" }
    } catch { why = "\(error)" }
    if attempt == 1 || attempt % 30 == 0 { log("not capturing yet: \(why)") }
    wake(); try? await Task.sleep(nanoseconds: 2_000_000_000)
  }
  log("gave up: \(why)"); exit(1)
}
Task { await begin() }
func finish() {
  Task { try? await current?.stopCapture(); try? rec.fh.close(); exit(0) }
}
signal(SIGINT, SIG_IGN); signal(SIGTERM, SIG_IGN)
let s1 = DispatchSource.makeSignalSource(signal: SIGINT); s1.setEventHandler(handler: finish); s1.resume()
let s2 = DispatchSource.makeSignalSource(signal: SIGTERM); s2.setEventHandler(handler: finish); s2.resume()
dispatchMain()
