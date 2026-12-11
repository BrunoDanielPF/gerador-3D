"""Check the native paint renderer without downloading or loading model weights."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import time

ROOT=Path(__file__).resolve().parent.parent


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    start=time.monotonic()
    report=dict(stage='dependency_preflight',neural_inference_executed=False,
                quality_measured=False,paint_vram_measured=False,
                baseline_replaced=False,vendor='vendor/Hunyuan3D-2',
                cuda_compiler_on_path=shutil.which('nvcc') is not None,
                msvc_on_path=shutil.which('cl') is not None)
    try:
        sys.path.insert(0,str(ROOT/report['vendor']))
        from hy3dgen.texgen import Hunyuan3DPaintPipeline
        report['pipeline_imported']=Hunyuan3DPaintPipeline is not None
        from hy3dgen.texgen.differentiable_renderer.mesh_render import MeshRender
        # CPU here avoids allocating CUDA before checking the native extension.
        # This is not a proposal to run neural painting on the CPU.
        MeshRender(default_resolution=512,texture_size=512,device='cpu')
        report['renderer_constructed']=True
        report['status']='dependencies_ready_weights_and_inference_unvalidated'
    except (ImportError,RuntimeError,OSError) as error:
        report.update(status='blocked_dependency',renderer_constructed=False,
                      error_type=type(error).__name__,error=str(error))
    report['elapsed_seconds']=round(time.monotonic()-start,2)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
