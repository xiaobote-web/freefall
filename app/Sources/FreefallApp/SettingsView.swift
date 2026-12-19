import FreefallClient
import FreefallCore
import SwiftUI

/// Settings: 700 x 520, sidebar + grouped forms.
struct SettingsView: View {
    @ObservedObject private var interface = InterfaceSettings.shared
    enum Pane: String, CaseIterable, Identifiable {
        case general = "General", voice = "Voice", models = "Models", safety = "Safety", shortcuts = "Shortcuts", privacy = "Privacy", about = "About"
        var id: String { rawValue }
        var icon: (String, Color) {
            switch self {
            case .general: return ("gearshape.fill", .gray)
            case .voice: return ("mic.fill", P.canopy)
            case .models: return ("cpu", P.sky)
            case .safety: return ("shield.fill", P.hold)
            case .shortcuts: return ("command", .gray)
            case .privacy: return ("lock.fill", P.landed)
            case .about: return ("info", .gray)
            }
        }
    }

    @ObservedObject var state: AppState
    @ViewState var pane: Pane? = .general
    @StateObject var mic = MicrophonePermission()
    @StateObject var appNotes = AppNotesModel()
    @ViewState var noteApp = ""
    @ViewState var noteText = ""
    /// The app whose notes Remove is about to delete (asks first).
    @ViewState var removeNotesApp: String?

