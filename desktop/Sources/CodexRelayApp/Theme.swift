import AppKit
import CodexRelayCore
import SwiftUI

enum RelayAppearance: String, CaseIterable, Identifiable {
    case system
    case dark
    case light

    var id: String { rawValue }
    var title: String {
        switch self {
        case .system: return "跟随系统"
        case .dark: return "暗色"
        case .light: return "亮色"
        }
    }
    var shortTitle: String {
        switch self {
        case .system: return "系统"
        case .dark: return "暗色"
        case .light: return "亮色"
        }
    }
    var icon: String {
        switch self {
        case .system: return "circle.lefthalf.filled"
        case .dark: return "moon.fill"
        case .light: return "sun.max.fill"
        }
    }
    var colorScheme: ColorScheme? {
        switch self {
        case .system: return nil
        case .dark: return .dark
        case .light: return .light
        }
    }
}

private func relayDynamic(
    _ name: String,
    light: NSColor,
    dark: NSColor
) -> Color {
    Color(nsColor: NSColor(name: NSColor.Name(name), dynamicProvider: { appearance in
        let match = appearance.bestMatch(from: [.darkAqua, .aqua])
        return match == .darkAqua ? dark : light
    }))
}

enum RelayTheme {
    private static func tone(_ name: String, _ day: Int, _ night: Int) -> Color {
        func rgb(_ hex: Int) -> NSColor {
            NSColor(srgbRed: CGFloat(hex >> 16) / 255, green: CGFloat((hex >> 8) & 255) / 255,
                    blue: CGFloat(hex & 255) / 255, alpha: 1)
        }
        return relayDynamic("relay." + name, light: rgb(day), dark: rgb(night))
    }
    static var background: Color { tone("canvas", 0xf4f6fb, 0x101522) }
    static var panel: Color { tone("surface", 0xffffff, 0x192133) }
    static var panelElevated: Color { tone("lift", 0xf7f8fc, 0x222c40) }
    static var line: Color { tone("line", 0xdfe4ef, 0x334056) }
    static var text: Color { tone("label", 0x182239, 0xf0f3ff) }
    static var textMuted: Color { tone("detail", 0x626d83, 0xabb9d1) }
    static var accent: Color { tone("action", 0x5146ce, 0xb1abff) }
    static var accentDim: Color { tone("secondary", 0x635be6, 0x8981ee) }
    static var purple: Color { tone("violet", 0x7562de, 0xb496fa) }
    static var green: Color { tone("good", 0x087969, 0x65dbbf) }
    static var amber: Color { tone("warning", 0x995902, 0xffc26d) }
    static var amberText: Color { amber }
    static var amberFill: Color { tone("low", 0xd48220, 0xffbc5c) }
    static var orange: Color { amber }
    static var red: Color { tone("error", 0xbd394c, 0xff90a0) }
    static var onAccent: Color { tone("inverted", 0xffffff, 0x171432) }
    static var track: Color { line }
    static var hover: Color { accent.opacity(0.065) }
    static var shadow: Color { Color.black.opacity(0.12) }
    static let cardRadius: CGFloat = 17

    static func levelColor(_ level: String) -> Color {
        switch level {
        case "pass": return green
        case "warn": return amber
        default: return red
        }
    }

    static func usageColor(_ usedPercent: Double) -> Color {
        quotaTextColor(usedPercent: usedPercent, mode: .used)
    }

    static func quotaTextColor(usedPercent: Double?, mode: QuotaDisplayMode) -> Color {
        guard let used = usedPercent.map({ min(max($0, 0), 100) }) else {
            return textMuted
        }
        if mode == .remaining {
            let remaining = max(0, 100 - used)
            if remaining <= 5 { return red }
            if remaining <= 20 { return amberText }
            return green
        }
        if used >= 95 { return red }
        if used >= 75 { return amberText }
        return green
    }

