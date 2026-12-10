"""Local Stable Diffusion refinement. No hosted inference and no API keys."""
import importlib.util
import os

MODEL_ID = os.environ.get("SPRITE_MODEL", "stable-diffusion-v1-5/stable-diffusion-v1-5")
pipeline = None


def hardware():
    try:
        import torch
        cuda = torch.cuda.is_available()
        return {"cuda": cuda, "name": torch.cuda.get_device_name(0) if cuda else "CUDA indisponível",
                "vram_gb": round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 1) if cuda else 0,
                "torch": torch.__version__, "diffusers": importlib.util.find_spec("diffusers") is not None,
                "model": MODEL_ID, "loaded": pipeline is not None}
    except ImportError:
        return {"cuda": False, "name": "PyTorch não instalado", "vram_gb": 0, "loaded": False, "model": MODEL_ID}


def load_pipeline():
    global pipeline
    if pipeline is not None:
        return pipeline
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA indisponível. Execute instalar.ps1 para instalar o PyTorch com suporte à NVIDIA.")
    from diffusers import StableDiffusionImg2ImgPipeline
    kwargs = {"torch_dtype": torch.float16, "use_safetensors": True}
    # Prefer fp16 weights on the default model to reduce download and memory use.
    if MODEL_ID == "stable-diffusion-v1-5/stable-diffusion-v1-5":
        kwargs["variant"] = "fp16"
    pipe = StableDiffusionImg2ImgPipeline.from_pretrained(MODEL_ID, **kwargs)
    pipe.enable_model_cpu_offload()
    pipe.enable_attention_slicing()
    pipe.enable_vae_slicing()
    pipe.set_progress_bar_config(disable=True)
    pipeline = pipe
    return pipe


def refine(frame, prompt, seed, strength, steps, colors, cancelled=lambda: False, fidelity=0.85):
    import torch
    from PIL import Image
    pipe = load_pipeline()
    # Pixel art is upscaled for diffusion, then projected back to the source grid.
    rgb = Image.new("RGB", frame.size, (224, 224, 224))
    rgb.paste(frame, mask=frame.getchannel("A"))
    guide = rgb.resize((512, 512), Image.Resampling.NEAREST)
    def callback(pipeline, step, timestep, callback_kwargs):
        if cancelled():
            raise InterruptedError("Geração cancelada.")
        return callback_kwargs
    with torch.inference_mode():
        output = pipe(prompt=f"pixel art game sprite, {prompt}, consistent design, clean silhouette, limited palette, flat solid background",
                      negative_prompt="blurry, text, watermark, extra limbs, duplicate character, photo, gradient",
                      image=guide, strength=strength, num_inference_steps=steps,
                      guidance_scale=6.0, generator=torch.Generator(device="cpu").manual_seed(seed),
                      callback_on_step_end=callback)
    if output.nsfw_content_detected and any(output.nsfw_content_detected):
        raise RuntimeError("O filtro do modelo bloqueou um quadro. Ajuste a referência ou a descrição.")
    generated = output.images[0].resize(frame.size, Image.Resampling.NEAREST).convert("RGB")
    # Anchor the refinement to both reference pixels and reference colors. A shared
    # source palette avoids inventing unrelated colors separately for each frame.
    original = frame.convert("RGB")
    result = Image.blend(generated, original, fidelity)
    palette = original.quantize(colors=colors, method=Image.Quantize.MEDIANCUT)
    result = result.quantize(palette=palette, dither=Image.Dither.NONE).convert("RGBA")
    # Fixed alpha keeps the reference silhouette; this is refinement, not pose synthesis.
    result.putalpha(frame.getchannel("A"))
    return result
