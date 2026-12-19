"""Video Tools Studio — Desktop App (Tkinter) powered by DesktopApp/engine."""
from __future__ import annotations

import json
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Any

DESKTOP_DIR = Path(__file__).resolve().parent
if str(DESKTOP_DIR) not in sys.path:
    sys.path.insert(0, str(DESKTOP_DIR))

from engine.engine import get_engine  # noqa: E402
from engine.outputs import ToolOutput  # noqa: E402
from engine.schemas.responses import ToolInfo  # noqa: E402

BG = "#1a1a1c"
CHROME = "#212124"
RAISED = "#2a2a2e"
STAGE = "#141416"
LINE = "#36363c"
TEXT = "#ececef"
MUTED = "#a5a5ae"
ACCENT = "#ff4f9a"


class VideoStudioApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Video Tools Studio — Desktop")
        self.geometry("1160x720")
        self.minsize(920, 600)
        self.configure(bg=BG)

        self.engine = get_engine()
        self.tools: list[ToolInfo] = self.engine.describe_tools()
        self.active_tool: ToolInfo | None = self.tools[0] if self.tools else None
        self.input_path: Path | None = None
        self.last_output: ToolOutput | None = None
        self.param_vars: dict[str, tk.Variable] = {}
        self.text_widgets: dict[str, tk.Text] = {}

        self._configure_styles()
        self._build_layout()
        if self.active_tool:
            self._select_tool(self.active_tool.name)

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=CHROME)
        style.configure("Stage.TFrame", background=STAGE)
        style.configure("TLabel", background=CHROME, foreground=TEXT, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", background=CHROME, foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Title.TLabel", background=CHROME, foreground=TEXT, font=("Segoe UI Semibold", 13))
        style.configure(
            "Accent.TButton",
            background=ACCENT,
            foreground="#1f0713",
            font=("Segoe UI Semibold", 10),
            borderwidth=0,
            padding=(12, 8),
        )
        style.map("Accent.TButton", background=[("active", "#ff6aa8")])
        style.configure(
            "Dark.TButton",
            background=RAISED,
            foreground=TEXT,
            borderwidth=1,
            padding=(10, 6),
        )

    def _build_layout(self) -> None:
        # Header
        header = tk.Frame(self, bg=CHROME, height=50, highlightbackground=LINE, highlightthickness=1)
        header.pack(side=tk.TOP, fill=tk.X)
        header.pack_propagate(False)

        tk.Label(
            header, text="▶  Video Tools Studio", bg=CHROME, fg=TEXT, font=("Segoe UI Semibold", 13)
        ).pack(side=tk.LEFT, padx=16)

        self.status_lbl = tk.Label(
            header,
            text=f"Engine Ready · {len(self.tools)} tools",
            bg=CHROME,
            fg="#5fd38d",
            font=("Segoe UI", 9),
        )
        self.status_lbl.pack(side=tk.RIGHT, padx=16)

        # Main 3-column workbench
        body = tk.Frame(self, bg=BG)
        body.pack(fill=tk.BOTH, expand=True)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        # Left: Tool Rail
        rail = tk.Frame(body, bg=CHROME, width=220, highlightbackground=LINE, highlightthickness=1)
        rail.grid(row=0, column=0, sticky="ns")
        rail.pack_propagate(False)
        tk.Label(rail, text="TOOLS", bg=CHROME, fg=MUTED, font=("Segoe UI Semibold", 9)).pack(
            anchor="w", padx=12, pady=(12, 6)
        )
        self.tool_buttons: dict[str, tk.Button] = {}
        for t in self.tools:
            btn = tk.Button(
                rail,
                text=f"{t.label}\n{t.accepts} → {t.produces}",
                anchor="w",
                justify="left",
                bg=CHROME,
                fg=MUTED,
                activebackground=RAISED,
                activeforeground=TEXT,
                relief=tk.FLAT,
                padx=10,
                pady=7,
                font=("Segoe UI", 9),
                command=lambda n=t.name: self._select_tool(n),
            )
            btn.pack(fill=tk.X, padx=8, pady=2)
            self.tool_buttons[t.name] = btn

        # Center: Stage
        stage = tk.Frame(body, bg=STAGE)
        stage.grid(row=0, column=1, sticky="nsew")

        stage_bar = tk.Frame(stage, bg=CHROME, height=44, highlightbackground=LINE, highlightthickness=1)
        stage_bar.pack(fill=tk.X)
        stage_bar.pack_propagate(False)

        self.file_lbl = tk.Label(stage_bar, text="No media selected", bg=CHROME, fg=MUTED, font=("Segoe UI", 9))
        self.file_lbl.pack(side=tk.LEFT, padx=14)
        ttk.Button(stage_bar, text="Open Media", style="Dark.TButton", command=self._pick_file).pack(
            side=tk.RIGHT, padx=12, pady=6
        )

        self.output_box = scrolledtext.ScrolledText(
            stage,
            bg=CHROME,
            fg=TEXT,
            insertbackground=TEXT,
            relief=tk.FLAT,
            font=("Consolas", 10),
            padx=14,
            pady=14,
            wrap=tk.WORD,
        )
        self.output_box.pack(fill=tk.BOTH, expand=True, padx=18, pady=18)

        # Right: Inspector
        inspector = tk.Frame(body, bg=CHROME, width=320, highlightbackground=LINE, highlightthickness=1)
        inspector.grid(row=0, column=2, sticky="ns")
        inspector.pack_propagate(False)

        self.insp_title = ttk.Label(inspector, text="", style="Title.TLabel")
        self.insp_title.pack(anchor="w", padx=14, pady=(14, 2))
        self.insp_desc = ttk.Label(inspector, text="", style="Muted.TLabel", wraplength=290)
        self.insp_desc.pack(anchor="w", padx=14, pady=(0, 10))

        self.params_frame = tk.Frame(inspector, bg=CHROME)
        self.params_frame.pack(fill=tk.BOTH, expand=True, padx=14)

        actions = tk.Frame(inspector, bg=CHROME)
        actions.pack(fill=tk.X, padx=14, pady=14)
        self.run_btn = ttk.Button(actions, text="Run Tool", style="Accent.TButton", command=self._run_active)
        self.run_btn.pack(fill=tk.X, pady=(0, 8))
        self.save_btn = ttk.Button(
            actions, text="Save Output", style="Dark.TButton", command=self._save_output, state=tk.DISABLED
        )
        self.save_btn.pack(fill=tk.X)

    def _select_tool(self, name: str) -> None:
        tool = next((t for t in self.tools if t.name == name), None)
        if not tool:
            return
        self.active_tool = tool
        for tname, btn in self.tool_buttons.items():
            if tname == name:
                btn.configure(bg=RAISED, fg=TEXT, highlightbackground=ACCENT, highlightthickness=1)
            else:
                btn.configure(bg=CHROME, fg=MUTED, highlightthickness=0)

        self.insp_title.configure(text=tool.label)
        self.insp_desc.configure(text=tool.description)
        self._build_param_controls(tool)

        if self.last_output is None:
            self._set_stage_text(
                f"{tool.label}\n\n{tool.description}\n\n"
                f"Accepts: {tool.accepts}   |   Produces: {tool.produces}\n"
                "Configure parameters on the right and click 'Run Tool'."
            )

    def _build_param_controls(self, tool: ToolInfo) -> None:
        for child in self.params_frame.winfo_children():
            child.destroy()
        self.param_vars.clear()
        self.text_widgets.clear()

        for spec in tool.params:
            row = tk.Frame(self.params_frame, bg=CHROME)
            row.pack(fill=tk.X, pady=4)

            if spec.kind == "bool":
                var = tk.BooleanVar(value=bool(spec.default))
                cb = tk.Checkbutton(
                    row,
                    text=spec.label,
                    variable=var,
                    bg=CHROME,
                    fg=TEXT,
                    selectcolor=RAISED,
                    activebackground=CHROME,
                    activeforeground=TEXT,
                )
                cb.pack(anchor="w")
                self.param_vars[spec.name] = var
            elif spec.kind == "choice":
                tk.Label(row, text=spec.label, bg=CHROME, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")
                var = tk.StringVar(value=str(spec.default))
                box = ttk.Combobox(row, textvariable=var, values=spec.choices, state="readonly")
                box.pack(fill=tk.X, pady=(2, 0))
                self.param_vars[spec.name] = var
            elif spec.kind in {"slider", "int"}:
                tk.Label(row, text=spec.label, bg=CHROME, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")
                var = tk.DoubleVar(value=float(spec.default)) if spec.kind == "slider" else tk.IntVar(value=int(spec.default))
                scale = tk.Scale(
                    row,
                    variable=var,
                    from_=spec.min if spec.min is not None else 0,
                    to=spec.max if spec.max is not None else 100,
                    resolution=spec.step if (spec.kind == "slider" and spec.step) else 1,
                    orient=tk.HORIZONTAL,
                    bg=CHROME,
                    fg=TEXT,
                    highlightthickness=0,
                    troughcolor=RAISED,
                    activebackground=ACCENT,
                )
                scale.pack(fill=tk.X)
                self.param_vars[spec.name] = var
            elif spec.kind == "textarea":
                tk.Label(row, text=spec.label, bg=CHROME, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")
                txt = tk.Text(row, height=3, bg=RAISED, fg=TEXT, insertbackground=TEXT, relief=tk.FLAT, font=("Segoe UI", 9))
                txt.insert("1.0", str(spec.default))
                txt.pack(fill=tk.X, pady=(2, 0))
                self.text_widgets[spec.name] = txt
            else:
                tk.Label(row, text=spec.label, bg=CHROME, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w")
                var = tk.StringVar(value=str(spec.default))
                ent = tk.Entry(row, textvariable=var, bg=RAISED, fg=TEXT, insertbackground=TEXT, relief=tk.FLAT)
                ent.pack(fill=tk.X, pady=(2, 0))
                self.param_vars[spec.name] = var

    def _collect_params(self) -> dict[str, Any]:
        params: dict[str, Any] = {}
        for k, var in self.param_vars.items():
            params[k] = var.get()
        for k, widget in self.text_widgets.items():
            params[k] = widget.get("1.0", tk.END).strip()
        return params

    def _pick_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Select Video, Audio, or Reference Image",
            filetypes=[
                ("Media & Image Files", "*.mp4 *.mov *.mkv *.webm *.mp3 *.wav *.m4a *.png *.jpg *.jpeg *.webp"),
                ("All Files", "*.*"),
            ],
        )
        if path:
            self.input_path = Path(path)
            self.file_lbl.configure(text=f"Input: {self.input_path.name}", fg=TEXT)

    def _set_stage_text(self, content: str) -> None:
        self.output_box.configure(state=tk.NORMAL)
        self.output_box.delete("1.0", tk.END)
        self.output_box.insert("1.0", content)
        self.output_box.configure(state=tk.DISABLED)

    def _run_active(self) -> None:
        if not self.active_tool:
            return
        tool_name = self.active_tool.name
        params = self._collect_params()
        self.run_btn.configure(state=tk.DISABLED)
        self.status_lbl.configure(text=f"Running {tool_name}...", fg="#ffb454")

        def _worker() -> None:
            try:
                out = self.engine.run(tool_name, self.input_path, params)
                self.after(0, lambda: self._on_success(tool_name, out))
            except Exception as exc:  # noqa: BLE001
                self.after(0, lambda err=exc: self._on_error(err))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_success(self, tool_name: str, out: ToolOutput) -> None:
        self.last_output = out
        self.run_btn.configure(state=tk.NORMAL)
        self.save_btn.configure(state=tk.NORMAL)
        self.status_lbl.configure(text=f"Done · {tool_name} ({out.kind})", fg="#5fd38d")

        if out.kind in {"json", "markdown", "subtitles"}:
            self._set_stage_text(out.data.decode("utf-8", errors="replace"))
        else:
            summary = {
                "tool": tool_name,
                "kind": out.kind,
                "extension": out.extension,
                "bytes": len(out.data),
                "metadata": out.metadata,
            }
            self._set_stage_text(json.dumps(summary, ensure_ascii=False, indent=2))

    def _on_error(self, exc: Exception) -> None:
        self.run_btn.configure(state=tk.NORMAL)
        self.status_lbl.configure(text="Error", fg="#ff6b6b")
        messagebox.showerror("Video Tools Studio", str(exc))

    def _save_output(self) -> None:
        if not self.last_output or not self.active_tool:
            return
        ext = self.last_output.extension
        dst = filedialog.asksaveasfilename(
            defaultextension=f".{ext}",
            initialfile=f"{self.active_tool.name}.{ext}",
        )
        if dst:
            Path(dst).write_bytes(self.last_output.data)
            self.status_lbl.configure(text=f"Saved {Path(dst).name}", fg="#5fd38d")


def main() -> None:
    app = VideoStudioApp()
    app.mainloop()


if __name__ == "__main__":
    main()
