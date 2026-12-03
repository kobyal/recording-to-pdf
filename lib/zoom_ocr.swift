// Print the text macOS Vision reads in an image, one line per text box (used by zoom_record.sh check
// to see whether Zoom shows "Join audio" / "Connecting to audio": then Zoom plays nothing and only the mic is recorded).
import Foundation
import Vision
import AppKit

guard CommandLine.arguments.count > 1, let img = NSImage(contentsOfFile: CommandLine.arguments[1]),
      let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { exit(1) }
let req = VNRecognizeTextRequest()
req.recognitionLevel = .fast
req.recognitionLanguages = ["en-US", "he-IL"]
try? VNImageRequestHandler(cgImage: cg).perform([req])
for o in req.results ?? [] { if let t = o.topCandidates(1).first?.string { print(t) } }
