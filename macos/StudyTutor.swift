import AppKit
import Foundation

private final class InstallerCanvas: NSView {
    override var isFlipped: Bool { true }
}

final class Wizard: NSObject, NSApplicationDelegate, NSWindowDelegate {
    var window: NSWindow!
    var content: NSView!
    var language = "ru"
    var languageMenu = NSPopUpButton()
    var modelChoice = "2B"
    var didExpand = false
    var model2 = NSButton(radioButtonWithTitle:"",target:nil,action:nil)
    var model4 = NSButton(radioButtonWithTitle:"",target:nil,action:nil)
    var modelKeep = NSButton(radioButtonWithTitle:"",target:nil,action:nil)
    var formCanvas = InstallerCanvas()
    var bodyScroll = NSScrollView()
    var logo = NSImageView()
    var autoModel = NSTextField(labelWithString:"")
    var featureIcons = [NSImageView]()
    var featureLabels = [NSTextField]()
    var photoDetail = NSTextField(wrappingLabelWithString:"")
    var updatesLabel = NSTextField(labelWithString:"")
    var versionLabel = NSTextField(labelWithString:"StudyTutor 0.8.9 • Apple Silicon")
    var rules = [NSBox]()
    var footerRule = NSBox()
    var lastExpanded: Bool?
    var normalBodyHeight: CGFloat = 365
    var advancedBodyHeight: CGFloat = 606
    var imageMenu = NSPopUpButton()
    var imageLabel = NSTextField(labelWithString: "")
    var imageChoice = 2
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
    var existing = false
    var advanced = NSButton(checkboxWithTitle: "", target: nil, action: nil)
    var inventoryText = NSTextView()
    var autoSummary = NSTextField(wrappingLabelWithString: "")
    var updateTools = NSButton(checkboxWithTitle: "", target: nil, action: nil)
    var updateModels = NSButton(checkboxWithTitle: "", target: nil, action: nil)
    var defaultThonny = true
    var defaultVSCode = false
    static func automaticProfile(_ ram: Int) -> String { ram >= 16 ? "4B" : "2B" }
    var selectedProfile: String {
        guard advanced.state == .on else { return Self.automaticProfile(ramGiB) }
        return modelChoice == "AUTO" && !existing ? Self.automaticProfile(ramGiB) : modelChoice
    }
    var selectedImage: Int { advanced.state == .on ? imageChoice : 2 }
    struct DownloadState: Decodable {
        let name: String
        let phase: String
        let received: Int64
        let total: Int64
    }
    var ramGiB: Int = Int(ProcessInfo.processInfo.physicalMemory / 1073741824)
    var progressView: NSView?
    var stageText = NSTextField(wrappingLabelWithString: "")
    var stageBar = NSProgressIndicator()
    var downloadText = NSTextField(wrappingLabelWithString: "")
    var downloadBar = NSProgressIndicator()
    var progressAction = NSButton(title: "", target: nil, action: nil)
    var diagnosticsAction = NSButton(title: "", target: nil, action: nil)
    var diagnosticText = ""
    var diagnosticPath: URL?
    var overallPercent = NSTextField(labelWithString: "")
    var transferPercent = NSTextField(labelWithString: "")
    var transferVolume = NSTextField(labelWithString: "")
    var transferSpeed = NSTextField(labelWithString: "")
    var phaseLabels = [NSTextField]()
    var phaseIcons = [NSImageView]()
    var lastName = ""
    var lastCount: Int64 = 0
    var sampleTime = ProcessInfo.processInfo.systemUptime
    var speed: Double = 0
    var lastPhase = ""
    var checksDone = false
    var modelFinished = false
    var currentStage = 1
    var progressDir: URL?
    var progressTimer: Timer?
    var running = false
    var installerProcess: Process?
    var installSucceeded = false
    var demo = false
    var screenshotFolder: String? = nil
    var desktop: DesktopSession?

    func t(_ ru: String, _ en: String) -> String { language == "en" ? en : ru }

