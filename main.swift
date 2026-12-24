import Cocoa
import WebKit

class Studio: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKDownloadDelegate {
    let server = Process()
    let window = NSWindow(contentRect: NSRect(x:0,y:0,width:1140,height:820), styleMask:[.titled,.closable,.resizable,.miniaturizable], backing:.buffered,defer:false)
    func applicationDidFinishLaunching(_ notification: Notification) {
        let root = Bundle.main.resourceURL!
        let pipe = Pipe()
        let runtime = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/LocalScribe/runtime")
        if FileManager.default.fileExists(atPath: root.appendingPathComponent("uv.lock").path) {
            let sync = Process()
            sync.executableURL = URL(fileURLWithPath: "/opt/homebrew/bin/uv")
            sync.arguments = ["sync", "--frozen", "--project", root.path, "--python", "3.10"]
            var environment = ProcessInfo.processInfo.environment
            environment["UV_PROJECT_ENVIRONMENT"] = runtime.appendingPathComponent(".venv").path
            sync.environment = environment
            do {
                try sync.run()
                sync.waitUntilExit()
                if sync.terminationStatus != 0 { throw CocoaError(.fileReadUnknown) }
            } catch {
                NSAlert(error: error).runModal()
                NSApp.terminate(nil)
                return
            }
        }
        server.executableURL = runtime.appendingPathComponent(".venv/bin/python")
        server.arguments = [root.appendingPathComponent("scripts/studio.py").path]
        var env = ProcessInfo.processInfo.environment
        env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
        env["STUDIO_APP"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        server.environment = env
        server.standardOutput = pipe
        let view = WKWebView()
        view.navigationDelegate = self
        window.contentView = view
        window.title = "LocalScribe"
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        do {
            try server.run()
            let data = pipe.fileHandleForReading.availableData
            guard let host = String(data:data,encoding:.utf8)?.components(separatedBy:"\n").first, host.hasPrefix("127.0.0.1:"), let url = URL(string:"http://"+host+"/") else { throw CocoaError(.fileReadUnknown) }
            view.load(URLRequest(url:url))
            pipe.fileHandleForReading.readabilityHandler = { handle in
                if handle.availableData.isEmpty {handle.readabilityHandler = nil}
            }
        } catch {
            NSAlert(error:error).runModal()
            NSApp.terminate(nil)
        }
    }
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy)->Void) {
        decisionHandler(action.shouldPerformDownload || action.request.url?.scheme == "blob" ? .download : .allow)
    }
    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) { download.delegate = self }
    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String, completionHandler: @escaping (URL?) -> Void) {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = suggestedFilename
        panel.begin { result in completionHandler(result == .OK ? panel.url : nil) }
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool { true }
    func applicationWillTerminate(_ notification:Notification) { if server.isRunning {server.terminate()} }
}
let app = NSApplication.shared
let studio = Studio()
app.delegate = studio
app.setActivationPolicy(.regular)
let menu = NSMenu()
let submenu = NSMenu()
menu.addItem(withTitle:"LocalScribe",action:nil,keyEquivalent:"").submenu = submenu
submenu.addItem(withTitle:"LocalScribe’dan çık",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
let edit = menu.addItem(withTitle:"Düzen",action:nil,keyEquivalent:"")
edit.submenu = NSMenu(title:"Düzen")
edit.submenu?.addItem(withTitle:"Kopyala",action:Selector(("copy:")),keyEquivalent:"c")
edit.submenu?.addItem(withTitle:"Tümünü seç",action:Selector(("selectAll:")),keyEquivalent:"a")
app.mainMenu = menu
app.run()
