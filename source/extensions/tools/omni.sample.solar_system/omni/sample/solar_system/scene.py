# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: LicenseRef-NvidiaProprietary

"""Procedural USD scene authoring; also runnable with any OpenUSD Python."

The orbital periods are Earth days. Distances and radii are deliberately
compressed for an overview; circular coplanar orbits are illustrative.
"""

import argparse
import math
from pathlib import Path

from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdShade

ROOT = "/SolarSystem"
FPS = 24
# name, orbital period (days), display radius, RGB
PLANETS = (
    ("Mercury", 87.97, 0.20, (0.52, 0.48, 0.43)),
    ("Venus", 224.70, 0.34, (0.90, 0.63, 0.26)),
    ("Earth", 365.26, 0.36, (0.08, 0.40, 0.90)),
    ("Mars", 686.98, 0.27, (0.80, 0.19, 0.08)),
    ("Jupiter", 4332.59, 1.00, (0.74, 0.52, 0.33)),
    ("Saturn", 10759.22, 0.82, (0.86, 0.73, 0.43)),
    ("Uranus", 30688.5, 0.57, (0.29, 0.79, 0.84)),
    ("Neptune", 60182.0, 0.55, (0.10, 0.23, 0.82)),
)


def _material(stage, name, color, emission=False):
    material = UsdShade.Material.Define(stage, f"{ROOT}/Materials/{name}")
    shader = UsdShade.Shader.Define(stage, material.GetPath().AppendChild("Surface"))
    shader.CreateIdAttr("UsdPreviewSurface")
    shader.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color))
    shader.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(0.6)
    if emission:
        shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*color) * 3)
    material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), "surface")
    return material


def _bind(prim, material):
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(material)


def _sphere(stage, path, radius, material):
    sphere = UsdGeom.Sphere.Define(stage, path)
    sphere.CreateRadiusAttr(radius)
    sphere.CreateExtentAttr([Gf.Vec3f(-radius), Gf.Vec3f(radius)])
    _bind(sphere.GetPrim(), material)
    return sphere


def build_scene(stage, orbit_scale=1.0, planet_scale=1.0, days_per_second=180.0, duration=30):
    """Replace only this sample's marked root, preserving unrelated stage content.

    Author into the root layer. Set the shared timeline to this sample's range.
    Reject collisions with user-authored /SolarSystem content.
    """
    values = (orbit_scale, planet_scale, days_per_second, duration)
    if not all(math.isfinite(v) and v > 0 for v in values):
        raise ValueError("Scale, speed, and duration must be finite positive numbers.")
    if not (0.5 <= orbit_scale <= 3 and 0.25 <= planet_scale <= 2):
        raise ValueError("Orbit scale must be 0.5–3; planet scale must be 0.25–2.")
    if not (1 <= days_per_second <= 2000 and 1 <= duration <= 120):
        raise ValueError("Speed must be 1–2000 days/second; duration must be 1–120 seconds.")
    existing = stage.GetPrimAtPath(ROOT)
    if existing and existing.GetCustomDataByKey("solarSystemLab") is not True:
        raise ValueError("/SolarSystem already exists and was not created by Solar System Lab.")
    # Generate separately so errors cannot leave a partially rebuilt scene.
    generated = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(generated, UsdGeom.GetStageUpAxis(stage))
    _populate(generated, orbit_scale, planet_scale, days_per_second, duration)
    with Usd.EditContext(stage, stage.GetRootLayer()):
        if existing:
            stage.RemovePrim(ROOT)
        if not Sdf.CopySpec(generated.GetRootLayer(), ROOT, stage.GetRootLayer(), ROOT):
            raise RuntimeError("Could not copy the generated solar system into the stage.")
        stage.SetStartTimeCode(0)
        stage.SetEndTimeCode(round(duration * FPS))
        stage.SetTimeCodesPerSecond(FPS)
        stage.SetFramesPerSecond(FPS)
        if not stage.GetDefaultPrim():
            stage.SetDefaultPrim(stage.GetPrimAtPath(ROOT))
    return stage.GetPrimAtPath(ROOT)


