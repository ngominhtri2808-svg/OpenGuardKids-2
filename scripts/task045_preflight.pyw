"""Visible Windows lab runner for the TASK-045 preflight."""

import os
import queue
import threading
import tkinter as tk
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from tkinter import scrolledtext

from verify_task045_usage_counter import verify_live_hour


def main():
    window = tk.Tk()
    window.title("OpenGuard Kids - TASK-045 preflight")
    window.geometry("680x430")
    tk.Label(window, text="Kiểm tra thời gian sử dụng trên Windows").pack(pady=10)
    output = scrolledtext.ScrolledText(window, height=17, state="disabled")
    output.pack(fill="both", expand=True, padx=10)
    messages = queue.SimpleQueue()
    running = False
    log_path = Path(os.environ["LOCALAPPDATA"]) / "OpenGuard Kids Lab" / (
        datetime.now().strftime("TASK-045-preflight-%Y%m%d-%H%M%S") + ".log"
    )

    def poll():
        output.configure(state="normal")
        while not messages.empty():
            line = messages.get_nowait()
            if line is None:
                button.configure(text="Đóng", state="normal", command=window.destroy)
                window.protocol("WM_DELETE_WINDOW", window.destroy)
            else:
                output.insert("end", line)
        output.configure(state="disabled")
        output.see("end")
        window.after(200, poll)

    def run(mode):
        try:
            log_path.parent.mkdir(exist_ok=True)
            with log_path.open("x", encoding="utf-8", buffering=1) as log:
                class Output:
                    def write(self, text):
                        messages.put(text)
                        return log.write(text)

                    def flush(self):
                        log.flush()

                with redirect_stdout(Output()):
                    try:
                        verify_live_hour(preflight=mode == "preflight", idle_only=mode == "idle",
                                         wait_for_start=False, collect_only=mode == "live-hour")
                    except (RuntimeError, OSError) as exc:
                        print(f"FAIL: {exc}")
        except OSError as exc:
            messages.put(f"Không thể ghi log: {exc}\n")
        finally:
            messages.put(None)

    def start(mode):
        nonlocal running
        if running:
            return
        running = True
        button.configure(state="disabled", text="Đang chạy")
        idle_button.configure(state="disabled")
        live_button.configure(state="disabled")
        window.protocol("WM_DELETE_WINDOW", lambda: None)
        messages.put(f"Log: {log_path}\n")
        threading.Thread(target=run, args=(mode,), daemon=True).start()

    controls = tk.Frame(window)
    controls.pack(pady=10)
    button = tk.Button(controls, text="Preflight đầy đủ (12:35)", command=lambda: start("preflight"))
    button.pack(side="left", padx=4)
    idle_button = tk.Button(controls, text="Kiểm tra riêng idle (06:15)", command=lambda: start("idle"))
    idle_button.pack(side="left", padx=4)
    live_button = tk.Button(controls, text="Ghi mẫu Windows (60:00)", command=lambda: start("live-hour"))
    live_button.pack(side="left", padx=4)
    window.after(200, poll)
    window.mainloop()


if __name__ == "__main__":
    main()
