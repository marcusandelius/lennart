# Projekt Lennart - gör om sajtens husmodell (server/static/model/house.json + house.bin, version 9 från 29/11) till en GLB för filmen.
# Sajtens modell är den uppdaterade designen: brevlådan med kuvert, LENNART-bokstäverna, plockskivan med omrörare, skärmregeln m.m.
# Positionerna är 16-bitars heltal inom modellens mått (mm, Z uppåt, framsidan mot -Y), som i server/static/house3d.js. Filmen räknar i meter.
# Kör:  blender -b --factory-startup -P husmodell_glb.py -- <house.json> <house.bin> <ut.glb>
import bpy, sys, json, os
import numpy as np
a = sys.argv[sys.argv.index('--') + 1:]; MAN, BIN, UT = a[0], a[1], a[2]
man = json.load(open(MAN)); buf = open(BIN, 'rb').read()
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
mn, sp = np.array(man['min']), np.array(man['span'])
def lin(h):   # sRGB-hex till linjär färg
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]); return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)) + (1.0,)
for p in man['parts']:
    q = np.frombuffer(buf, '<i2', p['vertices'] * 3, p['offset']).reshape(-1, 3).astype(np.float64)
    pos = ((q + 32768) / 65535 * sp + mn) / 1000.0
    idx = np.frombuffer(buf, '<u2', p['indices'], p['indexOffset']).reshape(-1, 3)
    me = bpy.data.meshes.new(p['name']); me.from_pydata(pos.tolist(), [], idx.tolist()); me.validate(); me.update()
    m = bpy.data.materials.new(p['name']); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = lin(p['color']); b.inputs['Roughness'].default_value = 0.55
    me.materials.append(m); o = bpy.data.objects.new(p['name'], me); sc.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.shade_smooth_by_angle(angle=0.6); o.select_set(False)
bpy.ops.export_scene.gltf(filepath=UT, export_format='GLB', export_apply=True, export_yup=True)
print('GLB klar', UT, len(man['parts']), 'delar')
