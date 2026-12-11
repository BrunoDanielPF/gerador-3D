"""Prepare a local derivative of pinned official weights for the vendored loader."""
import argparse,json,os,time
from pathlib import Path


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    if not (args.source/'hunyuan3d-paint-v2-0-turbo/unet/diffusion_pytorch_model.bin').is_file():
        raise ValueError('Fetch the official binary UNet checkpoint before preparing the local weights.')
    args.output.mkdir(parents=True,exist_ok=False);start=time.monotonic()
    # Hardlinks avoid another full copy; these files must remain read-only inputs.
    for sub in ('hunyuan3d-delight-v2-0','hunyuan3d-paint-v2-0-turbo'):
        for source in (args.source/sub).rglob('*'):
            if not source.is_file() or source.suffix=='.py':continue
            target=args.output/source.relative_to(args.source);target.parent.mkdir(parents=True,exist_ok=True)
            os.link(source.resolve(),target)
    # Vendored UNet loader explicitly requires torch.load(weights_only=True).
    folder=args.output/'hunyuan3d-paint-v2-0-turbo/unet'
    target=folder/'diffusion_pytorch_model.bin'
    # The available safetensors checkpoint includes additional IP-adapter keys
    # that the vendored architecture cannot load strictly. Never drop them.
    if not target.exists():
        raise ValueError('Official binary UNet checkpoint required; the safetensors variant is incompatible with this vendored architecture. Fetch the pinned diffusion_pytorch_model.bin.')
    (args.output/'preparation.json').write_text(json.dumps(dict(source=str(args.source),unet_conversion=False,strict_load_still_required=True,seconds=time.monotonic()-start),indent=2))
    print('LOCAL_WEIGHTS_PREPARED',args.output,flush=True)


if __name__=='__main__':main()