    func applicationDidFinishLaunching(_ notification: Notification) {
        let args = CommandLine.arguments
        if let i = args.firstIndex(of: "--screenshots"), i + 1 < args.count {
            demo = true; screenshotFolder = args[i + 1]
        }
        let base = "/Library/Application Support/StudyTutor/"
        existing = !demo && ["installed", "gateway.py", "tutor.py", "webui-venv"].contains { FileManager.default.fileExists(atPath: base + $0) }
        let installedVersion = (try? String(contentsOfFile: base + "installed", encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines)
        if !demo && !args.contains("--setup") && installedVersion == "0.8.9" {
            openDesktop()
            return
        }
        let bytes = (try? FileManager.default.attributesOfFileSystem(forPath: NSHomeDirectory())[.systemFreeSize] as? NSNumber)?.int64Value ?? 0
        freeGiB = demo ? 87 : Int(bytes / 1073741824)
        if demo { ramGiB = 8 }
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 720, height: 610),
            styleMask: [.titled, .closable, .miniaturizable], backing: .buffered, defer: false)
        window.title = "StudyTutor"
        window.appearance = NSAppearance(named: .aqua)
        window.isReleasedWhenClosed = false
        window.delegate = self
        content = InstallerCanvas(frame: NSRect(x:0,y:0,width:660,height:510))
        window.contentView = content
        content.wantsLayer = true
        content.layer?.backgroundColor = NSColor.windowBackgroundColor.cgColor
        bodyScroll.borderType = .noBorder
        bodyScroll.drawsBackground = false
        bodyScroll.hasVerticalScroller = true
        bodyScroll.autohidesScrollers = true
        bodyScroll.scrollerStyle = .overlay
        bodyScroll.documentView = formCanvas
        content.addSubview(bodyScroll)
        func label(_ field: NSTextField, _ size: CGFloat, _ weight: NSFont.Weight = .regular, secondary: Bool = false) {
            field.font = .systemFont(ofSize:size,weight:weight)
            field.textColor = secondary ? .secondaryLabelColor : .labelColor
        }
        logo.image = NSImage(systemSymbolName:"graduationcap.fill",accessibilityDescription:"StudyTutor")
        logo.contentTintColor = .systemBlue
        label(heading,26,.bold);label(subtitle,13,secondary:true)
        label(langLabel,14,.semibold);label(modelLabel,15,.semibold)
        label(imageLabel,15,.semibold);label(optional,15,.semibold);label(updatesLabel,15,.semibold)
        label(autoSummary,13,.medium,secondary:true);label(autoModel,26,.bold)
        label(photoDetail,12,secondary:true);label(mandatory,12,secondary:true)
        label(disk,17,.semibold);label(detail,12,secondary:true);label(versionLabel,11,secondary:true)
        languageMenu.addItems(withTitles:["Русский","English"])
        if existing, let saved = try? String(contentsOfFile:base+"language",encoding:.utf8), saved.trimmingCharacters(in:.whitespacesAndNewlines) == "en" {
            language = "en";languageMenu.selectItem(at:1)
        }
        languageMenu.target=self;languageMenu.action = #selector(changed)
        modelChoice=Self.automaticProfile(ramGiB)
        for button in [model2,model4,modelKeep] {
            button.target=self;button.action = #selector(modelChanged(_:));button.font = .systemFont(ofSize:14)
        }
        model2.identifier=NSUserInterfaceItemIdentifier("2B")
        model4.identifier=NSUserInterfaceItemIdentifier("4B")
        modelKeep.identifier=NSUserInterfaceItemIdentifier("AUTO")
        if existing, let mode = try? String(contentsOfFile:base+"image-mode",encoding:.utf8) {imageChoice=["ocr","vision","hybrid"].firstIndex(of:mode.trimmingCharacters(in:.whitespacesAndNewlines)) ?? 2}
        imageMenu.target=self;imageMenu.action = #selector(changed)
        defaultThonny = !existing || FileManager.default.fileExists(atPath:"/Applications/Thonny.app")
        defaultVSCode = existing && FileManager.default.fileExists(atPath:"/Applications/Visual Studio Code.app")
        thonny.state=defaultThonny ? .on : .off
        vscode.state=defaultVSCode ? .on : .off
        updateModels.state = .on
        for button in [thonny,vscode,updateTools,updateModels,advanced] {
            button.target=self;button.action = #selector(changed);button.font = .systemFont(ofSize:14)
        }
        for _ in 0..<4 {
            let rule=NSBox();rule.boxType = .separator;rules.append(rule);formCanvas.addSubview(rule)
        }
        for _ in 0..<5 {
            let icon=NSImageView(image:NSImage(systemSymbolName:"checkmark.circle.fill",accessibilityDescription:nil)!)
            icon.contentTintColor = .systemGreen
            let field=NSTextField(labelWithString:"");label(field,14)
            featureIcons.append(icon);featureLabels.append(field)
            formCanvas.addSubview(icon);formCanvas.addSubview(field)
        }
        let fields:[NSView]=[logo,heading,subtitle,langLabel,languageMenu,autoSummary,autoModel,
            modelLabel,model2,model4,modelKeep,imageLabel,imageMenu,photoDetail,optional,thonny,vscode,
            updatesLabel,updateTools,updateModels,mandatory]
        for field in fields {formCanvas.addSubview(field)}
        footerRule.boxType = .separator
        for field in [footerRule as NSView,disk,detail,advanced,install,versionLabel] {content.addSubview(field)}
        install.bezelStyle = .rounded;install.controlSize = .large
        install.target=self;install.action = #selector(beginInstall);install.keyEquivalent = "\r"
        refresh()
        window.center(); window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        if !demo && existing && args.contains("--automatic-update") {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { self.beginInstall() }
        }
        if let folder = screenshotFolder {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) {
                self.capture(folder, "01-installer-ru.png")
                let compactHeight=self.content.bounds.height
                precondition(self.selectedProfile=="2B" && self.model2.isHidden && !self.autoModel.isHidden)
                self.languageMenu.selectItem(at:1);self.ramGiB=16;self.changed()
                precondition(self.selectedProfile=="4B")
                self.capture(folder, "02-installer-en.png")
                self.existing=true;self.ramGiB=32;self.advanced.state = .on;self.vscode.state = .on;self.changed()
                precondition(self.selectedProfile=="4B" && self.model4.state == .on && self.autoModel.isHidden)
                precondition(self.content.bounds.height>compactHeight && !self.modelKeep.isHidden)
                self.capture(folder, "04-installer-advanced-en.png")
                self.languageMenu.selectItem(at:0);self.changed()
                self.capture(folder, "05-installer-advanced-ru.png")
                self.model2.performClick(nil)
                precondition(self.selectedProfile=="2B" && self.model2.state == .on && self.model4.state == .off)
                self.advanced.state = .off;self.changed()
                precondition(self.selectedProfile=="4B" && self.content.bounds.height==compactHeight)
                self.capture(folder, "06-installer-update-ru.png")
                print("Native installer layout, mode switching and radio selection verified")
                self.showProgress()
                self.language = "ru"
                self.showProgress()
                self.stageText.stringValue = "Этап 1 из 5 — Установка моделей (пример)"
                self.renderTransfer(DownloadState(name: "qwen-2B.gguf", phase: "downloading", received: 377 * 1048576, total: 1300 * 1048576))
                self.transferSpeed.stringValue = "8,2 МиБ/с • Осталось примерно 1 мин 53 сек"
                self.capture(folder, "03-installer-progress.png", view: self.progressView)
                NSApp.terminate(nil)
            }
        }
    }

    @objc func modelChanged(_ sender:NSButton) {
        modelChoice=sender.identifier?.rawValue ?? Self.automaticProfile(ramGiB)
        refresh()
    }

    @objc func changed() {
        language = languageMenu.indexOfSelectedItem == 1 ? "en" : "ru"
        if imageMenu.indexOfSelectedItem >= 0 { imageChoice = imageMenu.indexOfSelectedItem }
        if advanced.state == .on && !didExpand {
            modelChoice=Self.automaticProfile(ramGiB);didExpand=true
        }
        refresh()
    }

    func resizeInstaller(_ width:CGFloat,_ height:CGFloat) {
        if window.contentView?.bounds.size != NSSize(width:width,height:height) {
            window.setContentSize(NSSize(width:width,height:height))
            window.center()
        }
    }

    func layoutInstaller(expanded:Bool) {
        let w:CGFloat=660, margin:CGFloat=28, lineWidth=w-2*margin
        let bodyHeight=expanded ? advancedBodyHeight : normalBodyHeight
        let footerHeight:CGFloat=151
        let available=(window.screen ?? NSScreen.main)?.visibleFrame.height ?? 900
        let height=min(bodyHeight+footerHeight,max(390,available-44))
        // In the expanded mode, the settings scroll on short displays.
        // The disk status, advanced toggle and primary action stay visible.
        if content.bounds.size != NSSize(width:w,height:height) {
            window.setContentSize(NSSize(width:w,height:height));window.center()
        }
        content.frame.size=NSSize(width:w,height:height)
        let viewport=height-footerHeight
        bodyScroll.frame=NSRect(x:0,y:0,width:w,height:viewport)
        formCanvas.frame=NSRect(x:0,y:0,width:w,height:bodyHeight)
        func place(_ v:NSView,_ x:CGFloat,_ y:CGFloat,_ width:CGFloat,_ h:CGFloat) {
            v.frame=NSRect(x:x,y:y,width:width,height:h)
        }
        place(logo,margin,24,44,44)
        place(heading,86,20,546,34);place(subtitle,86,56,546,27)
        place(langLabel,margin,105,180,22);place(languageMenu,340,99,292,30)
        place(rules[0],margin,143,lineWidth,1);rules[0].isHidden=false
        place(autoSummary,margin,158,lineWidth,20);place(autoModel,margin,181,lineWidth,35)
        for i in featureLabels.indices {
            let y=CGFloat(222+i*25)
            place(featureIcons[i],margin,y,18,18);place(featureLabels[i],margin+28,y-1,lineWidth-28,22)
        }
        place(modelLabel,margin,158,lineWidth,22)
        place(model2,margin,185,lineWidth,22)
        place(model4,margin,211,lineWidth,22)
        place(modelKeep,margin,237,lineWidth,22)
        let shift:CGFloat=existing ? 0 : -26
        place(rules[1],margin,271+shift,lineWidth,1)
        place(imageLabel,margin,283+shift,lineWidth,22)
        place(imageMenu,margin,307+shift,lineWidth,30)
        place(photoDetail,margin,341+shift,lineWidth,32)
        place(rules[2],margin,378+shift,lineWidth,1)
        place(optional,margin,390+shift,lineWidth,22)
        place(thonny,margin,416+shift,lineWidth,23)
        place(vscode,margin,442+shift,lineWidth,23)
        place(rules[3],margin,474+shift,lineWidth,1)
        place(updatesLabel,margin,486+shift,lineWidth,22)
        place(updateTools,margin,511+shift,lineWidth,23)
        place(updateModels,margin,537+shift,lineWidth,23)
        place(mandatory,margin,564+shift,lineWidth,34)
        for i in 1...3 {rules[i].isHidden = !expanded}
        let detailViews:[NSView]=[modelLabel,model2,model4,modelKeep,imageLabel,imageMenu,photoDetail,optional,thonny,vscode,updatesLabel,updateTools,updateModels,mandatory]
        for v in detailViews {v.isHidden = !expanded}
        modelKeep.isHidden = !expanded || !existing
        autoSummary.isHidden=expanded;autoModel.isHidden=expanded
        for v in featureIcons {v.isHidden=expanded}
        for v in featureLabels {v.isHidden=expanded}
        place(footerRule,margin,viewport,lineWidth,1)
        place(disk,margin,viewport+13,lineWidth,25)
        place(detail,margin,viewport+42,lineWidth,39)
        place(advanced,margin,viewport+84,lineWidth,24)
        place(versionLabel,margin,viewport+119,300,20)
        place(install,420,viewport+111,212,34)
        if lastExpanded != expanded {
            bodyScroll.contentView.scroll(to:.zero)
            bodyScroll.reflectScrolledClipView(bodyScroll.contentView)
            lastExpanded=expanded
        }
    }

    func refresh() {
        heading.stringValue = existing ? t("Обновление ИИ-репетитора","Update StudyTutor") : t("Установка ИИ-репетитора","Install StudyTutor")
        subtitle.stringValue = t("Локальная учёба • Apple Silicon • \(ramGiB) ГБ RAM","Local learning • Apple Silicon • \(ramGiB) GB RAM")
        langLabel.stringValue=t("Язык интерфейса","Interface language")
        modelLabel.stringValue=t("Основная модель","Main model")
        model2.title=t("Qwen3.5 2B — экономичная, ~1,3 ГБ","Qwen3.5 2B — lightweight, ~1.3 GB")
        model4.title=t("Qwen3.5 4B — ~2,8 ГБ, RAM от 16 ГБ","Qwen3.5 4B — ~2.8 GB, 16 GB RAM recommended")
        modelKeep.title=t("Сохранить текущую модель","Keep current model")
        model2.state=modelChoice=="2B" ? .on : .off
        model4.state=modelChoice=="4B" ? .on : .off
        modelKeep.state=modelChoice=="AUTO" ? .on : .off
        let is4B=selectedProfile=="4B"
        imageLabel.stringValue=t("Анализ фотографий","Photo analysis")
        imageMenu.removeAllItems()
        imageMenu.addItems(withTitles:[t("Экономичный — распознавание текста","Lightweight — text recognition"),t("Интеллектуальный — Qwen Vision","Intelligent — Qwen Vision"),t("Комбинированный — OCR + Vision","Combined — OCR + Vision")])
        imageMenu.selectItem(at:imageChoice)
        photoDetail.stringValue=[
            t("Распознавание текста с минимальным потреблением ресурсов.","Text recognition with minimal resource use."),
            t("Анализ содержимого изображений нейросетью.","AI analysis of image contents."),
            t("Распознавание текста, формул, рисунков и схем.","Recognition of text, formulas, pictures and diagrams.")
        ][imageChoice]
        advanced.title=t("Расширенная настройка установки","Advanced installation settings")
        updatesLabel.stringValue=t("Обновление компонентов","Component updates")
        updateTools.title=t("Обновить Homebrew и IDE","Update Homebrew and IDEs")
        updateModels.title=t("Проверить обновления моделей","Check model updates")
        let expanded=advanced.state == .on
        autoSummary.stringValue=t("Автоматически подобрано для вашего Mac","Automatically selected for your Mac")
        autoModel.stringValue="Qwen3.5 "+Self.automaticProfile(ramGiB)
        let features=[t("Учебный чат","Learning chat"),t("Анализ фотографий","Photo analysis"),t("Работа с учебниками PDF","PDF textbooks"),t("Голосовой ввод","Voice input"),t("Модерация ответов","Response moderation")]
        for (i,field) in featureLabels.enumerated() {field.stringValue=features[i]}
        mandatory.stringValue=t("Отсутствующие обязательные компоненты устанавливаются автоматически.","Missing required components are installed automatically.")
        optional.stringValue=t("Дополнительные приложения","Optional applications")
        thonny.title=t("Thonny — изучение Python (~0,3–0,5 ГБ)","Thonny — learn Python (~0.3–0.5 GB)")
        vscode.title=t("VS Code — программирование (~0,5–1 ГБ)","VS Code — coding (~0.5–1 GB)")
        let need = (is4B ? 26 : 24) - (selectedImage == 0 ? 2 : 0) + ((expanded ? vscode.state == .on : defaultVSCode) ? 1 : 0)
        disk.stringValue = t("Свободно: \(freeGiB) ГиБ   /   Рекомендуется: \(need) ГиБ",
                             "Available: \(freeGiB) GiB   /   Recommended: \(need) GiB")
        detail.stringValue = t("Размеры ориентировочные, запас включает кэш и временные файлы. Прогресс — в этом окне. macOS покажет стандартное окно подтверждения администратора.",
                               "Sizes are estimates including caches and temporary files. Progress appears here. macOS will show its standard administrator authorization dialog.")
        if existing {
            disk.stringValue = t("Свободно: \(freeGiB) ГиБ", "Available: \(freeGiB) GiB")
            detail.stringValue = t("Существующие данные и исправные компоненты сохраняются. Место для обновления проверяется после подтверждения.", "Existing data and working components are retained. Update space is checked after authorization.")
        }
        if is4B && ramGiB < 16 {
            detail.stringValue = t("Для Qwen3.5 4B рекомендуется 16 ГБ RAM. На 8 ГБ возможны зависания и медленные ответы. Лучше выбрать 2B.", "Qwen3.5 4B recommends 16 GB RAM. On 8 GB it may be slow or freeze. Consider 2B.")
            detail.textColor = .systemOrange
        } else { detail.textColor = .secondaryLabelColor }
        install.title = existing ? t("Обновить", "Update") : t("Установить", "Install")
        install.isEnabled = (existing || freeGiB >= need) && !demo
        if demo { install.isEnabled = true }
        disk.textColor = existing || freeGiB >= need ? .labelColor : .systemRed
        layoutInstaller(expanded:expanded)
    }

    func quote(_ s: String) -> String { "'" + s.replacingOccurrences(of: "'", with: "'\\''") + "'" }

    @objc func beginInstall() {
        if demo { return }
        if selectedProfile == "4B" && ramGiB < 16 {
            let alert = NSAlert()
            alert.alertStyle = .warning
            alert.messageText = t("Рекомендуется 16 ГБ RAM для 4B", "16 GB RAM recommended for 4B")
            alert.informativeText = t("На вашем Mac \(ramGiB) ГБ RAM. Модель 2B будет экономнее. Продолжить с 4B?", "Your Mac has \(ramGiB) GB RAM. The 2B model is lighter. Continue with 4B?")
            alert.addButton(withTitle: t("Выбрать 2B", "Choose 2B"))
            alert.addButton(withTitle: t("Всё равно установить 4B", "Install 4B anyway"))
            if alert.runModal() == .alertFirstButtonReturn { modelChoice="2B"; refresh(); return }
        }
        guard let resources = Bundle.main.resourceURL else { return }
        var apps = [String]()
        let expanded = advanced.state == .on
        if expanded ? thonny.state == .on : defaultThonny { apps.append("thonny") }
        if expanded ? vscode.state == .on : defaultVSCode { apps.append("visual-studio-code") }
        let profile = selectedProfile
        var updates = [String]()
        if expanded && updateTools.state == .on {updates.append("Homebrew")}
        if expanded && updateModels.state == .on {updates.append("GGUF")}
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("StudyTutor-\(UUID().uuidString)", isDirectory: true)
        let command = "umask 022; TUTOR_GUI_AUTHORIZED=1 TUTOR_INSTALL_USER=\(quote(NSUserName())) HOMEBREW_NO_ASK=1 NONINTERACTIVE=1 TUTOR_LANG=\(quote(language)) TUTOR_PROFILE=\(quote(profile)) TUTOR_APPS=\(quote(apps.joined(separator: " "))) TUTOR_IMAGE_MODE=\(["ocr","vision","hybrid"][selectedImage]) TUTOR_ADVANCED=\(expanded ? 1 : 0) TUTOR_UPDATE_CHOICES=\(quote(updates.joined(separator:" "))) TUTOR_CONFIRMED=1 TUTOR_PROGRESS_DIR=\(quote(dir.path)) TUTOR_APP_BUNDLE=\(quote(Bundle.main.bundleURL.path)) /bin/bash \(quote(resources.appendingPathComponent("Install.command").path)) </dev/null > \(quote(dir.appendingPathComponent("install.log").path)) 2>&1"
        do {
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
            progressDir = dir
            running = true; installSucceeded = false
            showProgress()
            stageText.stringValue = t("Подтвердите установку в системном окне macOS", "Approve installation in the macOS authorization dialog")
            let process = Process()
            process.executableURL = URL(fileURLWithPath: "/usr/bin/osascript")
            process.arguments = ["-e", "on run argv", "-e", "do shell script (item 1 of argv) with administrator privileges", "-e", "end run", command]
            process.standardInput = FileHandle.nullDevice
            process.standardOutput = FileHandle.nullDevice
            process.standardError = FileHandle.nullDevice
            installerProcess = process
            process.terminationHandler = { [weak self] task in
                DispatchQueue.main.async {
                    guard let self = self else { return }
                    try? String(task.terminationStatus).write(to: dir.appendingPathComponent("exit"), atomically: true, encoding: .utf8)
                    self.updateProgress()
                    self.installerProcess = nil
                }
            }
            try process.run()
            progressTimer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in self?.updateProgress() }
        } catch {
            running = false
            window.contentView = content
            try? FileManager.default.removeItem(at: dir)
            let alert = NSAlert()
            alert.messageText = t("Не удалось открыть установку", "Unable to open installer")
            alert.informativeText = error.localizedDescription; alert.runModal()
        }
    }

    func showProgress() {
        let v = NSView(frame: NSRect(x: 0, y: 0, width: 720, height: 610))
        v.wantsLayer = true; v.layer?.backgroundColor = NSColor.windowBackgroundColor.cgColor
        func add(_ field: NSView, _ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat) {
            field.frame = NSRect(x: x, y: y, width: w, height: h); v.addSubview(field)
        }
        let title = NSTextField(labelWithString: t("Установка StudyTutor", "Installing StudyTutor"))
        title.font = .systemFont(ofSize: 26, weight: .bold); add(title, 32, 550, 656, 35)
        stageText.font = .systemFont(ofSize: 14, weight: .medium)
        stageText.textColor = .secondaryLabelColor
        stageText.stringValue = t("Подготовка установки…", "Preparing installation…")
        add(stageText, 32, 501, 570, 40)
        overallPercent.font = .monospacedDigitSystemFont(ofSize: 15, weight: .semibold)
        overallPercent.alignment = .right; overallPercent.stringValue = "0%"
        add(overallPercent, 610, 511, 78, 24)
        stageBar.style = .bar; stageBar.isIndeterminate = false; stageBar.minValue = 0; stageBar.maxValue = 5; stageBar.doubleValue = 0
        add(stageBar, 32, 485, 656, 16)
        downloadText.font = .systemFont(ofSize: 17, weight: .semibold)
        downloadText.stringValue = t("Подготовка компонентов", "Preparing components")
        add(downloadText, 32, 431, 656, 38)
        transferPercent.font = .monospacedDigitSystemFont(ofSize: 28, weight: .semibold)
        transferPercent.textColor = .systemBlue; transferPercent.stringValue = "—"
        add(transferPercent, 32, 386, 170, 38)
        transferVolume.font = .monospacedDigitSystemFont(ofSize: 15, weight: .regular)
        transferVolume.alignment = .right; transferVolume.textColor = .secondaryLabelColor
        transferVolume.stringValue = ""
        add(transferVolume, 208, 392, 480, 26)
        downloadBar.style = .bar; downloadBar.isIndeterminate = true; downloadBar.minValue = 0; downloadBar.maxValue = 100
        add(downloadBar, 32, 365, 656, 17); downloadBar.startAnimation(nil)
        transferSpeed.font = .systemFont(ofSize: 13); transferSpeed.textColor = .secondaryLabelColor
        transferSpeed.stringValue = ""; add(transferSpeed, 32, 332, 656, 24)
        let separator = NSBox(frame: NSRect(x: 32, y: 319, width: 656, height: 1))
        separator.boxType = .separator; v.addSubview(separator)
        phaseIcons = []; phaseLabels = []
        let labels = [t("Проверка установленных компонентов", "Checking installed components"), t("Загрузка модели", "Downloading model"), t("Проверка целостности файла", "Verifying file integrity"), t("Установка модели", "Installing model")]
        for (index, label) in labels.enumerated() {
            let y = CGFloat(278 - index * 36)
            let icon = NSImageView(); add(icon, 32, y, 22, 22); phaseIcons.append(icon)
            let field = NSTextField(labelWithString: label)
            field.font = .systemFont(ofSize: 15); add(field, 66, y, 622, 22); phaseLabels.append(field)
        }
        checksDone = false; modelFinished = false; currentStage = 1; lastName = ""; lastCount = 0; speed = 0; lastPhase = ""
        setChecklist(active: 0)
        let note = NSTextField(wrappingLabelWithString: t("При необходимости macOS покажет системное окно авторизации.", "macOS will show an authorization dialog if needed."))
        note.textColor = .secondaryLabelColor; note.font = .systemFont(ofSize: 12); add(note, 32, 106, 656, 42)
        inventoryText = NSTextView()
        diagnosticText = ""; diagnosticPath = nil
        diagnosticsAction.title = t("Диагностика", "Diagnostics")
        diagnosticsAction.target = self; diagnosticsAction.action = #selector(showDiagnostics)
        diagnosticsAction.bezelStyle = .rounded; diagnosticsAction.isHidden = true
        add(diagnosticsAction, 32, 35, 198, 42)
        progressAction.title = t("Назад", "Back"); progressAction.target = self; progressAction.action = #selector(progressDone)
        progressAction.isEnabled = !running; progressAction.bezelStyle = .rounded
        add(progressAction, 490, 35, 198, 42)
        window.setContentSize(NSSize(width:720,height:610));window.center()
        progressView = v; window.contentView = v
    }

    func setChecklist(active: Int, failed: Bool = false) {
        for i in phaseIcons.indices {
            let done = i < active
            let current = i == active
            let name = done ? "checkmark.circle.fill" : (current ? (failed ? "exclamationmark.circle.fill" : (i == 1 ? "arrow.down.circle.fill" : "arrow.right.circle.fill")) : "circle.fill")
            phaseIcons[i].image = NSImage(systemSymbolName: name, accessibilityDescription: nil)
            phaseIcons[i].contentTintColor = done ? .systemGreen : (current ? (failed ? .systemRed : .systemBlue) : .tertiaryLabelColor)
            phaseLabels[i].textColor = done || current ? .labelColor : .secondaryLabelColor
        }
    }

    func renderTransfer(_ state: DownloadState) {
        checksDone = true
        let now = ProcessInfo.processInfo.systemUptime
        if state.name != lastName || state.received < lastCount || state.phase != lastPhase {
            lastCount = state.received; sampleTime = now; speed = 0
        } else if state.received > lastCount {
            let elapsed = max(0.1, now - sampleTime)
            let rate = Double(state.received - lastCount) / elapsed
            speed = speed > 0 ? 0.65 * speed + 0.35 * rate : rate
            lastCount = state.received; sampleTime = now
        } else if now - sampleTime > 3 { speed = 0 }
        lastName = state.name; lastPhase = state.phase
        let name = state.name == "qwen-2B.gguf" ? "Qwen3.5 2B" : (state.name == "qwen-4B.gguf" ? "Qwen3.5 4B" : (state.name == "guard.gguf" ? "Qwen3Guard" : state.name))
        let unit = t("МиБ", "MiB")
        let bytes = String(format: "%.0f", Double(max(0,state.received))/1048576)
        transferVolume.stringValue = state.total > 0 ? bytes + t(" из ", " of ") + String(format: "%.0f",Double(state.total)/1048576) + " " + unit : bytes + " " + unit
        transferSpeed.stringValue = ""
        let downloading = state.phase == "downloading"
        if downloading && state.total > 0 {
            let percent = min(99,max(0,Double(state.received)/Double(state.total)*100))
            downloadBar.stopAnimation(nil); downloadBar.isIndeterminate = false; downloadBar.doubleValue = percent
            transferPercent.stringValue = "\(Int(percent))%"
        } else {
            transferPercent.stringValue = "—"
            if !downloadBar.isIndeterminate { downloadBar.isIndeterminate = true; downloadBar.startAnimation(nil) }
        }
        switch state.phase {
        case "verifying": downloadText.stringValue = t("Проверка модели ", "Verifying ") + name; setChecklist(active: 2)
        case "installing": downloadText.stringValue = t("Установка модели ", "Installing ") + name; setChecklist(active: 3)
        case "retrying": downloadText.stringValue = t("Восстановление загрузки ", "Resuming ") + name; setChecklist(active: 1)
        case "connecting": downloadText.stringValue = t("Подключение для загрузки ", "Connecting to download ") + name; setChecklist(active: 1)
        default:
            downloadText.stringValue = t("Загрузка ", "Downloading ") + name; setChecklist(active: 1)
            if speed > 0 {
                transferSpeed.stringValue = String(format:"%.1f",speed/1048576) + " " + t("МиБ/с","MiB/s")
                if state.total > state.received {
                    let seconds = (Double(state.total-state.received)/speed).rounded(.up)
                    if seconds.isFinite && seconds < 86400 {
                        let time = Int(seconds)
                        transferSpeed.stringValue += t("  •  Осталось примерно ", "  •  About ") + (time >= 60 ? "\(time/60) " + t("мин ","min ") : "") + "\(time%60) " + t("сек","sec")
                    }
                }
            }
        }
    }

    @objc func showDiagnostics() {
        let alert = NSAlert()
        alert.messageText = t("Подробности ошибки установки", "Installation error details")
        alert.informativeText = diagnosticPath.map { t("Журнал сохранён: ", "Log saved: ") + $0.path } ?? t("Скопируйте диагностику для поддержки.", "Copy diagnostics for support.")
        let scroll = NSScrollView(frame: NSRect(x: 0, y: 0, width: 580, height: 250))
        scroll.hasVerticalScroller = true; scroll.borderType = .bezelBorder
        let view = NSTextView(frame: scroll.bounds); view.isEditable = false
        view.isVerticallyResizable = true; view.autoresizingMask = [.width]
        view.font = .monospacedSystemFont(ofSize: 11, weight: .regular)
        view.string = diagnosticText; scroll.documentView = view; alert.accessoryView = scroll
        alert.addButton(withTitle: t("Скопировать", "Copy"))
        alert.addButton(withTitle: t("Закрыть", "Close"))
        if alert.runModal() == .alertFirstButtonReturn {
            NSPasteboard.general.clearContents(); NSPasteboard.general.setString(diagnosticText, forType: .string)
        }
    }

    func updateProgress() {
        guard let dir = progressDir else { return }
        func read(_ file: String) -> String? { try? String(contentsOf: dir.appendingPathComponent(file), encoding: .utf8) }
        if let status = read("exit"), let rc = Int(status.trimmingCharacters(in: .whitespacesAndNewlines)) {
            if let line = read("stage"), let step = Int(line.split(separator: "\t", maxSplits: 1).first ?? "") {
                currentStage = min(step,5)
                let completed = max(0,min(4,step-1))
                stageBar.doubleValue = Double(completed); overallPercent.stringValue = "\(completed*20)%"
            }
            running = false; installSucceeded = rc == 0
            progressTimer?.invalidate(); progressTimer = nil
            downloadBar.stopAnimation(nil); downloadBar.isIndeterminate = false
            if rc == 0 {
                stageBar.doubleValue = 5; downloadBar.doubleValue = 100
                overallPercent.stringValue = "100%"; transferPercent.stringValue = "100%"; transferVolume.stringValue = ""; transferSpeed.stringValue = ""; setChecklist(active: 4)
                stageText.stringValue = t("Установка завершена", "Installation complete")
                downloadText.stringValue = t("Open WebUI готов к первичной настройке родителем.", "Open WebUI is ready for initial parent configuration.")
            } else {
                downloadBar.doubleValue = 0
                transferPercent.stringValue = "—"; transferSpeed.stringValue = ""; transferVolume.stringValue = ""
                if currentStage > 1 { setChecklist(active: 4) }
                else { setChecklist(active: checksDone ? (lastPhase == "verifying" ? 2 : lastPhase == "installing" ? 3 : 1) : 0, failed: true) }
                stageText.stringValue = t("Установка остановлена • этап \(currentStage) из 5", "Installation stopped • stage \(currentStage) of 5")
                switch currentStage {
                case 2: downloadText.stringValue = t("Не удалось подготовить Open WebUI", "Could not prepare Open WebUI")
                case 3: downloadText.stringValue = t("Не удалось настроить локальную учётную запись", "Could not configure local account")
                case 4: downloadText.stringValue = t("Не удалось подготовить поиск по учебникам", "Could not prepare document search")
                case 5: downloadText.stringValue = t("Не удалось запустить учебный чат", "Could not start the learning chat")
                default: downloadText.stringValue = t("Не удалось установить компоненты", "Could not install components")
                }
                transferSpeed.stringValue = t("Скачанные файлы сохранены. Откройте диагностику или повторите.", "Downloaded files retained. Open diagnostics or retry.")
                diagnosticsAction.isHidden = false
            }
            progressAction.title = installSucceeded ? t("Открыть чат", "Open chat") : t("Повторить", "Retry")
            progressAction.isEnabled = true
            if rc != 0 {
                let log = read("install.log") ?? t("Системная авторизация отменена или журнал недоступен.", "Authorization cancelled or log unavailable.")
                diagnosticText = "StudyTutor 0.8.9 • Stage \(currentStage) • Exit \(rc)\n" + log
                // Keep diagnostics locally, never upload them automatically.
                let folder = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Logs/StudyTutor")
                do {
                    try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
                    let file = folder.appendingPathComponent("install-\(UUID().uuidString).log")
                    try diagnosticText.write(to: file, atomically: true, encoding: .utf8)
                    try FileManager.default.setAttributes([.posixPermissions: 0o600], ofItemAtPath: file.path)
                    diagnosticPath = file
                } catch {}
            }
            try? FileManager.default.removeItem(at: dir); progressDir = nil
            return
        }
        if let line = read("stage") {
            let fields = line.trimmingCharacters(in: .newlines).split(separator: "\t", maxSplits: 1)
            if fields.count == 2, let step = Int(fields[0]) {
                currentStage = min(step,5)
                let completed = max(0,min(4,step-1))
                stageBar.doubleValue = Double(completed); overallPercent.stringValue = "\(completed*20)%"
                if step > 1 { checksDone = true; modelFinished = true; setChecklist(active: 4) }
                stageText.stringValue = t("Этап \(min(step,5)) из 5 — ", "Stage \(min(step,5)) of 5 — ") + String(fields[1])
            }
        }
        if let inventory = read("inventory"), inventoryText.string != inventory { inventoryText.string = inventory }
        if let raw = read("download.json"), let data = raw.data(using: .utf8),
           let state = try? JSONDecoder().decode(DownloadState.self, from: data) {
            renderTransfer(state)
            return
        }
        if !lastName.isEmpty { modelFinished = true }
        if modelFinished { setChecklist(active: 4) }
        else if read("plan") != nil { checksDone = true; setChecklist(active: 1) }
        if let line = read("stage"), let label = line.split(separator: "\t", maxSplits: 1).last {
            downloadText.stringValue = String(label).trimmingCharacters(in: .newlines)
        }
        transferPercent.stringValue = "—"; transferVolume.stringValue = ""; transferSpeed.stringValue = ""
        if !downloadBar.isIndeterminate { downloadBar.isIndeterminate = true; downloadBar.startAnimation(nil) }
    }

    func openDesktop() {
        if let desktop=desktop {desktop.showChat();return}
        let path="/Library/Application Support/StudyTutor/language"
        let saved=(try? String(contentsOfFile:path,encoding:.utf8))?.trimmingCharacters(in:.whitespacesAndNewlines) ?? language
        window?.orderOut(nil)
        let session=DesktopSession(language:saved)
        desktop=session
        session.open()
    }
    @objc func progressDone() {
        if installSucceeded { openDesktop() }
        else { window.contentView = content; refresh() }
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool {
        if installSucceeded { openDesktop(); return false }
        return !running
    }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        if running { return .terminateCancel }
        if let desktop=desktop, !desktop.allowQuit { desktop.quit(); return .terminateCancel }
        if installSucceeded && desktop == nil {
            if DesktopSession.command(["stop"]).0 { installSucceeded=false; return .terminateNow }
            let alert=NSAlert(); alert.messageText=t("Не удалось остановить службы","Could not stop services"); alert.runModal()
            return .terminateCancel
        }
        return .terminateNow
    }
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if let desktop=desktop {desktop.showChat();return false}
        window?.makeKeyAndOrderFront(nil);return true
    }

    func capture(_ folder: String, _ filename: String, view: NSView? = nil) {
        let target = view ?? content!
        target.layoutSubtreeIfNeeded(); target.displayIfNeeded()
        guard let bitmap = target.bitmapImageRepForCachingDisplay(in: target.bounds) else { exit(2) }
        target.cacheDisplay(in: target.bounds, to: bitmap)
        guard let png = bitmap.representation(using: .png, properties: [:]) else { exit(2) }
        do {
            try FileManager.default.createDirectory(atPath: folder, withIntermediateDirectories: true)
            try png.write(to: URL(fileURLWithPath: folder).appendingPathComponent(filename))
        } catch { fputs("Screenshot failed: \(error)\n", stderr); exit(2) }
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { desktop == nil && !installSucceeded }
}
if CommandLine.arguments.contains("--self-test-install-policy") {
    precondition(Wizard.automaticProfile(8)=="2B")
    precondition(Wizard.automaticProfile(12)=="2B")
    precondition(Wizard.automaticProfile(16)=="4B")
    precondition(Wizard.automaticProfile(32)=="4B")
    print("macOS automatic model policy verified")
    exit(0)
}
let app = NSApplication.shared
let delegate = Wizard()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
