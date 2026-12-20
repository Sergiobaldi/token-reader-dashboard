from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path
import tkinter as tk

# Allow running as script from codigo/ or as bundled exe.
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from app.openbot_db import build_openbot_response, get_db_path  # noqa: E402

try:
    import customtkinter as ctk
except Exception as e:
    raise SystemExit(f"CustomTkinter is required to run the widget: {e}")

try:
    from CTkTable import CTkTable
except Exception:
    try:
        from ctktable import CTkTable  # type: ignore
    except Exception:
        CTkTable = None  # fallback handled at runtime

try:
    import pywinstyles
except Exception:
    pywinstyles = None

REFRESH_MS = 30_000
APP_BG = "#0f171a"
PANEL_BG = "#162225"
PANEL_ALT = "#1b2b2f"
TEXT = "#e7f2ef"
MUTED = "#93a8a3"
ACCENT = "#2fa58f"
ACCENT_SOFT = "#1f6f62"
BORDER = "#294045"


def fmt_tokens(n: int) -> str:
    n = int(n or 0)
    sign = "-" if n < 0 else ""
    n = abs(n)
    if n >= 1_000_000_000:
        return f"{sign}{n/1_000_000_000:.2f}B"
    if n >= 1_000_000:
        return f"{sign}{n/1_000_000:.2f}M"
    if n >= 1_000:
        return f"{sign}{n/1_000:.1f}K"
    return f"{sign}{n}"


def short_model(label: str, max_len: int = 34) -> str:
    label = (label or "unknown").strip()
    return label if len(label) <= max_len else label[: max_len - 1] + "…"


