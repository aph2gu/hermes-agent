// Synthetic AppKit fixture for disposable macOS CI only. No network, no user data.
// Usage: CUAWaitFixture <case>   case in: ready missing partial duplicate renamed plain baseline
// Every native button handler appends "click <title>" to $FIXTURE_LOG, so the
// harness can verify which control really received input, independent of Hermes.
import AppKit

let logPath = ProcessInfo.processInfo.environment["FIXTURE_LOG"] ?? "/tmp/cuawait-fixture.log"
let mode = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "ready"

func log(_ s: String) {
    let line = "\(Date().timeIntervalSince1970) \(s)\n"
    if let h = FileHandle(forWritingAtPath: logPath) { h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); h.closeFile() }
    else { FileManager.default.createFile(atPath: logPath, contents: line.data(using: .utf8)) }
}

class Delegate: NSObject, NSApplicationDelegate {
    var window: NSWindow!
    var start: NSButton!
    func applicationDidFinishLaunching(_ n: Notification) {
        let menu = NSMenu(); let appItem = NSMenuItem(); menu.addItem(appItem)
        let appMenu = NSMenu(); appMenu.addItem(withTitle: "Quit", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu
        NSApp.mainMenu = menu
        window = NSWindow(contentRect: NSRect(x: 240, y: 240, width: 500, height: 240),
                          styleMask: [.titled, .closable], backing: .buffered, defer: false)
        window.title = "Label wait fixture"
        start = NSButton(title: "Start", target: self, action: #selector(tap(_:)))
        start.frame = NSRect(x: 40, y: 120, width: 420, height: 70)
        window.contentView!.addSubview(start)
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        log("ready mode=\(mode) pid=\(ProcessInfo.processInfo.processIdentifier) wid=\(window.windowNumber)")
    }
    @objc func tap(_ s: NSButton) {
        log("click \(s.title)")
        guard s === start, s.title == "Start" else { return }
        s.title = "Loading Ready"
        if mode == "renamed" { window.title = "Other document" }
        if mode == "partial" { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.9) {
            self.start.title = "Ready"
            if mode == "duplicate" {
                let twin = NSButton(title: "Ready", target: self, action: #selector(self.tap(_:)))
                twin.frame = NSRect(x: 40, y: 30, width: 420, height: 60)
                self.window.contentView!.addSubview(twin)
            }
            log("label Ready shown mode=\(mode)")
        }
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let d = Delegate(); app.delegate = d
app.run()
