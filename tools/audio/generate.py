"""Recreate the selected 48 kHz mono MOSS takes from local model files.

Use the model and MOSS-TTS revisions in takes.json. Generation is an
optional authoring step. Running or compiling the game needs neither.
"""
import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
os.environ.setdefault("TORCH_FORCE_WEIGHTS_ONLY_LOAD", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def generate(model, output, recipe, names):
    import numpy as np
    import soundfile as sf
    import torch
    from moss_soundeffect_v2 import MossSoundEffectPipeline

    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("This recipe uses CUDA with bfloat16 support")
    if not (model / "model_index.json").is_file():
        raise FileNotFoundError(f"Expected a local model snapshot at {model}")
    output.mkdir(parents=True, exist_ok=True)
    for name in names:
        if (output / (name + ".wav")).exists():
            raise FileExistsError(f"Use a fresh folder for {name}")

    torch.set_num_threads(4)
    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True
    pipe = MossSoundEffectPipeline.from_pretrained(
        str(model), torch_dtype=torch.bfloat16, device="cuda")
    pipe.engine.eval()
    # Preserve the complex positional buffers when using BF16 weights.
    for param in pipe.transformer.parameters():
        if param.is_floating_point():
            param.data = param.data.to(dtype=torch.bfloat16)
    torch.cuda.empty_cache()
    if pipe.sample_rate != recipe["sample_rate"]:
        raise ValueError(f"Unexpected pipeline sample rate {pipe.sample_rate}")

    for name in names:
        take = recipe["sources"][name]
        print(f'Generating {name} ({take["seconds"]} s)', flush=True)
        with torch.inference_mode():
            wave = pipe(
                prompt=take["prompt"], seconds=take["seconds"], seed=take["seed"],
                cfg_scale=take["cfg"], num_inference_steps=recipe["steps"],
                sigma_shift=recipe["sigma_shift"], max_inference_seconds=30,
                progress_bar_cmd=lambda steps: steps)
            audio = wave[0, 0].detach().float().cpu().numpy()
        if len(audio) != take["seconds"] * pipe.sample_rate or not np.isfinite(audio).all():
            raise ValueError(f"Check output length and levels for {name}")
        sf.write(output / (name + ".wav"), audio, pipe.sample_rate, subtype="FLOAT")


if __name__ == "__main__":
    config = json.loads(Path(__file__).with_name("takes.json").read_text(encoding="utf-8"))["moss"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--only", nargs="+", choices=config["sources"])
    args = parser.parse_args()
    generate(args.model, args.output, config, args.only or config["sources"])
