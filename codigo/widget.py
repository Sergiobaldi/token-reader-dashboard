from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path

import tkinter as tk
from tkinter import ttk

# Allow running as script from codigo/ or as bundled exe.
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from app.openbot_db import build_openbot_response, get_db_path  # noqa: E402

REFRESH_MS = 30_000


def fmt_tokens(n: int) -> str:
    n = int(n or 0)
    if abs(n) >= 1_000_000_000:
        return f"{n/1_000_000_000:.2f}B"
    if abs(n) >= 1_000_000:
        return f"{n/1_000_000:.2f}M"
    if abs(n) >= 1_000:
        return f"{n/1_000:.1f}K"
    return str(n)


class TokenWidget(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Token Reader")
        self.geometry("420x520+60+60")
        self.minsize(380, 480)
        self.configure(bg="#f4f7f5")
        self.attributes("-topmost", True)
        self._refresh_job = None

        self.status_var = tk.StringVar(value="Loading...")
        self.updated_var = tk.StringVar(value="Last refresh: -")
        self.today_var = tk.StringVar(value="-")
        self.total_var = tk.StringVar(value="-")
        self.model_var = tk.StringVar(value="-")
        self.db_var = tk.StringVar(value=f"DB: {get_db_path()}")

        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        pad = {"padx": 14, "pady": 6}

        header = tk.Frame(self, bg="#1f7a6b")
        header.pack(fill="x")
        tk.Label(header, text="Token Reader", font=("Segoe UI", 16, "bold"), fg="white", bg="#1f7a6b").pack(anchor="w", padx=14, pady=(12, 0))
        tk.Label(header, text="OpenBot local usage (read-only)", font=("Segoe UI", 9), fg="#d7ece7", bg="#1f7a6b").pack(anchor="w", padx=14, pady=(0, 12))

        top = tk.Frame(self, bg="#f4f7f5")
        top.pack(fill="x", padx=14, pady=(12, 4))

        self._card(top, "Today tokens", self.today_var, 0)
        self._card(top, "Total tokens", self.total_var, 1)

        model_frame = tk.LabelFrame(self, text="Top model", bg="#f4f7f5", fg="#162126", font=("Segoe UI", 9, "bold"), padx=10, pady=8)
        model_frame.pack(fill="x", padx=14, pady=6)
        tk.Label(model_frame, textvariable=self.model_var, font=("Segoe UI", 10), bg="#f4f7f5", fg="#162126", justify="left", anchor="w", wraplength=360).pack(fill="x")

        chart_frame = tk.LabelFrame(self, text="Last 7 days (total tokens)", bg="#f4f7f5", fg="#162126", font=("Segoe UI", 9, "bold"), padx=10, pady=8)
        chart_frame.pack(fill="x", padx=14, pady=6)
        self.chart = tk.Canvas(chart_frame, height=120, bg="white", highlightthickness=1, highlightbackground="#dbe5e1")
        self.chart.pack(fill="x")

        sessions_frame = tk.LabelFrame(self, text="Last 3 sessions", bg="#f4f7f5", fg="#162126", font=("Segoe UI", 9, "bold"), padx=10, pady=8)
        sessions_frame.pack(fill="both", expand=True, padx=14, pady=6)
        self.sessions_box = tk.Text(sessions_frame, height=7, wrap="word", font=("Consolas", 9), bg="white", fg="#162126", relief="flat", highlightthickness=1, highlightbackground="#dbe5e1")
        self.sessions_box.pack(fill="both", expand=True)
        self.sessions_box.configure(state="disabled")

        bottom = tk.Frame(self, bg="#f4f7f5")
        bottom.pack(fill="x", padx=14, pady=(4, 10))
        tk.Button(bottom, text="Refresh", command=self.refresh, bg="#1f7a6b", fg="white", activebackground="#18685b", activeforeground="white", relief="flat", padx=12, pady=6, font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Button(bottom, text="Close", command=self.destroy, bg="#ffffff", fg="#162126", relief="flat", padx=12, pady=6, font=("Segoe UI", 9)).pack(side="left", padx=(8, 0))
        tk.Label(bottom, textvariable=self.updated_var, font=("Segoe UI", 8), bg="#f4f7f5", fg="#5d6c72").pack(side="right")

        tk.Label(self, textvariable=self.status_var, font=("Segoe UI", 8), bg="#f4f7f5", fg="#5d6c72", anchor="w", justify="left", wraplength=390).pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(self, textvariable=self.db_var, font=("Segoe UI", 7), bg="#f4f7f5", fg="#7a878d", anchor="w", justify="left", wraplength=390).pack(fill="x", padx=14, pady=(0, 10))

    def _card(self, parent: tk.Frame, label: str, var: tk.StringVar, col: int) -> None:
        frame = tk.Frame(parent, bg="white", highlightthickness=1, highlightbackground="#dbe5e1")
        frame.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 6, 0))
        parent.grid_columnconfigure(col, weight=1)
        tk.Label(frame, text=label, font=("Segoe UI", 9), bg="white", fg="#5d6c72").pack(anchor="w", padx=10, pady=(10, 2))
        tk.Label(frame, textvariable=var, font=("Segoe UI", 18, "bold"), bg="white", fg="#162126").pack(anchor="w", padx=10, pady=(0, 10))

    def refresh(self) -> None:
        if self._refresh_job is not None:
            try:
                self.after_cancel(self._refresh_job)
            except Exception:
                pass
            self._refresh_job = None
        try:
            data = build_openbot_response(get_db_path(), limit_recent=200)
            self._render(data)
            self.status_var.set("OK. Reads local OpenBot stats only. No data sent anywhere.")
        except Exception as e:
            self.status_var.set(f"Error: {e}")
        finally:
            self.updated_var.set("Last refresh: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            self._refresh_job = self.after(REFRESH_MS, self.refresh)

    def _render(self, data: dict) -> None:
        summary = data.get("summary", {})
        totals = summary.get("totals", {})
        by_day = summary.get("by_day", [])
        by_model = summary.get("by_model", [])
        sessions = data.get("recent_sessions", [])

        today = datetime.now().date().isoformat()
        today_row = next((d for d in by_day if d.get("date") == today), None)
        today_tokens = int(today_row.get("total_tokens", 0)) if today_row else 0
        self.today_var.set(fmt_tokens(today_tokens))
        self.total_var.set(fmt_tokens(int(totals.get("total_tokens", 0))))

        if by_model:
            top = by_model[0]
            cost = top.get("cost", 0)
            cost_text = f"${cost:.4f}" if cost else "no price data"
            self.model_var.set(f"{top.get('label', 'unknown')}\n{fmt_tokens(top.get('total_tokens', 0))} tokens, {top.get('sessions', 0)} sessions, {cost_text}")
        else:
            self.model_var.set("No model data")

        self._draw_chart(by_day)
        self._render_sessions(sessions[:3])

    def _draw_chart(self, by_day: list[dict]) -> None:
        self.chart.delete("all")
        w = max(self.chart.winfo_width(), 360)
        h = 120
        pad_l, pad_r, pad_t, pad_b = 28, 10, 10, 24
        # last 7 known days
        days = [d for d in by_day if d.get("date") and d.get("date") != "unknown"]
        days = days[-7:]
        if not days:
            self.chart.create_text(w/2, h/2, text="No data", fill="#5d6c72")
            return
        max_v = max(int(d.get("total_tokens", 0)) for d in days) or 1
        n = len(days)
        gap = 8
        bar_w = (w - pad_l - pad_r - gap * (n - 1)) / max(n, 1)
        for i, d in enumerate(days):
            v = int(d.get("total_tokens", 0))
            x0 = pad_l + i * (bar_w + gap)
            x1 = x0 + bar_w
            bar_h = (v / max_v) * (h - pad_t - pad_b)
            y1 = h - pad_b
            y0 = y1 - bar_h
            self.chart.create_rectangle(x0, y0, x1, y1, fill="#1f7a6b", outline="")
            self.chart.create_text((x0+x1)/2, h-10, text=str(d.get("date", ""))[5:], font=("Segoe UI", 7), fill="#5d6c72")
            self.chart.create_text((x0+x1)/2, max(y0-8, 8), text=fmt_tokens(v), font=("Segoe UI", 7), fill="#162126")

    def _render_sessions(self, sessions: list[dict]) -> None:
        self.sessions_box.configure(state="normal")
        self.sessions_box.delete("1.0", "end")
        if not sessions:
            self.sessions_box.insert("end", "No sessions found.")
        else:
            for s in sessions:
                date = (s.get("date") or "unknown")
                model = s.get("model_id") or "unknown"
                provider = s.get("provider") or "unknown"
                total = fmt_tokens(int(s.get("total_tokens", 0)))
                inp = fmt_tokens(int(s.get("input_tokens", 0)))
                out = fmt_tokens(int(s.get("output_tokens", 0)))
                cache = fmt_tokens(int(s.get("cache_read_tokens", 0)))
                self.sessions_box.insert("end", f"{date}  {provider}/{model}\n")
                self.sessions_box.insert("end", f"  total {total} (in {inp}, out {out}, cache {cache})\n\n")
        self.sessions_box.configure(state="disabled")


def main() -> None:
    app = TokenWidget()
    app.mainloop()


if __name__ == "__main__":
    main()