class TokenWidget(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")

        self.title("Token Reader Widget")
        self.geometry("500x700+60+60")
        self.minsize(460, 640)
        self.configure(fg_color=APP_BG)
        self.attributes("-topmost", True)
        self._refresh_job = None
        self._table = None

        self.status_var = tk.StringVar(value="Loading local OpenBot stats...")
        self.updated_var = tk.StringVar(value="Last refresh: -")
        self.today_var = tk.StringVar(value="-")
        self.total_var = tk.StringVar(value="-")
        self.model_var = tk.StringVar(value="-")
        self.model_detail_var = tk.StringVar(value="Waiting for data")
        self.db_var = tk.StringVar(value=f"DB: {get_db_path()}")

        self._build_ui()
        self._apply_windows_styles()
        self.refresh()

    def _apply_windows_styles(self) -> None:
        # Best-effort Windows 11 styling; degrade silently on unsupported systems.
        if pywinstyles is None:
            return
        try:
            version = sys.getwindowsversion()
            build = getattr(version, "build", 0)
        except Exception:
            build = 0
        try:
            # Dark title bar / border where supported.
            pywinstyles.apply_style(self, "dark")
        except Exception:
            pass
        try:
            # Rounded corners on Windows 11; fallback silently.
            if build >= 22000:
                pywinstyles.apply_style(self, "rounded")
        except Exception:
            pass

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        header = ctk.CTkFrame(self, fg_color=APP_BG, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 8))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            header,
            text="Token Reader",
            font=ctk.CTkFont(family="Segoe UI", size=28, weight="bold"),
            text_color=TEXT,
            anchor="w",
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            header,
            text="OpenBot local usage  •  read-only  •  stays on top",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=MUTED,
            anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))

        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=1, column=0, sticky="ew", padx=18, pady=(6, 8))
        cards.grid_columnconfigure((0, 1), weight=1)
        self._metric_card(cards, "Today tokens", self.today_var, 0, accent=True)
        self._metric_card(cards, "Total tokens", self.total_var, 1, accent=False)

        model_card = ctk.CTkFrame(self, fg_color=PANEL_BG, corner_radius=16, border_width=1, border_color=BORDER)
        model_card.grid(row=2, column=0, sticky="ew", padx=18, pady=8)
        model_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(model_card, text="Top model", font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=MUTED, anchor="w").grid(row=0, column=0, sticky="w", padx=16, pady=(14, 2))
        ctk.CTkLabel(model_card, textvariable=self.model_var, font=ctk.CTkFont("Segoe UI", 18, "bold"), text_color=TEXT, anchor="w", justify="left", wraplength=420).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 2))
        ctk.CTkLabel(model_card, textvariable=self.model_detail_var, font=ctk.CTkFont("Segoe UI", 12), text_color=MUTED, anchor="w", justify="left", wraplength=420).grid(row=2, column=0, sticky="w", padx=16, pady=(0, 14))

        chart_card = ctk.CTkFrame(self, fg_color=PANEL_BG, corner_radius=16, border_width=1, border_color=BORDER)
        chart_card.grid(row=3, column=0, sticky="ew", padx=18, pady=8)
        chart_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(chart_card, text="Last 7 days", font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=MUTED, anchor="w").grid(row=0, column=0, sticky="w", padx=16, pady=(14, 6))
        self.chart = tk.Canvas(chart_card, height=150, bg=PANEL_BG, highlightthickness=0, bd=0)
        self.chart.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 14))
        self.chart.bind("<Configure>", lambda _e: self._draw_chart(getattr(self, "_last_days", [])))

        table_card = ctk.CTkFrame(self, fg_color=PANEL_BG, corner_radius=16, border_width=1, border_color=BORDER)
        table_card.grid(row=4, column=0, sticky="nsew", padx=18, pady=8)
        table_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(table_card, text="Last 3 sessions", font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=MUTED, anchor="w").grid(row=0, column=0, sticky="w", padx=16, pady=(14, 8))
        self.table_host = ctk.CTkFrame(table_card, fg_color="transparent")
        self.table_host.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 14))
        table_card.grid_rowconfigure(1, weight=1)
        self._render_sessions([])

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=5, column=0, sticky="ew", padx=18, pady=(6, 4))
        bottom.grid_columnconfigure(2, weight=1)
        ctk.CTkButton(bottom, text="Refresh", command=self.refresh, width=110, height=36, corner_radius=10,
                      fg_color=ACCENT, hover_color=ACCENT_SOFT, text_color="#06231f",
                      font=ctk.CTkFont("Segoe UI", 13, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(bottom, text="Close", command=self.destroy, width=90, height=36, corner_radius=10,
                      fg_color=PANEL_ALT, hover_color="#24383d", border_width=1, border_color=BORDER,
                      text_color=TEXT, font=ctk.CTkFont("Segoe UI", 13)).grid(row=0, column=1, sticky="w", padx=(10, 0))
        ctk.CTkLabel(bottom, textvariable=self.updated_var, font=ctk.CTkFont("Segoe UI", 11), text_color=MUTED, anchor="e").grid(row=0, column=2, sticky="e")

        status_card = ctk.CTkFrame(self, fg_color="transparent")
        status_card.grid(row=6, column=0, sticky="ew", padx=18, pady=(0, 16))
        status_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(status_card, textvariable=self.status_var, font=ctk.CTkFont("Segoe UI", 11), text_color=MUTED, anchor="w", justify="left", wraplength=450).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(status_card, textvariable=self.db_var, font=ctk.CTkFont("Segoe UI", 10), text_color="#708784", anchor="w", justify="left", wraplength=450).grid(row=1, column=0, sticky="w", pady=(4, 0))

    def _metric_card(self, parent: ctk.CTkFrame, label: str, var: tk.StringVar, col: int, accent: bool) -> None:
        frame = ctk.CTkFrame(parent, fg_color=PANEL_BG, corner_radius=16, border_width=1, border_color=ACCENT if accent else BORDER)
        frame.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 6, 0 if col == 1 else 6))
        ctk.CTkLabel(frame, text=label, font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=MUTED, anchor="w").pack(anchor="w", padx=16, pady=(14, 2))
        ctk.CTkLabel(frame, textvariable=var, font=ctk.CTkFont("Segoe UI", 30, "bold"), text_color=ACCENT if accent else TEXT, anchor="w").pack(anchor="w", padx=16, pady=(0, 14))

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
            self.status_var.set("OK. Reads local OpenBot stats only (read-only). No data is sent anywhere.")
            self.db_var.set(f"DB: {get_db_path()}")
        except Exception as e:
            self.status_var.set(f"Error reading OpenBot DB: {e}")
        finally:
            self.updated_var.set("Last refresh: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            self._refresh_job = self.after(REFRESH_MS, self.refresh)

    def _render(self, data: dict) -> None:
        summary = data.get("summary", {})
        totals = summary.get("totals", {})
        by_day = summary.get("by_day", [])
        by_model = summary.get("by_model", [])
        sessions = data.get("recent_sessions") or data.get("sessions") or []

        today = datetime.now().date().isoformat()
        today_row = next((d for d in by_day if d.get("date") == today), None)
        today_tokens = int(today_row.get("total_tokens", 0)) if today_row else 0
        self.today_var.set(fmt_tokens(today_tokens))
        self.total_var.set(fmt_tokens(int(totals.get("total_tokens", 0))))

        if by_model:
            top = by_model[0]
            cost = top.get("cost", 0)
            cost_text = f"${float(cost):.4f}" if cost else "no price data"
            self.model_var.set(short_model(str(top.get("label", "unknown"))))
            self.model_detail_var.set(
                f"{fmt_tokens(int(top.get('total_tokens', 0)))} tokens  •  {int(top.get('sessions', 0))} sessions  •  {cost_text}"
            )
        else:
            self.model_var.set("No model data")
            self.model_detail_var.set("No OpenBot sessions found in the local DB.")

        self._last_days = [d for d in by_day if d.get("date") and d.get("date") != "unknown"][-7:]
        self._draw_chart(self._last_days)
        self._render_sessions(sessions[:3])

    def _draw_chart(self, days: list[dict]) -> None:
        self.chart.delete("all")
        w = max(int(self.chart.winfo_width()), 360)
        h = 150
        pad_l, pad_r, pad_t, pad_b = 18, 18, 18, 30
        if not days:
            self.chart.create_text(w / 2, h / 2, text="No usage data for the last 7 days", fill=MUTED, font=("Segoe UI", 11))
            return
        max_v = max(int(d.get("total_tokens", 0)) for d in days) or 1
        n = len(days)
        gap = 10
        avail = w - pad_l - pad_r - gap * (n - 1)
        bar_w = max(18, avail / max(n, 1))
        radius = min(8, bar_w / 3)
        for i, d in enumerate(days):
            v = int(d.get("total_tokens", 0))
            x0 = pad_l + i * (bar_w + gap)
            x1 = x0 + bar_w
            y1 = h - pad_b
            bar_h = max(2, (v / max_v) * (h - pad_t - pad_b)) if v > 0 else 2
            y0 = y1 - bar_h
            color = ACCENT if i == n - 1 else "#3d8f82"
            self._rounded_rect(x0, y0, x1, y1, radius, fill=color, outline="")
            self.chart.create_text((x0 + x1) / 2, h - 10, text=str(d.get("date", ""))[5:], fill=MUTED, font=("Segoe UI", 9))
            self.chart.create_text((x0 + x1) / 2, max(y0 - 10, 10), text=fmt_tokens(v), fill=TEXT, font=("Segoe UI", 9, "bold"))

    def _rounded_rect(self, x0: float, y0: float, x1: float, y1: float, r: float, **kwargs: Any) -> None:
        r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
        points = [
            x0 + r, y0,
            x1 - r, y0,
            x1, y0,
            x1, y0 + r,
            x1, y1 - r,
            x1, y1,
            x1 - r, y1,
            x0 + r, y1,
            x0, y1,
            x0, y1 - r,
            x0, y0 + r,
            x0, y0,
        ]
        self.chart.create_polygon(points, smooth=True, **kwargs)

    def _render_sessions(self, sessions: list[dict]) -> None:
        for child in self.table_host.winfo_children():
            child.destroy()
        headers = ["Date", "Model", "Total", "Cache"]
        rows: list[list[str]] = []
        for s in sessions[:3]:
            date = str(s.get("date") or "unknown")
            model = short_model(str(s.get("model_id") or "unknown"), 18)
            total = fmt_tokens(int(s.get("total_tokens", 0)))
            cache = fmt_tokens(int(s.get("cache_read_tokens", 0)))
            rows.append([date, model, total, cache])
        if not rows:
            rows = [["No sessions", "-", "-", "-"]]

        table_data = [headers] + rows
        if CTkTable is not None:
            self._table = CTkTable(
                master=self.table_host,
                values=table_data,
                colors=[PANEL_ALT, "#1a2a2e"],
                header_color=ACCENT_SOFT,
                text_color=TEXT,
                hover=False,
                corner_radius=8,
                font=ctk.CTkFont("Segoe UI", 11),
                justify="left",
            )
            self._table.pack(fill="x", expand=True)
        else:
            # Fallback if CTkTable is unavailable at runtime.
            fallback = ctk.CTkTextbox(self.table_host, height=110, fg_color="#1a2a2e", text_color=TEXT, font=ctk.CTkFont("Consolas", 11))
            fallback.pack(fill="x", expand=True)
            fallback.insert("1.0", "Date        Model              Total    Cache\n")
            for r in rows:
                fallback.insert("end", f"{r[0]:<11} {r[1]:<18} {r[2]:<8} {r[3]}\n")
            fallback.configure(state="disabled")


def main() -> None:
    app = TokenWidget()
    app.mainloop()


if __name__ == "__main__":
    main()
