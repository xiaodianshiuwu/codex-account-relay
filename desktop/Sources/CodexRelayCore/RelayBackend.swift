import Foundation

/// One cancellation handle per login. A cancelled attempt never owns the
/// next attempt's process, even when cancellation precedes Process.run().
public final class LoginAttempt: @unchecked Sendable {
    private let lock = NSLock()
    private var process: Process?
    private var cancelled = false

    public init() {}

    public var isCancelled: Bool {
        lock.lock()
        defer { lock.unlock() }
        return cancelled
    }

    func attach(_ child: Process) {
        lock.lock()
        process = child
        let stop = cancelled
        lock.unlock()
        if stop, child.isRunning { child.terminate() }
    }

    public func cancel() {
        lock.lock()
        cancelled = true
        let child = process
        lock.unlock()
        if let child, child.isRunning { child.terminate() }
    }
}

public final class RelayBackend: @unchecked Sendable {
    public let binaryPath: String?


    public init(binaryPath: String? = nil) {
        self.binaryPath = binaryPath ?? RelayBackend.discoverBinary()
    }

    public static func discoverBinary() -> String? {
        if let override = ProcessInfo.processInfo.environment["CODEX_RELAY_BIN"],
           FileManager.default.isExecutableFile(atPath: override) {
            return override
        }
        // The release app ships its Python backend inside the bundle so a
        // fresh download works without a separate pip/wheel install.
        if let bundled = Bundle.main.path(forResource: "codex-relay", ofType: nil),
           FileManager.default.isExecutableFile(atPath: bundled) {
            return bundled
        }
        let home = FileManager.default.homeDirectoryForCurrentUser.path
        let candidates = [
            "\(home)/.local/bin/codex-relay",
            "/opt/homebrew/bin/codex-relay",
            "/usr/local/bin/codex-relay",
        ]
        for path in candidates where FileManager.default.isExecutableFile(atPath: path) {
            return path
        }
        if let path = ProcessInfo.processInfo.environment["PATH"] {
            for component in path.split(separator: ":") {
                let candidate = "\(component)/codex-relay"
                if FileManager.default.isExecutableFile(atPath: candidate) {
                    return candidate
                }
            }
        }
        return nil
    }

    public var isAvailable: Bool { binaryPath != nil }

    private func requireBinary() throws -> String {
        guard let binaryPath else { throw RelayBackendError.binaryNotFound }
        return binaryPath
    }

    private func decoder() -> JSONDecoder {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return decoder
    }

    /// The CLI writes progress events as JSON lines to stderr. Exposing those
    /// lines in an alert turns a safety refusal into an unreadable dump. Keep
    /// only human-readable error lines and drop the transport prefix.
    private func cleanCLIError(_ text: String) -> String {
        let decoder = decoder()
        let lines = text.split(whereSeparator: \.isNewline).compactMap { raw -> String? in
            let line = raw.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !line.isEmpty else { return nil }
            if line.hasPrefix("{"), let data = line.data(using: .utf8),
               (try? decoder.decode(RelayProgressEvent.self, from: data)) != nil {
                return nil
            }
            return line.replacingOccurrences(of: "codex-relay: ", with: "")
        }
        let joined = lines.joined(separator: "\n")
        return joined.isEmpty ? "codex-relay failed" : joined
    }

    private var cliEnvironment: [String: String] {
        // AppPreferences stores the selected language in UserDefaults; the
        // core reads the same key so CLI diagnostics and human-readable output
        // always follow the app language.
        let defaults = ProcessInfo.processInfo.environment["CODEX_RELAY_PREFS_SUITE"]
            .flatMap(UserDefaults.init(suiteName:)) ?? .standard
        if let language = defaults.string(forKey: "relay.language"), !language.isEmpty {
            return ["CODEX_RELAY_LANG": language]
        }
        return [:]
    }

    public func run(_ arguments: [String], timeout: TimeInterval = 120, reportCodes: Set<Int32> = []) throws -> String {
        let binary = try requireBinary()
        let output = try ProcessRunner.run(
            executable: binary,
            arguments: arguments,
            timeout: timeout,
            environment: cliEnvironment
        )
        guard output.exitCode == 0 || (reportCodes.contains(output.exitCode) && !output.stdout.isEmpty) else {
            let message = output.stderr.isEmpty ? output.stdout : output.stderr
            throw RelayBackendError.commandFailed(output.exitCode, cleanCLIError(message))
        }
        return output.stdout
    }

    public func runJSON<T: Decodable>(_ type: T.Type, _ arguments: [String], timeout: TimeInterval = 120) throws -> T {
        let text = try run(arguments, timeout: timeout)
        guard let data = text.data(using: .utf8), !data.isEmpty else {
            throw RelayBackendError.decoding("输出为空")
        }
        do {
            return try decoder().decode(T.self, from: data)
        } catch {
            throw RelayBackendError.decoding("\(error.localizedDescription)\n\(text.prefix(1200))")
        }
    }

