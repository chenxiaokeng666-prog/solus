// Adapted from Mika (https://github.com/wangzan101/mika, Apache-2.0, a8133a0). Modified for Solus: renamed Mika to Solus,
// background-image skins and Mika settings removed. See ../../NOTICE.
package dev.solus.app.settings

/** 界面配色:跟随系统(默认)、一直浅色、一直深色。 */
enum class ThemeMode {
    System, Light, Dark;

    companion object {
        fun parse(s: String?): ThemeMode = entries.firstOrNull { it.name == s } ?: System
    }
}
