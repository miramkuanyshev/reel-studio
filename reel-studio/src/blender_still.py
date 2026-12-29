import time
import bpy

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 16
scene.render.resolution_x = 270
scene.render.resolution_y = 480
scene.render.filepath = "/workspace/reel-studio/output/blender-cycles-still.png"
t0 = time.perf_counter()
bpy.ops.render.render(write_still=True)
print(f"CYCLES_STILL_SECONDS {time.perf_counter() - t0:.2f}")
