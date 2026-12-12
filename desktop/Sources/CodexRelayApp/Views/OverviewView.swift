import CodexRelayCore
import SwiftUI

struct OverviewView: View {
    @EnvironmentObject private var model: AppModel
    @EnvironmentObject private var preferences: AppPreferences
    @Environment(\.locale) private var locale

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 17) {
                HStack {
                    HudSectionTitle(title: "概览", subtitle: "账号、额度与原会话接力状态")
                    Spacer()
                    if model.isRefreshing || model.isRefreshingUsage { ProgressView().controlSize(.small) }
                    Button { Task { await model.refreshUsage() } } label: {
                        Label(L10n.text("刷新用量"), systemImage: "arrow.clockwise")
                    }
                    .buttonStyle(HudButtonStyle(primary: true))
                    .disabled(model.isRefreshingUsage || model.isSwitching || model.isOpeningProcess)
                }

                if let error = model.usageSyncError {
                    HudNotice(color: RelayTheme.red) {
                        Label(L10n.format("额度同步失败：%@", error), systemImage: "exclamationmark.triangle")
                            .foregroundStyle(RelayTheme.red).textSelection(.enabled)
                    }
                }
                if let auth = model.unmanagedAuth {
                    unmanagedBanner(auth)
                } else if let account = model.currentAccount {
                    identity(account)
                    if account.needsRelogin { reloginBanner(account) }
                    HStack(spacing: 16) {
                        gauge("5 小时额度", account.usage?.primary, color: RelayTheme.accent)
                        gauge("每周额度", account.usage?.secondary, color: RelayTheme.green)
                    }
                } else {
                    RelayCard {
                        HStack {
                            VStack(alignment: .leading, spacing: 6) {
                                Text(L10n.text("未登录 Codex")).font(.title2.bold())
                                Text(L10n.text("请先在 ChatGPT/Codex 中登录，或添加账号。")).foregroundStyle(RelayTheme.textMuted)
                            }
                            Spacer()
                            Button(L10n.text("添加账号")) { model.beginAddAccount() }.buttonStyle(HudButtonStyle(primary: true))
                        }
                    }
                }

                if preferences.autoContinueEnabled && preferences.autoAllowRestart {
                    HudNotice(color: RelayTheme.amber) {
                        Label(L10n.format("自动接力已启用：剩余额度低于 %d%% 时将自动切换账号并重启 ChatGPT。可在设置页随时关闭。",
                                          Int(preferences.autoRemainingThreshold)), systemImage: "bolt.fill")
                    }
                }
                recentSessions
                systemCard
            }
            .padding(26)
            .frame(maxWidth: 1100)
            .frame(maxWidth: .infinity)
        }.foregroundStyle(RelayTheme.text)
    }

    private func identity(_ account: RelayAccount) -> some View {
        HStack(spacing: 14) {
            AccountAvatar(account: account, size: 56)
            VStack(alignment: .leading, spacing: 4) {
                HStack {
                    Text(account.displayName(locale: locale)).font(.hudDisplay(21)).lineLimit(1)
                    StatusBadge(text: "当前账号", color: RelayTheme.accent)
                }
                Text([account.email, account.plan?.uppercased()].compactMap { $0 }.joined(separator: " · "))
                    .font(.callout).foregroundStyle(RelayTheme.textMuted).lineLimit(1)
            }
            Spacer()
            VStack(alignment: .trailing, spacing: 7) {
                HStack {
                    Button { model.selectedAccountID = account.id; model.section = .accounts } label: {
                        Label(L10n.text("账号"), systemImage: "person.2")
                    }
                    Button { model.requestRestart() } label: {
                        Label(L10n.text("重启并恢复"), systemImage: "arrow.counterclockwise")
                    }
                }.buttonStyle(HudButtonStyle())
                Text(L10n.format("校验 // %@", RelayFormat.localTimestamp(account.lastVerifiedAt ?? account.usage?.checkedAt, locale: locale)))
                    .font(.caption).foregroundStyle(RelayTheme.textMuted)
            }
        }
        .padding(21)
        .background(LinearGradient(colors: [RelayTheme.panel, RelayTheme.accent.opacity(0.10)],
                                   startPoint: .leading, endPoint: .trailing), in: RoundedRectangle(cornerRadius: 19))
        .overlay { RoundedRectangle(cornerRadius: 19).strokeBorder(RelayTheme.accent.opacity(0.16)) }
    }

    private func gauge(_ title: String, _ window: RelayUsageWindow?, color: Color) -> some View {
        let value = window?.percent(for: preferences.quotaDisplayMode)
        let level = window?.clampedUsedPercent ?? 0
        let ink = level >= 95 ? RelayTheme.red : level >= 80 ? RelayTheme.amberFill : color
        return RelayCard {
            HStack(spacing: 18) {
                ZStack {
                    Circle().stroke(RelayTheme.track, lineWidth: 8)
                    if let value, value > 0 {
                        Circle().trim(from: 0, to: value / 100)
                            .stroke(ink, style: StrokeStyle(lineWidth: 8, lineCap: .round))
                            .rotationEffect(.degrees(-90))
                    }
                    Text(value.map { String(format: "%.0f%%", $0) } ?? "—")
                        .font(.hudDisplay(23)).foregroundStyle(RelayTheme.text)
                }.frame(width: 80, height: 80).padding(5)
                VStack(alignment: .leading, spacing: 6) {
                    Text(L10n.text(preferences.quotaDisplayMode.title)).font(.caption).foregroundStyle(ink)
                    Text(L10n.text(title)).font(.hudDisplay(18))
                    if let reset = window?.resetDate, value != nil {
                        Text(L10n.format("重置 // %@", reset.localizedString(locale: locale))).font(.caption).foregroundStyle(RelayTheme.textMuted)
                    } else if value == nil {
                        Text(L10n.text("暂无数据")).font(.caption).foregroundStyle(RelayTheme.textMuted)
                    }
                }
            }
        }
    }


    private var systemCard: some View {
        RelayCard {
            VStack(alignment: .leading, spacing: 10) {
                HudLabel(text: "系统状态", color: RelayTheme.accent)
                HStack(spacing: 8) {
                    Rectangle()
                        .fill(model.status?.desktopRunning == true ? RelayTheme.green : RelayTheme.amber)
                        .frame(width: 7, height: 7)
                    Text((model.status?.desktopRunning == true ? "ChatGPT 桌面 App 运行中" : "ChatGPT 桌面 App 未运行").localized(locale: locale))
                        .font(.callout)
                }
                KVRow(
                    key: "app-server",
                    value: {
                        let count = model.status?.desktopProcesses?.filter { $0.role == "desktop-app-server" }.count ?? 0
                        return count == 1 ? L10n.text("1 个进程") : L10n.format("%d 个进程", count)
                    }()
                )
                KVRow(
                    key: "共享 daemon",
                    value: model.status?.daemonRunning == true ? L10n.text("运行中") : L10n.text("未运行")
                )
                KVRow(key: "CODEX_HOME", value: model.status?.codexHome ?? "~/.codex", monospaced: true)
                if let last = model.status?.lastSwitch {
                    HudDivider()
                    KVRow(
                        key: "上次切换",
                        value: "\(model.preferredName(forAlias: last.from?.alias) ?? "?") → \(model.preferredName(forAlias: last.to?.alias) ?? "?") · \(last.mode ?? "-")"
                    )
                }
            }
        }
    }

    private var recentSessions: some View {
        RelayCard {
            VStack(alignment: .leading, spacing: 12) {
                HStack {
                    Text(L10n.text("最近会话")).font(.title3.bold())
                    Spacer()
                    Button(L10n.text("打开最近会话")) { model.requestOpenApp() }.buttonStyle(HudButtonStyle(compact: true))
                    Button(L10n.text("查看全部")) {
                        model.section = .sessions
                    }
                    .buttonStyle(HudButtonStyle(primary: false))
                }
                if model.sessions.isEmpty {
                    Text(L10n.text("暂无会话")).font(.callout).foregroundStyle(.secondary)
                } else {
                    ForEach(model.sessions.prefix(6)) { session in
                        Button {
                            model.accountFilter = nil
                            model.searchText = ""
                            model.selectedSessionID = session.id
                            model.section = .sessions
                        } label: {
                            HStack(spacing: 10) {
                                Image(systemName: "bubble.left")
                                    .foregroundStyle(RelayTheme.accent).frame(width: 32, height: 32)
                                    .background(RelayTheme.accent.opacity(0.09), in: RoundedRectangle(cornerRadius: 10))
                                VStack(alignment: .leading, spacing: 1) {
                                    Text(session.displayTitle(locale: locale))
                                        .font(.callout.weight(.medium))
                                        .lineLimit(1)
                                    Text(L10n.format("%@ · %@", session.creatorAlias ?? L10n.text("未归属"), session.updatedLocal ?? "-"))
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                }
                                Spacer()
                                Text(session.shortID)
                                    .font(.caption2.monospaced())
                                    .foregroundStyle(RelayTheme.textMuted)
                            }
                            .contentShape(Rectangle())
                            .padding(.vertical, 4)
                        }
                        .buttonStyle(.plain)
                        if session.id != model.sessions.prefix(6).last?.id {
                            HudDivider().opacity(0.7)
                        }
                    }
                }
            }
        }
    }

    private func unmanagedBanner(_ auth: RelayAuth) -> some View {
        banner(
            icon: "person.crop.circle.badge.questionmark",
            title: "当前账号尚未纳入仓库",
            message: L10n.format("%@。捕获后才能安全地切走并切回。", auth.email ?? "-"),
            color: RelayTheme.amber
        ) {
            Button(L10n.text("捕获当前账号")) { model.captureCurrentAccount() }
                .buttonStyle(HudButtonStyle(primary: true, compact: true))
        }
    }

    private func reloginBanner(_ account: RelayAccount) -> some View {
        banner(
            icon: "exclamationmark.triangle.fill",
            title: L10n.format("%@ 需要重新登录", account.preferredName),
            message: "该账号的 refresh token 已被撤销或失效。切换前请重新登录。",
            color: RelayTheme.red
        ) {
            Button(L10n.text("添加/重新登录")) { model.beginAddAccount() }
                .buttonStyle(HudButtonStyle(primary: true, compact: true))
        }
    }

    private func banner<Actions: View>(
        icon: String,
        title: String,
        message: String,
        color: Color,
        @ViewBuilder actions: () -> Actions
    ) -> some View {
        HudNotice(color: color) {
            HStack(spacing: 12) {
                Image(systemName: icon)
                    .font(.system(size: 16, weight: .semibold))
                    .foregroundStyle(color)
                VStack(alignment: .leading, spacing: 2) {
                    Text(title.localized(locale: locale)).font(.callout.weight(.semibold))
                    Text(message.localized(locale: locale)).font(.caption).foregroundStyle(RelayTheme.textMuted)
                }
                Spacer()
                actions()
            }
        }
    }
}
