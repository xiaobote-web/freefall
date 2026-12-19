import Foundation
import FreefallClient
import SwiftUI

// A local frequency model, trained only on completed, error-free real runs.
// Each category votes at most once per task. Never learn the payload of a
// keystroke or use a model-written title as the next command.
struct SuccessProfile: Equatable {
    enum Action: String, CaseIterable {
        case write, navigate, scroll, read, open, search
        var template: String {
            switch self {
            case .write: return ui("Draft only: ")
            case .navigate: return ui("Find a control: ")
            case .scroll: return ui("Scroll down a little")
            case .read: return ui("Summarize the visible text")
            case .open: return ui("Open app ")
            case .search: return ui("Find on page")
            }
        }
    }
    private(set) var samples = 0
    private(set) var counts: [Action: Int] = [:]
    init(_ history: [TaskRecord]) {
        for task in history where task.landed && ["drive", "background"].contains(task.mode)
            && !task.steps.isEmpty && task.steps.allSatisfy({ $0.ok && $0.status == .done }) {
            var actions = Set<Action>()
            for step in task.steps {
                switch step.line.split(separator: " ", maxSplits: 1).first {
                case "type", "type_element": actions.insert(.write)
                case "click", "double", "drag", "press_element": actions.insert(.navigate)
                case "scroll": actions.insert(.scroll)
                case "answer", "say": actions.insert(.read)
                case "open": actions.insert(.open)
                case "press" where step.line == "press cmd+f": actions.insert(.search)
                default: break
                }
            }
            samples += 1
            for action in actions { counts[action, default: 0] += 1 }
        }
    }
    var ranked: [Action] {
        counts.keys.sorted {
            let a = counts[$0] ?? 0, b = counts[$1] ?? 0
            return a == b ? $0.rawValue < $1.rawValue : a > b
        }
    }
    // Only closed-enum names and integers. Never interpolate titles or logs.
    var totals: String {
        (["success=\(samples)"] + ranked.map { "\($0.rawValue)=\(counts[$0] ?? 0)" }).joined(separator: " ")
    }
}

final class LocalLearning: ObservableObject {
    static let shared = LocalLearning()
    @Published private(set) var enabled = UserDefaults.standard.bool(forKey: "learnSuccessfulActions")
    @Published private(set) var profile = SuccessProfile([])
    @Published private(set) var summary = ""
    @Published private(set) var busy = false
    private var request: URLSessionDataTask?
    private var revision = UUID()
    private let defaults = UserDefaults.standard

    func setEnabled(_ value: Bool, history: [TaskRecord]) {
        enabled = value
        defaults.set(value, forKey: "learnSuccessfulActions")
        if !value {
            defaults.removeObject(forKey: "actionSummary")
            defaults.removeObject(forKey: "summaryKey")
        }
        train(history)
    }

    func train(_ history: [TaskRecord]) {
        let next = SuccessProfile(enabled ? history : [])
        guard next != profile else { return }
        revision = UUID()
        request?.cancel()
        busy = false
        profile = next
        summary = cached ?? ""
    }

    private var cacheKey: String { InterfaceSettings.shared.language.rawValue + ":" + profile.totals }
    var cached: String? {
        defaults.string(forKey: "summaryKey") == cacheKey ? defaults.string(forKey: "actionSummary") : nil
    }

    func summarize(host: String) {
        guard enabled, profile.samples > 0, !busy else { return }
        if let cached { summary = cached; return }
        let key = cacheKey, ticket = revision
        do {
            let query = try AggregateSummary.query(profile, host: host)
            let connection = URLSession(configuration: .ephemeral, delegate: NoSummaryRedirects(), delegateQueue: nil)
            busy = true
            request = connection.dataTask(with: query) { [weak self] bytes, response, _ in
                connection.finishTasksAndInvalidate()
                let answer = AggregateSummary.parse(bytes, status: (response as? HTTPURLResponse)?.statusCode)
                DispatchQueue.main.async {
                    guard let self, self.revision == ticket else { return }
                    self.busy = false
                    self.request = nil
                    guard key == self.cacheKey else { return }
                    if let answer {
                        self.defaults.set(answer, forKey: "actionSummary")
                        self.defaults.set(key, forKey: "summaryKey")
                        self.summary = answer
                    } else { self.summary = ui("Summary unavailable. Local learning still works.") }
                }
            }
            request?.resume()
        } catch { summary = ui("Summary unavailable. Local learning still works.") }
    }
}

private final class NoSummaryRedirects: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

// OpenCode's configured OpenAI-compatible Lite provider, without starting an
// agent, loading its system prompt, sending files or granting it any tools.
enum AggregateSummary {
    static let model = "gemini-3.5-flash-lite"
    private struct Config: Decodable {
        let provider: [String: Provider]
        struct Provider: Decodable {
            let options: Options?
            let models: [String: Model]?
            struct Model: Decodable {}
        }
        struct Options: Decodable { let baseURL: URL?; let apiKey: String? }
    }

