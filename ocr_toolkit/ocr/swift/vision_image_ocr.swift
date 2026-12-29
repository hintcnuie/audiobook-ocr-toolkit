// macOS Vision 本地 OCR（图片输入版）
// 用法：vision_image_ocr <图片路径> [更多图片...]
// 输出：JSON 数组，每项 {path, width_px, height_px, lines:[{text, conf, x, y, w, h}], error?}
//   x/y/w/h 为 Vision 归一化坐标（0~1，原点在左下角）
// 环境变量：OCR_LANGS（逗号分隔语言，默认 zh-Hans,en-US）
//          OCR_CORR（1/0 是否启用语言纠正，默认 0：逐字识别更贴近原文）
//          OCR_MIN_H（最小文字高度，默认 0.004）
import Foundation
import Vision
import AppKit

let args = CommandLine.arguments
guard args.count >= 2 else {
    fputs("usage: vision_image_ocr <image> [image...]\n", stderr)
    exit(2)
}

let env = ProcessInfo.processInfo.environment
let langs = (env["OCR_LANGS"] ?? "zh-Hans,en-US").split(separator: ",").map { String($0) }
let useCorrection = (env["OCR_CORR"] ?? "0") != "0"
let minHeight = Float(Double(env["OCR_MIN_H"] ?? "0.004") ?? 0.004)

var outputs: [[String: Any]] = []
for path in args.dropFirst() {
    guard let image = NSImage(contentsOfFile: path) else {
        outputs.append(["path": path, "error": "cannot load image"])
        continue
    }
    var rect = CGRect(origin: .zero, size: image.size)
    guard let cg = image.cgImage(forProposedRect: &rect, context: nil, hints: nil) else {
        outputs.append(["path": path, "error": "cannot decode image"])
        continue
    }
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = useCorrection
    req.recognitionLanguages = langs
    req.minimumTextHeight = minHeight
    let handler = VNImageRequestHandler(cgImage: cg, options: [:])
    do {
        try handler.perform([req])
        var lines: [[String: Any]] = []
        for obs in (req.results ?? []) {
            guard let c = obs.topCandidates(1).first else { continue }
            let bb = obs.boundingBox
            lines.append([
                "text": c.string,
                "conf": Double(c.confidence),
                "x": Double(bb.origin.x),
                "y": Double(bb.origin.y),
                "w": Double(bb.width),
                "h": Double(bb.height),
            ])
        }
        outputs.append([
            "path": path,
            "width_px": cg.width,
            "height_px": cg.height,
            "lines": lines,
        ])
    } catch {
        outputs.append(["path": path, "error": String(describing: error)])
    }
}

let data = try! JSONSerialization.data(withJSONObject: outputs, options: [])
FileHandle.standardOutput.write(data)
