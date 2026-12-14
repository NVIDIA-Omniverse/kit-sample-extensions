# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: LicenseRef-NvidiaProprietary

"""Run directly with OpenUSD Python, or through Kit's extension test runner."""

import importlib.util
import math
from pathlib import Path
import tempfile
import unittest

from pxr import Gf, Usd, UsdGeom, UsdShade

# Load the generator without importing the Kit extension entry point.
spec = importlib.util.spec_from_file_location("solar_scene", Path(__file__).parents[1] / "scene.py")
scene = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scene)


class TestSolarScene(unittest.TestCase):
    def test_export_reopen_and_animation(self):
        stage = Usd.Stage.CreateInMemory()
        scene.build_scene(stage, days_per_second=365.26, duration=1)
        self.assertEqual(len(stage.GetPrimAtPath("/SolarSystem/Planets").GetChildren()), 8)
        earth = UsdGeom.Xformable(stage.GetPrimAtPath("/SolarSystem/Planets/Earth"))
        at_start = earth.ComputeLocalToWorldTransform(0).ExtractTranslation()
        at_half = earth.ComputeLocalToWorldTransform(12).ExtractTranslation()
        at_end = earth.ComputeLocalToWorldTransform(24).ExtractTranslation()
        self.assertTrue(Gf.IsClose(at_start, at_end, 1e-6))
        self.assertTrue(Gf.IsClose(at_start, -at_half, 1e-6))
        for prim in stage.Traverse():
            if prim.IsA(UsdGeom.Sphere) or prim.IsA(UsdGeom.Mesh) or prim.IsA(UsdGeom.BasisCurves):
                self.assertTrue(UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()[0])
        ring = UsdGeom.Mesh(stage.GetPrimAtPath("/SolarSystem/Planets/Saturn/Rings"))
        self.assertEqual(sum(ring.GetFaceVertexCountsAttr().Get()), len(ring.GetFaceVertexIndicesAttr().Get()))
        self.assertLess(max(ring.GetFaceVertexIndicesAttr().Get()), len(ring.GetPointsAttr().Get()))
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "solar.usda")
            self.assertTrue(stage.Export(path))
            reopened = Usd.Stage.Open(path)
            self.assertEqual(reopened.GetEndTimeCode(), 24)
            self.assertTrue(reopened.GetPrimAtPath("/SolarSystem/Overview").IsA(UsdGeom.Camera))
            self.assertEqual(reopened.GetDefaultPrim().GetPath(), scene.ROOT)

    def test_rebuild_and_stage_preservation(self):
        stage = Usd.Stage.CreateInMemory()
        stage.DefinePrim("/UserContent", "Xform")
        scene.build_scene(stage, duration=1)
        scene.build_scene(stage, orbit_scale=2, duration=2)
        self.assertTrue(stage.GetPrimAtPath("/UserContent"))
        self.assertEqual(len(stage.GetPrimAtPath("/SolarSystem/Planets").GetChildren()), 8)
        self.assertEqual(stage.GetEndTimeCode(), 48)

    def test_invalid_input_and_collision_preserve_stage(self):
        stage = Usd.Stage.CreateInMemory()
        stage.DefinePrim(scene.ROOT, "Scope")
        before = stage.GetRootLayer().ExportToString()
        with self.assertRaises(ValueError):
            scene.build_scene(stage)
        self.assertEqual(before, stage.GetRootLayer().ExportToString())
        for bad in (0, -1, math.nan, math.inf, 1e9):
            with self.assertRaises(ValueError):
                scene.build_scene(stage, duration=bad)
        self.assertEqual(before, stage.GetRootLayer().ExportToString())

    def test_z_up_stage(self):
        stage = Usd.Stage.CreateInMemory()
        UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
        scene.build_scene(stage, duration=1)
        earth = UsdGeom.Xformable(stage.GetPrimAtPath("/SolarSystem/Planets/Earth"))
        position = earth.ComputeLocalToWorldTransform(0).ExtractTranslation()
        self.assertAlmostEqual(position[2], 0)
        self.assertGreater(abs(position[1]), 1)


if __name__ == "__main__":
    unittest.main()
