import Foundation
import Vision

struct Label: Encodable {
    let text: String
    let score: Float
    let top: Double
    let height: Double
}

let directory = URL(fileURLWithPath: CommandLine.arguments[1])
let images = try FileManager.default.contentsOfDirectory(at: directory, includingPropertiesForKeys: nil)
    .filter { $0.pathExtension == "jpg" }.sorted { $0.lastPathComponent < $1.lastPathComponent }
let encoder = JSONEncoder()
for image in images {
    try autoreleasepool {
        let reader = VNRecognizeTextRequest()
        reader.recognitionLanguages = ["zh-Hans", "en-US"]
        reader.recognitionLevel = .accurate
        reader.usesLanguageCorrection = false
        try VNImageRequestHandler(url: image).perform([reader])
        let labels = (reader.results ?? []).compactMap { result -> Label? in
            guard let choice = result.topCandidates(1).first else { return nil }
            return Label(text: choice.string, score: choice.confidence,
                         top: 1 - result.boundingBox.maxY, height: result.boundingBox.height)
        }
        print(String(decoding: try encoder.encode(labels), as: UTF8.self))
    }
}
