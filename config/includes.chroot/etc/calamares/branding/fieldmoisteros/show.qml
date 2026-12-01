import QtQuick 2.0;
import calamares.slideshow 1.0;

Presentation {
    Slide {
        Rectangle {
            anchors.fill: parent
            color: "#030914"
        }

        Column {
            anchors.centerIn: parent
            spacing: 18
            width: parent.width * 0.82

            Text {
                width: parent.width
                text: "WELCOME TO FIELDMOISTEROS"
                color: "#00d9ff"
                font.pixelSize: 25
                font.bold: true
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
            }

            Text {
                width: parent.width
                text: "Your intelligence and security workstation."
                color: "#ffffff"
                font.pixelSize: 18
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
            }

            Text {
                width: parent.width
                text: "Install FieldMoisterOS M0 to configure your system for intelligence research, OSINT, network analysis, and digital forensics."
                color: "#b9cbe0"
                font.pixelSize: 14
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
            }
        }
    }
}
