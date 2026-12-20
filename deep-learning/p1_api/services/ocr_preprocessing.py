import math
import numpy as np
import pix2tex.cli as pix2tex_cli

from PIL import Image
from pix2tex.dataset.transforms import test_transform


def predict_training_preprocessing(model, image):

    image = image.convert("RGB").copy()

    # Same dimensions as prepare_pix2tex.py
    image.thumbnail(
        (672, 192),
        Image.Resampling.LANCZOS
    )

    width, height = image.size

    padded_width = math.ceil(width / 32) * 32
    padded_height = math.ceil(height / 32) * 32

    canvas = Image.new(
        "RGB",
        (padded_width, padded_height),
        "white"
    )

    canvas.paste(
        image,
        (
            (padded_width - width) // 2,
            (padded_height - height) // 2
        )
    )

    # Same normalization as the training notebook
    tensor = test_transform(
        image=np.array(canvas)
    )["image"][:1].float().unsqueeze(0)

    tensor = tensor.to(model.args.device)

    tokens = model.model.generate(
        tensor,
        temperature=model.args.get("temperature", 0.25)
    )

    return pix2tex_cli.post_process(
        pix2tex_cli.token2str(tokens, model.tokenizer)[0]
    )
