import AppKit
import Foundation
import WebKit

// The web interface runs inside the app. No model or service runs with GUI-user
// permissions: the installed controller only accepts start/stop/status.
final class DesktopSession: NSObject, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate {
    let base = "/Library/Application Support/StudyTutor/"
    let local = URL(string: "http://127.0.0.1:8080/")!
    let prefs = UserDefaults.standard
    let language: String
    var window: NSWindow!
    var web: WKWebView!
    var status = NSTextField(labelWithString: "")
    var tray: NSStatusItem!
    var stateItem: NSMenuItem!
    var memoryItem: NSMenuItem!
    var backgroundItem: NSMenuItem!
    var idleItem: NSMenuItem!
    var autoItem: NSMenuItem!
    var timer: Timer?
    var operation = false
    var polling = false
    var quitting = false
    var allowQuit = false
    var state = "unknown"
    var hiddenSince: Date?
    var loaded = false
    var auto = false
    var memory = 0
    var gatewayVersion = "—"
    var mainModel = "—"
    var speechModel = "—"
    var phase = "idle"
    var version:String { Bundle.main.object(forInfoDictionaryKey:"CFBundleShortVersionString") as? String ?? "—" }

    init(language: String) {
        self.language = language
        super.init()
    }
    func t(_ ru: String,_ en: String)->String { language == "en" ? en : ru }

