import datetime
import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

# Проверка наличия библиотеки psutil
try:
    import psutil
except ImportError:
    print(
        "Ошибка: Библиотека 'psutil' не установлена!\nВыполните в терминале: pip install psutil"
    )
    sys.exit(1)

LOG_FILE = "system_monitor.log"


class SystemMonitorApp:

    def __init__(self, root):
        self.root = root
        self.root.title("Мониторинг CPU и RAM")
        self.root.geometry("480x560")
        self.root.resizable(False, False)

        # Стилизация
        self.style = ttk.Style()
        self.style.theme_use("clam")

        # Переменные порогов предупреждения (в %)
        self.cpu_threshold = tk.IntVar(value=80)
        self.ram_threshold = tk.IntVar(value=80)
        self.logging_enabled = tk.BooleanVar(value=True)

        # Флаг для однократного всплывающего уведомления
        self.alert_active = False

        self._create_widgets()

        # Первый вызов cpu_percent инициализирует замер (не блокируя GUI)
        psutil.cpu_percent(interval=None)

        # Запуск цикла обновления каждую 1 секунду (1000 мс)
        self.update_metrics()

    def _create_widgets(self):
        # 1. Секция CPU
        cpu_frame = ttk.LabelFrame(self.root, text=" Процессор (CPU) ", padding=10)
        cpu_frame.pack(fill="x", padx=15, pady=5)

        self.cpu_label = ttk.Label(
            cpu_frame, text="Загрузка: 0.0%", font=("Arial", 11, "bold")
        )
        self.cpu_label.pack(anchor="w")

        self.cpu_bar = ttk.Progressbar(cpu_frame, maximum=100, mode="determinate")
        self.cpu_bar.pack(fill="x", pady=5)

        thresh_cpu_box = ttk.Frame(cpu_frame)
        thresh_cpu_box.pack(fill="x", pady=(3, 0))
        ttk.Label(thresh_cpu_box, text="Порог предупреждения (%): ").pack(
            side="left"
        )
        ttk.Spinbox(
            thresh_cpu_box,
            from_=10,
            to=99,
            width=5,
            textvariable=self.cpu_threshold,
        ).pack(side="left")

        # 2. Секция RAM
        ram_frame = ttk.LabelFrame(
            self.root, text=" Оперативная память (RAM) ", padding=10
        )
        ram_frame.pack(fill="x", padx=15, pady=5)

        self.ram_label = ttk.Label(
            ram_frame,
            text="Использование: 0.0% (0.0 ГБ / 0.0 ГБ)",
            font=("Arial", 11, "bold"),
        )
        self.ram_label.pack(anchor="w")

        self.ram_bar = ttk.Progressbar(ram_frame, maximum=100, mode="determinate")
        self.ram_bar.pack(fill="x", pady=5)

        thresh_ram_box = ttk.Frame(ram_frame)
        thresh_ram_box.pack(fill="x", pady=(3, 0))
        ttk.Label(thresh_ram_box, text="Порог предупреждения (%): ").pack(
            side="left"
        )
        ttk.Spinbox(
            thresh_ram_box,
            from_=10,
            to=99,
            width=5,
            textvariable=self.ram_threshold,
        ).pack(side="left")

        # 3. Индикатор предупреждений
        self.status_box = tk.Label(
            self.root,
            text="Статус: Система в норме",
            font=("Arial", 11, "bold"),
            bg="#2ecc71",
            fg="white",
            relief="solid",
            bd=1,
            pady=6,
        )
        self.status_box.pack(fill="x", padx=15, pady=10)

        # 4. Лог-окно приложения
        log_frame = ttk.LabelFrame(
            self.root, text=f" Журнал мониторинга ({LOG_FILE}) ", padding=10
        )
        log_frame.pack(fill="both", expand=True, padx=15, pady=5)

        self.log_text = tk.Text(
            log_frame,
            font=("Consolas", 9),
            height=8,
            relief="solid",
            bd=1,
            state="disabled",
        )
        self.log_text.pack(fill="both", expand=True, pady=(0, 5))

        btn_box = ttk.Frame(log_frame)
        btn_box.pack(fill="x")
        ttk.Checkbutton(
            btn_box, text="Запись в файл", variable=self.logging_enabled
        ).pack(side="left")
        ttk.Button(
            btn_box, text="Очистить лог на экране", command=self.clear_screen_log
        ).pack(side="right")

    def update_metrics(self):
        """Периодическое получение данных и проверка порогов."""
        # 1. Получение метрик
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()

        ram_percent = mem.percent
        ram_used_gb = mem.used / (1024**3)
        ram_total_gb = mem.total / (1024**3)

        # 2. Обновление элементов интерфейса
        self.cpu_label.config(text=f"Загрузка: {cpu:.1f}%")
        self.cpu_bar["value"] = cpu

        self.ram_label.config(
            text=f"Использование: {ram_percent:.1f}% ({ram_used_gb:.1f} ГБ / {ram_total_gb:.1f} ГБ)"
        )
        self.ram_bar["value"] = ram_percent

        # 3. Проверка превышения порогов
        cpu_alert = cpu >= self.cpu_threshold.get()
        ram_alert = ram_percent >= self.ram_threshold.get()

        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if cpu_alert or ram_alert:
            reasons = []
            if cpu_alert:
                reasons.append(f"CPU: {cpu:.1f}%")
            if ram_alert:
                reasons.append(f"RAM: {ram_percent:.1f}%")

            alert_msg = f"ВНИМАНИЕ: Превышен порог ({', '.join(reasons)})!"
            self.status_box.config(
                text=f"⚠️ {alert_msg}", bg="#e74c3c", fg="white"
            )

            log_entry = (
                f"[{now_str}] [ПРЕДУПРЕЖДЕНИЕ] {alert_msg} | CPU: {cpu:.1f}%, RAM: {ram_percent:.1f}%\n"
            )
            self._write_log(log_entry, is_warning=True)
            self.alert_active = True
        else:
            self.status_box.config(
                text="✓ Статус: Система в норме", bg="#2ecc71", fg="white"
            )
            log_entry = f"[{now_str}] [ИНФО] CPU: {cpu:.1f}%, RAM: {ram_percent:.1f}%\n"
            self._write_log(log_entry, is_warning=False)
            self.alert_active = False

        # Планируем следующий опрос через 1 секунду
        self.root.after(1000, self.update_metrics)

    def _write_log(self, text, is_warning=False):
        # 1. Вывод на экран
        self.log_text.config(state="normal")
        self.log_text.insert(tk.END, text)
        self.log_text.see(tk.END)
        self.log_text.config(state="disabled")

        # 2. Запись в файл на диске
        if self.logging_enabled.get():
            try:
                with open(LOG_FILE, "a", encoding="utf-8") as f:
                    f.write(text)
            except Exception as e:
                print(f"Ошибка записи в лог-файл: {e}", file=sys.stderr)

    def clear_screen_log(self):
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", tk.END)
        self.log_text.config(state="disabled")


if __name__ == "__main__":
    root = tk.Tk()
    app = SystemMonitorApp(root)
    root.mainloop()
