import Foundation
import NaturalLanguage

// Embeddings já disponíveis no Mac. Nenhuma solicitação de download.
struct Input: Decodable {
    var query: String
    var anchors: [String:[[String]]]
}
let data = try JSONDecoder().decode(Input.self, from: FileHandle.standardInput.readDataToEndOfFile())
let language: NLLanguage = NLLanguageRecognizer.dominantLanguage(for: data.query) == .english ? .english : .portuguese
guard let model = NLEmbedding.sentenceEmbedding(for: language),
      let raw = model.vector(for: data.query) else { exit(2) }
let mag = sqrt(raw.reduce(0.0) { $0 + $1 * $1 })
guard mag > 0 else { exit(2) }
var result = [String:Double]()
for (label, phrases) in data.anchors {
    for phrase in phrases[language == .english ? 1 : 0] {
        guard let vector = model.vector(for: phrase) else { continue }
        var dot = 0.0
        var energy = 0.0
        for (a,b) in zip(raw,vector) {
            dot += a * b
            energy += b * b
        }
        if energy > 0 { result[label] = max(result[label] ?? -1, dot / (mag * sqrt(energy))) }
    }
}
FileHandle.standardOutput.write(try JSONEncoder().encode(result))