    private static func provider() throws -> Config.Options {
        let config = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".config/opencode/opencode.json")
        let data = try Data(contentsOf: config)
        let value = try JSONDecoder().decode(Config.self, from: data).provider["gemini"]
        guard value?.models?[model] != nil, let options = value?.options, let url = options.baseURL,
              url.scheme == "https", url.host != nil, url.user == nil, url.password == nil,
              url.query == nil, url.fragment == nil else { throw URLError(.badURL) }
        return options
    }

    static var host: String? { try? provider().baseURL?.host }

    static func body(_ profile: SuccessProfile) throws -> Data {
        let prompt = "Language \(InterfaceSettings.shared.language.rawValue). In one short sentence, describe the most frequent successful actions. Data: " + profile.totals
        let parameters: [String: Any] = [
            "model": model, "messages": [["role": "user", "content": prompt]],
            "max_tokens": 128, "temperature": 0, "stream": false
        ]
        return try JSONSerialization.data(withJSONObject: parameters)
    }

    static func query(_ profile: SuccessProfile, host: String) throws -> URLRequest {
        let options = try provider()
        guard let url = options.baseURL, url.host == host, let token = options.apiKey, !token.isEmpty,
              !token.hasPrefix("{"), !token.contains("\n"), !token.contains("\r") else { throw URLError(.badURL) }
        let base = url.path.isEmpty || url.path == "/" ? url.appendingPathComponent("v1") : url
        var request = URLRequest(url: base.appendingPathComponent("chat/completions"), timeoutInterval: 20)
        request.httpMethod = "POST"
        request.httpShouldHandleCookies = false
        request.setValue("Bearer " + token, forHTTPHeaderField: "Authorization")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try body(profile)
        return request
    }

    static func parse(_ bytes: Data?, status: Int?) -> String? {
        guard status == 200, let bytes, bytes.count < 65536,
              let object = try? JSONSerialization.jsonObject(with: bytes) as? [String: Any],
              let choices = object["choices"] as? [[String: Any]],
              let message = choices.first?["message"] as? [String: Any],
              let text = (message["content"] as? String)?.trimmingCharacters(in: .whitespacesAndNewlines),
              !text.isEmpty else { return nil }
        return String(text.prefix(320))
    }
}

struct HistoryPreferences: View {
    @ObservedObject var state: AppState
    @ObservedObject private var language = InterfaceSettings.shared
    @ObservedObject private var archive = ConversationArchive.shared
    @ObservedObject private var learner = LocalLearning.shared
    @ViewState private var host = ""
    @ViewState private var confirmSummary = false

    var body: some View {
        Section(header: FormHeader(ui("Conversations and local learning"))) {
            Toggle(ui("Save conversations to iCloud Drive"), isOn: Binding(
                get: { archive.enabled }, set: { archive.setCloud($0, tasks: state.tasks) }))
            Text(ui("Task text and replies can contain private information. Archive files stay in iCloud Drive / Freefall after you turn this off."))
                .font(T.callout).foregroundStyle(P.ink2)
            HStack {
                Text(ui("Archived: %@", String(archive.records.count)))
                Spacer()
                Button(ui("Refresh history")) { archive.refresh(state.tasks) }
            }
            if archive.problem { Text(ui("Check the archive and iCloud Drive. Existing files were kept.")).foregroundStyle(P.cutaway) }
            if archive.pending { Text(ui("Downloading history…")) }
            Toggle(ui("Learn from successful operations"), isOn: Binding(
                get: { learner.enabled }, set: { learner.setEnabled($0, history: state.tasks) }))
            if learner.enabled {
                Text(ui("Local ranking from %@ successful tasks. Suggestions only fill the input field.", String(learner.profile.samples)))
                    .font(T.callout).foregroundStyle(P.ink2)
                Button(learner.busy ? ui("Working") : ui("Summarize with OpenCode")) {
                    host = AggregateSummary.host ?? ""
                    confirmSummary = true
                }
                .disabled(learner.busy || learner.profile.samples == 0)
                .alert(ui("Summarize operation counts?"), isPresented: $confirmSummary) {
                    if !host.isEmpty {
                        Button(ui("Continue")) { learner.summarize(host: host) }
                    }
                    Button(ui("Cancel"), role: .cancel) {}
                } message: {
                    Text(host.isEmpty ? ui("OpenCode Lite configuration unavailable.") :
                         ui("Only these counts go to %@ through %@. No chat text. Cached when unchanged.", AggregateSummary.model, host)
                         + "\n" + learner.profile.totals)
                }
                if !learner.summary.isEmpty { Text(verbatim: learner.summary).textSelection(.enabled) }
            }
        }
    }
}