    public func listAccounts(refresh: Bool = false) throws -> [RelayAccount] {
        var args = ["list", "--json"]
        if refresh { args.append("--refresh") }
        let result = try runJSON(RelayAccountList.self, args, timeout: refresh ? 300 : 30)
        return result.profiles
    }

    public func activity() throws -> RelayActivity {
        try runJSON(RelayActivity.self, ["activity", "--json"], timeout: 120)
    }

    public func status() throws -> RelayStatus {
        try runJSON(RelayStatus.self, ["status", "--json"], timeout: 30)
    }

    public func usage(alias: String? = nil) throws -> [RelayAccount] {
        var args: [String] = ["usage", "--json"]
        if let alias, !alias.isEmpty {
            args.append("--")
            args.append(alias)
        }
        let result = try runJSON(RelayAccountList.self, args, timeout: 180)
        return result.profiles
    }

    public func sessions(limit: Int = 0, search: String? = nil) throws -> [RelaySession] {
        var args = ["sessions", "--json", "--limit", "\(max(0, limit))"]
        if let search, !search.isEmpty {
            args.append("--search=\(search)")
        }
        let result = try runJSON(RelaySessionList.self, args, timeout: 60)
        return result.threads
    }

    public func doctor() throws -> RelayDoctorReport {
        // Diagnostic findings return exit 1 with a complete, actionable report.
        let json = try run(["doctor", "--json"], timeout: 180, reportCodes: [1])
        return try decoder().decode(RelayDoctorReport.self, from: Data(json.utf8))
    }

    public func inspect(threadID: String) throws -> RelayInspectReport {
        let json = try run(["inspect", "--json", "--", threadID], timeout: 180, reportCodes: [1])
        let report = try decoder().decode(RelayInspectReport.self, from: Data(json.utf8))
        if report.available == false {
            throw RelayBackendError.commandFailed(1, report.reason ?? "Missing rollout")
        }
        return report
    }

    public func setDisplayName(alias: String, displayName: String) throws -> RelayAccount {
        let result = try runJSON(
            RelayAccountLabelResult.self,
            ["label", "--json", "--", alias, displayName],
            timeout: 30
        )
        return result.profile
    }

    public func captureCurrent(alias: String) throws {
        let output = try run(["add", "--capture", "--json", "--", alias], timeout: 30)
        if let data = output.data(using: .utf8),
           let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
           object["ok"] as? Bool == true {
            return
        }
        // A successful CLI call without a parseable result is still acceptable;
        // the caller refreshes accounts from disk.
    }

