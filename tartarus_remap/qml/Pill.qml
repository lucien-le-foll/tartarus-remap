import QtQuick
import "Palette.js" as Palette

// Bouton arrondi.
Rectangle {
    id: root

    property string label
    property color ink: Palette.ivory
    property bool strong: false
    default property alias content: icon.data
    signal clicked()

    implicitWidth: row.implicitWidth + 32
    implicitHeight: 36
    radius: height / 2
    color: "transparent"
    activeFocusOnTab: true
    border { width: activeFocus ? 2 : 0; color: Palette.ivory }

    Accessible.role: Accessible.Button
    Accessible.name: label
    Accessible.onPressAction: clicked()
    Keys.onSpacePressed: clicked()
    Keys.onReturnPressed: clicked()

    Behavior on color { ColorAnimation { duration: 200 } }

    Rectangle {
        anchors.fill: parent
        radius: parent.radius
        color: Qt.rgba(1, 1, 0.94, hover.hovered ? 0.12 : 0)
    }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: icon.children.length ? 8 : 0
        Item {
            id: icon
            width: children.length ? 16 : 0
            height: 16
            anchors.verticalCenter: parent.verticalCenter
        }
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: root.label
            color: root.ink
            font { family: "Onest"; pixelSize: 14; weight: root.strong ? Font.DemiBold : Font.Medium }
        }
    }
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { gesturePolicy: TapHandler.ReleaseWithinBounds; onTapped: root.clicked() }
}
