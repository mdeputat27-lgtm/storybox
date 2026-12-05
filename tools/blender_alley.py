"""Procedural rainy night alley in Blender (Cycles, CPU): model, base colour, brick texture, wet shading,
street lamp + blue window light, volumetric fog, rain, glow. Renders a vertical camera push-in to PNG frames.
Run: blender -b -P tools/blender_alley.py -- OUTDIR [frames]"""
import math, sys
import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]
FRAMES = int(argv[1]) if len(argv) > 1 else 144

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def mat(name, setup):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]; setup(nt, bsdf); return m


def brick(nt, b):
    n = nt.nodes; l = nt.links
    tc = n.new("ShaderNodeTexCoord"); br = n.new("ShaderNodeTexBrick")
    br.inputs["Color1"].default_value = (0.22, 0.07, 0.04, 1); br.inputs["Color2"].default_value = (0.13, 0.05, 0.03, 1)
    br.inputs["Mortar"].default_value = (0.08, 0.08, 0.08, 1); br.inputs["Scale"].default_value = 6
    br.inputs["Mortar Size"].default_value = 0.015
    noise = n.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 3
    mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.inputs["Factor"].default_value = 0.35
    l.new(tc.outputs["Object"], br.inputs["Vector"]); l.new(tc.outputs["Object"], noise.inputs["Vector"])
    l.new(br.outputs["Color"], mix.inputs[6]); l.new(noise.outputs["Color"], mix.inputs[7])
    l.new(mix.outputs[2], b.inputs["Base Color"])
    bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.6
    l.new(br.outputs["Fac"], bump.inputs["Height"]); l.new(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.75


def wet_ground(nt, b):
    n = nt.nodes; l = nt.links
    tc = n.new("ShaderNodeTexCoord"); noise = n.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 1.2
    ramp = n.new("ShaderNodeValToRGB"); ramp.color_ramp.elements[0].position = 0.45; ramp.color_ramp.elements[1].position = 0.55
    l.new(tc.outputs["Object"], noise.inputs["Vector"]); l.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"], b.inputs["Roughness"])          # puddles = low roughness, mirror-like
    b.inputs["Base Color"].default_value = (0.03, 0.03, 0.035, 1)


def emit(color, strength):
    def f(nt, b):
        b.inputs["Emission Color"].default_value = (*color, 1); b.inputs["Emission Strength"].default_value = strength
        b.inputs["Base Color"].default_value = (0, 0, 0, 1)
    return f


def box(name, loc, size, m):
    bpy.ops.mesh.primitive_cube_add(location=loc); o = bpy.context.object; o.name = name
    o.scale = size; o.data.materials.append(m); return o


M_brick = mat("brick", brick); M_ground = mat("ground", wet_ground)
M_warm = mat("warm_window", emit((1.0, 0.62, 0.3), 6)); M_blue = mat("blue_window", emit((0.25, 0.4, 1.0), 4))
M_dark = mat("dark", lambda nt, b: b.inputs["Base Color"].__setattr__("default_value", (0.02, 0.02, 0.02, 1)))
M_lamp = mat("lamp_bulb", emit((1.0, 0.75, 0.45), 40))

# 1 model: alley walls, back building, ground, windows, bins, boxes
box("ground", (0, 10, -0.05), (2.2, 22, 0.05), M_ground)
box("wall_L", (-2.3, 10, 5), (0.3, 22, 5), M_brick); box("wall_R", (2.3, 10, 5), (0.3, 22, 5), M_brick)
box("back", (0, 26, 6), (2.4, 0.3, 6), M_brick)
for i, (x, y, z, m) in enumerate([(-1.99, 6, 3.2, M_warm), (1.99, 9, 4.5, M_blue), (-1.99, 14, 2.6, M_dark),
                                   (0.5, 25.69, 4.0, M_warm), (-0.8, 25.69, 7.0, M_dark), (0.9, 25.69, 7.0, M_warm)]):
    sx = 0.02 if abs(x) > 1.5 else 0.45
    sy = 0.45 if abs(x) > 1.5 else 0.02
    box(f"win{i}", (x, y, z), (sx, sy, 0.6), m)
for i, (x, y) in enumerate([(-1.5, 5), (-1.6, 5.9), (1.5, 11), (1.4, 12.2)]):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.35, depth=0.9, location=(x, y, 0.45))
    bpy.context.object.data.materials.append(M_dark)