    static func quotaBarColor(usedPercent: Double?, mode: QuotaDisplayMode) -> Color {
        guard let used = usedPercent.map({ min(max($0, 0), 100) }) else {
            return textMuted
        }
        if mode == .remaining {
            let remaining = max(0, 100 - used)
            if remaining <= 5 { return red }
            if remaining <= 20 { return amberFill }
            return green
        }
        if used >= 95 { return red }
        if used >= 75 { return amberFill }
        return green
    }

    /// Cache hit rate is the opposite of quota usage: higher is better.
    static func cacheColor(_ percent: Double) -> Color {
        if percent >= 90 { return green }
        if percent >= 60 { return accent }
        return amberText
    }
}

extension Font {
    static func hudDisplay(_ size: CGFloat, weight: Font.Weight = .bold) -> Font {
        .system(size: size, weight: weight, design: .rounded).monospacedDigit()
    }

    static func hudMono(_ size: CGFloat, weight: Font.Weight = .regular) -> Font {
        .system(size: max(10.5, size), weight: weight, design: .monospaced)
    }

    static func hudLabel(_ size: CGFloat = 9) -> Font {
        .system(size: max(11, size + 2.5), weight: .medium)
    }
}

struct HudBackground: View {
    var body: some View { RelayTheme.background.ignoresSafeArea() }
}

struct RelayCard<Content: View>: View {
    var padding: CGFloat = 18
    var accented: Bool = false
    @ViewBuilder var content: Content

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: RelayTheme.cardRadius, style: .continuous)
        content
            .padding(padding)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(RelayTheme.panel, in: shape)
            .overlay {
                shape.strokeBorder(accented ? RelayTheme.accent.opacity(0.40) : RelayTheme.line, lineWidth: 0.8)
            }
            .shadow(color: RelayTheme.shadow.opacity(0.28), radius: 8, y: 3)
    }
}

struct HudSectionTitle: View {
    @Environment(\.locale) private var locale
    let title: String
    var subtitle: String? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(title.localized(locale: locale)).font(.hudDisplay(27)).foregroundStyle(RelayTheme.text)
            if let subtitle {
                Text(subtitle.localized(locale: locale)).font(.body).foregroundStyle(RelayTheme.textMuted)
            }
        }
    }
}

struct HudLabel: View {
    @Environment(\.locale) private var locale
    let text: String
    var color: Color = RelayTheme.textMuted

    var body: some View {
        Text(text.localized(locale: locale))
            .font(.system(size: 13, weight: .semibold))
            .foregroundStyle(color)
            .lineLimit(1)
            .minimumScaleFactor(0.7)
    }
}

struct HudDivider: View {
    var body: some View {
        Rectangle()
            .fill(RelayTheme.line)
            .frame(height: 1)
    }
}

struct StatusBadge: View {
    @Environment(\.locale) private var locale
    let text: String
    let color: Color
    var icon: String? = nil

    var body: some View {
        HStack(spacing: 4) {
            if let icon {
                Image(systemName: icon).font(.system(size: 8.5, weight: .bold))
            } else {
                Circle().fill(color).frame(width: 6, height: 6)
            }
            Text(text.localized(locale: locale))
                .font(.hudLabel(8.5))
                .lineLimit(1)
        }
        .foregroundStyle(color)
        .padding(.horizontal, 7)
        .padding(.vertical, 3)
        .background(color.opacity(0.10))
        .clipShape(RoundedRectangle(cornerRadius: 3, style: .continuous))
    }
}

struct UsageBar: View {
    @Environment(\.locale) private var locale
    let title: String
    let window: RelayUsageWindow?
    var compact: Bool = false
    var mode: QuotaDisplayMode = .remaining
    var showsModeLabel: Bool = true

