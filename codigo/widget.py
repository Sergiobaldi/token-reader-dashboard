from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path
import tkinter as tk
from typing import Any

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

REFRESH_DAILY_MS = 30_000
REFRESH_HOURLY_MS = 30_000
REFRESH_LIVE_MS = 2_000
APP_BG = "#0f171a"
PANEL_BG = "#162225"
PANEL_ALT = "#1b2b2f"
TEXT = "#e7f2ef"
MUTED = "#93a8a3"
ACCENT = "#2fa58f"
ACCENT_SOFT = "#1f6f62"
BORDER = "#294045"
LIVE_RED = "#ff6b6b"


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
        self.geometry("540x760+60+60")
        self.minsize(500, 700)
        self.configure(fg_color=APP_BG)
        self.attributes("-topmost", True)
        self._refresh_job = None
        self._data: dict[str, Any] = {}
        self._mode = "Daily"  # Daily | Hourly | Live

        self.status_var = tk.StringVar(value="Loading local OpenBot stats...")
        self.updated_var = tk.StringVar(value="Last refresh: -")
        self.card1_label_var = tk.StringVar(value="Today tokens")
        self.card1_value_var = tk.StringVar(value="-")
        self.card2_label_var = tk.StringVar(value="Total tokens")
        self.card2_value_var = tk.StringVar(value="-")
        self.card3_label_var = tk.StringVar(value="Sessions")
        self.card3_value_var = tk.StringVar(value="-")
        self.chart_title_var = tk.StringVar(value="Last 7 days")
        self.model_var = tk.StringVar(value="-")
        self.model_detail_var = tk.StringVar(value="Waiting for data")
        self.extra_var = tk.StringVar(value="")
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
            pywinstyles.apply_style(self, "dark")
        except Exception:
            pass
        try:
            if build >= 22000:
                pywinstyles.apply_style(self, "rounded")
        except Exception:
            pass

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(5, weight=1)

        header = ctk.CTkFrame(self, fg_color=APP_BG, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 6))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="Token Reader", font=ctk.CTkFont(family="Segoe UI", size=28, weight="bold"), text_color=TEXT, anchor="w").grid(row=0, column=0, sticky="w")
        sub = ctk.CTkFrame(header, fg_color="transparent")
        sub.grid(row=1, column=0, sticky="w", pady=(2, 0))
        ctk.CTkLabel(sub, text="OpenBot local usage  •  read-only  •  stays on top", font=ctk.CTkFont(family="Segoe UI", size=12), text_color=MUTED, anchor="w").pack(side="left")
        self.live_dot = ctk.CTkLabel(sub, text="● LIVE", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color=LIVE_RED)
        # shown only in Live mode

        mode_row = ctk.CTkFrame(self, fg_color="transparent")
        mode_row.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 8))
        mode_row.grid_columnconfigure(0, weight=1)
        self.mode_selector = ctk.CTkSegmentedButton(
            mode_row,
            values=["Daily", "Hourly", "Live"],
            command=self._on_mode_change,
            font=ctk.CTkFont("Segoe UI", 13, "bold"),
            selected_color=ACCENT,
            selected_hover_color=ACCENT_SOFT,
            unselected_color=PANEL_ALT,
            unselected_hover_color="#24383d",
            text_color=TEXT,
        )
        self.mode_selector.set("Daily")
        self.mode_selector.grid(row=0, column=0, sticky="ew")

        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=2, column=0, sticky="ew", padx=18, pady=(2, 8))
        cards.grid_columnconfigure((0, 1, 2), weight=1)
        self._metric_card(cards, self.card1_label_var, self.card1_value_var, 0, accent=True)
        self._metric_card(cards, self.card2_label_var, self.card2_value_var, 1, accent=False)
        self._metric_card(cards, self.card3_label_var, self.card3_value_var, 2, accent=False)

        model_card = ctk.CTkFrame(self, fg_color=PANEL_BG, corner_radius=16, border_width=1, border_color=BORDER)
        model_card.grid(row=3, column=0, sticky="ew", padx=18, pady=6)
        model_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(model_card, text="Top model / info", font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=MUTED, anchor="w").grid(row=0, column=0, sticky="w", padx=16, pady=(12, 2))
        ctk.CTkLabel(model_card, textvariable=self.model_var, font=ctk.CTkFont("Segoe UI", 17, "bold"), text_color=TEXT, anchor="w", justify="left", wraplength=460).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 2))
        ctk.CTkLabel(model_card, textvariable=self.model_detail_var, font=ctk.CTkFont("Segoe UI", 12), text_color=MUTED, anchor="w", justify="left", wraplength=460).grid(row=2, column=0, sticky="w", padx=16, pady=(0, 2))
        ctk.CTkLabel(model_card, textvariable=self.extra_var, font=ctk.CTkFont("Segoe UI", 11), text_color="#9ccfc2", anchor="w", justify="left", wraplength=460).grid(row=3, column=0, sticky="w", padx=16, pady=(0, 12))

        chart_card = ctk.CTkFrame(self, fg_color=PANEL_BG, corner_radius=16, border_width=1, border_color=BORDER)
        chart_card.grid(row=4, column=0, sticky="ew", padx=18, pady=6)
        chart_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(chart_card, textvariable=self.chart_title_var, font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=MUTED, anchor="w").grid(row=0, column=0, sticky="w", padx=16, pady=(12, 6))
        self.chart = tk.Canvas(chart_card, height=160, bg=PANEL_BG, highlightthickness=0, bd=0)
        self.chart.grid(row=1, column=0, sticky="ew", padx=12, pady=(0, 12))
        self.chart.bind("<Configure>", lambda _e: self._render_chart())

        table_card = ctk.CTkFrame(self, fg_color=PANEL_BG, corner_radius=16, border_width=1, border_color=BORDER)
        table_card.grid(row=5, column=0, sticky="nsew", padx=18, pady=6)
        table_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(table_card, text="Last 3 sessions", font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=MUTED, anchor="w").grid(row=0, column=0, sticky="w", padx=16, pady=(12, 8))
        self.table_host = ctk.CTkFrame(table_card, fg_color="transparent")
        self.table_host.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        table_card.grid_rowconfigure(1, weight=1)
        self._render_sessions([])

        bottom = ctk.CTkFrame(self, fg_color="transparent")
        bottom.grid(row=6, column=0, sticky="ew", padx=18, pady=(4, 4))
        bottom.grid_columnconfigure(2, weight=1)
        ctk.CTkButton(bottom, text="Refresh", command=self.refresh, width=110, height=36, corner_radius=10, fg_color=ACCENT, hover_color=ACCENT_SOFT, text_color="#06231f", font=ctk.CTkFont("Segoe UI", 13, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(bottom, text="Close", command=self.destroy, width=90, height=36, corner_radius=10, fg_color=PANEL_ALT, hover_color="#24383d", border_width=1, border_color=BORDER, text_color=TEXT, font=ctk.CTkFont("Segoe UI", 13)).grid(row=0, column=1, sticky="w", padx=(10, 0))
        ctk.CTkLabel(bottom, textvariable=self.updated_var, font=ctk.CTkFont("Segoe UI", 11), text_color=MUTED, anchor="e").grid(row=0, column=2, sticky="e")

        status_card = ctk.CTkFrame(self, fg_color="transparent")
        status_card.grid(row=7, column=0, sticky="ew", padx=18, pady=(0, 14))
        status_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(status_card, textvariable=self.status_var, font=ctk.CTkFont("Segoe UI", 11), text_color=MUTED, anchor="w", justify="left", wraplength=480).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(status_card, textvariable=self.db_var, font=ctk.CTkFont("Segoe UI", 10), text_color="#708784", anchor="w", justify="left", wraplength=480).grid(row=1, column=0, sticky="w", pady=(4, 0))

    def _metric_card(self, parent: ctk.CTkFrame, label_var: tk.StringVar, value_var: tk.StringVar, col: int, accent: bool) -> None:
        frame = ctk.CTkFrame(parent, fg_color=PANEL_BG, corner_radius=16, border_width=1, border_color=ACCENT if accent else BORDER)
        frame.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 5, 0 if col == 2 else 5))
        ctk.CTkLabel(frame, textvariable=label_var, font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=MUTED, anchor="w").pack(anchor="w", padx=14, pady=(12, 2))
        ctk.CTkLabel(frame, textvariable=value_var, font=ctk.CTkFont("Segoe UI", 26, "bold"), text_color=ACCENT if accent else TEXT, anchor="w").pack(anchor="w", padx=14, pady=(0, 12))

    def _refresh_interval_ms(self) -> int:
        return REFRESH_LIVE_MS if self._mode == "Live" else REFRESH_DAILY_MS

    def _on_mode_change(self, value: str) -> None:
        self._mode = value
        self._render()
        # Reschedule refresh at the right interval for the new mode.
        self._schedule_next_refresh()

    def _schedule_next_refresh(self) -> None:
        if self._refresh_job is not None:
            try:
                self.after_cancel(self._refresh_job)
            except Exception:
                pass
            self._refresh_job = None
        self._refresh_job = self.after(self._refresh_interval_ms(), self.refresh)

    def refresh(self) -> None:
        if self._refresh_job is not None:
            try:
                self.after_cancel(self._refresh_job)
            except Exception:
                pass
            self._refresh_job = None
        try:
            self._data = build_openbot_response(get_db_path(), limit_recent=200)
            self._render()
            if self._mode == "Live":
                self.status_var.set("Live: updating every 2 s. Reads local OpenBot stats only (read-only). No data is sent anywhere.")
            else:
                self.status_var.set("OK. Reads local OpenBot stats only (read-only). No data is sent anywhere.")
            self.db_var.set(f"DB: {get_db_path()}")
        except Exception as e:
            self.status_var.set(f"Error reading OpenBot DB: {e}")
        finally:
            self.updated_var.set("Last refresh: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            self._schedule_next_refresh()

    def _render(self) -> None:
        data = self._data or {}
        summary = data.get("summary", {})
        totals = summary.get("totals", {})
        by_day = summary.get("by_day", [])
        by_model = summary.get("by_model", [])
        sessions = data.get("recent_sessions") or data.get("sessions") or []
        by_hour = data.get("by_hour") or []
        by_minute = data.get("by_minute_last30") or []
        live = data.get("live") or {}

        # LIVE indicator
        if self._mode == "Live":
            self.live_dot.pack(side="left", padx=(10, 0))
        else:
            self.live_dot.pack_forget()

        # Top model / info
        if by_model:
            top = by_model[0]
            cost = top.get("cost", 0)
            cost_text = f"${float(cost):.4f}" if cost else "no price data"
            self.model_var.set(short_model(str(top.get("label", "unknown"))))
            self.model_detail_var.set(f"{fmt_tokens(int(top.get('total_tokens', 0)))} tokens  •  {int(top.get('sessions', 0))} sessions  •  {cost_text}")
        else:
            self.model_var.set("No model data")
            self.model_detail_var.set("No OpenBot sessions found in the local DB.")

        # Mode-specific UI
        if self._mode == "Hourly":
            self._render_hourly(by_hour, by_model, live)
        elif self._mode == "Live":
            self._render_live(by_minute, by_model, live)
        else:
            self._render_daily(by_day, totals)

        self._render_sessions(sessions[:3])

    def _render_daily(self, by_day: list[dict], totals: dict) -> None:
        today = datetime.now().date().isoformat()
        today_row = next((d for d in by_day if d.get("date") == today), None)
        today_tokens = int(today_row.get("total_tokens", 0)) if today_row else 0
        self.card1_label_var.set("Today tokens")
        self.card1_value_var.set(fmt_tokens(today_tokens))
        self.card2_label_var.set("Total tokens")
        self.card2_value_var.set(fmt_tokens(int(totals.get("total_tokens", 0))))
        self.card3_label_var.set("Sessions")
        self.card3_value_var.set(fmt_tokens(int(totals.get("sessions", 0))))
        self.chart_title_var.set("Last 7 days (daily totals)")
        self.extra_var.set("")
        self._chart_items = []
        for d in [x for x in by_day if x.get("date") and x.get("date") != "unknown"][-7:]:
            self._chart_items.append({"label": str(d.get("date", ""))[5:], "value": int(d.get("total_tokens", 0))})
        self._render_chart()

    def _render_hourly(self, by_hour: list[dict], by_model: list[dict], live: dict) -> None:
        today_tokens = int(live.get("today_tokens", 0))
        this_hour_tokens = int(live.get("this_hour_tokens", 0))
        # peak hour
        peak = None
        for b in by_hour:
            if peak is None or int(b.get("total_tokens", 0)) > int(peak.get("total_tokens", 0)):
                peak = b
        peak_label = peak.get("label", "--:--") if peak else "--:--"
        peak_val = int(peak.get("total_tokens", 0)) if peak else 0

        self.card1_label_var.set("This hour")
        self.card1_value_var.set(fmt_tokens(this_hour_tokens))
        self.card2_label_var.set("Today tokens")
        self.card2_value_var.set(fmt_tokens(today_tokens))
        self.card3_label_var.set("Peak hour")
        self.card3_value_var.set(peak_label)
        self.chart_title_var.set("Today by hour (local time)")
        self.extra_var.set(f"Peak: {peak_label}  •  {fmt_tokens(peak_val)} tokens")

        self._chart_items = []
        for b in (by_hour or [{"hour": h, "label": f"{h:02d}:00", "total_tokens": 0} for h in range(24)]):
            lbl = str(b.get("label", "00:00"))[:2]  # hour number
            self._chart_items.append({"label": lbl, "value": int(b.get("total_tokens", 0)), "full": b.get("label", "")})
        self._render_chart()

    def _render_live(self, by_minute: list[dict], by_model: list[dict], live: dict) -> None:
        today_tokens = int(live.get("today_tokens", 0))
        this_hour_tokens = int(live.get("this_hour_tokens", 0))
        this_minute_tokens = int(live.get("this_minute_tokens", 0))
        last = live.get("last_message") or {}

        self.card1_label_var.set("This minute")
        self.card1_value_var.set(fmt_tokens(this_minute_tokens))
        self.card2_label_var.set("This hour")
        self.card2_value_var.set(fmt_tokens(this_hour_tokens))
        self.card3_label_var.set("Today tokens")
        self.card3_value_var.set(fmt_tokens(today_tokens))
        self.chart_title_var.set("Last 30 minutes (live)")
        if last:
            lm_time = str(last.get("created_at", "unknown"))
            lm_time_short = lm_time[11:19] if len(lm_time) >= 19 else lm_time
            lm_model = short_model(str(last.get("model", "unknown")), 24)
            self.extra_var.set(f"Last message: {lm_time_short}  •  {lm_model}  •  {fmt_tokens(int(last.get('total_tokens', 0)))} tokens")
        else:
            self.extra_var.set("Last message: none yet")

        self._chart_items = []
        for m in by_minute:
            lbl = str(m.get("label", ""))[3:] if len(str(m.get("label", ""))) == 5 else str(m.get("label", ""))
            # show only minute part every 5 minutes
            minute_str = str(m.get("label", "00:00"))
            self._chart_items.append({"label": minute_str, "value": int(m.get("total_tokens", 0))})
        self._render_chart()

    def _render_chart(self) -> None:
        self.chart.delete("all")
        items = getattr(self, "_chart_items", [])
        w = max(int(self.chart.winfo_width()), 360)
        h = 160
        pad_l, pad_r, pad_t, pad_b = 18, 18, 18, 30
        if not items:
            self.chart.create_text(w / 2, h / 2, text="No usage data", fill=MUTED, font=("Segoe UI", 11))
            return
        max_v = max(int(d.get("value", 0)) for d in items) or 1
        n = len(items)
        gap = 4 if n > 20 else 8
        avail = w - pad_l - pad_r - gap * (n - 1)
        bar_w = max(3, avail / max(n, 1))
        radius = min(6, bar_w / 3)
        for i, d in enumerate(items):
            v = int(d.get("value", 0))
            x0 = pad_l + i * (bar_w + gap)
            x1 = x0 + bar_w
            y1 = h - pad_b
            bar_h = max(2, (v / max_v) * (h - pad_t - pad_b)) if v > 0 else 2
            y0 = y1 - bar_h
            # color last bar accent
            if self._mode == "Live":
                color = ACCENT if i == n - 1 else "#3d8f82"
            elif self._mode == "Hourly":
                now_hour = datetime.now().hour
                color = ACCENT if i == now_hour else "#3d8f82"
            else:
                color = ACCENT if i == n - 1 else "#3d8f82"
            if bar_w >= 6:
                self._rounded_rect(x0, y0, x1, y1, radius, fill=color, outline="")
            else:
                self.chart.create_rectangle(x0, y0, x1, y1, fill=color, outline="")

            # labels
            label = str(d.get("label", ""))
            show = False
            if self._mode == "Daily":
                show = True
            elif self._mode == "Hourly":
                show = (i % 3 == 0)
            elif self._mode == "Live":
                # label every 5 minutes
                try:
                    minute = int(label.split(":")[1])
                    show = (minute % 5 == 0)
                except Exception:
                    show = (i % 5 == 0)
                label = label[-2:] if show else label  # show MM
            if show and bar_w >= 6:
                self.chart.create_text((x0 + x1) / 2, h - 10, text=label, fill=MUTED, font=("Segoe UI", 8))

            # value label for small charts only
            if n <= 12 and v > 0:
                self.chart.create_text((x0 + x1) / 2, max(y0 - 9, 9), text=fmt_tokens(v), fill=TEXT, font=("Segoe UI", 8, "bold"))

    def _rounded_rect(self, x0: float, y0: float, x1: float, y1: float, r: float, **kwargs: Any) -> None:
        r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
        points = [
            x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
            x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
            x0, y1, x0, y1 - r, x0, y0 + r, x0, y0,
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
