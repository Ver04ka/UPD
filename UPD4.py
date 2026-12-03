import re
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk


class ColorConverterApp:

    def __init__(self, root):
        self.root = root
        self.root.title("Конвертер цветов HEX ⇄ RGB")
        self.root.geometry("460x520")
        self.root.resizable(False, False)

        # Стилизация
        self.style = ttk.Style()
        self.style.theme_use("clam")

        # Флаг для предотвращения бесконечной рекурсии при взаимном обновлении
        self._updating = False

        # Переменные каналов (R, G, B)
        self.r_var = tk.IntVar(value=52)
        self.g_var = tk.IntVar(value=152)
        self.b_var = tk.IntVar(value=219)
        self.hex_var = tk.StringVar(value="#3498DB")

        self._create_widgets()
        self._sync_from_rgb()

    def _create_widgets(self):
        # 1. Поле предпросмотра текущего цвета
        preview_frame = ttk.LabelFrame(
            self.root, text=" Предпросмотр цвета ", padding=10
        )
        preview_frame.pack(fill="x", padx=15, pady=(10, 5))

        self.color_box = tk.Label(
            preview_frame,
            text="",
            bg="#3498DB",
            height=3,
            relief="solid",
            bd=1,
            cursor="hand2",
        )
        self.color_box.pack(fill="x")
        # Клик по квадрату цвета открывает системную палитру
        self.color_box.bind("<Button-1>", lambda e: self.pick_color())

        btn_palette = ttk.Button(
            preview_frame,
            text="Выбрать из системной палитры...",
            command=self.pick_color,
        )
        btn_palette.pack(pady=(8, 0))

        # 2. Секция HEX
        hex_frame = ttk.LabelFrame(
            self.root, text=" HEX Формат (#RRGGBB) ", padding=10
        )
        hex_frame.pack(fill="x", padx=15, pady=5)

        self.hex_entry = ttk.Entry(
            hex_frame,
            textvariable=self.hex_var,
            font=("Consolas", 13, "bold"),
            justify="center",
        )
        self.hex_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        # Обновление по нажатию Enter или потере фокуса
        self.hex_entry.bind("<Return>", lambda e: self._on_hex_input())
        self.hex_entry.bind("<FocusOut>", lambda e: self._on_hex_input())

        btn_apply_hex = ttk.Button(
            hex_frame, text="Применить", command=self._on_hex_input
        )
        btn_apply_hex.pack(side="left", padx=(0, 5))

        btn_copy_hex = ttk.Button(
            hex_frame,
            text="Копировать",
            command=lambda: self.copy_to_clipboard(self.hex_var.get()),
        )
        btn_copy_hex.pack(side="right")

        # 3. Секция RGB
        rgb_frame = ttk.LabelFrame(
            self.root, text=" RGB Формат (0-255) ", padding=10
        )
        rgb_frame.pack(fill="x", padx=15, pady=5)

        # Слайдеры для каждого канала
        self._create_slider(
            rgb_frame, "Красный (R):", self.r_var, "#e74c3c"
        )
        self._create_slider(
            rgb_frame, "Зелёный (G):", self.g_var, "#2ecc71"
        )
        self._create_slider(rgb_frame, "Синий (B):", self.b_var, "#3498db")

        # Строка с общим представлением rgb(...) и кнопкой копирования
        copy_rgb_frame = ttk.Frame(rgb_frame)
        copy_rgb_frame.pack(fill="x", pady=(10, 0))

        self.rgb_string_label = ttk.Label(
            copy_rgb_frame,
            text="rgb(52, 152, 219)",
            font=("Consolas", 11, "bold"),
        )
        self.rgb_string_label.pack(side="left")

        btn_copy_rgb = ttk.Button(
            copy_rgb_frame,
            text="Копировать RGB",
            command=lambda: self.copy_to_clipboard(
                self.rgb_string_label.cget("text")
            ),
        )
        btn_copy_rgb.pack(side="right")

    def _create_slider(self, parent, label_text, var, color):
        frame = ttk.Frame(parent)
        frame.pack(fill="x", pady=3)

        lbl = tk.Label(
            frame, text=label_text, width=12, anchor="w", fg=color, font=("Arial", 9, "bold")
        )
        lbl.pack(side="left")

        slider = ttk.Scale(
            frame,
            from_=0,
            to=255,
            variable=var,
            command=lambda v: self._on_slider_moved(var, v),
        )
        slider.pack(side="left", fill="x", expand=True, padx=5)

        val_display = ttk.Label(
            frame, textvariable=var, width=4, font=("Consolas", 10, "bold")
        )
        val_display.pack(side="right")

    def _on_slider_moved(self, var, val):
        var.set(int(float(val)))
        if not self._updating:
            self._sync_from_rgb()

    def _sync_from_rgb(self):
        """Переводит RGB в HEX и красит блок предпросмотра."""
        self._updating = True
        r, g, b = self.r_var.get(), self.g_var.get(), self.b_var.get()
        hex_code = f"#{r:02X}{g:02X}{b:02X}"

        self.hex_var.set(hex_code)
        self.color_box.config(bg=hex_code)
        self.rgb_string_label.config(text=f"rgb({r}, {g}, {b})")
        self._updating = False

    def _on_hex_input(self):
        """Переводит введённый HEX в значения каналов RGB."""
        raw_hex = self.hex_var.get().strip().lstrip("#")

        # Поддержка короткой записи (например, #FFF -> #FFFFFF)
        if len(raw_hex) == 3 and re.match(r"^[0-9a-fA-F]{3}$", raw_hex):
            raw_hex = "".join([c * 2 for c in raw_hex])

        if not re.match(r"^[0-9a-fA-F]{6}$", raw_hex):
            messagebox.showerror(
                "Ошибка HEX",
                "Некорректный HEX-код цвета!\nИспользуйте формат: #RRGGBB (например: #FF5733)",
            )
            self._sync_from_rgb()
            return

        self._updating = True
        r = int(raw_hex[0:2], 16)
        g = int(raw_hex[2:4], 16)
        b = int(raw_hex[4:6], 16)

        self.r_var.set(r)
        self.g_var.set(g)
        self.b_var.set(b)

        formatted_hex = f"#{raw_hex.upper()}"
        self.hex_var.set(formatted_hex)
        self.color_box.config(bg=formatted_hex)
        self.rgb_string_label.config(text=f"rgb({r}, {g}, {b})")
        self._updating = False

    def pick_color(self):
        """Открытие системной палитры цветов."""
        chosen = colorchooser.askcolor(
            color=self.hex_var.get(), title="Выберите цвет"
        )
        if chosen and chosen[1]:
            self.hex_var.set(chosen[1].upper())
            self._on_hex_input()

    def copy_to_clipboard(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        messagebox.showinfo("Успех", f"Скопировано в буфер обмена:\n{text}")


if __name__ == "__main__":
    root = tk.Tk()
    app = ColorConverterApp(root)
    root.mainloop()