    var body: some View {
        let used = window?.clampedUsedPercent
        let shown = window?.percent(for: mode)
        let textColor = RelayTheme.quotaTextColor(usedPercent: used, mode: mode)
        let barColor = RelayTheme.quotaBarColor(usedPercent: used, mode: mode)
        VStack(alignment: .leading, spacing: compact ? 4 : 7) {
            HStack(spacing: 5) {
                Text(title.localized(locale: locale))
                    .font(.hudLabel(compact ? 8 : 9))
                    .foregroundStyle(RelayTheme.textMuted)
                if showsModeLabel {
                    Text(mode.shortTitle.localized(locale: locale))
                        .font(.hudLabel(compact ? 7 : 8))
                        .foregroundStyle(textColor.opacity(0.9))
                }
                Spacer()
                Text(shown.map { String(format: "%.0f%%", $0) } ?? "-")
                    .font(.hudMono(compact ? 9 : 11, weight: .semibold))
                    .foregroundStyle(textColor)
            }
            GeometryReader { proxy in
                ZStack(alignment: .leading) {
                    RoundedRectangle(cornerRadius: 9, style: .continuous)
                        .fill(RelayTheme.track)
                    RoundedRectangle(cornerRadius: 9, style: .continuous)
                        .fill(
                            LinearGradient(
                                colors: [barColor.opacity(0.72), barColor],
                                startPoint: .leading,
                                endPoint: .trailing
                            )
                        )
                        .frame(width: max(0, proxy.size.width * CGFloat((shown ?? 0) / 100)))
                }
            }
            .frame(height: compact ? 4 : 6)
            if let reset = window?.resetDate, !compact {
                Text(L10n.format("重置 // %@", reset.localizedString(locale: locale)))
                    .font(.hudLabel(8))
                    .foregroundStyle(RelayTheme.textMuted)
            }
        }
    }
}

struct KVRow: View {
    @Environment(\.locale) private var locale
    let key: String
    let value: String
    var monospaced: Bool = false

    var body: some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text(key.localized(locale: locale))
                .font(.hudLabel(8))
                .foregroundStyle(RelayTheme.textMuted)
                .frame(minWidth: 78, maxWidth: 110, alignment: .leading)
            Spacer(minLength: 0)
            Text(value)
                .font(monospaced ? .hudMono(10) : .system(size: 11.5))
                .foregroundStyle(RelayTheme.text)
                .multilineTextAlignment(.trailing)
                .lineLimit(3)
                .truncationMode(.middle)
                .frame(maxWidth: .infinity, alignment: .trailing)
                .textSelection(.enabled)
        }
        .padding(.vertical, 1)
    }
}

struct EmptyStateView: View {
    @Environment(\.locale) private var locale
    let icon: String
    let title: String
    let message: String

    var body: some View {
        VStack(spacing: 10) {
            Image(systemName: icon)
                .font(.system(size: 30, weight: .light))
                .foregroundStyle(RelayTheme.accent.opacity(0.75))
            Text(title.localized(locale: locale))
                .font(.hudLabel(11))
                .foregroundStyle(RelayTheme.text)
            Text(message.localized(locale: locale))
                .font(.callout)
                .foregroundStyle(RelayTheme.textMuted)
                .multilineTextAlignment(.center)
                .frame(maxWidth: 360)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .padding(32)
    }
}

// MARK: - Buttons

struct HudButtonStyle: ButtonStyle {
    var primary: Bool = false
    var danger: Bool = false
    var compact: Bool = false

    @Environment(\.isEnabled) private var isEnabled

