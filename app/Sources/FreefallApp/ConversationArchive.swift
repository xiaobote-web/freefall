import Foundation
import FreefallClient
import FreefallCore

// The conversation archive never contains executable commands, coordinates,
// typed payloads, screenshots, audio, cookies, credentials or raw timing logs.
// Like any chat transcript, text intentionally supplied in a prompt or reply
// may itself be sensitive. Sync is opt-in and separate from planner memory.
extension TaskRecord {
    var conversationReplies: [String] {
        var results = replies ?? []
        for step in steps where step.ok {
            let message: String?
            switch CommandParser.parse(step.line)?.command {
            case .say(let s), .done(let s): message = s
            case .draw(let drawing) where drawing.shape == .answer: message = drawing.text
            default: message = nil
            }
            if let message, !message.isEmpty, !results.contains(message) { results.append(message) }
        }
        return results
    }

    var transcript: TaskRecord {
        var copy = self
        copy.run = nil
        copy.replies = conversationReplies
        copy.steps = []
        return copy
    }

    var finished: Bool { state == "done" || state == "stopped" }
}

// The working history still uses the upstream 200-record limit. Only the
// History window joins it with this archive. Imported data never enters the
// live task queue, model context, memory, or the local training set.
struct ArchiveFiles {
    let local: URL
    let cloud: URL
    let identity: UUID

    static func join(_ current: [TaskRecord], _ older: [TaskRecord]) -> [TaskRecord] {
        var seen = Set<String>()
        return (current + older).filter { seen.insert($0.id).inserted }
            .sorted { $0.started != $1.started ? $0.started > $1.started : $0.id < $1.id }
    }

    func read(_ url: URL) throws -> [TaskRecord] {
        let info = try url.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey])
        guard info.isRegularFile == true, info.isSymbolicLink != true, (info.fileSize ?? 0) < 128 * 1024 * 1024 else {
            throw CocoaError(.fileReadCorruptFile)
        }
        let data = try Data(contentsOf: url)
        return try JSONDecoder().decode([TaskRecord].self, from: data).filter(\.finished).map(\.transcript)
    }

    func write(_ records: [TaskRecord], to url: URL) throws {
        let fm = FileManager.default
        let directory = url.deletingLastPathComponent()
        try fm.createDirectory(at: directory, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
        guard try directory.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else {
            throw CocoaError(.fileWriteNoPermission)
        }
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys]
        let bytes = try encoder.encode(records)
        if fm.fileExists(atPath: url.path) {
            // Never replace a corrupt, evicted or unexpectedly newer file.
            let old = try read(url)
            guard Set(old.map(\.id)).isSubset(of: Set(records.map(\.id))) else { throw CocoaError(.fileWriteUnknown) }
            if old == records { return }
        }
        try bytes.write(to: url, options: .atomic)
        try fm.setAttributes([.posixPermissions: 0o600], ofItemAtPath: url.path)
    }

    struct Result {
        var records: [TaskRecord]
        var pending = false
        var failed = false
    }

    // Each installation owns a different file. Reinstalling cannot erase a
    // previous Mac's archive. Merge by task UUID, never by the text of a task.
    func sync(_ recent: [TaskRecord], useCloud: Bool) -> Result {
        let fm = FileManager.default
        var out = Result(records: recent.filter(\.finished).map(\.transcript))
        var localOK = true
        if fm.fileExists(atPath: local.path) {
            do { out.records = Self.join(out.records, try read(local)) }
            catch { out.failed = true; localOK = false }
        }
        if useCloud {
            let own = cloud.appendingPathComponent("History-\(identity.uuidString).json")
            do {
                let parent = cloud.deletingLastPathComponent()
                guard fm.fileExists(atPath: parent.path) else { throw CocoaError(.fileNoSuchFile) }
                if !fm.fileExists(atPath: cloud.path) {
                    try fm.createDirectory(at: cloud, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
                }
                guard try cloud.resourceValues(forKeys: [.isSymbolicLinkKey]).isSymbolicLink != true else {
                    throw CocoaError(.fileReadNoPermission)
                }
                let urls = try fm.contentsOfDirectory(at: cloud, includingPropertiesForKeys: [.ubiquitousItemDownloadingStatusKey])
                var canWrite = localOK
                for url in urls {
                    var name = url.lastPathComponent
                    if name.hasPrefix("."), name.hasSuffix(".icloud") { name = String(name.dropFirst().dropLast(7)) }
                    guard name.hasPrefix("History-"), name.hasSuffix(".json"),
                          UUID(uuidString: String(name.dropFirst(8).dropLast(5))) != nil else { continue }
                    do {
                        let file = cloud.appendingPathComponent(name)
                        if url.lastPathComponent != name ||
                            (try? file.resourceValues(forKeys: [.ubiquitousItemDownloadingStatusKey]).ubiquitousItemDownloadingStatus) == .notDownloaded {
                            if name == own.lastPathComponent { canWrite = false }
                            out.pending = true
                            try? fm.startDownloadingUbiquitousItem(at: file)
                            continue
                        }
                        out.records = Self.join(out.records, try read(file))
                    } catch {
                        if name == own.lastPathComponent { canWrite = false }
                        out.failed = true
                    }
                }
                if canWrite && !out.records.isEmpty { try write(out.records, to: own) }
            } catch { out.failed = true }
        }
        if localOK && !out.records.isEmpty {
            do { try write(out.records, to: local) } catch { out.failed = true }
        }
        return out
    }
}

final class ConversationArchive: ObservableObject {
    static let shared = ConversationArchive()
    private let queue = DispatchQueue(label: "ai.freefall.history", qos: .utility)
    private let files: ArchiveFiles
    private let defaults = UserDefaults.standard
    private var retry = 0
    @Published private(set) var records: [TaskRecord] = []
    @Published private(set) var problem = false
    @Published private(set) var pending = false
    @Published private(set) var enabled: Bool

    private init() {
        let fm = FileManager.default
        let path = fm.homeDirectoryForCurrentUser.appendingPathComponent("Library/Mobile Documents/com~apple~CloudDocs/Freefall")
        let id = defaults.string(forKey: "archiveID").flatMap(UUID.init(uuidString:)) ?? UUID()
        let directory = fm.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("Freefall")
        files = ArchiveFiles(local: directory.appendingPathComponent("history-archive.json"), cloud: path, identity: id)
        enabled = defaults.object(forKey: "archiveToICloud") as? Bool ??
            ((try? fm.contentsOfDirectory(atPath: path.path))?.contains { $0.hasPrefix("History-") || $0.hasPrefix(".History-") } ?? false)
    }

    func setCloud(_ on: Bool, tasks: [TaskRecord]) {
        defaults.set(on, forKey: "archiveToICloud")
        enabled = on
        refresh(tasks)
    }

    func refresh(_ recent: [TaskRecord]) {
        guard HistoryStore.enabled else { return }
        defaults.set(files.identity.uuidString, forKey: "archiveID")
        let cloud = enabled
        queue.async { [files] in
            let result = files.sync(recent, useCloud: cloud)
            DispatchQueue.main.async {
                self.records = result.records
                self.problem = result.failed
                self.pending = result.pending
                if result.pending && self.enabled && self.retry < 4 {
                    self.retry += 1
                    DispatchQueue.main.asyncAfter(deadline: .now() + 15) {
                        self.refresh(HistoryStore.load())
                    }
                }
            }
        }
    }
}
