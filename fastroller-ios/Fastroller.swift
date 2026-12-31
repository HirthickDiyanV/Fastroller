import SwiftUI
import Network
import CoreMotion
import WebKit
import Darwin

@main
struct FastrollerApp: App {
    @StateObject private var pad = Controller()
    @Environment(\.scenePhase) private var scene

    var body: some Scene {
        WindowGroup {
            TabView {
                SpeakerView().tabItem { Label("PC Speaker", systemImage: "speaker.wave.2.fill") }
                ControllerView(pad: pad).tabItem { Label("Controller", systemImage: "gamecontroller.fill") }
            }
            .preferredColorScheme(.dark)
            .tint(.mint)
            .onChange(of: scene) { if $0 == .background { pad.stop() } }
        }
    }
}

struct SpeakerView: View {
    @State private var link = ""
    @State private var url: URL?
    @State private var error = false

    var body: some View {
        VStack(spacing: 18) {
            if let target = url {
                Player(url: target)
                Button("Disconnect") { url = nil }
            } else {
                Image(systemName: "speaker.wave.2.fill").font(.largeTitle).foregroundColor(.mint)
                Text("PC Speaker").font(.largeTitle.bold())
                Text("On Windows, open Connection → PC Speaker and start Wi-Fi sharing.")
                TextField("Paste the PC Speaker link", text: $link)
                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                    .keyboardType(.URL).textFieldStyle(.roundedBorder)
                Button("Open player") {
                    let text = link.trimmingCharacters(in: .whitespacesAndNewlines)
                    let pattern = #"^http://(10\.\d{1,3}|192\.168|172\.(1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}:3150/[a-zA-Z0-9_-]{22}/$"#
                    guard text.range(of: pattern, options: .regularExpression) != nil,
                          let target = URL(string: text) else { error = true; return }
                    error = false
                    url = target
                }.buttonStyle(.borderedProminent)
                if error { Text("Check the Wi-Fi link on your PC.").foregroundColor(.orange) }
            }
        }.multilineTextAlignment(.center).padding()
    }
}

struct Player: UIViewRepresentable {
    let url: URL
    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        let view = WKWebView(frame: .zero, configuration: config)
        view.load(URLRequest(url: url))
        return view
    }
    func updateUIView(_ view: WKWebView, context: Context) {}
    static func dismantleUIView(_ view: WKWebView, coordinator: ()) {
        view.stopLoading()
        view.loadHTMLString("", baseURL: nil)
    }
}

final class Controller: ObservableObject {
    @Published var status = "Ready"
    @Published var running = false
    @Published var pressed = Set<Int>()
    private let motion = CMMotionManager()
    private var listener: NWListener?
    private var peer: NWConnection?
    private var timer: Timer?
    private var sending = false

