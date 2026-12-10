"""Controlled dense extraction benchmark, before paint or polygon reduction."""
import argparse
import hashlib
import json
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('parent', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--resolution', type=int, choices=(256, 384, 512), default=384)
    parser.add_argument('--variant', choices=('turbo','standard'), default='turbo')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if (args.output / 'benchmark.json').exists():
        raise FileExistsError('Use uma pasta nova para preservar o experimento anterior.')
    from PIL import Image
    import numpy as np
    import torch
    import trimesh
    from app.geometry import generate_hunyuan, clean_fragments, HUNYUAN_MV_REVISION
    from huggingface_hub import try_to_load_from_cache

    steps = 30 if args.variant == 'standard' else 8
    record = dict(status='running', parent=str(args.parent.resolve()),
                  resolution=args.resolution, steps=steps, seed=12345,
                  variant=args.variant,
                  variables_changed=['octree_resolution'] if args.variant=='turbo' else ['weights_variant','inference_steps','octree_resolution'], textured=False,
                  polygon_reduction=False, reconstruction_coordinate_system='Z-up',
                  glb_coordinate_system='Y-up')
    subfolder = 'hunyuan3d-dit-v2-mv' + ('-turbo' if args.variant=='turbo' else '')
    cached = try_to_load_from_cache('tencent/Hunyuan3D-2mv', subfolder+'/model.fp16.safetensors', revision=HUNYUAN_MV_REVISION)
    record['checkpoint_cached_before_run'] = isinstance(cached, str)
    images = {}
    record['reference_sha256'] = {}
    for role in ('front', 'left', 'back', 'right'):
        source = args.parent / 'references' / f'{role}.png'
        record['reference_sha256'][role] = hashlib.sha256(source.read_bytes()).hexdigest()
        images[role] = Image.open(source).convert('RGBA')
    started = time.monotonic()
    torch.cuda.reset_peak_memory_stats()
    def save():
        (args.output / 'benchmark.json').write_text(json.dumps(record, indent=2), encoding='utf-8')
    save()
    try:
        mesh, stats = generate_hunyuan(images, args.resolution, steps, multiview=True, multiview_variant=args.variant,
                                      notify=lambda message: print(message, flush=True))
        record.update(stats)
        record['raw_triangles'] = len(mesh.faces)
        mesh.export(args.output / 'raw.glb')
        mesh = clean_fragments(mesh)
        source = mesh.copy()
        source.apply_transform(trimesh.transformations.rotation_matrix(np.pi/2, [1, 0, 0]))
        np.savez_compressed(args.output / 'reconstruction.npz', vertices=source.vertices, faces=source.faces)
        mesh.export(args.output / 'dense.glb')
        record.update(status='completed', triangles=len(mesh.faces), vertices=len(mesh.vertices),
                      watertight=bool(mesh.is_watertight), winding_consistent=bool(mesh.is_winding_consistent))
    except BaseException as error:
        record.update(status='interrupted' if isinstance(error, KeyboardInterrupt) else 'failed', error=str(error), traceback=traceback.format_exc())
        raise
    finally:
        record.update(seconds=round(time.monotonic()-started, 1),
                      peak_vram_mb=round(torch.cuda.max_memory_allocated()/1024**2),
                      gpu=torch.cuda.get_device_name(0))
        save()
        print(json.dumps(record, indent=2), flush=True)


if __name__ == '__main__':
    from app.generation_lock import run_exclusive
    run_exclusive(main)
