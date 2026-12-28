"""Panel táctil flotante: gestos -> teclas (Windows, solo librería estándar)."""
import ctypes
import tkinter as tk
from ctypes import wintypes

TECLAS = {"w": 0x57, "a": 0x41, "s": 0x53, "d": 0x44,
          "z": 0x5A, "tab": 0x09, "esc": 0x1B,
          "space": 0x20}
UMBRAL = 40  # píxeles para contar como deslizamiento

user32 = ctypes.windll.user32
user32.SetProcessDPIAware()
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetParent.argtypes = [wintypes.HWND]
user32.GetParent.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetPropW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.HANDLE]
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]


def tecla(nombre, soltar=False):
    vk = TECLAS[nombre]
    scan = user32.MapVirtualKeyW(vk, 0)
    user32.keybd_event(vk, scan, 2 if soltar else 0, 0)


class App:
    def __init__(self, root):
        self.root = root
        self.destino = None
        self.ancla = None
        self.activa = None      # tecla que se está manteniendo
        self.toques = 0
        self.t_toques = None    # espera entre toques
        self.t_largo = None     # espera para "mantener"
        self.t_repetir = None

        root.title("Gestos")
        root.geometry("360x320+80+80")
        root.attributes("-topmost", True)
        root.attributes("-alpha", 0.85)
        root.protocol("WM_DELETE_WINDOW", self.cerrar)

        self.activo = True
        self.boton = tk.Button(root, text="ACTIVO (tocar para pausar)",
                               bg="#16a34a", fg="white",
                               font=("Segoe UI", 12, "bold"), pady=8,
                               command=self.alternar)
        self.boton.pack(fill="x")

        self.zona = tk.Label(root, bg="#1e293b", fg="white",
                             font=("Segoe UI", 16), text="Desliza o toca aquí")
        self.zona.pack(fill="both", expand=True)
        self.zona.bind("<ButtonPress-1>", self.presionar)
        self.zona.bind("<B1-Motion>", self.mover)
        self.zona.bind("<ButtonRelease-1>", self.levantar)
        # Respaldo si Windows convierte "mantener" en clic derecho
        self.zona.bind("<ButtonRelease-3>", self.clic_derecho)

        root.update_idletasks()
        self.hwnd = user32.GetParent(root.winfo_id())
        # Desactiva el "mantener pulsado = clic derecho" en el panel
        for h in (self.hwnd, self.zona.winfo_id()):
            user32.SetPropW(h, "MicrosoftTabletPenServiceProperty", 1)
        estilo = user32.GetWindowLongW(self.hwnd, -20)
        user32.SetWindowLongW(self.hwnd, -20, estilo | 0x08000000)
        self.vigilar_foco()

    def alternar(self):
        self.activo = not self.activo
        if self.activo:
            self.boton.config(text="ACTIVO (tocar para pausar)", bg="#16a34a")
            self.zona.pack(fill="both", expand=True)
            self.root.geometry("360x320")
        else:
            # Suelta todo y deja solo el botón para no tapar la pantalla
            self.cancelar("t_largo")
            self.cancelar("t_toques")
            self.soltar_tecla()
            self.ancla = None
            self.toques = 0
            self.boton.config(text="PAUSADO (tocar para activar)", bg="#b91c1c")
            self.zona.pack_forget()
            self.root.geometry("360x50")

    def vigilar_foco(self):
        actual = user32.GetForegroundWindow()
        if actual and actual != self.hwnd:
            self.destino = actual
        self.root.after(150, self.vigilar_foco)

    def cancelar(self, nombre):
        tarea = getattr(self, nombre)
        if tarea:
            self.root.after_cancel(tarea)
            setattr(self, nombre, None)

    def enfocar(self):
        if self.destino and user32.GetForegroundWindow() == self.hwnd:
            user32.SetForegroundWindow(self.destino)

    def mantener(self, nombre):
        if nombre == self.activa:
            return
        self.soltar_tecla()
        self.enfocar()
        self.activa = nombre
        self.toques = 0
        tecla(nombre)
        self.t_repetir = self.root.after(400, self.repetir)
        self.zona.config(text=f"Manteniendo {nombre.upper()}")

    def repetir(self):
        tecla(self.activa)  # imita la repetición de un teclado real
        self.t_repetir = self.root.after(50, self.repetir)

    def soltar_tecla(self):
        self.cancelar("t_repetir")
        if self.activa:
            tecla(self.activa, soltar=True)
            self.activa = None
            self.zona.config(text="Desliza o toca aquí")

    def presionar(self, e):
        self.cancelar("t_toques")
        self.ancla = (e.x_root, e.y_root)
        self.t_largo = self.root.after(500, self.toque_largo)

    def toque_largo(self):
        self.t_largo = None
        self.mantener("z")

    def mover(self, e):
        if not self.ancla or self.activa == "z":
            return
        dx, dy = e.x_root - self.ancla[0], e.y_root - self.ancla[1]
        if max(abs(dx), abs(dy)) < UMBRAL:
            return
        self.cancelar("t_largo")
        self.ancla = (e.x_root, e.y_root)
        if abs(dx) > abs(dy):
            self.mantener("d" if dx > 0 else "a")
        else:
            self.mantener("s" if dy > 0 else "w")

    def levantar(self, e):
        if not self.ancla:
            return
        self.ancla = None
        self.cancelar("t_largo")
        if self.activa:
            self.soltar_tecla()
            return
        self.toques += 1
        if self.toques >= 3:
            self.terminar_toques()
        else:
            self.t_toques = self.root.after(350, self.terminar_toques)

    def terminar_toques(self):
        self.t_toques = None
        nombre = {1: "space", 2: "tab", 3: "esc"}.get(self.toques)
        self.toques = 0
        if nombre:
            self.enfocar()
            tecla(nombre)
            tecla(nombre, soltar=True)
            self.zona.config(text="ESPACIO" if nombre == "space" else nombre.upper())

    def clic_derecho(self, e):
        self.cancelar("t_largo")
        self.ancla = None
        self.enfocar()
        tecla("z")
        self.root.after(100, lambda: tecla("z", soltar=True))

    def cerrar(self):
        self.soltar_tecla()
        self.root.destroy()


if __name__ == "__main__":
    ventana = tk.Tk()
    App(ventana)
    ventana.mainloop()
