import tkinter as tk
from tkinter import ttk
import threading
import time
import winsound
import json
import os
from pystray import Icon, Menu, MenuItem
from PIL import Image, ImageDraw


class PomodoroTimer:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("番茄钟")
        self.root.geometry("350x400")
        self.root.resizable(False, False)

        self.config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pomodoro_config.json")
        self.load_config()

        self.remaining = self.work_duration * 60
        self.running = False
        self.is_work = True
        self.paused = False
        self.tray_icon = None

        self.setup_ui()
        self.update_display()
        self.root.protocol('WM_DELETE_WINDOW', self.minimize_to_tray)

    def load_config(self):
        try:
            with open(self.config_path, 'r') as f:
                config = json.load(f)
            self.work_duration = config.get("work_duration", 25)
            self.break_duration = config.get("break_duration", 5)
        except (FileNotFoundError, json.JSONDecodeError):
            self.work_duration = 25
            self.break_duration = 5

    def save_config(self):
        with open(self.config_path, 'w') as f:
            json.dump({"work_duration": self.work_duration, "break_duration": self.break_duration}, f)

    def setup_ui(self):
        main_frame = ttk.Frame(self.root, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)

        self.mode_label = ttk.Label(main_frame, text="工作中", font=("Microsoft YaHei", 16))
        self.mode_label.pack(pady=(0, 10))

        self.timer_label = ttk.Label(main_frame, text="25:00", font=("Consolas", 56))
        self.timer_label.pack(pady=20)

        self.progress = ttk.Progressbar(main_frame, mode='determinate', length=300)
        self.progress.pack(pady=(0, 20))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=10)

        self.start_btn = ttk.Button(btn_frame, text="开始", command=self.start, width=8)
        self.start_btn.pack(side=tk.LEFT, padx=5)

        self.pause_btn = ttk.Button(btn_frame, text="暂停", command=self.pause, width=8, state=tk.DISABLED)
        self.pause_btn.pack(side=tk.LEFT, padx=5)

        self.reset_btn = ttk.Button(btn_frame, text="重置", command=self.reset, width=8)
        self.reset_btn.pack(side=tk.LEFT, padx=5)

        settings_frame = ttk.Frame(main_frame)
        settings_frame.pack(pady=(20, 0))
        ttk.Button(settings_frame, text="⚙ 设置", command=self.open_settings).pack()

        self.status_label = ttk.Label(main_frame, text="就绪", font=("Microsoft YaHei", 9))
        self.status_label.pack(pady=(10, 0))

    def update_display(self):
        remaining_int = int(self.remaining)
        minutes = remaining_int // 60
        seconds = remaining_int % 60
        self.timer_label.config(text=f"{minutes:02d}:{seconds:02d}")

        total = (self.work_duration if self.is_work else self.break_duration) * 60
        self.progress['maximum'] = total
        self.progress['value'] = total - remaining_int

        if self.tray_icon:
            mode_text = "工作" if self.is_work else "休息"
            self.tray_icon.title = f"番茄钟 - {mode_text} {minutes:02d}:{seconds:02d}"

    def start(self):
        if not self.running:
            self.running = True
            self.paused = False
            self.target_end = time.monotonic() + self.remaining
            self.start_btn.config(state=tk.DISABLED)
            self.pause_btn.config(state=tk.NORMAL)
            self.status_label.config(text="计时中...")
            threading.Thread(target=self._timer_thread, daemon=True).start()
        elif self.paused:
            self.paused = False
            self.target_end = time.monotonic() + self.remaining
            self.pause_btn.config(state=tk.NORMAL)
            self.status_label.config(text="计时中...")

    def pause(self):
        if self.running and not self.paused:
            self.paused = True
            self.pause_btn.config(state=tk.DISABLED)
            self.status_label.config(text="已暂停")

    def reset(self):
        self.running = False
        self.paused = False
        self.is_work = True
        self.remaining = self.work_duration * 60
        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED)
        self.mode_label.config(text="工作中")
        self.status_label.config(text="就绪")
        self.update_display()

    def _timer_thread(self):
        while self.running:
            if not self.paused:
                now = time.monotonic()
                self.remaining = max(0, self.target_end - now)
                self.root.after(0, self.update_display)
                if self.remaining <= 0:
                    self.running = False
                    self.root.after(0, self._timer_finished)
                    break
                time.sleep(0.2)
            else:
                time.sleep(0.1)

    def _timer_finished(self):
        winsound.Beep(1000, 300)
        winsound.Beep(1200, 300)
        winsound.Beep(1000, 300)

        if self.is_work:
            self.is_work = False
            self.remaining = self.break_duration * 60
            self.mode_label.config(text="休息中")
            self.status_label.config(text="工作完成！休息一下")
            if self.tray_icon:
                self.tray_icon.notify("工作时间结束！该休息了")
        else:
            self.is_work = True
            self.remaining = self.work_duration * 60
            self.mode_label.config(text="工作中")
            self.status_label.config(text="休息结束！开始工作")
            if self.tray_icon:
                self.tray_icon.notify("休息时间结束！开始工作吧")

        self.update_display()
        self.start_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED)
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def minimize_to_tray(self):
        self.root.withdraw()
        if not self.tray_icon:
            threading.Thread(target=self._create_tray_icon, daemon=True).start()

    def _create_tray_icon(self):
        image = Image.new('RGB', (64, 64), color='tomato')
        draw = ImageDraw.Draw(image)
        draw.rectangle([14, 8, 50, 54], fill='white')
        draw.ellipse([20, 24, 44, 50], fill='tomato')

        menu = Menu(
            MenuItem("显示窗口", self.show_window, default=True),
            MenuItem("开始/暂停", self.toggle_timer),
            Menu.SEPARATOR,
            MenuItem("退出", self.quit_app)
        )
        self.tray_icon = Icon("pomodoro", image, "番茄钟", menu)
        self.tray_icon.run()

    def show_window(self):
        self.root.after(0, self._restore_window)

    def _restore_window(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def toggle_timer(self):
        if self.running and not self.paused:
            self.root.after(0, self.pause)
        else:
            self.root.after(0, self.start)

    def quit_app(self):
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.after(0, self.root.destroy)

    def open_settings(self):
        settings_win = tk.Toplevel(self.root)
        settings_win.title("设置")
        settings_win.geometry("300x200")
        settings_win.resizable(False, False)
        settings_win.transient(self.root)
        settings_win.grab_set()

        frame = ttk.Frame(settings_win, padding=20)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="工作时长 (分钟):", font=("Microsoft YaHei", 10)).pack(anchor=tk.W, pady=(0, 5))
        work_var = tk.IntVar(value=self.work_duration)
        ttk.Spinbox(frame, from_=1, to=120, textvariable=work_var, width=10).pack(anchor=tk.W, pady=(0, 15))

        ttk.Label(frame, text="休息时长 (分钟):", font=("Microsoft YaHei", 10)).pack(anchor=tk.W, pady=(0, 5))
        break_var = tk.IntVar(value=self.break_duration)
        ttk.Spinbox(frame, from_=1, to=60, textvariable=break_var, width=10).pack(anchor=tk.W, pady=(0, 15))

        def save():
            self.work_duration = work_var.get()
            self.break_duration = break_var.get()
            self.save_config()
            self.reset()
            settings_win.destroy()

        ttk.Button(frame, text="保存", command=save).pack()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = PomodoroTimer()
    app.run()