    static func command(_ args: [String])->(Bool,String) {
        let p=Process(), pipe=Pipe()
        p.executableURL=URL(fileURLWithPath:"/Library/Application Support/StudyTutor/studytutor-control")
        p.arguments=args;p.standardOutput=pipe;p.standardError=pipe;p.standardInput=FileHandle.nullDevice
        do {
            try p.run()
            let data=pipe.fileHandleForReading.readDataToEndOfFile()
            p.waitUntilExit()
            return (p.terminationStatus==0,String(data:data,encoding:.utf8)?.trimmingCharacters(in:.whitespacesAndNewlines) ?? "")
        } catch { return (false,error.localizedDescription) }
    }
    static func health(_ port: Int)->[String:Any]? {
        let p=Process(), pipe=Pipe()
        p.executableURL=URL(fileURLWithPath:"/usr/bin/curl")
        p.arguments=["--noproxy","*","-fsS","--max-time","2","http://127.0.0.1:\(port)/health"]
        p.standardOutput=pipe;p.standardError=FileHandle.nullDevice;p.standardInput=FileHandle.nullDevice
        do {
            try p.run()
            let data=pipe.fileHandleForReading.readDataToEndOfFile();p.waitUntilExit()
            guard p.terminationStatus==0 else {return nil}
            return (try? JSONSerialization.jsonObject(with:data)) as? [String:Any]
        } catch {return nil}
    }
    func item(_ title:String,_ action:Selector,_ key:String="")->NSMenuItem {
        let i=NSMenuItem(title:title,action:action,keyEquivalent:key);i.target=self;return i
    }
    func open() {
        let config=WKWebViewConfiguration()
        config.websiteDataStore = .default()
        web=WKWebView(frame:.zero,configuration:config)
        web.navigationDelegate=self;web.uiDelegate=self
        web.allowsBackForwardNavigationGestures=true
        window=NSWindow(contentRect:NSRect(x:0,y:0,width:1120,height:760),
                        styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
        window.title="StudyTutor "+version;window.minSize=NSSize(width:680,height:480)
        window.delegate=self;window.isReleasedWhenClosed=false
        window.contentView=web;window.center()
        tray=NSStatusBar.system.statusItem(withLength:NSStatusItem.squareLength)
        tray.button?.image=NSImage(systemSymbolName:"graduationcap.fill",accessibilityDescription:"StudyTutor")
        let menu=NSMenu()
        menu.autoenablesItems=false
        stateItem=NSMenuItem(title:"StudyTutor",action:nil,keyEquivalent:"");stateItem.isEnabled=false;menu.addItem(stateItem)
        memoryItem=NSMenuItem(title:"",action:nil,keyEquivalent:"");memoryItem.isEnabled=false;menu.addItem(memoryItem)
        menu.addItem(.separator());menu.addItem(item(t("О программе","About StudyTutor"),#selector(about)))
        menu.addItem(item(t("Открыть чат","Open chat"),#selector(showChat)))
        menu.addItem(item(t("Обновить чат","Reload chat"),#selector(reloadChat)))
        menu.addItem(item(t("Остановить генерацию","Stop generation"),#selector(cancelGeneration)))
        menu.addItem(item(t("Перезапустить службы","Restart services"),#selector(restart)))
        menu.addItem(.separator())
        backgroundItem=item(t("Работать в фоне при закрытии окна","Keep running when window closes"),#selector(toggleBackground));menu.addItem(backgroundItem)
        idleItem=item(t("Останавливать в фоне при бездействии","Stop after background inactivity"),#selector(toggleIdle));menu.addItem(idleItem)
        menu.addItem(item(t("Интервал бездействия…","Idle interval…"),#selector(idleInterval)))
        autoItem=item(t("Автозапуск служб при включении Mac","Start services at Mac boot"),#selector(toggleAuto));menu.addItem(autoItem)
        menu.addItem(.separator())
        menu.addItem(item(t("Обновление / восстановление","Update / repair"),#selector(update)))
        menu.addItem(item(t("Диагностика","Diagnostics"),#selector(diagnostics)))
        menu.addItem(.separator());menu.addItem(item(t("Полностью завершить StudyTutor","Quit StudyTutor completely"),#selector(quit),"q"))
        tray.menu=menu
        let main=NSMenu(), appItem=NSMenuItem(), editItem=NSMenuItem()
        main.addItem(appItem);main.addItem(editItem)
        let appMenu=NSMenu(title:"StudyTutor")
        appMenu.addItem(item(t("О программе","About StudyTutor"),#selector(about)))
        appMenu.addItem(.separator())
        appMenu.addItem(item(t("Открыть чат","Open chat"),#selector(showChat)))
        appMenu.addItem(item(t("Обновить чат","Reload chat"),#selector(reloadChat),"r"))
        appMenu.addItem(item(t("Остановить генерацию","Stop generation"),#selector(cancelGeneration),"."))
        appMenu.addItem(item(t("Перезапустить службы","Restart services"),#selector(restart)))
        appMenu.addItem(item(t("Обновление / восстановление","Update / repair"),#selector(update)))
        appMenu.addItem(item(t("Диагностика","Diagnostics"),#selector(diagnostics)))
        appMenu.addItem(.separator())
        appMenu.addItem(item(t("Завершить StudyTutor","Quit StudyTutor"),#selector(quit),"q"))
        appItem.submenu=appMenu
        let edit=NSMenu(title:t("Правка","Edit"))
        for (title,action,key) in [(t("Вырезать","Cut"),"cut:","x"),(t("Копировать","Copy"),"copy:","c"),(t("Вставить","Paste"),"paste:","v"),(t("Выбрать всё","Select All"),"selectAll:","a")] {
            edit.addItem(NSMenuItem(title:title,action:NSSelectorFromString(action),keyEquivalent:key))
        }
        editItem.submenu=edit;NSApp.mainMenu=main
        timer=Timer.scheduledTimer(withTimeInterval:2,repeats:true){[weak self] _ in self?.poll()}
        window.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)
        refresh();start()
    }
    func refresh() {
        let text:String
        if operation {text=t("Управление службами…","Managing services…")}
        else if state=="running" {text=t("Службы запущены","Services running")}
        else if state=="stopped" {text=t("Службы остановлены","Services stopped")}
        else {text=t("Службы недоступны / не все остановлены","Services unavailable / partially running")}
        let stages=["checking_input":t("Проверяю вопрос…","Checking question…"),"generating":t("Формирую ответ…","Generating answer…"),"checking_output":t("Проверяю ответ…","Checking answer…"),"displaying":t("Показываю ответ…","Displaying answer…")]
        let activity=stages[phase] ?? text
        window.title="StudyTutor "+version+(operation || phase != "idle" || state != "running" ? " — "+(operation ? text : activity) : "")
        stateItem.title="StudyTutor "+version+" — "+activity;memoryItem.title=t("Память служб (RSS): ","Service memory (RSS): ")+String(memory)+" MiB"
        tray.button?.contentTintColor=state=="running" ? .systemGreen : .secondaryLabelColor
        backgroundItem.state=prefs.bool(forKey:"background") ? .on : .off
        idleItem.state=prefs.bool(forKey:"idleStop") ? .on : .off
        autoItem.state=auto ? .on : .off
    }
    func poll() {
        guard !polling && !operation else{return}
        polling=true
        DispatchQueue.global(qos:.utility).async { [weak self] in
            guard let self=self else{return}
            let (ok,result)=Self.command(["status"])
            let parts=result.split(separator:" ")
            let gateway=Self.health(8765)
            let busy=gateway?["busy"] as? Bool
            let ready=gateway?["ok"] as? Bool == true && Self.health(8080)?["status"] as? Bool == true
            DispatchQueue.main.async {
                self.polling=false
                guard !self.operation else{return}
                if ok && parts.count==3 {
                    self.state=String(parts[0])=="running" && !ready ? "partial" : String(parts[0]);self.memory=Int(parts[1]) ?? 0;self.auto=parts[2]=="1"
                }else{self.state="unknown"}
                self.gatewayVersion=gateway?["gateway_version"] as? String ?? "—"
                self.mainModel=gateway?["main_model"] as? String ?? "—"
                self.speechModel=gateway?["speech_model"] as? String ?? "—"
                self.phase=gateway?["phase"] as? String ?? "idle"
                self.refresh()
                let minutes=max(1,self.prefs.object(forKey:"idleMinutes") as? Int ?? 10)
                if self.state=="running",self.prefs.bool(forKey:"background"),self.prefs.bool(forKey:"idleStop"),let since=self.hiddenSince,
                   Date().timeIntervalSince(since)>=Double(minutes*60),busy==false {
                    self.stop(quit:false)
                }
            }
        }
    }
    func start(){
        guard !operation else{return}
        operation=true;refresh()
        DispatchQueue.global(qos:.userInitiated).async { [weak self] in
            guard let self=self else{return}
            let (ok,message)=Self.command(["start"])
            var ready=false
            if ok {
                for _ in 0..<90 {
                    if Self.health(8765)?["ok"] as? Bool == true,
                       Self.health(8080)?["status"] as? Bool == true {ready=true;break}
                    Thread.sleep(forTimeInterval:2)
                }
            }
            DispatchQueue.main.async {
                self.operation=false
                if ready {
                    self.state="running";self.loaded=true;self.web.load(URLRequest(url:self.local))
                }else{
                    self.state="unknown";self.alert(self.t("Не удалось запустить StudyTutor","Could not start StudyTutor"),message)
                }
                self.refresh();self.poll()
            }
        }
    }
    func stop(quit:Bool,then:(()->Void)?=nil){
        guard !operation else{return}
        operation=true;refresh()
        web.stopLoading()
        DispatchQueue.global(qos:.userInitiated).async { [weak self] in
            let (ok,message)=Self.command(["stop"])
            DispatchQueue.main.async {
                guard let self=self else{return}
                self.operation=false
                if ok{
                    self.state="stopped";self.memory=0;self.loaded=false
                    self.web.stopLoading();self.web.loadHTMLString("<html></html>",baseURL:nil)
                    self.refresh()
                    if let then=then{then()}
                    else if quit{self.allowQuit=true;NSApp.terminate(nil)}
                }else{
                    self.quitting=false;self.state="partial";self.refresh()
                    self.alert(self.t("Не все службы остановлены","Some services remain running"),message)
                }
            }
        }
    }
    func alert(_ title:String,_ detail:String){
        let a=NSAlert();a.messageText=title;a.informativeText=detail;a.runModal()
    }
    @objc func showChat(){
        hiddenSince=nil;window.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)
        if state != "running" || !loaded {start()}
    }
    @objc func reloadChat(){if state=="running" && loaded{web.reload()}else{start()}}
    @objc func restart(){stop(quit:false){[weak self] in self?.start()}}
    @objc func quit(){
        if quitting || operation{return}
        quitting=true;stop(quit:true)
    }
    @objc func toggleBackground(){prefs.set(!prefs.bool(forKey:"background"),forKey:"background");refresh()}
    @objc func toggleIdle(){
        if !prefs.bool(forKey:"idleStop"){
            let a=NSAlert();a.messageText=t("Остановка в фоне","Background stop")
            a.informativeText=t("Останавливает все учебные службы после выбранного интервала скрытого окна, если шлюз не генерирует ответ. Фоновые загрузки документов могут прерваться.","Stops all study services after the selected hidden-window interval if the gateway is not generating. Background document imports may be interrupted.")
            a.addButton(withTitle:t("Включить","Enable"));a.addButton(withTitle:t("Отмена","Cancel"))
            if a.runModal() != .alertFirstButtonReturn{return}
        }
        prefs.set(!prefs.bool(forKey:"idleStop"),forKey:"idleStop");refresh()
    }
    @objc func idleInterval(){
        let a=NSAlert();a.messageText=t("Остановка в фоне через","Background stop after")
        let picker=NSPopUpButton(frame:NSRect(x:0,y:0,width:180,height:28))
        let values=[1,5,10,15,30]
        picker.addItems(withTitles:values.map{String($0)+t(" мин"," min")})
        picker.selectItem(at:values.firstIndex(of:prefs.object(forKey:"idleMinutes") as? Int ?? 10) ?? 2)
        a.accessoryView=picker;a.addButton(withTitle:"OK");a.addButton(withTitle:t("Отмена","Cancel"))
        if a.runModal() == .alertFirstButtonReturn{prefs.set(values[picker.indexOfSelectedItem],forKey:"idleMinutes")}
    }
    @objc func toggleAuto(){
        let arg=auto ? "--auto-off":"--auto-on"
        let p=Process()
        p.executableURL=URL(fileURLWithPath:"/usr/bin/osascript")
        p.arguments=["-e","on run argv","-e","do shell script (quoted form of (item 1 of argv) & \" \" & quoted form of (item 2 of argv)) with administrator privileges","-e","end run",base+"studytutor-control",arg]
        do{try p.run();p.waitUntilExit();poll()}catch{alert(t("Не удалось изменить автозапуск","Could not change autostart"),error.localizedDescription)}
    }
    @objc func cancelGeneration(){
        DispatchQueue.global(qos:.userInitiated).async {
            let p=Process()
            p.executableURL=URL(fileURLWithPath:"/usr/bin/curl")
            p.arguments=["--noproxy","*","-fsS","--max-time","5","-H","Content-Type: application/json","-d","{}","http://127.0.0.1:8765/cancel"]
            p.standardOutput=FileHandle.nullDevice;p.standardError=FileHandle.nullDevice
            do{try p.run();p.waitUntilExit()}catch{}
        }
    }
    @objc func about(){
        alert("StudyTutor "+version,t("Версия шлюза: ","Gateway version: ")+gatewayVersion+"\n"+t("Основная модель: ","Main model: ")+mainModel+"\nWhisper: "+speechModel+"\n"+t("Оперативная память: ","RAM: ")+String(ProcessInfo.processInfo.physicalMemory/1073741824)+" GiB\n"+t("Интернет: выключен по умолчанию","Internet: off by default"))
    }
    @objc func diagnostics(){
        alert("StudyTutor "+version,t("Версия шлюза: ","Gateway version: ")+gatewayVersion+"\n"+t("Состояние: ","State: ")+state+"\nRSS: \(memory) MiB\n"+t("RSS — приблизительная сумма резидентной памяти служб, без отдельного учёта GPU.","RSS is an approximate sum of resident service memory, not separate GPU usage.")+"\n"+t("Журналы установки: ~/Library/Logs/StudyTutor","Installer logs: ~/Library/Logs/StudyTutor"))
    }
    @objc func update(){
        guard let script=Bundle.main.resourceURL?.appendingPathComponent("Update.command") else{return}
        stop(quit:false){[weak self] in
            guard let self=self else{return}
            let p=Process();p.executableURL=URL(fileURLWithPath:"/bin/bash");p.arguments=[script.path]
            do{try p.run();self.allowQuit=true;NSApp.terminate(nil)}
            catch{self.alert(self.t("Не удалось открыть обновление","Could not launch update"),error.localizedDescription)}
        }
    }
    func windowShouldClose(_ sender:NSWindow)->Bool {
        if prefs.bool(forKey:"background"){hiddenSince=Date();sender.orderOut(nil)}
        else{quit()}
        return false
    }
    func windowDidMiniaturize(_ notification:Notification){hiddenSince=Date()}
    func windowDidDeminiaturize(_ notification:Notification){hiddenSince=nil;if !loaded{start()}}
    func allowed(_ url:URL?)->Bool{
        guard let u=url else{return false}
        return u.scheme=="http" && u.host=="127.0.0.1" && u.port==8080
    }
    func webView(_ webView:WKWebView,decidePolicyFor action:WKNavigationAction,decisionHandler:@escaping(WKNavigationActionPolicy)->Void){
        let url=action.request.url
        decisionHandler(allowed(url)||url?.absoluteString=="about:blank" ? .allow:.cancel)
    }
    func webView(_ webView:WKWebView,createWebViewWith configuration:WKWebViewConfiguration,for navigationAction:WKNavigationAction,windowFeatures:WKWindowFeatures)->WKWebView?{
        if allowed(navigationAction.request.url){webView.load(navigationAction.request)}
        return nil
    }
    func webView(_ webView:WKWebView,runOpenPanelWith parameters:WKOpenPanelParameters,initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping([URL]?)->Void){
        guard allowed(frame.request.url) else{completionHandler(nil);return}
        let panel=NSOpenPanel();panel.allowsMultipleSelection=parameters.allowsMultipleSelection
        panel.canChooseFiles=true;panel.canChooseDirectories=parameters.allowsDirectories
        panel.beginSheetModal(for:window){response in completionHandler(response == .OK ? panel.urls:nil)}
    }
    func webView(_ webView:WKWebView,requestMediaCapturePermissionFor origin:WKSecurityOrigin,initiatedByFrame frame:WKFrameInfo,type:WKMediaCaptureType,decisionHandler:@escaping(WKPermissionDecision)->Void){
        decisionHandler(origin.host=="127.0.0.1" && origin.port==8080 && type == .microphone && frame.isMainFrame ? .prompt:.deny)
    }
}