    static func wifiIP() -> String {
        var addresses: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&addresses) == 0, let first = addresses else { return "Check Wi-Fi" }
        defer { freeifaddrs(first) }
        var cursor: UnsafeMutablePointer<ifaddrs>? = first
        while let entry = cursor {
            cursor = entry.pointee.ifa_next
            guard String(cString: entry.pointee.ifa_name) == "en0",
                  let addr = entry.pointee.ifa_addr, Int32(addr.pointee.sa_family) == AF_INET else { continue }
            var name = [CChar](repeating: 0, count: Int(NI_MAXHOST))
            if getnameinfo(addr, socklen_t(addr.pointee.sa_len), &name, socklen_t(name.count), nil, 0, NI_NUMERICHOST) == 0 {
                return String(cString: name)
            }
        }
        return "Check Wi-Fi"
    }

    func start() {
        let tcp = NWProtocolTCP.Options()
        tcp.noDelay = true
        do {
            let server = try NWListener(using: NWParameters(tls: nil, tcp: tcp), on: 3141)
            listener = server
            running = true
            status = "Waiting on " + Self.wifiIP()
            server.stateUpdateHandler = { [weak self, weak server] state in
                guard let self, self.listener === server else { return }
                if case .failed(let error) = state { self.stop(); self.status = error.localizedDescription }
            }
            server.newConnectionHandler = { [weak self] client in
                guard let self, self.running, self.peer == nil else { client.cancel(); return }
                self.peer = client
                client.stateUpdateHandler = { [weak self, weak client] state in
                    guard let self, let client, self.peer === client else { return }
                    switch state {
                    case .ready: self.begin(client)
                    case .failed, .cancelled: self.stop()
                    default: break
                    }
                }
                client.start(queue: .main)
            }
            server.start(queue: .main)
        } catch { status = error.localizedDescription }
    }

    private func begin(_ client: NWConnection) {
        status = "Connected"
        let hello = "<MODE>joystick</MODE><MODESPEC>1,0,8</MODESPEC><APPVER=5.3.0><PROTO=1>\n"
        client.send(content: Data(hello.utf8), completion: .idempotent)
        receive(client)
        motion.accelerometerUpdateInterval = 1.0 / 60
        motion.startAccelerometerUpdates()
        timer = Timer.scheduledTimer(withTimeInterval: 1.0 / 60, repeats: true) { [weak self] _ in
            self?.sendFrame()
        }
    }

    private func receive(_ client: NWConnection) {
        client.receive(minimumIncompleteLength: 1, maximumLength: 1024) { [weak self, weak client] data, _, done, error in
            guard let self, let client, self.peer === client else { return }
            if done || error != nil || String(decoding: data ?? Data(), as: UTF8.self).contains("<STOP>") {
                self.stop()
            } else { self.receive(client) }
        }
    }

    private func sendFrame() {
        guard let client = peer, !sending else { return }
        let g = motion.accelerometerData?.acceleration
        let x = Int(max(-1, min(1, -(g?.x ?? 0) * 1.6)) * 16384)
        let buttons = (0..<8).map { pressed.contains($0) ? "1" : "0" }.joined(separator: ";")
        let line = "[{A\(x),0};\(buttons)]\n"
        sending = true
        client.send(content: Data(line.utf8), completion: .contentProcessed { [weak self, weak client] error in
            guard let self, let client, self.peer === client else { return }
            self.sending = false
            if error != nil { self.stop() }
        })
    }

    func stop() {
        timer?.invalidate()
        timer = nil
        motion.stopAccelerometerUpdates()
        peer?.cancel()
        peer = nil
        listener?.cancel()
        listener = nil
        sending = false
        pressed.removeAll()
        running = false
        status = "Ready"
    }
}

struct ControllerView: View {
    @ObservedObject var pad: Controller
    let labels = ["A", "B", "X", "Y", "LB", "RB", "Back", "Start"]
    var body: some View {
        VStack(spacing: 20) {
            Text("Controller").font(.largeTitle.bold())
            Text(pad.status).monospacedDigit()
            Text("Choose Wi-Fi IP on your PC. Enter the iPhone address and click Connect. Tilt left or right to steer.")
                .multilineTextAlignment(.center).foregroundColor(.secondary)
            Button(pad.running ? "Stop controller" : "Start controller") {
                if pad.running { pad.stop() } else { pad.start() }
            }.buttonStyle(.borderedProminent)
            LazyVGrid(columns: Array(repeating: GridItem(.flexible()), count: 2)) {
                ForEach(labels.indices, id: \.self) { index in
                    Text(labels[index]).font(.title2.bold()).frame(maxWidth: .infinity, minHeight: 56)
                        .background(pad.pressed.contains(index) ? Color.mint : Color.gray.opacity(0.3))
                        .cornerRadius(14)
                        .gesture(DragGesture(minimumDistance: 0).onChanged { _ in
                            pad.pressed.insert(index)
                        }.onEnded { _ in pad.pressed.remove(index) })
                }
            }
        }.padding()
    }
}