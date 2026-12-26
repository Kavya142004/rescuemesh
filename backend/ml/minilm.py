"""The transformer MiniLM (Apache 2.0) as a Keras model with the ready weights of its authors.

It has 6 layers and was trained on a billion pairs of sentences, so it knows English before it sees our messages.
File: https://chroma-onnx-models.s3.amazonaws.com/all-MiniLM-L6-v2/onnx.tar.gz (model.onnx)
"""

import keras
import keras_hub
import numpy as np
import onnx
from onnx import numpy_helper


def build_minilm(file: str) -> keras.Model:
    model = keras_hub.models.BertBackbone(
        30522, 6, 12, 384, 1536, dropout=0.1, max_sequence_length=512
    )
    stored = {item.name: numpy_helper.to_array(item) for item in onnx.load(file).graph.initializer}
    # The six big tables of each layer have no names in the file, but they are always in the same order
    tables = [
        stored[name]
        for name in sorted((n for n in stored if n.startswith("onnx::")), key=lambda n: int(n[13:]))
    ]
    weights = {
        "token_embedding/embeddings": stored["embeddings.word_embeddings.weight"],
        "position_embedding/embeddings": stored["embeddings.position_embeddings.weight"],
        "segment_embedding/embeddings": stored["embeddings.token_type_embeddings.weight"],
        "embeddings_layer_norm/gamma": stored["embeddings.LayerNorm.weight"],
        "embeddings_layer_norm/beta": stored["embeddings.LayerNorm.bias"],
    }
    for i in range(6):
        ours, theirs = f"transformer_layer_{i}/", f"encoder.layer.{i}."
        query, key, value, output, wide, narrow = tables[6 * i : 6 * i + 6]
        for name, table in (("query", query), ("key", key), ("value", value)):
            weights[f"{ours}self_attention_layer/{name}/kernel"] = table
            weights[f"{ours}self_attention_layer/{name}/bias"] = stored[
                f"{theirs}attention.self.{name}.bias"
            ]
        weights |= {
            f"{ours}self_attention_layer/attention_output/kernel": output,
            f"{ours}self_attention_layer/attention_output/bias": stored[
                f"{theirs}attention.output.dense.bias"
            ],
            f"{ours}self_attention_layer_norm/gamma": stored[
                f"{theirs}attention.output.LayerNorm.weight"
            ],
            f"{ours}self_attention_layer_norm/beta": stored[
                f"{theirs}attention.output.LayerNorm.bias"
            ],
            f"{ours}feedforward_intermediate_dense/kernel": wide,
            f"{ours}feedforward_intermediate_dense/bias": stored[
                f"{theirs}intermediate.dense.bias"
            ],
            f"{ours}feedforward_output_dense/kernel": narrow,
            f"{ours}feedforward_output_dense/bias": stored[f"{theirs}output.dense.bias"],
            f"{ours}feedforward_layer_norm/gamma": stored[f"{theirs}output.LayerNorm.weight"],
            f"{ours}feedforward_layer_norm/beta": stored[f"{theirs}output.LayerNorm.bias"],
        }
    for weight in model.weights:
        if not weight.path.startswith("pooled_dense"):  # this layer is not used
            weight.assign(np.reshape(weights[weight.path], weight.shape))
    return model
