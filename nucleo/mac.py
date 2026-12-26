"""macOS: el programa vive en el Dock. Al pulsar su icono abre la página; con Cmd+Q se cierra bien.

AppKit exige el hilo principal, así que el servidor va en otro.
"""
import logging
import threading

log = logging.getLogger("radiochat")


def _sin_siesta():
    """Pide a macOS que no frene el programa cuando no se ve (App Nap): perdería audio y contestaría tarde.
    Hay que pedirlo así, porque el NSAppSleepDisabled del Info.plist ya no lo respeta."""
    try:
        from Foundation import NSProcessInfo, NSUserDefaults
        NSUserDefaults.standardUserDefaults().setBool_forKey_(True, "NSAppSleepDisabled")
        # NSActivityUserInitiatedAllowingIdleSystemSleep | NSActivityLatencyCritical
        return NSProcessInfo.processInfo().beginActivityWithOptions_reason_(0x00EFFFFF | 0xFF00000000, "Listening to the radio")
    except Exception:
        log.exception("no se pudo desactivar App Nap")


def corre(trabajo, servidor):
    """trabajo(): hace funcionar el servidor hasta que acaba."""
    from AppKit import NSApplication, NSApplicationActivationPolicyRegular, NSMenu, NSMenuItem
    from Foundation import NSObject
    from PyObjCTools import AppHelper

    app = NSApplication.sharedApplication()
    despierto = _sin_siesta()                     # noqa: F841  (vale mientras exista)
    acabado = threading.Event()

    class Delegado(NSObject):
        def applicationShouldHandleReopen_hasVisibleWindows_(self, _app, _hay):
            servidor.abre_pagina()
            return False

        def applicationShouldTerminate_(self, _app):
            if acabado.is_set():
                return 1                          # NSTerminateNow
            servidor.sal()
            return 0                              # NSTerminateCancel: el hilo terminará la aplicación al acabar

    def hilo():
        try:
            trabajo()
        finally:                                  # con la emisora ya en recepción
            acabado.set()
            AppHelper.callAfter(app.terminate_, None)

    delegado = Delegado.alloc().init()
    app.setDelegate_(delegado)
    app.setActivationPolicy_(NSApplicationActivationPolicyRegular)
    barra, entrada, menu = NSMenu.alloc().init(), NSMenuItem.alloc().init(), NSMenu.alloc().init()
    menu.addItemWithTitle_action_keyEquivalent_("Quit RadioChat", "terminate:", "q")
    entrada.setSubmenu_(menu)
    barra.addItem_(entrada)
    app.setMainMenu_(barra)
    threading.Thread(target=hilo, daemon=True).start()
    app.run()