    func makeBody(configuration: Configuration) -> some View {
        let base = danger ? RelayTheme.red : RelayTheme.accent
        configuration.label
            .font(.hudLabel(compact ? 8 : 9))
            .foregroundStyle(primary ? RelayTheme.onAccent : (danger ? RelayTheme.red : RelayTheme.text))
            .lineLimit(2)
            .multilineTextAlignment(.center)
            .padding(.horizontal, compact ? 8 : 12)
            .padding(.vertical, compact ? 4 : 7)
            .background {
                if primary {
                    RoundedRectangle(cornerRadius: 9, style: .continuous)
                        .fill(
                            LinearGradient(
                                colors: [base, base.opacity(0.94)],
                                startPoint: .topLeading,
                                endPoint: .bottomTrailing
                            )
                        )
                } else {
                    RoundedRectangle(cornerRadius: 9, style: .continuous)
                        .fill(RelayTheme.panelElevated)
                }
            }
            .overlay {
                RoundedRectangle(cornerRadius: 9, style: .continuous)
                    .strokeBorder(primary ? base.opacity(0.05) : RelayTheme.line.opacity(0.65), lineWidth: 0.7)
            }
            .shadow(color: primary ? base.opacity(0.20) : .clear, radius: 4, y: 1)
            .opacity(isEnabled ? (configuration.isPressed ? 0.70 : 1) : 0.42)
            .scaleEffect(configuration.isPressed ? 0.985 : 1)
            .animation(.easeOut(duration: 0.12), value: configuration.isPressed)
    }
}

struct HudTextFieldStyle: TextFieldStyle {
    func _body(configuration: TextField<Self._Label>) -> some View {
        configuration
            .font(.hudMono(12))
            .foregroundStyle(RelayTheme.text)
            .padding(.horizontal, 11)
            .padding(.vertical, 9)
            .background(RelayTheme.panelElevated)
            .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
            .overlay {
                RoundedRectangle(cornerRadius: 9, style: .continuous)
                    .strokeBorder(RelayTheme.line.opacity(0.65), lineWidth: 0.7)
            }
    }
}

struct HudNotice<Content: View>: View {
    let color: Color
    @ViewBuilder var content: Content

    init(color: Color, @ViewBuilder content: () -> Content) {
        self.color = color
        self.content = content()
    }

    var body: some View {
        content
            .padding(12)
            .background(color.opacity(0.075))
            .clipShape(RoundedRectangle(cornerRadius: 9, style: .continuous))
            .overlay(alignment: .leading) {
                Rectangle().fill(color.opacity(0.9)).frame(width: 2)
            }
            .overlay {
                RoundedRectangle(cornerRadius: 9, style: .continuous)
                    .strokeBorder(color.opacity(0.22), lineWidth: 0.7)
            }
    }
}

struct SwitchProgressBar: View {
    let active: Bool

    var body: some View {
        TimelineView(.animation(minimumInterval: 1.0 / 30.0)) { timeline in
            GeometryReader { proxy in
                let width = max(proxy.size.width, 1)
                let segment = min(max(width * 0.28, 72), 150)
                let cycle = 1.45
                let phase = CGFloat(
                    timeline.date.timeIntervalSinceReferenceDate
                        .truncatingRemainder(dividingBy: cycle) / cycle
                )
                let secondPhase = (phase + 0.52).truncatingRemainder(dividingBy: 1)
                ZStack(alignment: .leading) {
                    RoundedRectangle(cornerRadius: 2, style: .continuous)
                        .fill(RelayTheme.track)
                    RoundedRectangle(cornerRadius: 2, style: .continuous)
                        .fill(
                            LinearGradient(
                                colors: [.clear, RelayTheme.accent.opacity(0.9), .clear],
                                startPoint: .leading,
                                endPoint: .trailing
                            )
                        )
                        .frame(width: segment)
                        .offset(x: -segment + (width + segment) * phase)
                        .opacity(active ? 0.92 : 0)
                    RoundedRectangle(cornerRadius: 2, style: .continuous)
                        .fill(RelayTheme.accent.opacity(active ? 0.38 : 0))
                        .frame(width: segment * 0.72)
                        .offset(x: -segment + (width + segment) * secondPhase)
                }
                .clipShape(RoundedRectangle(cornerRadius: 2, style: .continuous))
            }
        }
        .frame(height: 6)
    }
}

struct HudProgressLine: View {
    var value: Double? = nil
    var color: Color = RelayTheme.accent

