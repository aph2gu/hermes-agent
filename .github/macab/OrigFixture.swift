// Synthetic AppKit fixture for disposable CI only. Logs native handler receipts.
import AppKit

let logPath = ProcessInfo.processInfo.environment["FIXTURE_LOG"] ?? "/tmp/cua8-fixture.log"
func log(_ s: String) {
    let line = "\(Date().timeIntervalSince1970) \(s)\n"
    if let h = FileHandle(forWritingAtPath: logPath) { h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); h.closeFile() }
    else { FileManager.default.createFile(atPath: logPath, contents: line.data(using: .utf8)) }
}

class Delegate: NSObject, NSApplicationDelegate, NSTextFieldDelegate {
    var window: NSWindow!
    var counts = ["Alpha": 0, "Bravo": 0]
    let field = NSTextField(string: "seed-text")
    func applicationDidFinishLaunching(_ n: Notification) {
        let menu = NSMenu(); let appItem = NSMenuItem(); menu.addItem(appItem)
        let appMenu = NSMenu(); appMenu.addItem(withTitle: "Quit", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        appItem.submenu = appMenu
        let editItem = NSMenuItem(); menu.addItem(editItem)
        let edit = NSMenu(title: "Edit")
        edit.addItem(withTitle: "Select All", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        editItem.submenu = edit
        NSApp.mainMenu = menu
        window = NSWindow(contentRect: NSRect(x: 240, y: 240, width: 420, height: 220),
                          styleMask: [.titled, .closable], backing: .buffered, defer: false)
        window.title = "CUA8 Fixture"
        let v = window.contentView!
        for (i, name) in ["Alpha", "Bravo"].enumerated() {
            let b = NSButton(title: name, target: self, action: #selector(tap(_:)))
            b.frame = NSRect(x: 30 + i * 220, y: 140, width: 140, height: 40)
            v.addSubview(b)
        }
        for i in 0..<2 {
            let b = NSButton(title: "Delta", target: self, action: #selector(tapDelta(_:)))
            b.tag = i + 1
            b.frame = NSRect(x: 30 + i * 220, y: 98, width: 140, height: 32)
            v.addSubview(b)
        }
        let e = NSButton(title: "Echo" + String(repeating: "L", count: 600), target: self, action: #selector(tapEcho(_:)))
        e.frame = NSRect(x: 30, y: 10, width: 360, height: 30)
        v.addSubview(e)
        field.frame = NSRect(x: 30, y: 60, width: 360, height: 28)
        field.delegate = self
        v.addSubview(field)
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        log("ready pid=\(ProcessInfo.processInfo.processIdentifier) wid=\(window.windowNumber)")
    }
    @objc func tap(_ s: NSButton) { counts[s.title, default: 0] += 1; log("click \(s.title) count=\(counts[s.title]!)") }
    @objc func tapDelta(_ s: NSButton) { counts["Delta", default: 0] += 1; log("click Delta tag=\(s.tag) count=\(counts["Delta"]!)") }
    @objc func tapEcho(_ s: NSButton) { counts["Echo", default: 0] += 1; log("click Echo len=\(s.title.count) count=\(counts["Echo"]!)") }
    func controlTextDidChange(_ n: Notification) { log("text \(field.stringValue)") }
}

let app = NSApplication.shared
app.setActivationPolicy(.regular)
let d = Delegate(); app.delegate = d
app.run()
