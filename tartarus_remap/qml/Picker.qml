import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import "Palette.js" as Palette

// Le clavier de choix, qui monte comme de l'eau.
Item {
    id: root

    required property var backend
    required property string serif
    // Garde le dernier contenu affiché pendant que le panneau redescend.
    property string ident: ""
    readonly property var current: {
        backend.views
        return backend.currentAction(backend.selected)
    }

    implicitHeight: 362

    Connections {
        target: root.backend
        function onSelectionChanged() {
            if (root.backend.selected !== "")
                root.ident = root.backend.selected
        }
    }

    Shape {
        width: parent.width
        height: parent.height
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeWidth: -1
            fillColor: Palette.water
            startX: 0; startY: 17
            PathCubic { control1X: 110; control1Y: 2; control2X: 215; control2Y: 3; x: 330; y: 13 }
            PathCubic { control1X: 445; control1Y: 23; control2X: 560; control2Y: 28; x: 690; y: 17 }
            PathCubic { control1X: 820; control1Y: 6; control2X: 930; control2Y: 1; x: root.width; y: 14 }
            PathLine { x: root.width; y: root.height - 31 }
            PathArc { x: root.width - 31; y: root.height; radiusX: 31; radiusY: 31 }
            PathLine { x: 31; y: root.height }
            PathArc { x: 0; y: root.height - 31; radiusX: 31; radiusY: 31 }
            PathLine { x: 0; y: 17 }
        }
    }

    RowLayout {
        id: bar
        x: (root.width - width) / 2
        y: 32
        width: 1032
        height: 36
        spacing: 8

        Text {
            text: {
                root.backend.views
                return root.backend.selected !== "" ? root.backend.title(root.backend.selected) : ""
            }
            color: Palette.ivory
            font { family: root.serif; pixelSize: 22 }
            Accessible.role: Accessible.StaticText
            Accessible.name: text
        }
        Text {
            Layout.fillWidth: true
            Layout.leftMargin: 6
            Layout.topMargin: 3
            text: "Appuie sur la nouvelle touche, ou clique dessus ici."
            color: Palette.sage
            elide: Text.ElideRight
            font { family: "Onest"; pixelSize: 14 }
        }
        Pill { label: "Désactiver"; activeFocusOnTab: false; onClicked: root.backend.disable() }
        Pill {
            label: {
                const view = root.backend.views[root.ident]
                return root.backend.layer === 1 || (view && view.target) ? "Par défaut" : "Comme le layer 1"
            }
            activeFocusOnTab: false
            onClicked: root.backend.reset()
        }
        Pill {
            label: "Terminé"
            strong: true
            color: Palette.lime
            ink: Palette.onLime
            activeFocusOnTab: false
            onClicked: root.backend.select("")
        }
    }

    Item {
        x: (root.width - width) / 2
        y: 82
        width: 1032
        height: 254

        Repeater {
            model: root.backend.choices
            Rectangle {
                id: cap
                required property var modelData
                readonly property bool current: root.current === modelData.action
                readonly property bool possible: !modelData.hold || root.backend.canHold(root.ident)

                x: modelData.x
                y: modelData.y
                width: modelData.w
                height: 39
                topLeftRadius: 15
                topRightRadius: 13
                bottomRightRadius: 16
                bottomLeftRadius: 14
                antialiasing: true
                opacity: possible ? 1 : 0.3
                color: current ? Palette.lime
                     : Qt.rgba(240 / 255, 240 / 255, 220 / 255, hover.hovered && possible ? 0.2 : 0.1)

                Accessible.role: Accessible.Button
                Accessible.name: modelData.target
                    ? (modelData.hold ? "Maintenir pour le layer " : "Basculer vers le layer ") + modelData.target
                    : modelData.text
                Accessible.onPressAction: root.backend.assign(modelData.action)

                Text {
                    anchors { fill: parent; leftMargin: 3; rightMargin: 3 }
                    text: cap.modelData.text
                    color: cap.current ? Palette.onLime
                         : cap.modelData.target ? Palette.tint[cap.modelData.target] : Palette.ivory
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    fontSizeMode: Text.HorizontalFit
                    minimumPixelSize: 9
                    font {
                        family: "Onest"
                        pixelSize: text.length <= 2 ? 15 : cap.width < 45 ? 11 : 13
                    }
                }
                HoverHandler { id: hover; cursorShape: cap.possible ? Qt.PointingHandCursor : Qt.ArrowCursor }
                TapHandler {
                    enabled: cap.possible
                    gesturePolicy: TapHandler.ReleaseWithinBounds
                    onTapped: root.backend.assign(cap.modelData.action)
                }
            }
        }
    }
}
