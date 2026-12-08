import QtQuick
import "Palette.js" as Palette

// Une entrée du Tartarus : touche, molette, bouton du pouce ou direction de la croix.
Item {
    id: root

    required property string ident
    required property var backend
    required property string serif
    property string number: ""
    property bool small: false
    property var radii: [height / 2, height / 2, height / 2, height / 2]

    readonly property var view: backend.views[ident]
    readonly property bool selected: backend.selected === ident
    readonly property color ink: view.target ? Palette.deep[view.target]
                               : view.inherited ? Palette.sage : Palette.tint[backend.layer]

    z: selected ? 1 : 0
    scale: view.held || tap.pressed ? 0.95 : 1
    activeFocusOnTab: true

    Accessible.role: Accessible.Button
    Accessible.name: view.name
    Accessible.checkable: true
    Accessible.checked: selected
    Accessible.onPressAction: backend.select(ident)
    Keys.onSpacePressed: backend.select(ident)
    Keys.onReturnPressed: backend.select(ident)

    Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }

    component Stone: Rectangle {
        topLeftRadius: root.radii[0]
        topRightRadius: root.radii[1]
        bottomRightRadius: root.radii[2]
        bottomLeftRadius: root.radii[3]
        antialiasing: true
    }

    // L'onde qui part de la touche choisie.
    Stone {
        id: ripple
        anchors.fill: parent
        color: "transparent"
        border { width: 1; color: Palette.lime }
        opacity: 0
        ParallelAnimation {
            id: wave
            loops: 2
            NumberAnimation { target: ripple; property: "scale"; from: 1; to: 1.75; duration: 1000; easing.type: Easing.OutCubic }
            NumberAnimation { target: ripple; property: "opacity"; from: 0.9; to: 0; duration: 1000; easing.type: Easing.OutCubic }
        }
    }
    onSelectedChanged: {
        if (selected) {
            wave.restart()
        } else {
            wave.stop()
            ripple.opacity = 0
        }
    }

    Stone {
        anchors.fill: parent
        color: root.view.target ? Palette.tint[root.view.target] : Palette.key
        Behavior on color { ColorAnimation { duration: 200 } }
    }
    Stone {
        anchors.fill: parent
        color: hover.hovered ? Qt.rgba(1, 1, 0.94, 0.09) : "transparent"
        border {
            width: root.selected || root.activeFocus ? 2 : 1
            color: root.selected ? Palette.lime
                 : root.activeFocus ? Palette.ivory : Qt.rgba(1, 1, 0.94, 0.09)
        }
    }

    Text {
        visible: root.number !== ""
        anchors.horizontalCenter: parent.horizontalCenter
        y: 8
        text: root.number
        color: root.view.target ? root.ink : Palette.sage
        font { family: "Onest"; pixelSize: 11 }
    }
    Text {
        readonly property int size: text.length
        anchors {
            fill: parent
            leftMargin: 5; rightMargin: 5
            topMargin: root.number !== "" ? 15 : 0
        }
        text: root.view.text
        color: root.ink
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        wrapMode: root.height < 40 ? Text.NoWrap : Text.Wrap
        elide: Text.ElideRight
        maximumLineCount: root.height < 40 ? 1 : 2
        lineHeight: 0.92
        fontSizeMode: Text.Fit
        minimumPixelSize: 10
        font {
            family: root.small ? "Onest" : root.serif
            pixelSize: root.small ? (size <= 2 ? 18 : size <= 5 ? 13 : 11)
                                  : (size <= 2 ? 28 : size <= 6 ? 19 : size <= 8 ? 16 : 13)
        }
        Behavior on color { ColorAnimation { duration: 200 } }
    }

    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler {
        id: tap
        gesturePolicy: TapHandler.ReleaseWithinBounds
        onTapped: root.backend.select(root.ident)
    }
}