    var body: some View {
        NavigationSplitView {
            List(Pane.allCases, selection: $pane) { p in
                Label {
                    Text(ui(p.rawValue)).font(T.body)
                } icon: {
                    Image(systemName: p.icon.0).font(.system(size: 10, weight: .semibold)).foregroundStyle(.white)
                        .frame(width: 20, height: 20)
                        .background(RoundedRectangle(cornerRadius: 5).fill(p.icon.1.opacity(0.85)))
                }
                .tag(p)
            }
            .navigationSplitViewColumnWidth(170)
        } detail: {
            Group {
                switch pane ?? .general {
                case .general: general
                case .models: models
                case .safety: safety
                case .privacy: privacy
                case .shortcuts: shortcuts
                case .voice: voice
                case .about: about
                }
            }
            .formStyle(.grouped)
            .toggleStyle(CanopySwitch())
            .safeAreaInset(edge: .top, spacing: 0) {
                Text(ui((pane ?? .general).rawValue)).font(T.title).foregroundStyle(P.ink)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, 20).padding(.top, 14)
            }
        }
        .tint(P.canopy)
        .frame(width: 700, height: 520)
    }

    var general: some View {
        Form {
            Section(header: FormHeader(ui("Behaviour"))) {
                InterfacePicker()
                LabeledContent(ui("Input mode")) {
                    ModeSegments(mode: $state.mode, driveAllowed: state.driveConsent).frame(width: 320)
                }
                VStack(alignment: .leading, spacing: 2) {
                    HStack {
                        Text(ui("Speed")).accessibilityHidden(true)
                        Spacer()
                        Text(ui("Careful")).font(T.caption).foregroundStyle(P.ink3)
                        Slider(value: $state.speed, in: 0...1, step: 0.5).frame(width: 150)
                            .accessibilityLabel(ui("Speed"))
                        Text(ui("Fast")).font(T.caption).foregroundStyle(P.ink3)
                    }
                    Text(ui("Careful waits for the screen to settle after every step.")).font(T.callout).foregroundStyle(P.ink2)
                }
                Toggle(ui("Show the buddy"), isOn: $state.showBuddy)
                Toggle(ui("Follow my cursor when idle"), isOn: $state.followCursor)
            }
            Section(header: FormHeader(ui("Drawing on screen"))) {
                Toggle(isOn: $state.drawingOn) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(ui("Let Freefall draw on my screen"))
                        Text(ui("Boxes, arrows, numbered steps, notes and written answers. Esc clears them; click one to dismiss it."))
                            .font(T.callout).foregroundStyle(P.ink2)
                    }
                }
                Toggle(isOn: $state.drawingsVisible) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(ui("Let the model see its drawings"))
                        Text(ui("On: the drawings are in the screenshots, so the model can check where it drew. Private mode never includes them."))
                            .font(T.callout).foregroundStyle(P.ink2)
                    }
                }
                Picker(ui("Pointer speed"), selection: $state.cursorSpeed) {
                    Text(ui("Slow")).tag(Theme.Buddy.Speed.slow)
                    Text(ui("Normal")).tag(Theme.Buddy.Speed.normal)
                    Text(ui("Fast")).tag(Theme.Buddy.Speed.fast)
                }
                .pickerStyle(.segmented)
            }
            startupSection
            safetySection
            brainSection
            Section(header: FormHeader(ui("Setup"))) {
                LabeledContent(ui("Onboarding")) {
                    Button(ui("Run onboarding again")) { state.runOnboarding() }
                        .accessibilityHint(ui("Opens the first-run setup from the start. Your settings and consent stay."))
                }
            }
        }
    }

    var safetySection: some View {
        Section(header: FormHeader(ui("Safety"))) {
            Toggle(isOn: $state.confirmRisky) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(ui("Ask before sending, deleting, paying or entering a password"))
                    Text(ui("Everything else runs without asking. Off: Freefall never asks.")).font(T.callout).foregroundStyle(P.ink2)
                }
            }
            Stepper(value: $state.countdown, in: 1...10) {
                VStack(alignment: .leading, spacing: 2) {
                    HStack { Text(ui("Countdown")); Spacer(); Text("\(state.countdown) s").font(T.mono.monospacedDigit()).foregroundStyle(P.ink2) }
                    Text(ui("How long a confirmation waits. If you don't choose Now, Freefall does not do it.")).font(T.callout).foregroundStyle(P.ink2)
                }
            }
            Toggle(isOn: $state.driveConsent) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(ui("Allow Drive mode"))
                    Text(ui("Drive uses your real mouse and keyboard. Press Esc twice to stop.")).font(T.callout).foregroundStyle(P.ink2)
                }
            }
            LabeledContent(ui("Stop")) { Text(ui("Esc twice, always on")).foregroundStyle(P.ink2) }
            VStack(alignment: .leading, spacing: 4) {
                Picker(ui("Pointer tolerance"), selection: $state.pointerTolerance) {
                    ForEach(PointerTolerance.allCases, id: \.self) { Text(ui($0.title)).tag($0) }
                }
                .pickerStyle(.segmented)
                Text(ui(state.pointerTolerance.note) + ui(" Used in Drive and Dry-run.")).font(T.callout).foregroundStyle(P.ink2)
            }
        }
    }

    var brainSection: some View {
        Section(header: FormHeader(ui("Brain"))) {
            LabeledContent(ui("Brain")) {
                HStack(spacing: 8) {
                    statusDot
                    TextField("", text: $state.brainURL).font(T.mono).textFieldStyle(.roundedBorder).frame(width: 230)
                    if case .unreachable = state.status { Button(ui("Retry")) { state.connect() } }
                }
            }
            if let note = state.brainNote {
                Text(note).font(T.callout).foregroundStyle(P.ink2).textSelection(.enabled)
            }
            Toggle(isOn: $state.autoStartBrain) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(ui("Start the brain automatically"))
                    Text(ui("When nothing answers at a local brain URL, Freefall starts one with your model and keys."))
                        .font(T.callout).foregroundStyle(P.ink2)
                }
            }
            LabeledContent(ui("Provider and model")) {
                HStack {
                    Picker("", selection: Binding(get: { state.provider }, set: { name in
                        state.provider = name
                        state.model = BrainLaunch.provider(named: name).defaultModel
                        state.brainSettingsChanged()
                    })) {
                        ForEach(BrainLaunch.providers, id: \.name) { Text($0.name).tag($0.name) }
                    }.labelsHidden().frame(width: 110)
                    TextField("", text: $state.model).font(T.mono).textFieldStyle(.roundedBorder).frame(width: 130)
                        .onSubmit { state.brainSettingsChanged() }
                }
            }
            ChatGPTPlanRow(state: state)
        }
    }

    var statusDot: some View {
        let (text, color): (String, Color) = {
            switch state.status {
            case .connected: return (ui("Connected"), P.landed)
            case .connecting: return (ui("Connecting"), P.hold)
            case .unreachable: return (ui("Not reachable"), P.cutaway)
            case .off: return (ui("Not connected"), P.ink3)
            }
        }()
        return HStack(spacing: 5) {
            Circle().fill(color).frame(width: 6, height: 6)
            Text(text).font(T.caption).foregroundStyle(P.ink2)
        }
    }

    @ViewState var keyDraft = KeychainDraft()
    @ViewState var keyAccount = "OPENAI_API_KEY"

    var models: some View {
        Form {
            brainSection
            Section(header: FormHeader(ui("API keys"))) {
                Picker(ui("Key"), selection: $keyAccount) {
                    ForEach(BrainLaunch.keyAccounts, id: \.self) { Text($0).font(T.mono) }
                }
                .onChange(of: keyAccount) { _ in
                    keyDraft = KeychainDraft()
                }
                if KeychainStore.has(account: keyAccount) && !keyDraft.replacing {
                    LabeledContent(ui("Saved in Keychain")) {
                        Button(ui("Replace")) { keyDraft.beginReplacement() }
                    }
                } else {
                    HStack {
                        SecureField(ui("Paste the key"), text: $keyDraft.value)
                        Button(ui("Save")) {
                            if keyDraft.save(using: { KeychainStore.save($0, account: keyAccount) }) {
                                state.keySaved(account: keyAccount)
                            }
                        }.disabled(!keyDraft.canSave)
                    }
                }
                if keyDraft.saveFailed { Text(ui("Could not save to Keychain. Try again.")).foregroundStyle(.red) }
                Text(ui("Keys stay in your login Keychain. Freefall hands the selected model's key (and the OpenAI key, for voice) only to the brain it starts on this Mac, as that process's environment: never over the network, never to files or logs. Saving a key or changing the model restarts that brain. A brain you start yourself, or a remote one, uses its own environment."))
                    .font(T.callout).foregroundStyle(P.ink2)
            }
        }
    }

    var safety: some View { Form { safetySection } }

    var privacy: some View {
        Form {
            Section(header: FormHeader(ui("What leaves your Mac"))) {
                Picker(ui("Share"), selection: $state.captureMode) {
                    Text(ui("Whole screen")).tag(CaptureMode.screen)
                    Text(ui("Private mode: one app")).tag(CaptureMode.app)
                }
                if state.captureMode == .app {
                    Picker(ui("App to share"), selection: $state.privateApp) {
                        Text(ui("Pick an app")).tag("")
                        ForEach(Self.appChoices(state.privateApp), id: \.self) { Text($0).tag($0) }
                    }
                }
                Text(state.localizedIndicator + ".").font(T.callout).foregroundStyle(P.ink2)
                Text(state.captureMode == .screen
                     ? ui("Every window on the display you are using streams to the model while Freefall runs, plus your voice and the text of the app you are using.")
                     : ui("Only that app's windows are sent; everything else is blacked out, and Freefall reads and acts in that app only."))
                    .font(T.callout).foregroundStyle(P.ink2)
                if state.companion.memoryEnabled {
                    Text(ui(state.shownRecipients.isEmpty ? Disclosure.memoryLocal : Disclosure.memorySent))
                        .font(T.callout).foregroundStyle(P.ink2)
                }
                if appNotes.answer.enabled, !appNotes.answer.apps.isEmpty {
                    Text(state.localizedNotesDisclosure)
                        .font(T.callout).foregroundStyle(P.ink2)
                }
            }
            Section(header: FormHeader(ui("What the model sees"))) {
                Toggle(ui("Let the model see Freefall"), isOn: $state.letModelSeeFreefall)
                Text(ui("Off: the buddy, pills and popover are hidden from screen capture.")).font(T.callout).foregroundStyle(P.ink2)
            }
            HistoryPreferences(state: state)
            memorySection
            appNotesSection
            Section(header: FormHeader(ui("Permissions"))) {
                permissionRow(ui("Screen Recording"), CGPreflightScreenCaptureAccess()) {
                    PermissionsModel.open("Privacy_ScreenCapture")
                }
                permissionRow(ui("Accessibility"), AXIsProcessTrusted()) {
                    PermissionsModel.open("Privacy_Accessibility")
                }
                permissionRow(ui("Microphone"), mic.status == .authorized,
                              button: mic.status == .notDetermined ? ui("Allow") : ui("Open")) {
                    Task { await mic.resolve { PermissionsModel.open("Privacy_Microphone") } }
                }
                .disabled(mic.requesting)
                .onAppear { mic.refresh() }
                .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
                    mic.refresh()
                }
            }
        }
    }

    /// Running apps for the Private mode picker, keeping the saved one listed.
    static func appChoices(_ saved: String) -> [String] {
        var apps = AppState.shareableApps()
        if !saved.isEmpty, !apps.contains(saved) { apps.insert(saved, at: 0) }
        return apps
    }

    func permissionRow(_ name: String, _ ok: Bool, button: String = ui("Open"), action: @escaping () -> Void) -> some View {
        LabeledContent(name) {
            HStack {
                Image(systemName: ok ? "checkmark.circle.fill" : "circle").foregroundStyle(ok ? P.landed : P.ink3)
                Button(button, action: action)
            }
        }
    }

    var shortcuts: some View {
        Form {
            Section(header: FormHeader(ui("Keys"))) {
                LabeledContent(ui("Push to talk (hold)")) {
                    ShortcutRecorder(current: state.companion.talk, others: [state.companion.stop, state.companion.open],
                                     clearable: false) { s in
                        if let s { state.companion.talk = s }
                    }
                }
                LabeledContent(ui("Open the command box")) {
                    ShortcutRecorder(current: state.companion.open, others: [state.companion.talk, state.companion.stop],
                                     clearable: true) { s in
                        state.companion.open = s
                    }
                }
                if let note = state.openShortcutNote { Text(note).font(T.callout).foregroundStyle(P.cutaway) }
                LabeledContent(ui("Stop everything")) { Keycap(text: "Esc Esc") }
                LabeledContent(ui("Also stop with")) {
                    ShortcutRecorder(current: state.companion.stop, others: [state.companion.talk, state.companion.open],
                                     clearable: true) { s in
                        state.companion.stop = s
                    }
                }
                LabeledContent(ui("Confirm / cancel")) { HStack { Keycap(text: "Return"); Keycap(text: "Esc") } }
                if let note = state.shortcutNote { Text(note).font(T.callout).foregroundStyle(P.cutaway) }
                Text(ui("Esc twice always stops everything and cannot be changed. Shortcuts macOS already uses (Spotlight, screenshots, app switching and others) are refused."))
                    .font(T.callout).foregroundStyle(P.ink2)
                if state.companion.talk != .defaultTalk {
                    Button(ui("Restore ⌃Space")) { state.companion.talk = .defaultTalk }.buttonStyle(LinkButton())
                }
            }
        }
    }

    @ViewState var microphoneList: [AudioInputDevice] = []

    var voice: some View {
        Form {
            Section(header: FormHeader(ui("Voice"))) {
                Picker(ui("Microphone"), selection: Binding(get: { state.companion.microphoneUID ?? "" },
                                                        set: { state.companion.microphoneUID = $0.isEmpty ? nil : $0 })) {
                    Text(ui("System default")).tag("")
                    ForEach(microphoneList) { Text($0.name).tag($0.uid) }
                    if let uid = state.companion.microphoneUID, MicrophoneChoice.resolve(uid: uid, in: microphoneList) == nil {
                        Text(ui("Not connected (system default)")).tag(uid)
                    }
                }
                LabeledContent(ui("Format")) { Text(ui("24 kHz mono, 40 ms chunks")).font(T.mono).foregroundStyle(P.ink2) }
                Text(ui("The microphone opens while you hold the talk keys, and stays open while Live is on. A chosen microphone that is unplugged falls back to the system default."))
                    .font(T.callout).foregroundStyle(P.ink2)
            }
            Section(header: FormHeader(ui("Speech to text"))) {
                Toggle(isOn: Binding(get: { state.voiceLocal }, set: { on in state.setVoiceLocal(on) })) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(ui("Voice stays on this Mac"))
                        Text(ui("Your speech is turned into text by a Whisper server on this Mac (%@), never sent to a cloud service. The text of your request still goes to the model you picked. Live mode stays off while this is on, because it streams your voice to its model. Set up the server once: the README section Voice that stays on your Mac.", BrainLaunch.Voice.localURL))
                            .font(T.callout).foregroundStyle(P.ink2)
                    }
                }
                Picker(ui("Language"), selection: Binding(get: { state.voiceLanguage }, set: { code in
                    state.voiceLanguage = code
                    state.brainSettingsChanged()
                })) {
                    ForEach(BrainLaunch.Voice.languages, id: \.code) { option in
                        Text(option.code.isEmpty ? ui(option.name) :
                            Locale(identifier: interface.language.rawValue).localizedString(forLanguageCode: option.code) ?? option.name)
                            .tag(option.code)
                    }
                }
                Text(ui("The language you speak. It goes to speech to text and tells the model how to read your request. Applies to the brain Freefall starts."))
                    .font(T.callout).foregroundStyle(P.ink2)
            }
            SpeechRecognitionSection(state: state)
            Section(header: FormHeader(ui("Spoken replies"))) {
                Toggle(isOn: $state.voiceOn) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(ui("Speak replies"))
                        Text(ui("Off by default. Answers are always written on screen; this reads them out loud too."))
                            .font(T.callout).foregroundStyle(P.ink2)
                    }
                }
                Picker(ui("Voice engine"), selection: $state.voiceEngine) {
                    Text(ui("On this Mac")).tag(SpeechSettings.Engine.system)
                    Text(ui("OpenAI (cloud)")).tag(SpeechSettings.Engine.openai)
                }
                .disabled(!state.voiceOn)
                .onChange(of: state.voiceEngine) { _ in state.voiceName = "" }
                Picker(ui("Voice"), selection: $state.voiceName) {
                    Text(ui("Default")).tag("")
                    if state.voiceEngine == .system {
                        ForEach(SystemSpeech.voices, id: \.id) { v in Text(v.name).tag(v.id) }
                    } else {
                        ForEach(SpeechSettings.cloudVoices, id: \.self) { Text($0.capitalized).tag($0) }
                    }
                }
                .disabled(!state.voiceOn)
                HStack {
                    Text(ui("Rate")).accessibilityHidden(true)
                    Spacer()
                    Text(ui("Slow")).font(T.caption).foregroundStyle(P.ink3)
                    Slider(value: $state.voiceRate, in: 0...1).frame(width: 150)
                        .accessibilityLabel(ui("Speech rate"))
                    Text(ui("Fast")).font(T.caption).foregroundStyle(P.ink3)
                }
                .disabled(!state.voiceOn)
                LabeledContent(ui("Test")) {
                    Button(ui("Play a test reply")) { state.playTestReply() }
                        .accessibilityHint(ui("Speaks one sample line in the chosen voice. No microphone needed."))
                }
                .disabled(!state.voiceOn)
                Text(state.voiceEngine == .system
                     ? ui("Spoken on this Mac: no key, nothing leaves your computer. The talk keys or Esc stop it at once.")
                     : (KeychainStore.has(account: "OPENAI_API_KEY")
                        ? ui("Each reply's text goes to OpenAI with your OpenAI key and plays as it streams. The talk keys or Esc stop it at once.")
                        : ui("Needs an OpenAI key (Settings > Models). Until then replies are spoken on this Mac.")))
                    .font(T.callout).foregroundStyle(P.ink2)
            }
        }
        .onAppear { microphoneList = state.microphones.inputDevices() }
    }

    @ViewState var launchAtLogin = false
    @ViewState var launchNote: String?

    var startupSection: some View {
        Section(header: FormHeader(ui("Startup"))) {
            Toggle(ui("Open Freefall at login"), isOn: Binding(get: { launchAtLogin }, set: { on in
                state.loginItem.set(on)
                launchAtLogin = state.loginItem.isOn
                launchNote = state.loginItem.note
            }))
            if let launchNote { Text(ui(launchNote)).font(T.callout).foregroundStyle(P.ink2) }
            Toggle(isOn: $state.updateDaily) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(ui("Check for updates once a day"))
                    Text(ui("Asks GitHub for a newer signed release and only tells you; nothing downloads without your OK. Off: Freefall checks only when you pick Check for Updates in the menu-bar icon's right-click menu."))
                        .font(T.callout).foregroundStyle(P.ink2)
                }
            }
        }
        .onAppear {
            launchAtLogin = state.loginItem.isOn
            launchNote = state.loginItem.note
        }
    }

    @ViewState var memoryContents = MemoryStore.Contents()

    var memorySection: some View {
        Section(header: FormHeader(ui("Memory"))) {
            Toggle(isOn: $state.companion.memoryEnabled) {
                VStack(alignment: .leading, spacing: 2) {
                    Text(ui("Remember my recent tasks and preferences"))
                    Text(ui("Kept only on this Mac in ~/.freefall/memory.json (readable by you alone). A short summary goes to the model you picked with each request, so it plans with your context. Nothing else leaves the Mac."))
                        .font(T.callout).foregroundStyle(P.ink2)
                }
            }
            if memoryContents.isEmpty {
                Text(ui("Nothing remembered yet.")).font(T.callout).foregroundStyle(P.ink3)
            } else {
                ForEach(memoryContents.preferences) { e in
                    LabeledContent(ui("Preference")) { Text(e.text).font(T.callout).lineLimit(2).textSelection(.enabled) }
                }
                ForEach(memoryContents.tasks) { e in
                    LabeledContent(ui("Task")) { Text(e.text).font(T.callout).lineLimit(1).truncationMode(.middle).textSelection(.enabled) }
                }
            }
            Button(ui("Clear memory")) {
                state.clearMemory()
                memoryContents = state.memory.load()
            }
            .disabled(memoryContents.isEmpty)
        }
        .onAppear { memoryContents = state.memory.load() }
    }

    /// Per-app notes (#143): the brain keeps them and sends an app's notes
    /// only while that app is the one Freefall works in or the one in front.
    var appNotesSection: some View {
        Section(header: FormHeader(ui("Notes for one app"))) {
            Text(ui("Instructions the model follows in one app only, such as how to sign emails in your mail app. An app's notes are sent only with requests while that app is the one Freefall works in or the one in front, never for other apps. They never turn confirmations off."))
                .font(T.callout).foregroundStyle(P.ink2)
            Text(state.localizedNotesDisclosure).font(T.callout).foregroundStyle(P.ink2)
            if !appNotes.answer.enabled {
                Text(ui("Notes are off in the brain's config (app_notes = false), so none are sent."))
                    .font(T.callout).foregroundStyle(P.ink3)
            }
            ForEach(appNotes.answer.appNames, id: \.self) { app in
                LabeledContent(app) {
                    HStack(alignment: .top) {
                        VStack(alignment: .leading, spacing: 2) {
                            // Keyed by position, never by the text: two equal notes
                            // would make SwiftUI log a fault that quotes them.
                            ForEach(Array((appNotes.answer.apps[app] ?? []).enumerated()), id: \.offset) { _, line in
                                Text(line).font(T.callout).lineLimit(2).textSelection(.enabled)
                            }
                        }
                        Button(ui("Remove")) { removeNotesApp = app }
                            .disabled(appNotes.working)
                    }
                }
            }
            Picker(ui("App"), selection: $noteApp) {
                Text(ui("Choose a running app")).tag("")
                ForEach(appNotes.choices, id: \.self) { Text($0).tag($0) }
            }
            TextField(ui("Note"), text: $noteText, prompt: Text(ui("One line, up to 200 characters")))
            Button(ui("Add note")) {
                appNotes.add(app: noteApp, note: noteText) { ok in if ok { noteText = "" } }
            }
            .disabled(appNotes.working || noteApp.isEmpty || noteText.trimmingCharacters(in: .whitespaces).isEmpty)
            if let why = appNotes.error { Text(why).font(T.callout).foregroundStyle(.red) }
        }
        .confirmationDialog(
            ui("Remove all notes for %@?", removeNotesApp ?? ui("this app")),
            isPresented: Binding(get: { removeNotesApp != nil }, set: { if !$0 { removeNotesApp = nil } }),
            titleVisibility: .visible
        ) {
            Button(ui("Remove all notes"), role: .destructive) {
                if let app = removeNotesApp { appNotes.remove(app: app) }
                removeNotesApp = nil
            }
            Button(ui("Cancel"), role: .cancel) { removeNotesApp = nil }
        } message: {
            Text(ui("Every note for this app is deleted. This cannot be undone."))
        }
        .onAppear {
            appNotes.refreshChoices()
            appNotes.refresh()
        }
    }

    var about: some View {
        Form {
            Section {
                HStack(spacing: 12) {
                    DropMark(size: 36)
                    VStack(alignment: .leading) {
                        Text("Freefall").font(T.title)
                        Text(ui("Version %@. Open source, model-agnostic.", Freefall.version)).font(T.callout).foregroundStyle(P.ink2)
                    }
                }
            }
        }
    }
}
