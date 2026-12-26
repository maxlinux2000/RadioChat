# Aspecto del DMG: la ventana de siempre, con el programa, una flecha y la carpeta Aplicaciones. Lo usa macos.sh
app = defines.get("app", "construye/macos/RadioChat.app")  # noqa: F821  (lo pone dmgbuild)
format = "UDZO"
files = [app]
symlinks = {"Applications": "/Applications"}
icon = "empaqueta/icono.icns"
background = "empaqueta/dmg.png"
window_rect = ((200, 200), (600, 400))
default_view = "icon-view"
show_toolbar = show_status_bar = show_sidebar = show_pathbar = show_tab_view = False
icon_size = 112
text_size = 13
icon_locations = {"RadioChat.app": (150, 190), "Applications": (450, 190)}
