import CodexRelayCore
import SwiftUI

struct RelayMark: View {
    var size: CGFloat = 40
    var body: some View {
        Image(systemName: "arrow.left.arrow.right")
            .font(.system(size: size * 0.46, weight: .bold))
            .foregroundStyle(.white)
            .frame(width: size, height: size)
            .background(LinearGradient(colors: [Color(red: 0.53, green: 0.47, blue: 1), Color(red: 0.26, green: 0.19, blue: 0.72)],
                                       startPoint: .topLeading, endPoint: .bottomTrailing),
                        in: RoundedRectangle(cornerRadius: size * 0.32, style: .continuous))
            .shadow(color: RelayTheme.accent.opacity(0.17), radius: 5, y: 3)
    }
}

struct SidebarView: View {
    @EnvironmentObject private var model: AppModel
    @EnvironmentObject private var preferences: AppPreferences
    @Environment(\.locale) private var locale

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            HStack(spacing: 10) {
                RelayMark()
                Text("Codex Relay").font(.system(size: 18, weight: .bold, design: .rounded))
            }.padding(.horizontal, 7)
            VStack(spacing: 5) {
                ForEach(SidebarSection.allCases) { item in
                    if item == .settings { HudDivider().padding(7) }
                    SidebarItem(item: item, selected: model.section == item) { model.section = item }
                }
            }
            Spacer(minLength: 0)
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    HudLabel(text: "当前账号")
                    Spacer()
                    Text("v" + AppVersion.display).font(.caption).foregroundStyle(RelayTheme.textMuted)
                }
                if let account = model.currentAccount {
                    Button {
                        model.selectedAccountID = account.id
                        model.section = .accounts
                    } label: {
                        HStack {
                            AccountAvatar(account: account, size: 32)
                            VStack(alignment: .leading) {
                                Text(account.displayName(locale: locale)).font(.headline)
                                Text(account.email ?? account.alias).font(.caption).foregroundStyle(RelayTheme.textMuted)
                            }.lineLimit(1)
                            Spacer()
                            Image(systemName: "chevron.right").font(.caption)
                        }.contentShape(Rectangle())
                    }.buttonStyle(.plain)
                    UsageBar(title: "5 小时", window: account.usage?.primary, compact: true, mode: preferences.quotaDisplayMode)
                    UsageBar(title: "1 周", window: account.usage?.secondary, compact: true, mode: preferences.quotaDisplayMode)
                } else if let auth = model.unmanagedAuth {
                    Text(auth.email ?? L10n.text("未纳入账号仓库")).lineLimit(1)
                    Button(L10n.text("捕获当前账号")) { model.captureCurrentAccount() }.buttonStyle(HudButtonStyle(primary: true))
                } else {
                    Text(L10n.text("未检测到活动账号")).foregroundStyle(RelayTheme.textMuted)
                    Button(L10n.text("添加账号")) { model.beginAddAccount() }.buttonStyle(HudButtonStyle(primary: true))
                }
            }.padding(13).background(RelayTheme.background, in: RoundedRectangle(cornerRadius: 16))
        }
        .foregroundStyle(RelayTheme.text)
        .padding(.horizontal, 13).padding(.vertical, 19)
        .background(RelayTheme.panel)
    }
}

private struct SidebarItem: View {
    @Environment(\.locale) private var locale
    let item: SidebarSection
    let selected: Bool
    let action: () -> Void
    @State private var hovering = false
    var body: some View {
        Button(action: action) {
            HStack(spacing: 12) {
                Image(systemName: item.icon).font(.system(size: 15, weight: .medium)).frame(width: 20)
                Text(item.title.localized(locale: locale)).font(.system(size: 14, weight: selected ? .semibold : .medium))
                Spacer()
            }
            .foregroundStyle(selected ? RelayTheme.accent : RelayTheme.textMuted)
            .padding(.horizontal, 12).frame(height: 40)
            .background(selected ? RelayTheme.accent.opacity(0.11) : hovering ? RelayTheme.hover : .clear,
                        in: RoundedRectangle(cornerRadius: 11))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(selected ? .isSelected : [])
        .onHover { hovering = $0 }
    }
}
