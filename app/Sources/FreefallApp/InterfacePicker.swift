import FreefallClient
import FreefallCore
import SwiftUI

struct InterfacePicker: View {
    @ObservedObject private var settings = InterfaceSettings.shared
    var compact = false

    var body: some View {
        if compact {
            HStack(spacing: 4) {
                Image(systemName: "globe").accessibilityHidden(true)
                picker.labelsHidden().frame(width: 112)
            }
        } else {
            picker
        }
    }

    var picker: some View {
        Picker(ui("Interface language"), selection: $settings.language) {
            ForEach(InterfaceLanguage.allCases, id: \.self) { language in
                Text(verbatim: language.name).tag(language)
            }
        }
        .pickerStyle(.menu)
        .accessibilityLabel(ui("Interface language"))
    }
}

extension AppState {
    // Ask the existing disclosure rules for a format string. Names are supplied
    // afterwards and are never translated, parsed as formats or used as keys.
    var localizedDisclosure: String {
        let names = shownRecipients
        let key = Disclosure.firstRun(recipients: names.isEmpty ? [] : ["%@"], voiceLocal: voiceStaysLocal)
        let base = names.isEmpty ? ui(key) : ui(key, Disclosure.list(names))
        guard companion.memoryEnabled else { return base }
        return base + " " + ui(names.isEmpty ? Disclosure.memoryLocal : Disclosure.memorySent)
    }

    var localizedNewRecipients: String? {
        guard consent.accepted != nil else { return nil }
        let new = consent.unaccepted(shownRecipients)
        return new.isEmpty ? nil : ui("New since you last agreed: %@.", Disclosure.list(new))
    }

    var localizedNotesDisclosure: String {
        if let name = notesRecipient {
            return ui(Disclosure.appNotesLine(recipient: "%@"), name)
        }
        return ui(Disclosure.appNotesLine(recipient: nil))
    }

    var localizedIndicator: String {
        let names = recipients(includeLive: live)
        let key = Disclosure.indicator(capture: captureMode, targetApp: sharedApp.map { _ in "%@" },
                                       recipients: names.isEmpty ? [] : ["%@"],
                                       active: menuBarActivity.isActive, voiceLocal: false)
        let value: String
        if captureMode == .app {
            guard let name = sharedApp else { return ui(key) }
            value = names.isEmpty ? ui(key, name) : ui(key, name, Disclosure.list(names))
        } else {
            value = names.isEmpty ? ui(key) : ui(key, Disclosure.list(names))
        }
        return value + (voiceStaysLocal && !names.isEmpty ? ui("; your voice stays on this Mac") : "")
    }

    func localizedOfferTitle(_ offer: ModelChoice.Offer) -> String {
        if let name = offer.provider, offer.title == "Use \(name)" { return ui("Use %@", name) }
        return ui(offer.title)
    }

    func localizedOfferNote(_ offer: ModelChoice.Offer) -> String {
        let choice = BrainLaunch.provider(named: provider)
        let reason = choice.scripted ? ui(ModelChoice.demoNotice) : ui("%@ needs a key before it can work.", choice.name)
        guard let name = offer.provider else {
            return reason + (choice.scripted ? "" : ui(" Paste it in Settings > Models, or pick another model."))
        }
        if name == ChatGPTPlan.providerName {
            return reason + ui(" You are signed in to ChatGPT in the Codex CLI, so Freefall can use that plan with no API key.")
        }
        return reason + ui(" Your %@ key is already saved.", name)
    }
}

extension AppState {
    var localizedMenuTitle: String {
        let names = recipients(includeLive: live)
        if captureMode == .app && sharedApp == nil || names.isEmpty { return ui(menuBarTitle) }
        guard menuBarActivity.isActive else { return ui("Shared with %@ when you ask", Disclosure.list(names)) }
        let source = captureMode == .screen ? ui("Screen") : (sharedApp ?? "")
        return source + " → " + names.joined(separator: ", ")
    }
}