    var body: some View {
        GeometryReader { proxy in
            ZStack(alignment: .leading) {
                RoundedRectangle(cornerRadius: 4).fill(RelayTheme.track)
                if let value {
                    RoundedRectangle(cornerRadius: 4)
                        .fill(LinearGradient(colors: [color.opacity(0.7), color], startPoint: .leading, endPoint: .trailing))
                        .frame(width: proxy.size.width * CGFloat(min(max(value, 0), 1)))
                } else {
                    TimelineView(.animation(minimumInterval: 1.0 / 20.0)) { timeline in
                        let phase = timeline.date.timeIntervalSinceReferenceDate
                            .truncatingRemainder(dividingBy: 1.8) / 1.8
                        RoundedRectangle(cornerRadius: 4)
                            .fill(LinearGradient(colors: [.clear, color, .clear], startPoint: .leading, endPoint: .trailing))
                            .frame(width: proxy.size.width * 0.32)
                            .offset(x: (proxy.size.width + 20) * CGFloat(phase) - 20)
                    }
                    .clipShape(RoundedRectangle(cornerRadius: 4))
                }
            }
        }
        .frame(height: 4)
    }
}

enum AppVersion {
    static var display: String {
        (Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String) ?? "0.6.1"
    }
}

extension Error {
    /// User-facing backend errors are localized in the app layer; the core
    /// target intentionally has no dependency on SwiftUI/L10n.
    var relayLocalizedDescription: String {
        guard let error = self as? RelayBackendError else {
            return localizedDescription
        }
        switch error {
        case .binaryNotFound:
            return L10n.text("找不到 codex-relay。请确认已运行 install.sh，或设置 CODEX_RELAY_BIN。")
        case .launchFailed(let message):
            return L10n.format("无法启动 codex-relay：%@", message)
        case .timeout(let command):
            return L10n.format("命令超时：%@", command)
        case .commandFailed(_, let message):
            // `message` is already cleaned of progress-event JSON and the
            // `codex-relay:` prefix; omit the exit-code noise from the alert.
            return message.isEmpty ? L10n.text("未知错误") : message
        case .decoding(let message):
            let detail = message == "输出为空" ? L10n.text("输出为空") : message
            return L10n.format("无法解析 codex-relay 输出：%@", detail)
        }
    }
}

extension RelayUsageWindow {
    /// Localized window duration (for example 5 hours / 1 week), independent
    /// of the raw `windowMinutes` value returned by Codex.
    func displayWindowLabel(locale: Locale) -> String {
        guard let windowMinutes else { return "" }
        if windowMinutes >= 24 * 60 {
            return L10n.format("%d 天", windowMinutes / (24 * 60))
        }
        if windowMinutes >= 60 {
            return L10n.format("%d 小时", windowMinutes / 60)
        }
        return L10n.format("%d 分钟", windowMinutes)
    }
}

extension RelayAccount {
    /// The core model uses a Chinese fallback marker for unnamed accounts;
    /// localize it at the presentation boundary without touching user data.
    func displayName(locale: Locale) -> String {
        let name = preferredName
        return name == "未命名账号" ? "未命名账号".localized(locale: locale) : name
    }
}

extension RelaySession {
    func displayTitle(locale: Locale) -> String {
        let title = displayTitle
        return title == "(未命名会话)" ? "(未命名会话)".localized(locale: locale) : title
    }
}

enum RelayFormat {
    static func localTimestamp(_ raw: String?, locale: Locale = .current) -> String {
        guard let raw, !raw.isEmpty else { return "-" }
        let iso = ISO8601DateFormatter()
        iso.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        var date = iso.date(from: raw)
        if date == nil {
            iso.formatOptions = [.withInternetDateTime]
            date = iso.date(from: raw)
        }
        guard let date else { return raw }
        return date.localizedString(locale: locale)
    }
}

extension String {
    var shortened: String {
        count > 42 ? String(prefix(41)) + "…" : self
    }
}
