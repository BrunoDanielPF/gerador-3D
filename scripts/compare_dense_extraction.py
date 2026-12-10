"""Render dense volumes under identical transforms, lighting and cameras."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree
from app.mesh import godot_transform
from app.texturing import SurfaceRenderer, pose_matrix

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('parent', type=Path)
parser.add_argument('candidate', type=Path)
parser.add_argument('--cameras', type=Path, help='Optional JSON list of two explicit comparison cameras.')
parser.add_argument('--output', type=Path, help='Separate comparison directory, preserving earlier reports.')
args = parser.parse_args()
output=args.output or args.candidate
output.mkdir(parents=True,exist_ok=True)
meshes = []
for folder in (args.parent, args.candidate):
    with np.load(folder / 'reconstruction.npz') as data:
        meshes.append(trimesh.Trimesh(data['vertices'], data['faces'], process=False))
# Use the control transform for both: do not fit away candidate changes.
transform = godot_transform(meshes[0], 2)
for mesh in meshes:
    mesh.apply_transform(transform)
candidate = json.loads((args.candidate / 'benchmark.json').read_text())
control_metadata = args.parent / 'metadata.json'
if not control_metadata.exists():
    control_metadata = args.parent / 'benchmark.json'
control_meta = json.loads(control_metadata.read_text(encoding='utf-8'))
control_meta = control_meta.get('geometry_engine', control_meta)
control_resolution = control_meta.get('shape_resolution', 256)
cameras = [dict(position=[3, 1.7, 3], target=[0, 1, 0], fov=40),
           dict(position=[-3, 1.7, -3], target=[0, 1, 0], fov=40)]
if args.cameras:
    cameras=json.loads(args.cameras.read_text(encoding='utf-8'))
    if not isinstance(cameras,list) or len(cameras)!=2:
        raise ValueError('Supply exactly two comparison cameras.')
report = {'control': str(args.parent), 'candidate': str(args.candidate),
          'profiles': [dict(engine=meta.get('engine'), resolution=meta.get('shape_resolution'), steps=meta.get('shape_steps')) for meta in (control_meta,candidate)],
          'triangles': [len(mesh.faces) for mesh in meshes],
          'common_transform': transform.tolist(), 'cameras': cameras,
          'caveat': 'Agreement with the control measures change, not accuracy against a true 3D mesh.'}
images = []
for index, mesh in enumerate(meshes):
    renderer = SurfaceRenderer(mesh, clay=True)
    try:
        images.append([renderer.render(pose_matrix(cam['position'], cam['target'], (0, 1, 0), cam['fov']), 768) for cam in cameras])
    finally:
        renderer.close()
report['silhouette_agreement'] = []
for angle in range(2):
    a, b = [images[i][angle][:, :, 3] > .5 for i in range(2)]
    report['silhouette_agreement'].append(float((a & b).sum() / max(1, (a | b).sum())))
distances = []
rng = np.random.default_rng(12345)
for source, target in ((meshes[0], meshes[1]), (meshes[1], meshes[0])):
    # Fixed area-weighted samples; nearest vertices are an approximation.
    points, _ = trimesh.sample.sample_surface(source, 30000, seed=rng)
    distances.extend(cKDTree(target.vertices).query(points)[0].tolist())
report['approx_symmetric_vertex_distance_m'] = dict(mean=float(np.mean(distances)), p95=float(np.percentile(distances, 95)))
canvas = Image.new('RGB', (1080, 1760), '#151923')
draw = ImageDraw.Draw(canvas)
font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 27)
small = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 21)
draw.text((22, 16), 'Extração densa · antes de reduzir ou pintar', font=font, fill='white')
for i, resolution in enumerate((control_resolution, candidate['resolution'])):
    meta = (control_meta, candidate)[i]
    engine = meta.get('engine','')
    variant = 'Turbo' if 'Turbo' in engine else ('Standard' if 'Standard' in engine else 'Controle')
    draw.text((24+i*540, 68), f'{variant} {resolution} · {len(meshes[i].faces):,} faces'.replace(',', '.'), font=small, fill='white')
for row, (angle, crop, label) in enumerate(((0, None, 'Frente 3/4'), (0, (150, 30, 620, 380), 'Detalhes superiores · mesmo recorte'), (1, None, 'Traseira 3/4'))):
    y = 118+row*530
    draw.text((24, y), label, font=small, fill='#c7d2e8')
    for col in range(2):
        image = Image.fromarray(np.uint8(np.clip(images[col][angle], 0, 1)*255), 'RGBA')
        image.save(output / f'clay-{col}-{angle}.png')
        if crop:
            image = image.crop(crop)
        image.thumbnail((510, 475))
        tile = Image.new('RGB', (510, 475), '#eee9df')
        tile.paste(image, ((510-image.width)//2, (475-image.height)//2), image.getchannel('A'))
        canvas.paste(tile, (15+col*540, y+36))
draw.text((24, 1722), 'Mesma câmera e luz. Mais faces não garantem mais fidelidade.', font=small, fill='white')
canvas.save(output / 'comparison-mobile.jpg', quality=94)
(output / 'comparison.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