    public func switchAccount(
        alias: String,
        threadID: String,
        allowRestart: Bool,
        continuationPrompt: String? = nil,
        confirmedIdle: Bool = false,
        progress: @escaping (RelayProgressEvent) -> Void
    ) throws -> RelaySwitchResult {
        let binary = try requireBinary()
        var args = [
            "switch",
            "--desktop",
            "--thread=\(threadID)",
            "--json",
            "--progress",
        ]
        if allowRestart {
            args.append("--allow-chatgpt-restart")
        }
        if confirmedIdle { args.append("--confirm-idle") }
        var promptFile: URL?
        if let continuationPrompt {
            let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".txt")
            guard FileManager.default.createFile(atPath: file.path, contents: Data(continuationPrompt.utf8), attributes: [.posixPermissions: 0o600]) else {
                throw RelayBackendError.launchFailed("Cannot prepare continuation prompt")
            }
            promptFile = file
            args += ["--continue-prompt-file", file.path]
        }
        args += ["--", alias]
        defer { if let promptFile { try? FileManager.default.removeItem(at: promptFile) } }
        let output = try ProcessRunner.runStreaming(
            executable: binary,
            arguments: args,
            timeout: 0,
            environment: cliEnvironment,
            onStdoutLine: { _ in },
            onStderrLine: { line in
                guard let data = line.data(using: .utf8),
                      let event = try? self.decoder().decode(RelayProgressEvent.self, from: data) else {
                    return
                }
                progress(event)
            }
        )
        guard output.exitCode == 0 else {
            throw RelayBackendError.commandFailed(
                output.exitCode,
                cleanCLIError(output.stderr)
            )
        }
        do {
            return try decoder().decode(RelaySwitchResult.self, from: Data(output.stdout.utf8))
        } catch {
            throw RelayBackendError.decoding("\(error.localizedDescription)\n\(output.stdout.prefix(1200))")
        }
    }

    public func restart(
        threadID: String,
        allowRestart: Bool,
        progress: @escaping (RelayProgressEvent) -> Void
    ) throws -> RelaySwitchResult {
        let binary = try requireBinary()
        var args = ["restart", "--thread=\(threadID)", "--json", "--progress"]
        if allowRestart {
            args.append("--allow-chatgpt-restart")
        }
        let output = try ProcessRunner.runStreaming(
            executable: binary,
            arguments: args,
            timeout: 0,
            environment: cliEnvironment,
            onStdoutLine: { _ in },
            onStderrLine: { line in
                guard let data = line.data(using: .utf8),
                      let event = try? self.decoder().decode(RelayProgressEvent.self, from: data) else {
                    return
                }
                progress(event)
            }
        )
        guard output.exitCode == 0 else {
            throw RelayBackendError.commandFailed(
                output.exitCode,
                cleanCLIError(output.stderr)
            )
        }
        do {
            return try decoder().decode(RelaySwitchResult.self, from: Data(output.stdout.utf8))
        } catch {
            throw RelayBackendError.decoding("\(error.localizedDescription)\n\(output.stdout.prefix(1200))")
        }
    }

    public func addAccount(
        alias: String,
        deviceAuth: Bool,
        attempt: LoginAttempt = LoginAttempt(),
        onLine: @escaping (String) -> Void
    ) throws {
        let binary = try requireBinary()
        var args = ["add"]
        if deviceAuth { args.append("--device") }
        args += ["--", alias]
        if attempt.isCancelled { throw CancellationError() }
        let output = try ProcessRunner.runStreaming(
            executable: binary,
            arguments: args,
            timeout: 660,
            environment: cliEnvironment,
            onStart: { attempt.attach($0) },
            onStdoutLine: { line in
                DispatchQueue.main.async { onLine(line) }
            },
            onStderrLine: { line in
                DispatchQueue.main.async { onLine(line) }
            }
        )
        guard output.exitCode == 0 else {
            throw RelayBackendError.commandFailed(
                output.exitCode,
                cleanCLIError(output.stderr)
            )
        }
    }

    /// Opens a thread through the CLI so the explicit ChatGPT permission flag
    /// and the process-control guard are applied before any deep link is sent.
    public func resumeThread(_ threadID: String, allowRestart: Bool) throws {
        var args = ["resume", "--desktop", "--json"]
        if allowRestart { args.append("--allow-chatgpt-restart") }
        args += ["--", threadID]
        _ = try run(args, timeout: 45)
    }

    /// Opens the most recent thread through the CLI. Used for the explicit
    /// "open ChatGPT" action; it never launches the app behind the user's back.
    public func resumeLast(allowRestart: Bool) throws {
        var args = ["resume", "--last", "--desktop", "--json"]
        if allowRestart { args.append("--allow-chatgpt-restart") }
        _ = try run(args, timeout: 45)
    }

    /// One auto-continue tick executed by the app while it is running. The
    /// CLI owns the quota comparison, switching and prompt delivery so the
    /// app and the terminal daemon cannot drift into different policies.
    public func autoContinueOnce() throws -> RelayAutoResult {
        let binary = try requireBinary()
        let output = try ProcessRunner.run(
            executable: binary,
            arguments: ["auto", "--once", "--respect-settings", "--allow-chatgpt-restart", "--yes", "--json"],
            timeout: 0,
            environment: cliEnvironment
        )
        guard [0, 1, 2, 3].contains(output.exitCode) else {
            let message = output.stderr.isEmpty ? output.stdout : output.stderr
            throw RelayBackendError.commandFailed(output.exitCode, cleanCLIError(message))
        }
        guard let data = output.stdout.data(using: .utf8), !data.isEmpty else {
            throw RelayBackendError.commandFailed(output.exitCode, cleanCLIError(output.stderr))
        }
        do {
            return try decoder().decode(RelayAutoResult.self, from: data)
        } catch {
            throw RelayBackendError.decoding("\(error.localizedDescription)\n\(output.stdout.prefix(1200))")
        }
    }

    public func guardSnapshot() throws -> GuardSnapshot {
        let text = try run(["guard", "gui-snapshot"], timeout: 45)
        return try JSONDecoder().decode(GuardSnapshot.self, from: Data(text.utf8))
    }

    public func guardAction(_ action: String, threadID: String, hostID: String) throws {
        guard ["background", "stop"].contains(action), UUID(uuidString: threadID) != nil else {
            throw RelayBackendError.decoding("Invalid monitor action or thread ID")
        }
        _ = try run(["guard", "--host=\(hostID)", action, threadID], timeout: action == "background" ? 0 : 15)
    }

    public func saveGuardSettings(_ settings: GuardSettings) throws {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".json")
        defer { try? FileManager.default.removeItem(at: url) }
        guard FileManager.default.createFile(atPath: url.path, contents: try JSONEncoder().encode(settings),
                                      attributes: [.posixPermissions: 0o600]) else {
            throw RelayBackendError.launchFailed("Cannot prepare guard settings")
        }
        _ = try run(["guard", "settings", "--file", url.path], timeout: 15)
    }

    public func openPath(_ path: String) throws {
        let output = try ProcessRunner.run(
            executable: "/usr/bin/open",
            arguments: [path],
            timeout: 10
        )
        guard output.exitCode == 0 else {
            throw RelayBackendError.commandFailed(output.exitCode, cleanCLIError(output.stderr))
        }
    }

    public func versionLine() -> String {
        (try? run(["--version"], timeout: 15).trimmingCharacters(in: .whitespacesAndNewlines)) ?? "未知"
    }
}
