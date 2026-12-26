"""Trains the network that reads emergency messages: which help do the people need?

    python -m ml.train_triage <folder with disaster_messages.csv and disaster_categories.csv> <model.onnx of MiniLM>

Data: "Multilingual Disaster Response Messages" (Figure Eight / Appen), 26,000 real messages, for example from
the earthquake in Haiti in 2010, labelled by people.
The network is the transformer MiniLM (see minilm.py). All its layers are trained a little further with our messages.
"""

import json
import sys
from pathlib import Path

import keras
import numpy as np
import onnxruntime
import pandas as pd
from onnxruntime.quantization import QuantType, quantize_dynamic
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, precision_recall_fscore_support, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.multiclass import OneVsRestClassifier

from app.ml.pieces import LENGTH, split_words, to_numbers
from app.ml.words import ask_words, find_terms
from ml.minilm import build_minilm

OUT = Path(__file__).parent.parent / "app/ml/artifacts"
NEEDS = {
    "rescue": ["search_and_rescue", "missing_people", "child_alone"],
    "medical": ["medical_help", "medical_products", "hospitals"],
    "water": ["water"],
    "food": ["food"],
    "shelter": ["shelter"],
    "infrastructure": ["electricity", "transport", "buildings"],
}


OUTPUTS = [*NEEDS, "life"]  # the last one is "a life is in danger": rescue or medical help
EPOCHS, BATCH = 3, 32
LIFE_FOUND = 0.75  # a missed message is worse than a false alarm


def read_data(folder: Path) -> tuple[pd.DataFrame, np.ndarray]:
    """The first columns are our outputs, then come the 35 original labels as extra exercises."""
    messages = pd.read_csv(folder / "disaster_messages.csv").drop_duplicates("id")
    labels = pd.read_csv(folder / "disaster_categories.csv").drop_duplicates("id")
    data = messages.merge(labels, on="id").drop_duplicates("message")
    for need, names in NEEDS.items():
        data[need] = data.categories.str.contains("|".join(f"(?:^|;){name}-1" for name in names))
    data["life"] = data.rescue | data.medical
    extra = data.categories.str.findall(r"(\d)(?:;|$)").tolist()
    return data, np.hstack([data[OUTPUTS], np.array(extra) == "1"]).astype(np.float32)


def build(file: str, outputs: int) -> tuple[keras.Model, keras.Model]:
    """The transformer reads the whole message, then the mean of all words decides."""
    numbers = keras.Input((LENGTH,), dtype="int32", name="numbers")
    mask = keras.ops.cast(numbers > 0, "int32")
    inputs = {
        "token_ids": numbers,
        "segment_ids": keras.ops.zeros_like(numbers),
        "padding_mask": mask,
    }
    words = build_minilm(file)(inputs)["sequence_output"]
    weight = keras.ops.cast(mask, "float32")[..., None]
    x = keras.ops.sum(words * weight, axis=1) / keras.ops.sum(weight, axis=1)
    x = keras.layers.Dropout(0.2)(x)
    everything = keras.layers.Dense(outputs, activation="sigmoid")(x)
    return keras.Model(numbers, everything), keras.Model(numbers, everything[:, : len(OUTPUTS)])


def best_limits(truth: np.ndarray, chances: np.ndarray) -> np.ndarray:
    """The limits, found with the validation messages: the best F1 value for each need, and for "life" the
    limit that finds enough of the messages."""
    choices = np.arange(0.15, 0.75, 0.025)
    scores = [
        precision_recall_fscore_support(truth, chances >= c, average=None, zero_division=0)[2]
        for c in choices
    ]
    limits = choices[np.argmax(scores, axis=0)]
    limits[-1] = np.quantile(chances[truth[:, -1] == 1, -1], 1 - LIFE_FOUND)
    return limits


def measure(truth: np.ndarray, chances: np.ndarray, limits: np.ndarray) -> dict:
    precision, recall, f1, count = precision_recall_fscore_support(
        truth, chances >= limits, average=None, zero_division=0
    )
    needs = {
        need: {
            "messages": int(count[i]),
            "found": round(float(recall[i]), 4),
            "right": round(float(precision[i]), 4),
            "f1": round(float(f1[i]), 4),
        }
        for i, need in enumerate(OUTPUTS)
    }
    return {
        "messages": len(truth),
        "macro_f1": round(float(f1[:-1].mean()), 4),
        "auc": round(float(roc_auc_score(truth, chances)), 4),
        "average_precision": round(float(average_precision_score(truth, chances)), 4),
        "needs": needs,
    }


