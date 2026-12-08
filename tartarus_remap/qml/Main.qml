import QtQuick
import QtQuick.Shapes
import QtQuick.Window
import "Palette.js" as Palette

Window {
    id: window

    required property var backend
    required property string serif
    readonly property bool choosing: backend.selected !== ""

    width: 1120
    height: 790
    minimumWidth: 560
    minimumHeight: 395
    visible: true
    title: "Tartarus Pro"
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint

    onActiveChanged: backend.setActive(active)
    onChoosingChanged: if (choosing) catcher.forceActiveFocus()

    // La vitre. Le flou derrière elle est fait par Niri.
    Rectangle {
        anchors.fill: parent
        radius: 32
        antialiasing: true
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(17 / 255, 21 / 255, 16 / 255, 0.8) }
            GradientStop { position: 1; color: Qt.rgba(46 / 255, 50 / 255, 34 / 255, 0.74) }
        }
        border { width: 1; color: Palette.line }

        DragHandler { target: null; onActiveChanged: if (active) window.startSystemMove() }
        TapHandler { onTapped: window.backend.select("") }
    }

    // Tout est dessiné à la taille de la maquette puis mis à l'échelle.
    Item {
        id: stage
        readonly property real factor: Math.min(window.width / 1120, window.height / 790)
        width: window.width / factor
        height: window.height / factor
        scale: factor
        transformOrigin: Item.TopLeft

        // Reçoit les touches du clavier pendant un choix.
        Item {
            id: catcher
            focus: true
            Keys.onPressed: (event) => {
                if (!window.choosing)
                    return
                event.accepted = true
                if (!event.isAutoRepeat)
                    window.backend.keyDown(event.nativeScanCode)
            }
            Keys.onReleased: (event) => {
                if (!window.choosing)
                    return
                event.accepted = true
                if (!event.isAutoRepeat)
                    window.backend.keyUp(event.nativeScanCode)
            }
        }

        Text {
            x: 28; y: 16
            height: 44
            verticalAlignment: Text.AlignVCenter
            text: "Tartarus Pro"
            color: Palette.ivory
            font { family: window.serif; pixelSize: 26 }
        }

        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            y: 16
            width: tabs.width + 8
            height: 44
            radius: 22
            color: Qt.rgba(8 / 255, 11 / 255, 8 / 255, 0.34)
            Row {
                id: tabs
                anchors.centerIn: parent
                spacing: 2
                Repeater {
                    model: 3
                    Pill {
                        id: tab
                        required property int index
                        readonly property int rank: index + 1
                        readonly property bool current: window.backend.layer === rank
                        label: "Layer " + rank
                        color: current ? Palette.tint[rank] : "transparent"
                        ink: current ? Palette.deep[rank] : Palette.tint[rank]
                        activeFocusOnTab: !window.choosing
                        Accessible.checkable: true
                        Accessible.checked: current
                        onClicked: window.backend.layer = rank
                        Shape {
                            width: 16; height: 16
                            preferredRendererType: Shape.CurveRenderer
                            ShapePath {
                                strokeWidth: -1
                                fillColor: tab.ink
                                fillRule: ShapePath.WindingFill
                                PathSvg { path: Palette.shape[tab.rank] }
                            }
                        }
                    }
                }
            }
        }

        Rectangle {
            id: closer
            anchors { right: parent.right; rightMargin: 18 }
            y: 18
            width: 40; height: 40; radius: 20
            color: Qt.rgba(1, 1, 0.94, closeHover.hovered ? 0.12 : 0)
            border { width: activeFocus ? 2 : 1; color: activeFocus ? Palette.ivory : Palette.line }
            activeFocusOnTab: !window.choosing
            Accessible.role: Accessible.Button
            Accessible.name: "Fermer la fenêtre"
            Accessible.onPressAction: window.close()
            Keys.onSpacePressed: window.close()
            Keys.onReturnPressed: window.close()
            Shape {
                anchors.centerIn: parent
                width: 14; height: 14
                preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    strokeColor: Palette.ivory
                    strokeWidth: 1.6
                    fillColor: "transparent"
                    capStyle: ShapePath.RoundCap
                    PathSvg { path: "M3 3L11 11M11 3L3 11" }
                }
            }
            HoverHandler { id: closeHover; cursorShape: Qt.PointingHandCursor }
            TapHandler { onTapped: window.close() }
        }

        // Le Tartarus.
        Item {
            id: device
            readonly property real ceiling: 68
            readonly property real ground: stage.height - (window.choosing ? picker.height - 14 : 64)
            width: 392 + 80 + 180
            height: 312
            anchors.horizontalCenter: parent.horizontalCenter
            y: ceiling + (ground - ceiling - height) / 2
            // Au repos, le Tartarus prend ses aises.
            scale: window.choosing ? 1 : 1.3
            Behavior on y { NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }
            Behavior on scale { NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }

            component Key: Pebble {
                backend: window.backend
                serif: window.serif
                activeFocusOnTab: !window.choosing
            }

            Repeater {
                model: 19
                Key {
                    required property int index
                    readonly property int rank: index + 1
                    ident: String(rank).padStart(2, "0")
                    number: ident
                    x: (index % 5) * 80
                    y: Math.floor(index / 5) * 80
                    width: 72; height: 72
                    radii: [0, 1, 2, 3].map(k => Palette.corner(rank, k))
                }
            }
            Repeater {
                model: ["wheel_up", "wheel_click", "wheel_down"]
                Key {
                    required property int index
                    required property string modelData
                    ident: modelData
                    small: true
                    x: 322
                    y: 240 + index * 24.67
                    width: 68; height: 22.67
                    radii: index === 0 ? [18, 18, 5, 5] : index === 1 ? [5, 5, 5, 5] : [5, 5, 18, 18]
                }
            }

            Item {
                x: 472
                width: 180
                height: parent.height

                Key {
                    ident: "thumb"
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: 92; height: 48
                    radii: [24, 22, 24, 21]
                }
                Shape {
                    y: 60
                    width: 180; height: 180
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        fillColor: Qt.rgba(150 / 255, 190 / 255, 84 / 255, 0.2)
                        strokeColor: Qt.rgba(206 / 255, 232 / 255, 150 / 255, 0.42)
                        strokeWidth: 1
                        joinStyle: ShapePath.RoundJoin
                        PathSvg { path: "M90 90L131.6 10.2A90 90 0 1 1 117.1 4.2Z" }
                    }
                    ShapePath {
                        fillColor: "transparent"
                        strokeColor: Qt.rgba(206 / 255, 232 / 255, 150 / 255, 0.32)
                        strokeWidth: 1
                        capStyle: ShapePath.RoundCap
                        PathSvg { path: "M101 85.4L164 59.4M101 94.6L164 120.6M94.6 101L120.6 164M85.4 101L59.4 164M79 94.6L16 120.6M79 85.4L16 59.4M85.4 79L59.4 16" }
                    }
                }
                Repeater {
                    model: ["pad_n", "pad_ne", "pad_e", "pad_se", "pad_s", "pad_sw", "pad_w", "pad_nw"]
                    Key {
                        required property int index
                        required property string modelData
                        ident: modelData
                        small: true
                        x: 67 + 62 * Math.sin(index * Math.PI / 4)
                        y: 127 - 62 * Math.cos(index * Math.PI / 4)
                        width: 46; height: 46
                    }
                }
                Key {
                    ident: "20"
                    number: "20"
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 252
                    width: 124; height: 60
                    radii: [30, 27, 30, 28]
                }
            }
        }

        // Une phrase utile, ou ce qui empêche le remappage de marcher.
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            y: stage.height - 58
            height: 36
            spacing: 12
            opacity: window.choosing ? 0 : 1
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 160 } }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                readonly property string trouble: window.backend.error || window.backend.problem
                text: {
                    window.backend.views
                    return trouble || window.backend.hint(window.backend.layer)
                }
                color: trouble ? Palette.tint[3] : Palette.sage
                font { family: "Onest"; pixelSize: 14 }
                Accessible.role: Accessible.StaticText
                Accessible.name: text
            }
            Pill {
                visible: window.backend.stopped
                label: "Démarrer"
                strong: true
                color: Palette.lime
                ink: Palette.onLime
                onClicked: window.backend.startService()
            }
        }

        Item {
            anchors.bottom: parent.bottom
            width: parent.width
            height: window.choosing ? picker.height : 0
            clip: true
            visible: height > 0
            Behavior on height { NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }
            // Un clic entre deux touches du panneau ne le referme pas.
            TapHandler { gesturePolicy: TapHandler.ReleaseWithinBounds }
            Picker {
                id: picker
                width: parent.width
                height: implicitHeight
                backend: window.backend
                serif: window.serif
            }
        }
    }
}
