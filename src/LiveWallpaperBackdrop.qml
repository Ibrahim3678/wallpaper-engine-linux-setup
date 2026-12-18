pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: root
    property string path: ""

    FileView {
        id: manifest
        path: `${Quickshell.env("XDG_CACHE_HOME") || Quickshell.env("HOME") + "/.cache"}/end4-live-wallpaper/backdrop-path`
        preload: true
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: root.path = text().trim()
        onLoadFailed: root.path = ""
        Component.onCompleted: reload()
    }

    Timer {
        interval: 10000
        repeat: true
        running: true
        onTriggered: manifest.reload()
    }
}
