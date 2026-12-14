# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: LicenseRef-NvidiaProprietary

import asyncio
from pathlib import Path

import carb.settings
import omni.ext
import omni.kit.app
import omni.kit.menu.utils
import omni.timeline
import omni.ui as ui
import omni.usd
from omni.kit.viewport.utility import get_active_viewport

from .scene import FPS, ROOT, build_scene


class SolarSystemExtension(omni.ext.IExt):
    """Small authoring lab using omni.ui, USD, the viewport, and the timeline."""

    def on_startup(self, ext_id):
        self._startup_task = None
        self._window = None
        self._menu = [omni.kit.menu.utils.MenuItemDescription(name="Solar System Lab", onclick_fn=self._show)]
        omni.kit.menu.utils.add_menu_items(self._menu, "Window")
        ui.Workspace.set_show_window_fn("Solar System Lab", self._show)
        self._show()
        if carb.settings.get_settings().get("/exts/omni.sample.solar_system/autoBuild"):
            self._startup_task = asyncio.ensure_future(self._start_scene())

    async def _start_scene(self):
        # Only the dedicated sample app opts into creating a stage at startup.
        try:
            context = omni.usd.get_context()
            if context.get_stage() is None:
                await context.new_stage_async()
            await omni.kit.app.get_app().next_update_async()
            self._build()
            viewport_window = ui.Workspace.get_window("Viewport")
            if viewport_window:
                self._window.dock_in(viewport_window, ui.DockPosition.RIGHT, 0.27)
        except Exception as error:
            self._status.text = f"Startup failed: {error}"

    def _show(self, visible=True):
        if self._window:
            self._window.visible = visible
            return
        if not visible:
            return
        self._window = ui.Window("Solar System Lab", width=370, height=650)
        with self._window.frame:
            with ui.VStack(spacing=10, style={"margin": 14}):
                ui.Label("SOLAR SYSTEM LAB", height=30, style={"font_size": 24, "color": 0xFFFFCC77})
                ui.Label("Eight worlds. One procedural USD scene.", height=22)
                ui.Label("Sizes and distances are stylized; orbital periods use Earth days.", word_wrap=True, height=38)
                self._orbit = self._slider("Orbit spacing", 1.0, 0.5, 3.0)
                self._planet = self._slider("Planet size", 1.0, 0.25, 2.0)
                self._speed = self._slider("Days / second", 180.0, 1.0, 2000.0)
                ui.Label(
                    "Build replaces the lab's /SolarSystem and sets a 30-second timeline.", word_wrap=True, height=36
                )
                ui.Button("Build / Rebuild Solar System", clicked_fn=self._build, height=32)
                with ui.HStack(height=28, spacing=6):
                    ui.Button("Play", clicked_fn=self._play)
                    ui.Button("Pause", clicked_fn=lambda: omni.timeline.get_timeline_interface().pause())
                    ui.Button("Overview", clicked_fn=self._overview)
                ui.Label("Export current stage to a new USD file:", height=20)
                self._path = ui.StringField(height=24).model
                self._path.set_value(str(Path.home() / "solar-system.usda"))
                ui.Button("Export Stage", clicked_fn=self._export, height=28)
                self._status = ui.Label("Ready. Build a scene to begin.", word_wrap=True, height=42)

    @staticmethod
    def _slider(label, value, minimum, maximum):
        with ui.HStack(height=24):
            ui.Label(label, width=115)
            slider = ui.FloatSlider(min=minimum, max=maximum)
            slider.model.set_value(value)
        return slider.model

    def _build(self):
        stage = omni.usd.get_context().get_stage()
        if stage is None:
            self._status.text = "Open or create a stage first (File > New)."
            return
        try:
            # Pause before changing the shared stage's playback range.
            timeline = omni.timeline.get_timeline_interface()
            timeline.pause()
            build_scene(stage, self._orbit.as_float, self._planet.as_float, self._speed.as_float)
            timeline.set_current_time(0)
            timeline.set_start_time(0)
            timeline.set_end_time(stage.GetEndTimeCode() / FPS)
            timeline.set_looping(True)
            self._overview()
            self._status.text = "Built eight planets and Saturn's rings. Press Play to orbit."
        except Exception as error:
            self._status.text = f"Build failed: {error}"

    def _play(self):
        stage = omni.usd.get_context().get_stage()
        if stage is None or not stage.GetPrimAtPath(ROOT):
            self._status.text = "Build the solar system first."
            return
        omni.timeline.get_timeline_interface().play()

    def _overview(self):
        viewport = get_active_viewport()
        stage = omni.usd.get_context().get_stage()
        if viewport and stage and stage.GetPrimAtPath(f"{ROOT}/Overview"):
            viewport.camera_path = f"{ROOT}/Overview"
        else:
            self._status.text = "Build a scene and open a viewport to use Overview."

    def _export(self):
        try:
            stage = omni.usd.get_context().get_stage()
            if stage is None:
                raise ValueError("Open or create a stage first.")
            path = Path(self._path.as_string).expanduser()
            if path.suffix.lower() not in (".usd", ".usda", ".usdc"):
                raise ValueError("Choose a .usd, .usda, or .usdc file.")
            if path.exists():
                raise ValueError("File already exists; choose a new filename.")
            if not stage.Export(str(path)):
                raise RuntimeError("USD export failed.")
            self._status.text = f"Exported {path}"
        except Exception as error:
            self._status.text = f"Export failed: {error}"

    def on_shutdown(self):
        if self._startup_task:
            self._startup_task.cancel()
            self._startup_task = None
        ui.Workspace.set_show_window_fn("Solar System Lab", None)
        omni.kit.menu.utils.remove_menu_items(self._menu, "Window")
        if self._window:
            self._window.destroy()
            self._window = None
