from __future__ import annotations

import json
import shutil
import subprocess
import threading
import traceback
from pathlib import Path
from typing import Any

import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

from core.analyzer import analyze_silence
from core.cutter import cut_video
from core.timeline import build_timeline
from core.zoom_engine import build_zoom_plan
from core.zoom_renderer import apply_zoom_effects
from utils.ffmpeg import get_ffprobe


# ---------------------------------------------------------------------------
# SmartCut Studio
# A desktop interface for silence detection, manual cut selection and
# per-transition smart zoom selection.
#
# This file intentionally keeps media processing in the existing core modules.
# It does not reimplement the analyzer, cutter, timeline or zoom renderer.
# ---------------------------------------------------------------------------


class SmartCutStudio(ctk.CTk):
    # -----------------------------------------------------------------------
    # Theme
    # -----------------------------------------------------------------------

    APP_NAME = "SmartCut Studio"

    BG = "#080D18"
    SIDEBAR = "#0D1525"
    PANEL = "#111D31"
    PANEL_ALT = "#16243B"
    PANEL_HOVER = "#1B2D49"

    ACCENT = "#2589FF"
    ACCENT_HOVER = "#0871E8"
    ACCENT_SOFT = "#142F52"

    SUCCESS = "#32C48D"
    WARNING = "#F5B942"
    DANGER = "#F06A73"

    TEXT = "#F3F6FC"
    MUTED = "#91A2BC"
    BORDER = "#22334D"

    WINDOW_WIDTH = 1180
    WINDOW_HEIGHT = 800
    MIN_WIDTH = 960
    MIN_HEIGHT = 680

    # -----------------------------------------------------------------------
    # Initialization
    # -----------------------------------------------------------------------

    def __init__(self) -> None:
        super().__init__()

        self.title(self.APP_NAME)
        self.geometry(f"{self.WINDOW_WIDTH}x{self.WINDOW_HEIGHT}")
        self.minsize(self.MIN_WIDTH, self.MIN_HEIGHT)
        self.configure(fg_color=self.BG)

        self.video_path: Path | None = None
        self.video_duration: float | None = None

        self.silences: list[dict[str, Any]] = []
        self.silence_vars: list[tk.BooleanVar] = []
        self.silence_rows: list[ctk.CTkFrame] = []

        self.timeline: dict[str, Any] | None = None
        self.zoom_plan: list[dict[str, Any]] = []
        self.zoom_vars: list[tk.BooleanVar] = []

        self.analysis_ready = False
        self.is_busy = False
        self.last_output: Path | None = None

        self.noise_var = tk.StringVar(value="-35")
        self.minimum_silence_var = tk.StringVar(value="1.0")
        self.padding_var = tk.StringVar(value="0.5")

        self.zoom_enabled_var = tk.BooleanVar(value=True)
        self.zoom_strength_var = tk.StringVar(value="1.30")
        self.zoom_speed_var = tk.StringVar(value="medium")

        self.remove_count_var = tk.StringVar(value="0")
        self.keep_count_var = tk.StringVar(value="0")
        self.zoom_count_var = tk.StringVar(value="0")

        self._configure_customtkinter()
        self._build_application()
        self._set_status("Ready. Choose a video to get started.")

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # -----------------------------------------------------------------------
    # Application construction
    # -----------------------------------------------------------------------

    def _configure_customtkinter(self) -> None:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

    def _build_application(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_main_area()

    def _build_sidebar(self) -> None:
        self.sidebar = ctk.CTkFrame(
            self,
            width=218,
            corner_radius=0,
            fg_color=self.SIDEBAR,
            border_width=0,
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(8, weight=1)

        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=19, pady=(25, 28))

        ctk.CTkLabel(
            brand,
            text="SC",
            width=43,
            height=43,
            corner_radius=13,
            fg_color=self.ACCENT,
            text_color="white",
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")

        ctk.CTkLabel(
            brand,
            text="SmartCut",
            font=("Segoe UI", 21, "bold"),
            text_color=self.TEXT,
        ).pack(anchor="w", pady=(12, 0))

        ctk.CTkLabel(
            brand,
            text="STUDIO",
            font=("Segoe UI", 10, "bold"),
            text_color=self.MUTED,
        ).pack(anchor="w", pady=(0, 0))

        self.nav_buttons: dict[str, ctk.CTkButton] = {}

        self.nav_buttons["overview"] = self._nav_button(
            "Overview", "◫", self._show_overview
        )
        self.nav_buttons["silence"] = self._nav_button(
            "Silence Editor", "✂", self._show_silence
        )
        self.nav_buttons["zoom"] = self._nav_button(
            "Smart Zoom", "⌕", self._show_zoom
        )

        ctk.CTkFrame(
            self.sidebar,
            height=1,
            fg_color=self.BORDER,
        ).pack(fill="x", padx=18, pady=20)

        ctk.CTkLabel(
            self.sidebar,
            text="WORKFLOW",
            font=("Segoe UI", 10, "bold"),
            text_color=self.MUTED,
        ).pack(anchor="w", padx=22, pady=(0, 10))

        self.workflow_label = ctk.CTkLabel(
            self.sidebar,
            text="1  Choose video\n\n2  Analyze silence\n\n3  Review cuts\n\n4  Configure zoom\n\n5  Export",
            justify="left",
            anchor="w",
            font=("Segoe UI", 12),
            text_color=self.MUTED,
        )
        self.workflow_label.pack(fill="x", padx=22)

        bottom = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        bottom.pack(side="bottom", fill="x", padx=18, pady=20)

        ctk.CTkLabel(
            bottom,
            text="SMARTCUT STUDIO",
            font=("Segoe UI", 9, "bold"),
            text_color="#60738F",
        ).pack(anchor="w")

        ctk.CTkLabel(
            bottom,
            text="Local video processing",
            font=("Segoe UI", 10),
            text_color=self.MUTED,
        ).pack(anchor="w", pady=(3, 0))

    def _nav_button(
        self,
        label: str,
        symbol: str,
        command,
    ) -> ctk.CTkButton:
        button = ctk.CTkButton(
            self.sidebar,
            text=f"{symbol}   {label}",
            command=command,
            height=43,
            corner_radius=9,
            anchor="w",
            fg_color="transparent",
            hover_color=self.PANEL_HOVER,
            text_color=self.MUTED,
            font=("Segoe UI", 12, "bold"),
        )
        button.pack(fill="x", padx=12, pady=3)
        return button

    def _build_main_area(self) -> None:
        self.main = ctk.CTkFrame(
            self,
            fg_color=self.BG,
            corner_radius=0,
        )
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(1, weight=1)

        self.header = ctk.CTkFrame(
            self.main,
            fg_color="transparent",
        )
        self.header.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=30,
            pady=(25, 14),
        )
        self.header.grid_columnconfigure(0, weight=1)

        self.page_title = ctk.CTkLabel(
            self.header,
            text="Video workspace",
            font=("Segoe UI", 27, "bold"),
            text_color=self.TEXT,
        )
        self.page_title.grid(row=0, column=0, sticky="w")

        self.page_subtitle = ctk.CTkLabel(
            self.header,
            text="Prepare your recording with precise silence removal and smart zoom.",
            font=("Segoe UI", 12),
            text_color=self.MUTED,
        )
        self.page_subtitle.grid(
            row=1,
            column=0,
            sticky="w",
            pady=(5, 0),
        )

        self.header_status = ctk.CTkLabel(
            self.header,
            text="● READY",
            text_color=self.SUCCESS,
            font=("Segoe UI", 10, "bold"),
        )
        self.header_status.grid(row=0, column=1, rowspan=2, padx=(15, 0))

        self.page_host = ctk.CTkFrame(
            self.main,
            fg_color="transparent",
        )
        self.page_host.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=30,
            pady=(0, 12),
        )
        self.page_host.grid_columnconfigure(0, weight=1)
        self.page_host.grid_rowconfigure(0, weight=1)

        self._build_footer()
        self._show_overview()

    def _build_footer(self) -> None:
        self.footer = ctk.CTkFrame(
            self.main,
            fg_color=self.SIDEBAR,
            corner_radius=12,
            height=62,
        )
        self.footer.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=30,
            pady=(0, 20),
        )
        self.footer.grid_columnconfigure(0, weight=1)

        self.status_label = ctk.CTkLabel(
            self.footer,
            text="Ready",
            font=("Segoe UI", 11),
            text_color=self.MUTED,
            anchor="w",
        )
        self.status_label.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=16,
            pady=14,
        )

        self.progress = ctk.CTkProgressBar(
            self.footer,
            width=130,
            height=7,
            progress_color=self.ACCENT,
            fg_color=self.PANEL_ALT,
        )
        self.progress.grid(
            row=0,
            column=1,
            padx=12,
            pady=14,
        )
        self.progress.set(0)

        self.export_button = self._primary_button(
            self.footer,
            "Export video",
            self.export_video,
            width=150,
            height=38,
        )
        self.export_button.grid(
            row=0,
            column=2,
            padx=(5, 14),
            pady=10,
        )
        self.export_button.configure(state="disabled")

    # -----------------------------------------------------------------------
    # Reusable UI components
    # -----------------------------------------------------------------------

    def _card(
        self,
        parent,
        title: str | None = None,
        subtitle: str | None = None,
    ) -> ctk.CTkFrame:
        card = ctk.CTkFrame(
            parent,
            fg_color=self.PANEL,
            corner_radius=14,
            border_width=1,
            border_color=self.BORDER,
        )

        if title:
            heading = ctk.CTkFrame(
                card,
                fg_color="transparent",
            )
            heading.pack(fill="x", padx=17, pady=(15, 0))

            ctk.CTkLabel(
                heading,
                text=title,
                font=("Segoe UI", 13, "bold"),
                text_color=self.TEXT,
            ).pack(anchor="w")

            if subtitle:
                ctk.CTkLabel(
                    heading,
                    text=subtitle,
                    font=("Segoe UI", 10),
                    text_color=self.MUTED,
                ).pack(anchor="w", pady=(4, 0))

        return card

    def _primary_button(
        self,
        parent,
        text: str,
        command,
        width: int | None = None,
        height: int = 40,
    ) -> ctk.CTkButton:
        return ctk.CTkButton(
            parent,
            text=text,
            command=command,
            width=width or 150,
            height=height,
            corner_radius=9,
            fg_color=self.ACCENT,
            hover_color=self.ACCENT_HOVER,
            text_color="white",
            font=("Segoe UI", 12, "bold"),
        )

    def _secondary_button(
        self,
        parent,
        text: str,
        command,
        width: int | None = None,
        height: int = 36,
    ) -> ctk.CTkButton:
        return ctk.CTkButton(
            parent,
            text=text,
            command=command,
            width=width or 130,
            height=height,
            corner_radius=9,
            fg_color=self.PANEL_ALT,
            hover_color=self.PANEL_HOVER,
            text_color=self.TEXT,
            border_width=1,
            border_color=self.BORDER,
            font=("Segoe UI", 11, "bold"),
        )

    def _setting_entry(
        self,
        parent,
        label: str,
        variable: tk.StringVar,
        width: int = 110,
    ) -> None:
        wrapper = ctk.CTkFrame(parent, fg_color="transparent")
        wrapper.pack(side="left", fill="x", expand=True, padx=(0, 12))

        ctk.CTkLabel(
            wrapper,
            text=label,
            text_color=self.MUTED,
            font=("Segoe UI", 10),
        ).pack(anchor="w")

        ctk.CTkEntry(
            wrapper,
            textvariable=variable,
            width=width,
            height=35,
            corner_radius=8,
            fg_color=self.SIDEBAR,
            border_color=self.BORDER,
            text_color=self.TEXT,
        ).pack(fill="x", pady=(6, 0))

    def _clear_page(self) -> None:
        for child in self.page_host.winfo_children():
            child.destroy()

    def _activate_nav(self, active: str) -> None:
        for key, button in self.nav_buttons.items():
            if key == active:
                button.configure(
                    fg_color=self.ACCENT_SOFT,
                    text_color=self.TEXT,
                )
            else:
                button.configure(
                    fg_color="transparent",
                    text_color=self.MUTED,
                )

    # -----------------------------------------------------------------------
    # Overview page
    # -----------------------------------------------------------------------

    def _show_overview(self) -> None:
        self._activate_nav("overview")
        self._clear_page()

        self.page_title.configure(text="Video workspace")
        self.page_subtitle.configure(
            text="Everything you need to clean up your recording."
        )

        container = ctk.CTkScrollableFrame(
            self.page_host,
            fg_color="transparent",
            scrollbar_button_color=self.PANEL_ALT,
        )
        container.grid(row=0, column=0, sticky="nsew")
        container.grid_columnconfigure(0, weight=1)

        self._build_video_picker(container)
        self._build_overview_stats(container)
        self._build_quick_settings(container)
        self._build_analyze_action(container)

    def _build_video_picker(self, parent) -> None:
        card = self._card(
            parent,
            "Source video",
            "Choose the recording you want to process.",
        )
        card.pack(fill="x", pady=(0, 14))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=17, pady=16)
        row.grid_columnconfigure(0, weight=1)

        self.video_name_label = ctk.CTkLabel(
            row,
            text=(
                self.video_path.name
                if self.video_path
                else "No video selected"
            ),
            text_color=self.TEXT if self.video_path else self.MUTED,
            font=("Segoe UI", 13, "bold"),
            anchor="w",
        )
        self.video_name_label.grid(row=0, column=0, sticky="w")

        self.video_path_label = ctk.CTkLabel(
            row,
            text=(
                str(self.video_path.parent)
                if self.video_path
                else "MP4, MOV, MKV or AVI"
            ),
            text_color=self.MUTED,
            font=("Segoe UI", 10),
            anchor="w",
        )
        self.video_path_label.grid(
            row=1,
            column=0,
            sticky="w",
            pady=(5, 0),
        )

        self._secondary_button(
            row,
            "Choose video",
            self.choose_video,
            width=145,
        ).grid(row=0, column=1, rowspan=2, padx=(12, 0))

    def _build_overview_stats(self, parent) -> None:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=(0, 14))
        row.grid_columnconfigure((0, 1, 2), weight=1, uniform="stats")

        self._stat_card(
            row,
            "DETECTED SILENCES",
            self.remove_count_var,
            "Selected for removal",
            0,
        )
        self._stat_card(
            row,
            "KEPT SECTIONS",
            self.keep_count_var,
            "Speech / active footage",
            1,
        )
        self._stat_card(
            row,
            "ZOOM EVENTS",
            self.zoom_count_var,
            "Available transitions",
            2,
        )

    def _stat_card(
        self,
        parent,
        label: str,
        variable: tk.StringVar,
        description: str,
        column: int,
    ) -> None:
        card = self._card(parent)
        card.grid(
            row=0,
            column=column,
            sticky="nsew",
            padx=(0 if column == 0 else 7, 0 if column == 2 else 7),
        )

        ctk.CTkLabel(
            card,
            text=label,
            text_color=self.MUTED,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", padx=14, pady=(13, 5))

        ctk.CTkLabel(
            card,
            textvariable=variable,
            text_color=self.TEXT,
            font=("Segoe UI", 25, "bold"),
        ).pack(anchor="w", padx=14)

        ctk.CTkLabel(
            card,
            text=description,
            text_color=self.MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=14, pady=(0, 13))

    def _build_quick_settings(self, parent) -> None:
        card = self._card(
            parent,
            "Detection settings",
            "Fine-tune how the analyzer identifies silence.",
        )
        card.pack(fill="x", pady=(0, 14))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=17, pady=15)

        self._setting_entry(
            row,
            "Silence threshold (dB)",
            self.noise_var,
        )
        self._setting_entry(
            row,
            "Minimum silence (seconds)",
            self.minimum_silence_var,
        )
        self._setting_entry(
            row,
            "Keep around speech (seconds)",
            self.padding_var,
        )

    def _build_analyze_action(self, parent) -> None:
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=(0, 12))

        self._primary_button(
            row,
            "Analyze video",
            self.analyze,
            width=190,
            height=45,
        ).pack(side="left")

        self._secondary_button(
            row,
            "Review silence",
            self._show_silence,
            width=145,
            height=45,
        ).pack(side="left", padx=9)

        self._secondary_button(
            row,
            "Configure zoom",
            self._show_zoom,
            width=145,
            height=45,
        ).pack(side="left")

    # -----------------------------------------------------------------------
    # Silence editor page
    # -----------------------------------------------------------------------

    def _show_silence(self) -> None:
        self._activate_nav("silence")
        self._clear_page()

        self.page_title.configure(text="Silence editor")
        self.page_subtitle.configure(
            text="Choose exactly which detected silent sections should be removed."
        )

        container = ctk.CTkFrame(
            self.page_host,
            fg_color="transparent",
        )
        container.grid(row=0, column=0, sticky="nsew")
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(1, weight=1)

        toolbar = self._card(
            container,
            "Detected silent sections",
            "Checked items will be removed. Unchecked items will remain in the video.",
        )
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        controls = ctk.CTkFrame(toolbar, fg_color="transparent")
        controls.pack(fill="x", padx=15, pady=13)

        self.silence_summary_label = ctk.CTkLabel(
            controls,
            text=self._silence_summary(),
            text_color=self.MUTED,
            font=("Segoe UI", 10),
        )
        self.silence_summary_label.pack(side="left")

        self._secondary_button(
            controls,
            "Select all",
            self.select_all_silences,
            width=100,
        ).pack(side="right", padx=(6, 0))

        self._secondary_button(
            controls,
            "Select none",
            self.clear_silence_selection,
            width=105,
        ).pack(side="right")

        self.silence_scroll = ctk.CTkScrollableFrame(
            container,
            fg_color=self.PANEL,
            corner_radius=14,
            border_width=1,
            border_color=self.BORDER,
        )
        self.silence_scroll.grid(
            row=1,
            column=0,
            sticky="nsew",
        )

        self._render_silence_rows()

    def _silence_summary(self) -> str:
        selected = sum(1 for var in self.silence_vars if var.get())
        total = len(self.silence_vars)
        return f"{selected} of {total} silences selected for removal"

    def _render_silence_rows(self) -> None:
        if not hasattr(self, "silence_scroll"):
            return

        for child in self.silence_scroll.winfo_children():
            child.destroy()

        if not self.silences:
            ctk.CTkLabel(
                self.silence_scroll,
                text="No analysis results yet. Analyze a video first.",
                text_color=self.MUTED,
                font=("Segoe UI", 12),
            ).pack(pady=35)
            return

        for index, silence in enumerate(self.silences):
            variable = self.silence_vars[index]

            row = ctk.CTkFrame(
                self.silence_scroll,
                fg_color=self.PANEL_ALT,
                corner_radius=10,
            )
            row.pack(fill="x", padx=10, pady=5)

            check = ctk.CTkCheckBox(
                row,
                text="",
                variable=variable,
                command=self._on_silence_selection_changed,
                width=25,
                checkbox_width=20,
                checkbox_height=20,
                fg_color=self.ACCENT,
                hover_color=self.ACCENT_HOVER,
                border_color=self.MUTED,
            )
            check.pack(side="left", padx=(13, 8), pady=13)

            info = ctk.CTkFrame(row, fg_color="transparent")
            info.pack(side="left", fill="x", expand=True, pady=10)

            start = float(silence.get("start", 0))
            end = float(silence.get("end", 0))
            duration = float(silence.get("duration", end - start))

            ctk.CTkLabel(
                info,
                text=f"Silence {index + 1:02d}",
                text_color=self.TEXT,
                font=("Segoe UI", 11, "bold"),
            ).pack(anchor="w")

            ctk.CTkLabel(
                info,
                text=f"{self._format_time(start)}  →  {self._format_time(end)}",
                text_color=self.MUTED,
                font=("Consolas", 10),
            ).pack(anchor="w", pady=(3, 0))

            ctk.CTkLabel(
                row,
                text=f"{duration:.2f}s",
                text_color=self.WARNING,
                font=("Segoe UI", 11, "bold"),
            ).pack(side="right", padx=17)

    def _on_silence_selection_changed(self) -> None:
        selected = sum(1 for var in self.silence_vars if var.get())
        total = len(self.silence_vars)

        self.remove_count_var.set(str(selected))
        self.keep_count_var.set(
            str(max(0, len(self.timeline.get("sections", [])) if self.timeline else 0))
        )

        if hasattr(self, "silence_summary_label"):
            self.silence_summary_label.configure(
                text=f"{selected} of {total} silences selected for removal"
            )

        self._rebuild_timeline_and_zoom()

    def select_all_silences(self) -> None:
        for variable in self.silence_vars:
            variable.set(True)
        self._on_silence_selection_changed()
        self._render_silence_rows()

    def clear_silence_selection(self) -> None:
        for variable in self.silence_vars:
            variable.set(False)
        self._on_silence_selection_changed()
        self._render_silence_rows()

    # -----------------------------------------------------------------------
    # Smart zoom page
    # -----------------------------------------------------------------------

    def _show_zoom(self) -> None:
        self._activate_nav("zoom")
        self._clear_page()

        self.page_title.configure(text="Smart Zoom")
        self.page_subtitle.configure(
            text="Choose the transitions that should receive a centered zoom animation."
        )

        container = ctk.CTkFrame(
            self.page_host,
            fg_color="transparent",
        )
        container.grid(row=0, column=0, sticky="nsew")
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(1, weight=1)

        settings = self._card(
            container,
            "Zoom settings",
            "These settings control the zoom plan generated from your edited timeline.",
        )
        settings.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        settings_row = ctk.CTkFrame(settings, fg_color="transparent")
        settings_row.pack(fill="x", padx=16, pady=14)

        toggle = ctk.CTkSwitch(
            settings_row,
            text="Enable Smart Zoom",
            variable=self.zoom_enabled_var,
            command=self._on_zoom_enabled_changed,
            progress_color=self.ACCENT,
            button_color=self.TEXT,
            button_hover_color="#DCE8FA",
            text_color=self.TEXT,
            font=("Segoe UI", 11, "bold"),
        )
        toggle.pack(side="left", padx=(0, 25))

        ctk.CTkLabel(
            settings_row,
            text="Zoom strength",
            text_color=self.MUTED,
            font=("Segoe UI", 10),
        ).pack(side="left", padx=(0, 7))

        ctk.CTkEntry(
            settings_row,
            textvariable=self.zoom_strength_var,
            width=75,
            height=33,
        ).pack(side="left", padx=(0, 18))

        ctk.CTkLabel(
            settings_row,
            text="Animation",
            text_color=self.MUTED,
            font=("Segoe UI", 10),
        ).pack(side="left", padx=(0, 7))

        ctk.CTkOptionMenu(
            settings_row,
            variable=self.zoom_speed_var,
            values=["fast", "medium", "smooth"],
            width=115,
            height=33,
            fg_color=self.PANEL_ALT,
            button_color=self.ACCENT,
            button_hover_color=self.ACCENT_HOVER,
        ).pack(side="left")

        list_card = self._card(
            container,
            "Zoom events",
            "Uncheck any event to skip its zoom animation. The original video section remains.",
        )
        list_card.grid(row=1, column=0, sticky="nsew")
        list_card.grid_columnconfigure(0, weight=1)
        list_card.grid_rowconfigure(1, weight=1)

        list_toolbar = ctk.CTkFrame(
            list_card,
            fg_color="transparent",
        )
        list_toolbar.pack(fill="x", padx=15, pady=12)

        self.zoom_summary_label = ctk.CTkLabel(
            list_toolbar,
            text=self._zoom_summary(),
            text_color=self.MUTED,
            font=("Segoe UI", 10),
        )
        self.zoom_summary_label.pack(side="left")

        self._secondary_button(
            list_toolbar,
            "Enable all",
            self.select_all_zoom,
            width=100,
        ).pack(side="right", padx=(6, 0))

        self._secondary_button(
            list_toolbar,
            "Disable all",
            self.clear_zoom_selection,
            width=105,
        ).pack(side="right")

        self.zoom_scroll = ctk.CTkScrollableFrame(
            list_card,
            fg_color="transparent",
        )
        self.zoom_scroll.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=(0, 12),
        )

        self._render_zoom_rows()

    def _zoom_summary(self) -> str:
        enabled = sum(1 for var in self.zoom_vars if var.get())
        return f"{enabled} of {len(self.zoom_vars)} zoom events enabled"

    def _render_zoom_rows(self) -> None:
        if not hasattr(self, "zoom_scroll"):
            return

        for child in self.zoom_scroll.winfo_children():
            child.destroy()

        if not self.zoom_plan:
            ctk.CTkLabel(
                self.zoom_scroll,
                text=(
                    "No zoom events available.\n"
                    "Analyze a video and keep at least two video sections "
                    "to create transition points."
                ),
                text_color=self.MUTED,
                font=("Segoe UI", 11),
                justify="center",
            ).pack(pady=35)
            return

        for index, event in enumerate(self.zoom_plan):
            row = ctk.CTkFrame(
                self.zoom_scroll,
                fg_color=self.PANEL_ALT,
                corner_radius=10,
            )
            row.pack(fill="x", padx=2, pady=5)

            variable = self.zoom_vars[index]

            checkbox = ctk.CTkCheckBox(
                row,
                text="",
                variable=variable,
                command=self._on_zoom_selection_changed,
                checkbox_width=20,
                checkbox_height=20,
                fg_color=self.ACCENT,
                hover_color=self.ACCENT_HOVER,
                border_color=self.MUTED,
            )
            checkbox.pack(side="left", padx=(13, 8), pady=12)

            info = ctk.CTkFrame(row, fg_color="transparent")
            info.pack(side="left", fill="x", expand=True, pady=9)

            effect = str(event.get("effect", "zoom"))
            event_time = float(event.get("time", 0))
            duration = float(event.get("duration", 0))
            strength = float(event.get("strength", 1.0))

            ctk.CTkLabel(
                info,
                text=f"Transition {index + 1:02d}  ·  {effect.replace('_', ' ').title()}",
                text_color=self.TEXT,
                font=("Segoe UI", 11, "bold"),
            ).pack(anchor="w")

            ctk.CTkLabel(
                info,
                text=(
                    f"At {self._format_time(event_time)}"
                    f"   ·   {duration:.2f}s animation"
                    f"   ·   {strength:.2f}×"
                ),
                text_color=self.MUTED,
                font=("Consolas", 9),
            ).pack(anchor="w", pady=(3, 0))

    def _on_zoom_enabled_changed(self) -> None:
        if hasattr(self, "zoom_scroll"):
            self._render_zoom_rows()

        self._update_zoom_count()

    def _on_zoom_selection_changed(self) -> None:
        self._update_zoom_count()

        if hasattr(self, "zoom_summary_label"):
            self.zoom_summary_label.configure(text=self._zoom_summary())

    def select_all_zoom(self) -> None:
        for variable in self.zoom_vars:
            variable.set(True)
        self._on_zoom_selection_changed()
        self._render_zoom_rows()

    def clear_zoom_selection(self) -> None:
        for variable in self.zoom_vars:
            variable.set(False)
        self._on_zoom_selection_changed()
        self._render_zoom_rows()

    def _update_zoom_count(self) -> None:
        if not self.zoom_enabled_var.get():
            self.zoom_count_var.set("0")
            return

        enabled = sum(1 for var in self.zoom_vars if var.get())
        self.zoom_count_var.set(str(enabled))

    # -----------------------------------------------------------------------
    # File selection and analysis
    # -----------------------------------------------------------------------

    def choose_video(self) -> None:
        if self.is_busy:
            return

        selected = filedialog.askopenfilename(
            title="Choose a video",
            filetypes=[
                ("Video files", "*.mp4 *.mkv *.mov *.avi *.webm"),
                ("All files", "*.*"),
            ],
        )

        if not selected:
            return

        self.video_path = Path(selected)
        self.video_duration = None
        self.analysis_ready = False
        self.last_output = None

        self.silences = []
        self.silence_vars = []
        self.timeline = None
        self.zoom_plan = []
        self.zoom_vars = []

        self.video_name_label.configure(
            text=self.video_path.name,
            text_color=self.TEXT,
        )
        self.video_path_label.configure(
            text=str(self.video_path.parent)
        )

        self.remove_count_var.set("0")
        self.keep_count_var.set("0")
        self.zoom_count_var.set("0")

        self.export_button.configure(state="disabled")
        self._set_status(f"Selected: {self.video_path.name}")
        self._show_overview()

    def _validate_analysis_settings(self) -> tuple[float, float, float]:
        try:
            noise = float(self.noise_var.get())
            minimum = float(self.minimum_silence_var.get())
            padding = float(self.padding_var.get())
        except ValueError as error:
            raise ValueError("Please enter valid numeric detection settings.") from error

        if not -100 <= noise <= 0:
            raise ValueError("Silence threshold must be between -100 and 0 dB.")

        if minimum <= 0:
            raise ValueError("Minimum silence must be greater than zero.")

        if padding < 0:
            raise ValueError("Keep around speech cannot be negative.")

        return noise, minimum, padding

    def analyze(self) -> None:
        if self.is_busy:
            return

        if not self.video_path:
            messagebox.showwarning(
                self.APP_NAME,
                "Choose a video before starting the analysis.",
            )
            return

        try:
            noise, minimum, _padding = self._validate_analysis_settings()
        except ValueError as error:
            messagebox.showerror("Invalid settings", str(error))
            return

        self._set_busy(True, "Analyzing video and reading its properties...")

        video = self.video_path

        def worker() -> None:
            try:
                duration = self._read_video_duration(video)
                result = analyze_silence(
                    str(video),
                    noise_db=noise,
                    min_silence=minimum,
                )

                self.after(
                    0,
                    lambda: self._analysis_finished(
                        duration,
                        result,
                    ),
                )
            except Exception as error:
                details = f"{error}\n\n{traceback.format_exc()}"
                self.after(0, lambda d=details: self._show_error(d))

        threading.Thread(
            target=worker,
            daemon=True,
            name="SmartCut-Analysis",
        ).start()

    def _read_video_duration(self, video_path: Path) -> float:
        command = [
            get_ffprobe(),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(video_path),
        ]

        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )

        metadata = json.loads(completed.stdout)
        duration = float(metadata["format"]["duration"])

        if duration <= 0:
            raise RuntimeError("Could not read a valid video duration.")

        return duration

    def _analysis_finished(
        self,
        duration: float,
        silences: list[dict[str, Any]],
    ) -> None:
        self.video_duration = duration
        self.silences = list(silences)
        self.silence_vars = [
            tk.BooleanVar(value=True)
            for _ in self.silences
        ]
        self.analysis_ready = True

        self._rebuild_timeline_and_zoom()

        self.remove_count_var.set(str(len(self.silences)))
        self.keep_count_var.set(
            str(len(self.timeline.get("sections", [])) if self.timeline else 0)
        )

        self.export_button.configure(state="normal")
        self._set_busy(False, "Analysis completed. Review your cuts and zoom events.")

        if hasattr(self, "silence_scroll"):
            self._render_silence_rows()

        if hasattr(self, "zoom_scroll"):
            self._render_zoom_rows()

        self._show_overview()

        if not silences:
            self._set_status(
                "Analysis completed. No silence was detected; you can still apply zoom if events exist."
            )

    # -----------------------------------------------------------------------
    # Timeline and zoom plan
    # -----------------------------------------------------------------------

    def _selected_silences(self) -> list[dict[str, Any]]:
        return [
            silence
            for silence, variable in zip(self.silences, self.silence_vars)
            if variable.get()
        ]

    def _rebuild_timeline_and_zoom(
        self,
        preserve_zoom_selection: bool = False,
    ) -> None:
        if not self.analysis_ready or self.video_duration is None:
            return

        try:
            previous_selection: dict[tuple[float, str], bool] = {}
            if preserve_zoom_selection:
                for event, variable in zip(self.zoom_plan, self.zoom_vars):
                    key = (
                        round(float(event.get("time", 0)), 4),
                        str(event.get("effect", "")),
                    )
                    previous_selection[key] = variable.get()

            _noise, _minimum, padding = self._validate_analysis_settings()

            selected_silences = self._selected_silences()

            self.timeline = build_timeline(
                self.video_duration,
                selected_silences,
                padding=padding,
            )

            strength = float(self.zoom_strength_var.get())
            if not 1.0 < strength <= 2.0:
                raise ValueError("Zoom strength must be greater than 1.0 and no more than 2.0.")

            self.zoom_plan = build_zoom_plan(
                self.timeline,
                strength=strength,
                animation_speed=self.zoom_speed_var.get(),
            )

            self.zoom_vars = []
            for event in self.zoom_plan:
                key = (
                    round(float(event.get("time", 0)), 4),
                    str(event.get("effect", "")),
                )
                selected = previous_selection.get(key, True)
                self.zoom_vars.append(tk.BooleanVar(value=selected))

            sections = self.timeline.get("sections", [])
            self.keep_count_var.set(str(len(sections)))
            self.remove_count_var.set(str(len(selected_silences)))
            self._update_zoom_count()

            if hasattr(self, "silence_summary_label"):
                self.silence_summary_label.configure(
                    text=self._silence_summary()
                )

            if hasattr(self, "zoom_summary_label"):
                self.zoom_summary_label.configure(
                    text=self._zoom_summary()
                )

            if hasattr(self, "silence_scroll"):
                self._render_silence_rows()

            if hasattr(self, "zoom_scroll"):
                self._render_zoom_rows()

        except Exception as error:
            self.timeline = None
            self.zoom_plan = []
            self.zoom_vars = []
            self.zoom_count_var.set("0")
            self._set_status(f"Could not rebuild timeline: {error}")

    def _selected_zoom_events(self) -> list[dict[str, Any]]:
        if not self.zoom_enabled_var.get():
            return []

        return [
            event
            for event, variable in zip(self.zoom_plan, self.zoom_vars)
            if variable.get()
        ]

    # -----------------------------------------------------------------------
    # Export
    # -----------------------------------------------------------------------

    def export_video(self) -> None:
        if self.is_busy:
            return

        if not self.video_path:
            messagebox.showwarning(
                self.APP_NAME,
                "Choose a video first.",
            )
            return

        if not self.analysis_ready:
            messagebox.showwarning(
                self.APP_NAME,
                "Analyze the video before exporting.",
            )
            return

        try:
            _noise, _minimum, padding = self._validate_analysis_settings()

            strength = float(self.zoom_strength_var.get())
            if not 1.0 < strength <= 2.0:
                raise ValueError("Zoom strength must be greater than 1.0 and no more than 2.0.")
        except ValueError as error:
            messagebox.showerror("Invalid settings", str(error))
            return

        # Rebuild from the latest controls before exporting. Preserve the
        # user's per-transition enable/disable choices where events still match.
        self._rebuild_timeline_and_zoom(preserve_zoom_selection=True)

        output_name = f"{self.video_path.stem}_SmartCut.mp4"

        destination = filedialog.asksaveasfilename(
            title="Save processed video",
            initialdir=str(self.video_path.parent),
            initialfile=output_name,
            defaultextension=".mp4",
            filetypes=[("MP4 video", "*.mp4")],
        )

        if not destination:
            return

        destination_path = Path(destination)

        if destination_path.resolve() == self.video_path.resolve():
            messagebox.showerror(
                "Invalid output",
                "The output file cannot overwrite the source video.",
            )
            return

        selected_silences = self._selected_silences()
        selected_zoom = self._selected_zoom_events()
        source = self.video_path

        self._set_busy(True, "Preparing your video...")

        def worker() -> None:
            temporary_cut: Path | None = None

            try:
                if selected_silences:
                    self.after(
                        0,
                        lambda: self._set_status("Removing selected silent sections..."),
                    )

                    cut_result = cut_video(
                        str(source),
                        selected_silences,
                        padding=padding,
                    )
                    base_video = Path(cut_result)
                    temporary_cut = base_video
                else:
                    base_video = source

                if selected_zoom:
                    self.after(
                        0,
                        lambda: self._set_status(
                            f"Applying {len(selected_zoom)} selected zoom events..."
                        ),
                    )

                    apply_zoom_effects(
                        str(base_video),
                        selected_zoom,
                        output_path=str(destination_path),
                    )
                else:
                    self.after(
                        0,
                        lambda: self._set_status("Finalizing video file..."),
                    )

                    if base_video.resolve() != destination_path.resolve():
                        shutil.copy2(base_video, destination_path)

                if not destination_path.exists():
                    raise RuntimeError("The output video was not created.")

                if destination_path.stat().st_size == 0:
                    raise RuntimeError("The output video is empty.")

                self.after(
                    0,
                    lambda: self._export_finished(destination_path),
                )

            except Exception as error:
                details = f"{error}\n\n{traceback.format_exc()}"
                self.after(0, lambda d=details: self._show_error(d))

        threading.Thread(
            target=worker,
            daemon=True,
            name="SmartCut-Export",
        ).start()

    def _export_finished(self, output: Path) -> None:
        self.last_output = output
        self._set_busy(False, "Export completed successfully.")
        self._set_status(f"Saved: {output.name}")

        messagebox.showinfo(
            "Export complete",
            f"Your video is ready:\n\n{output}",
        )

    # -----------------------------------------------------------------------
    # Navigation and utility methods
    # -----------------------------------------------------------------------

    def _show_error(self, error: str) -> None:
        self._set_busy(False, "An error occurred.")
        messagebox.showerror(
            self.APP_NAME,
            error,
        )

    def _set_busy(self, busy: bool, message: str = "Ready") -> None:
        self.is_busy = busy

        if busy:
            self.header_status.configure(
                text="● WORKING",
                text_color=self.WARNING,
            )
            self.progress.configure(mode="indeterminate")
            self.progress.start()
            self.export_button.configure(state="disabled")
        else:
            self.header_status.configure(
                text="● READY",
                text_color=self.SUCCESS,
            )
            self.progress.stop()
            self.progress.configure(mode="determinate")
            self.progress.set(0)
            self.export_button.configure(
                state="normal" if self.analysis_ready else "disabled"
            )

        self.status_label.configure(text=message)

    def _set_status(self, message: str) -> None:
        if hasattr(self, "status_label"):
            self.status_label.configure(text=message)

    @staticmethod
    def _format_time(seconds: float) -> str:
        seconds = max(0.0, float(seconds))
        minutes = int(seconds // 60)
        remaining = seconds - (minutes * 60)
        return f"{minutes:02d}:{remaining:05.2f}"

    def _on_close(self) -> None:
        if self.is_busy:
            should_close = messagebox.askyesno(
                self.APP_NAME,
                "A task is still running. Close the application anyway?",
            )
            if not should_close:
                return

        self.destroy()


# ---------------------------------------------------------------------------
# Application entry point
# ---------------------------------------------------------------------------

def main() -> None:
    app = SmartCutStudio()
    app.mainloop()


if __name__ == "__main__":
    main()