def export(model: keras.Model) -> onnxruntime.InferenceSession:
    """Keras to ONNX, then 8 instead of 32 bits for each weight: 23 MB instead of 90 MB."""
    model.predict(np.zeros((1, LENGTH), np.int32), verbose=0)
    model.export("/tmp/triage.onnx", format="onnx", verbose=False)
    file = str(OUT / "triage.onnx")
    quantize_dynamic("/tmp/triage.onnx", file, weight_type=QuantType.QInt8)
    return onnxruntime.InferenceSession(file, providers=["CPUExecutionProvider"])


def main():
    keras.utils.set_random_seed(1)
    data, labels = read_data(Path(sys.argv[1]))
    y = labels[:, : len(OUTPUTS)]
    # The same words in another order or with other signs belong to one group, a group is only in one part
    groups = data.message.map(lambda text: " ".join(sorted(set(split_words(text)))))
    rest, test = next(
        GroupShuffleSplit(1, test_size=0.2, random_state=1).split(data, groups=groups)
    )
    train, check = next(
        GroupShuffleSplit(1, test_size=0.12, random_state=2).split(rest, groups=groups.iloc[rest])
    )
    train, check = rest[train], rest[check]

    x = np.stack([to_numbers(split_words(text)) for text in data.message]).astype(np.int32)
    learner, model = build(sys.argv[2], labels.shape[1])
    steps = EPOCHS * len(train) // BATCH
    speed = keras.optimizers.schedules.CosineDecay(
        0.0, steps, warmup_target=5e-5, warmup_steps=steps // 10
    )
    learner.compile(keras.optimizers.AdamW(speed, weight_decay=0.01), "binary_crossentropy")
    best = keras.callbacks.ModelCheckpoint(
        "/tmp/triage.weights.h5", save_best_only=True, save_weights_only=True
    )
    learner.fit(
        x[train],
        labels[train],
        BATCH,
        EPOCHS,
        verbose=2,
        callbacks=[best],
        validation_data=(x[check], labels[check]),
    )
    learner.load_weights("/tmp/triage.weights.h5")
    network = export(model)

    # The second model only counts words. It uses the same split_words as the application.
    messages = [split_words(text) for text in data.message]
    words = [messages[i] for i in train]
    tfidf = TfidfVectorizer(analyzer=find_terms, sublinear_tf=True, min_df=3).fit(words)
    simple = OneVsRestClassifier(LogisticRegression(C=5, max_iter=1000))
    simple.fit(tfidf.transform(words), y[train])
    np.savez_compressed(
        OUT / "words.npz",
        terms=tfidf.get_feature_names_out().astype(str),
        idf=tfidf.idf_.astype(np.float32),
        weights=np.vstack([part.coef_[0] for part in simple.estimators_]).astype(np.float32),
        bias=np.array([part.intercept_[0] for part in simple.estimators_], np.float32),
    )

    # All results are measured with the saved files, because the application uses them
    def ask_network(rows: np.ndarray) -> np.ndarray:
        parts = np.array_split(x[rows], 60)
        return np.concatenate([network.run(None, {"numbers": part})[0] for part in parts])

    ways = {}
    for name, ask in (
        ("transformer", ask_network),
        ("words", lambda rows: ask_words([messages[i] for i in rows])),
    ):
        ways[name] = ask(check), ask(test)
    ways["both"] = tuple((a + b) / 2 for a, b in zip(*list(ways.values()), strict=True))

    direct = (data.genre.iloc[test] == "direct").to_numpy()
    limits = {name: best_limits(y[check], chances) for name, (chances, _) in ways.items()}
    chances = ways["both"][1]
    result = {
        "training": len(train),
        "weights": model.count_params(),
        "terms": len(tfidf.vocabulary_),
        "limits": dict(zip(OUTPUTS, [round(float(v), 3) for v in limits["both"]], strict=True)),
        "test": measure(y[test], chances, limits["both"]),
        "test_direct": measure(y[test][direct], chances[direct], limits["both"]),
        "transformer": measure(y[test], ways["transformer"][1], limits["transformer"]),
        "simple": measure(y[test], ways["words"][1], limits["words"]),
    }
    (OUT / "model_card.json").write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


main()