box("crate", (1.6, 7.5, 0.35), (0.4, 0.5, 0.35), M_dark)

# 5 lighting: street lamp (warm), moonlight (cold), blue window spill
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.12, location=(-1.6, 8, 3.6)); bpy.context.object.data.materials.append(M_lamp)
bpy.ops.object.light_add(type="SPOT", location=(-1.6, 8, 3.55)); L = bpy.context.object
L.data.energy = 900; L.data.color = (1.0, 0.7, 0.42); L.data.spot_size = math.radians(80); L.data.shadow_soft_size = 0.1
bpy.ops.object.light_add(type="AREA", location=(1.8, 9, 4.5), rotation=(0, math.radians(-90), 0))
bpy.context.object.data.energy = 120; bpy.context.object.data.color = (0.3, 0.45, 1.0)
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(35), 0, math.radians(20)))
bpy.context.object.data.energy = 0.25; bpy.context.object.data.color = (0.55, 0.65, 1.0)

# 6 fog: volume box filling the alley
fog = box("fog", (0, 12, 4), (2.0, 16, 4.5), bpy.data.materials.new("fog"))
fm = fog.data.materials[0]; fm.use_nodes = True; nt = fm.node_tree
nt.nodes.remove(nt.nodes["Principled BSDF"]); vol = nt.nodes.new("ShaderNodeVolumePrincipled")
vol.inputs["Density"].default_value = 0.035
nt.links.new(vol.outputs[0], nt.nodes["Material Output"].inputs["Volume"])

# 7 rain: particles instancing thin stretched streaks
bpy.ops.mesh.primitive_cylinder_add(radius=0.004, depth=0.35, location=(0, 0, -50)); drop = bpy.context.object
drop.data.materials.append(mat("rain", emit((0.75, 0.8, 0.9), 1.5)))
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 10, 9)); em = bpy.context.object; em.scale = (2.1, 14, 1)
ps = em.modifiers.new("rain", "PARTICLE_SYSTEM").particle_system.settings
ps.count = 9000; ps.frame_start = -60; ps.frame_end = FRAMES; ps.lifetime = 60
ps.normal_factor = 0; ps.object_align_factor[2] = -9; ps.render_type = "OBJECT"; ps.instance_object = drop
ps.particle_size = 1; em.hide_render = False; ps.use_render_emitter = False

# camera push-in down the alley, vertical frame
bpy.ops.object.camera_add(location=(0.2, -1.0, 1.55), rotation=(math.radians(88), 0, 0)); cam = bpy.context.object
cam.data.lens = 20; sc.camera = cam
cam.keyframe_insert("location", frame=1); cam.location = (-0.1, 5.5, 1.75); cam.keyframe_insert("location", frame=FRAMES)
bpy.data.worlds.new("w"); sc.world = bpy.data.worlds["w"]; sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.01, 0.012, 0.02, 1)

# render: Cycles CPU, denoise; 8 post: glare (glow) in compositor
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 24; sc.cycles.use_denoising = True
sc.cycles.volume_step_rate = 4; sc.cycles.max_bounces = 4
sc.render.resolution_x, sc.render.resolution_y = 720, 1280; sc.render.fps = 24
sc.frame_start, sc.frame_end = 1, FRAMES
sc.view_settings.look = "AgX - Medium High Contrast" if "AgX - Medium High Contrast" in [i.identifier for i in sc.view_settings.bl_rna.properties["look"].enum_items] else sc.view_settings.look
sc.use_nodes = True; ct = sc.node_tree
rl = ct.nodes.new("CompositorNodeRLayers"); gl = ct.nodes.new("CompositorNodeGlare"); gl.glare_type = "FOG_GLOW"
gl.threshold = 0.6; gl.size = 8; comp = ct.nodes.get("Composite") or ct.nodes.new("CompositorNodeComposite")
ct.links.new(rl.outputs["Image"], gl.inputs["Image"]); ct.links.new(gl.outputs["Image"], comp.inputs["Image"])
sc.render.filepath = OUT.rstrip("/") + "/f_"; sc.render.image_settings.file_format = "PNG"
bpy.ops.render.render(animation=True)
