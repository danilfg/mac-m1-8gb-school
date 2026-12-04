import AppKit
import Foundation

final class Wizard: NSObject, NSApplicationDelegate {
    var window: NSWindow!
    var content: NSView!
    var language = "ru"
    var languageMenu = NSPopUpButton()
    var modelMenu = NSPopUpButton()
    var thonny = NSButton(checkboxWithTitle: "", target: nil, action: nil)
    var vscode = NSButton(checkboxWithTitle: "", target: nil, action: nil)
    var heading = NSTextField(labelWithString: "")
    var subtitle = NSTextField(wrappingLabelWithString: "")
    var langLabel = NSTextField(labelWithString: "")
    var modelLabel = NSTextField(labelWithString: "")
    var mandatory = NSTextField(wrappingLabelWithString: "")
    var optional = NSTextField(labelWithString: "")
    var disk = NSTextField(wrappingLabelWithString: "")
    var detail = NSTextField(wrappingLabelWithString: "")
    var install = NSButton(title: "", target: nil, action: nil)
    var freeGiB: Int = 0
    var demo = false
    var screenshotFolder: String? = nil

    func t(_ ru: String, _ en: String) -> String { language == "en" ? en : ru }

    func applicationDidFinishLaunching(_ notification: Notification) {
        let args = CommandLine.arguments
        if let i = args.firstIndex(of: "--screenshots"), i + 1 < args.count {
            demo = true; screenshotFolder = args[i + 1]
        }
        if !demo && !args.contains("--setup") &&
            FileManager.default.fileExists(atPath: "/Library/Application Support/StudyTutor/language") {
            NSWorkspace.shared.open(URL(string: "http://127.0.0.1:8080/")!)
            NSApp.terminate(nil)
            return
        }
        let bytes = (try? FileManager.default.attributesOfFileSystem(forPath: NSHomeDirectory())[.systemFreeSize] as? NSNumber)?.int64Value ?? 0
        freeGiB = demo ? 87 : Int(bytes / 1073741824)
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 720, height: 610),
            styleMask: [.titled, .closable, .miniaturizable], backing: .buffered, defer: false)
        window.title = "StudyTutor"
        window.appearance = NSAppearance(named: .aqua)
        window.isReleasedWhenClosed = false
        content = NSView(frame: NSRect(x: 0, y: 0, width: 720, height: 610))
        content.wantsLayer = true
        content.layer?.backgroundColor = NSColor(calibratedWhite: 0.97, alpha: 1).cgColor
        window.contentView = content

        func add(_ v: NSView, _ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat) {
            v.frame = NSRect(x: x, y: y, width: w, height: h); content.addSubview(v)
        }
        func label(_ field: NSTextField, _ size: CGFloat, _ weight: NSFont.Weight = .regular) {
            field.font = NSFont.systemFont(ofSize: size, weight: weight)
            field.textColor = .labelColor
        }
        let logo = NSImageView(image: NSImage(systemSymbolName: "graduationcap.fill", accessibilityDescription: "StudyTutor")!)
        logo.contentTintColor = NSColor.systemBlue; add(logo, 30, 535, 48, 48)
        label(heading, 26, .bold); add(heading, 92, 557, 590, 34)
        label(subtitle, 13); subtitle.textColor = .secondaryLabelColor; add(subtitle, 92, 516, 590, 38)
        label(langLabel, 14, .semibold); add(langLabel, 32, 479, 180, 22)
        languageMenu.addItems(withTitles: ["Русский", "English"])
        languageMenu.target = self; languageMenu.action = #selector(changed)
        add(languageMenu, 220, 475, 465, 30)
        label(modelLabel, 14, .semibold); add(modelLabel, 32, 435, 180, 22)
        modelMenu.target = self; modelMenu.action = #selector(changed)
        add(modelMenu, 220, 430, 465, 30)
        label(mandatory, 13); add(mandatory, 32, 340, 650, 77)
        label(optional, 14, .semibold); add(optional, 32, 308, 650, 25)
        thonny.state = .on; thonny.target = self; thonny.action = #selector(changed); add(thonny, 32, 276, 650, 28)
        vscode.target = self; vscode.action = #selector(changed); add(vscode, 32, 243, 650, 28)
        let separator = NSBox(frame: NSRect(x: 32, y: 222, width: 650, height: 1))
        separator.boxType = .separator; content.addSubview(separator)
        label(disk, 19, .semibold); add(disk, 32, 157, 650, 57)
        label(detail, 13); detail.textColor = .secondaryLabelColor; add(detail, 32, 95, 650, 60)
        install.bezelStyle = .rounded; install.controlSize = .large
        install.target = self; install.action = #selector(beginInstall)
        install.keyEquivalent = "\r"; add(install, 457, 31, 225, 42)
        let version = NSTextField(labelWithString: "StudyTutor 0.4 • Apple Silicon")
        version.textColor = .secondaryLabelColor; version.font = .systemFont(ofSize: 12); add(version, 32, 42, 390, 22)
        refresh()
        window.center(); window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        if let folder = screenshotFolder {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) {
                self.capture(folder, "01-installer-ru.png")
                self.languageMenu.selectItem(at: 1); self.changed()
                self.modelMenu.selectItem(at: 1); self.vscode.state = .on; self.refresh()
                self.capture(folder, "02-installer-en.png")
                NSApp.terminate(nil)
            }
        }
    }

    @objc func changed() {
        language = languageMenu.indexOfSelectedItem == 1 ? "en" : "ru"
        refresh()
    }

    func refresh() {
        let selected = max(0, modelMenu.indexOfSelectedItem)
        heading.stringValue = t("Установка ИИ-репетитора", "Install StudyTutor")
        subtitle.stringValue = t("Локальная учёба и программирование • Open WebUI", "Local learning and coding • Open WebUI")
        langLabel.stringValue = t("Язык интерфейса", "Interface language")
        modelLabel.stringValue = t("Основная модель", "Main model")
        modelMenu.removeAllItems()
        modelMenu.addItems(withTitles: [t("2B — экономная · ~1,3 ГБ", "2B — lightweight · ~1.3 GB"), t("4B — выше качество · ~2,8 ГБ", "4B — higher quality · ~2.8 GB")])
        modelMenu.selectItem(at: min(selected, 1))
        mandatory.stringValue = t("Обязательные компоненты\nOpen WebUI • llama.cpp • Qwen3Guard (~0,5 ГБ)\nПоиск по PDF • OCR фотографий • локальные службы",
                                  "Required components\nOpen WebUI • llama.cpp • Qwen3Guard (~0.5 GB)\nPDF search • photo OCR • local services")
        optional.stringValue = t("Дополнительные приложения", "Optional applications")
        thonny.title = t("Thonny — изучение Python · ~0,3–0,5 ГБ", "Thonny — learn Python · ~0.3–0.5 GB")
        vscode.title = t("VS Code — программирование · ~0,5–1 ГБ", "VS Code — coding · ~0.5–1 GB")
        let need = (selected == 1 ? 22 : 20) + (vscode.state == .on ? 1 : 0)
        disk.stringValue = t("Свободно: \(freeGiB) ГиБ   /   Рекомендуется: \(need) ГиБ",
                             "Available: \(freeGiB) GiB   /   Recommended: \(need) GiB")
        detail.stringValue = t("Размеры ориентировочные, запас включает кэш и временные файлы. Загрузка и запрос пароля будут в Terminal. После установки откроется Open WebUI.",
                               "Sizes are estimates including caches and temporary files. Downloads and password prompts appear in Terminal. Open WebUI opens after installation.")
        install.title = t("Установить", "Install")
        install.isEnabled = freeGiB >= need && !demo
        if demo { install.isEnabled = true }
        disk.textColor = freeGiB >= need ? .labelColor : .systemRed
    }

    func quote(_ s: String) -> String { "'" + s.replacingOccurrences(of: "'", with: "'\\''") + "'" }

    @objc func beginInstall() {
        if demo { return }
        guard let resources = Bundle.main.resourceURL else { return }
        var apps = [String]()
        if thonny.state == .on { apps.append("thonny") }
        if vscode.state == .on { apps.append("visual-studio-code") }
        let profile = modelMenu.indexOfSelectedItem == 1 ? "4B" : "2B"
        let command = "TUTOR_LANG=\(quote(language)) TUTOR_PROFILE=\(quote(profile)) TUTOR_APPS=\(quote(apps.joined(separator: " "))) TUTOR_CONFIRMED=1 TUTOR_APP_BUNDLE=\(quote(Bundle.main.bundleURL.path)) /bin/bash \(quote(resources.appendingPathComponent("Install.command").path))"
        // Open a temporary executable .command through LaunchServices; no password is stored.
        let path = FileManager.default.temporaryDirectory.appendingPathComponent("StudyTutor-\(UUID().uuidString).command")
        let script = "#!/bin/bash\nrm -f -- \"$0\"\n" + command + "\n"
        do {
            try script.write(to: path, atomically: true, encoding: .utf8)
            try FileManager.default.setAttributes([.posixPermissions: 0o700], ofItemAtPath: path.path)
            if !NSWorkspace.shared.open(path) { throw NSError(domain: "StudyTutor", code: 1) }
            NSApp.terminate(nil)
        } catch {
            let alert = NSAlert()
            alert.messageText = t("Не удалось открыть установку", "Unable to open installer")
            alert.informativeText = error.localizedDescription; alert.runModal()
        }
    }

    func capture(_ folder: String, _ filename: String) {
        content.layoutSubtreeIfNeeded(); content.displayIfNeeded()
        guard let bitmap = content.bitmapImageRepForCachingDisplay(in: content.bounds) else { exit(2) }
        content.cacheDisplay(in: content.bounds, to: bitmap)
        guard let png = bitmap.representation(using: .png, properties: [:]) else { exit(2) }
        do {
            try FileManager.default.createDirectory(atPath: folder, withIntermediateDirectories: true)
            try png.write(to: URL(fileURLWithPath: folder).appendingPathComponent(filename))
        } catch { fputs("Screenshot failed: \(error)\n", stderr); exit(2) }
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}
let app = NSApplication.shared
let delegate = Wizard()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
