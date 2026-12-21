// Synthetic AppKit fixture for the supplemental edit -> click another button -> write-same-field case.
// Disposable macOS CI only. The receiver logs every button handler ("click <title>") and polls the
// field's real stringValue every 50 ms ("value <text>"), so AX writes that skip delegate callbacks
// are still verified at the receiver.
import AppKit

let logPath = ProcessInfo.processInfo.environment["FIXTURE_LOG"] ?? "/tmp/cuaedit-fixture.log"

func log(_ s: String) {
    let line = "\(Date().timeIntervalSince1970) \(s)\n"
    if let h = FileHandle(forWritingAtPath: logPath) { h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); h.closeFile() }
    else { FileManager.default.createFile(atPath: logPath, contents: line.data(using: .utf8)) }
}

class Delegate: NSObject, NSApplicationDelegate, NSTextFieldDelegate {
    var window: NSWindow!
    let field = NSTextField(string: "seed-text")
    var last = ""
    func applicationDidFinishLaunching(_ n: Notification) {
        let menu = NSMenu(); let appItem = NSMenuItem(); menu.addItem(appItem)
        let appMenu = NSMenu(); appMenu.addItem(withTitle: "Quit", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu
        NSApp.mainMenu = menu
        window = NSWindow(contentRect: NSRect(x: 240, y: 240, width: 420, height: 200),
                          styleMask: [.titled, .closable], backing: .buffered, defer: false)
        window.title = "Edit fixture"
        let v = window.contentView!
        for (i, name) in ["Alpha", "Bravo"].enumerated() {
            let b = NSButton(title: name, target: self, action: #selector(tap(_:)))
            b.frame = NSRect(x: 30 + i * 220, y: 120, width: 140, height: 40)
            v.addSubview(b)
        }
        field.frame = NSRect(x: 30, y: 50, width: 360, height: 28)
        field.delegate = self
        v.addSubview(field)
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        last = field.stringValue
        log("ready pid=\(ProcessInfo.processInfo.processIdentifier) wid=\(window.windowNumber)")
        log("value \(last)")
        Timer.scheduledTimer(withTimeInterval: 0.05, repeats: true) { _ in
            let now = self.field.currentEditor()?.string ?? self.field.stringValue
            if now != self.last { self.last = now; log("value \(now)") }
        }
    }
    @objc func tap(_ s: NSButton) { log("click \(s.title)") }
    func controlTextDidChange(_ n: Notification) { log("text \(field.stringValue)") }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let d = Delegate(); app.delegate = d
app.run()