def _populate(stage, orbit_scale, planet_scale, days_per_second, duration):
    root = UsdGeom.Xform.Define(stage, ROOT)
    root.GetPrim().SetCustomDataByKey("solarSystemLab", True)
    root.GetPrim().SetDocumentation(
        "Illustrative solar system: compressed sizes, circular orbits; periods in Earth days."
    )
    # Keep the generated scene consistent when added to an existing non-Y-up stage.
    if UsdGeom.GetStageUpAxis(stage) == UsdGeom.Tokens.z:
        root.AddRotateXOp().Set(90)
    sun_mat = _material(stage, "Sun", (1.0, 0.49, 0.08), emission=True)
    _sphere(stage, f"{ROOT}/Sun", 1.6 * planet_scale, sun_mat)
    orbit_mat = _material(stage, "Orbit", (0.12, 0.23, 0.36), emission=True)
    frames = round(duration * FPS)
    for index, (name, period, radius, color) in enumerate(PLANETS):
        distance = (4.5 + index * 3.2) * orbit_scale
        body = UsdGeom.Xform.Define(stage, f"{ROOT}/Planets/{name}")
        body.GetPrim().CreateAttribute("orbitalPeriodDays", Sdf.ValueTypeNames.Double, custom=True).Set(period)
        position = body.AddTranslateOp()
        phase = index * 0.79
        for frame in range(frames + 1):
            angle = phase + math.tau * (frame / FPS) * days_per_second / period
            point = Gf.Vec3d(distance * math.cos(angle), 0, distance * math.sin(angle))
            position.Set(point, frame)
            if frame == 0:
                position.Set(point)
        material = _material(stage, name, color)
        _sphere(stage, f"{body.GetPath()}/Globe", radius * planet_scale, material)
        orbit = UsdGeom.BasisCurves.Define(stage, f"{ROOT}/Orbits/{name}")
        orbit.CreateTypeAttr("linear")
        orbit.CreateWrapAttr("periodic")
        orbit.CreateCurveVertexCountsAttr([128])
        orbit.CreatePointsAttr(
            [
                Gf.Vec3f(distance * math.cos(i * math.tau / 128), 0, distance * math.sin(i * math.tau / 128))
                for i in range(128)
            ]
        )
        orbit.CreateWidthsAttr([0.018 * orbit_scale])
        orbit.SetWidthsInterpolation("constant")
        _bind(orbit.GetPrim(), orbit_mat)
        if name == "Saturn":
            _rings(stage, body.GetPath(), radius * planet_scale, material)
    fill = UsdLux.DomeLight.Define(stage, f"{ROOT}/Lights/Fill")
    fill.CreateIntensityAttr(180)
    light = UsdLux.SphereLight.Define(stage, f"{ROOT}/Lights/Sunlight")
    light.CreateRadiusAttr(1.7 * planet_scale)
    light.CreateIntensityAttr(7000)
    light.CreateColorAttr(Gf.Vec3f(1.0, 0.88, 0.70))
    camera = UsdGeom.Camera.Define(stage, f"{ROOT}/Overview")
    camera.CreateClippingRangeAttr(Gf.Vec2f(0.1, 1000))
    camera.CreateFocalLengthAttr(40)
    camera.CreateHorizontalApertureAttr(36)
    camera.CreateVerticalApertureAttr(24)
    view = Gf.Matrix4d().SetLookAt(Gf.Vec3d(36, 48, 62) * orbit_scale, Gf.Vec3d(0), Gf.Vec3d(0, 1, 0))
    camera.AddTransformOp().Set(view.GetInverse())


def _rings(stage, body_path, radius, material):
    ring = UsdGeom.Mesh.Define(stage, body_path.AppendChild("Rings"))
    points, indices = [], []
    count = 128
    for i in range(count):
        angle = math.tau * i / count
        for size in (radius * 1.35, radius * 2.1):
            points.append(Gf.Vec3f(size * math.cos(angle), 0, size * math.sin(angle)))
        a, b = i * 2, ((i + 1) % count) * 2
        indices.extend((a, b, b + 1, a + 1))
    ring.CreatePointsAttr(points)
    ring.CreateFaceVertexCountsAttr([4] * count)
    ring.CreateFaceVertexIndicesAttr(indices)
    ring.CreateSubdivisionSchemeAttr("none")
    ring.CreateDoubleSidedAttr(True)
    ring.AddRotateZOp().Set(26.7)
    _bind(ring.GetPrim(), material)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New .usda, .usdc, or .usd file (must not exist)")
    parser.add_argument("--orbit-scale", type=float, default=1)
    parser.add_argument("--planet-scale", type=float, default=1)
    parser.add_argument("--days-per-second", type=float, default=180)
    parser.add_argument("--duration", type=float, default=30)
    args = parser.parse_args()
    if args.output.suffix.lower() not in (".usd", ".usda", ".usdc"):
        parser.error("Output must end in .usd, .usda, or .usdc")
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
    UsdGeom.SetStageMetersPerUnit(stage, 1)
    try:
        build_scene(stage, args.orbit_scale, args.planet_scale, args.days_per_second, args.duration)
    except ValueError as error:
        parser.error(str(error))
    if not stage.GetRootLayer().Export(str(args.output)):
        raise RuntimeError(f"Could not export {args.output}")
    print(f"Created {args.output}: 8 planets, Saturn rings, animated orbits, lights, overview camera")


if __name__ == "__main__":
    main()
