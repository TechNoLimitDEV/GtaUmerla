// SPDX-License-Identifier: GPL-3.0-only
// Veyra FX. ReShade runs on our SDR swapchain. LSFG stays under user control.
import QtQuick
import QtQuick.Window
import QtQuick.Layouts

VGroup {
    id: card
    objectName: "fx-output"
    readonly property var host: Window.window
    readonly property bool russian: String(veyra.uiLanguage || Qt.uiLanguage).toLowerCase().startsWith("ru")
    readonly property bool hasFx: typeof veyra.fxPreset === "function"
    property int selectedIndex: hasFx ? veyra.fxPreset() : 0
    property int effectState: hasFx ? veyra.fxState() : 0
    property bool steamError: false
    readonly property bool needsFgOff: veyra.fgEnabled === true || veyra.fgActive === true
    readonly property bool canPrepare: veyra.hasSource === true && !veyra.applying &&
                                       host !== null && typeof host.goPage === "function" &&
                                       host.visibility !== Window.FullScreen
    function trFx(ru, en) { return russian ? ru : en }
    function prepare() {
        if (!canPrepare) return
        if (needsFgOff) return
        if (host.visibility === Window.Maximized) host.showNormal()
        host.goPage("min")
        host.requestActivate()
    }

    Timer {
        running: card.visible && card.hasFx
        repeat: true
        interval: 250
        onTriggered: {
            card.selectedIndex = veyra.fxPreset()
            card.effectState = veyra.fxState()
        }
    }

    VRow {
        label: "ReShade"
        hintBelow: true
        hintColor: card.effectState >= 3 ? Theme.warn : Theme.t3
        hint: !card.hasFx ? card.trFx("Нужна сборка Veyra FX", "Veyra FX build required")
              : [card.trFx("Цвет и детализация на экране", "Display colour and detail"),
                 card.trFx("Ожидание следующего кадра", "Waiting for the next frame"),
                 card.trFx("Обработка SDR включена", "SDR effects enabled"),
                 card.trFx("Нужен вывод SDR без XeSS FG", "Requires SDR output without XeSS FG"),
                 card.trFx("Проверьте файлы VeyraFX. Выключите и снова выберите пресет.",
                           "Check VeyraFX files. Select Off and retry.")][card.effectState]
        VSelect {
            objectName: "fx-reshade"
            enabled: card.hasFx
            options: (card.hasFx ? veyra.fxPresets() : ["Off"]).map((name, i) => ({
                id: String(i), label: i === 0 ? card.trFx("Выкл.", "Off") : name
            }))
            value: options[card.selectedIndex]?.label ?? options[0].label
            onPicked: id => {
                veyra.setFxPreset(Number(id))
                card.selectedIndex = veyra.fxPreset()
                card.effectState = card.selectedIndex ? 1 : 0
            }
        }
    }

    VRow {
        label: "Lossless Scaling"
        hintBelow: true
        hintColor: card.steamError ? Theme.warn : Theme.t3
        hint: card.steamError ? card.trFx("Steam недоступен. Запустите Lossless Scaling вручную.",
                                         "Steam unavailable. Start Lossless Scaling manually.")
                              : card.trFx("Выберите LS1 или LSFG в приложении Lossless Scaling.",
                                          "Choose LS1 or LSFG in the Lossless Scaling app.")
        VButton {
            objectName: "fx-steam"
            text: card.trFx("Открыть в Steam", "Open in Steam")
            enabled: typeof veyra.launchLosslessScaling === "function"
            onClicked: card.steamError = !veyra.launchLosslessScaling()
        }
    }

    VRow {
        label: card.trFx("Окно для LSFG", "LSFG window")
        hintBelow: true
        hint: !veyra.hasSource ? card.trFx("Сначала откройте видео или захват.", "Open a video or capture source first.")
              : card.host && card.host.visibility === Window.FullScreen
                ? card.trFx("Выйдите из полноэкранного режима.", "Exit fullscreen first.")
              : card.needsFgOff
                ? card.trFx("Отключите генерацию Veyra перед запуском LSFG.", "Disable Veyra frame generation before LSFG.")
                : card.trFx("Перейдите в кинорежим. Нажмите Scale в Lossless Scaling и вернитесь к видео.",
                            "Enter cinema mode. Press Scale in Lossless Scaling and refocus the video.")
        VButton {
            objectName: "fx-cinema"
            primary: true
            text: veyra.fgEnabled ? card.trFx("Отключить FG", "Disable FG")
                                  : card.trFx("Кинорежим", "Cinema mode")
            enabled: card.canPrepare && (!card.needsFgOff || veyra.fgEnabled)
            onClicked: {
                if (veyra.fgEnabled) veyra.fgEnabled = false
                else card.prepare()
            }
        }
    }
}
