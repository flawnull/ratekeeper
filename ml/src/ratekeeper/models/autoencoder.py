"""The anomaly-detection autoencoder: build, train, score (arXiv:2601.08910, section 3.1).

The paper specifies a fully connected autoencoder "with a single encoding
and decoding layer", 25 inputs, a d = 2 latent space, and the mean squared
reconstruction error as the anomaly score. The rest was checked against the
authors' code (SampleProcessing/ae/models.py build_autoencoder_data and
experiment_testae.py): ReLU on both layers, MSE loss, the Adamax optimizer
at its default learning rate, batch size 32, an 80/20 train/validation split,
and early stopping on validation loss with patience 3, restoring the best
weights, for at most 100 epochs.

Keras 3 runs on the JAX backend, which is deterministic on CPU: the same
seed and inputs give the same weights.
"""

import os

os.environ.setdefault("KERAS_BACKEND", "jax")

from dataclasses import asdict, dataclass
from typing import Any, Final, Literal

import keras
import numpy as np
import numpy.typing as npt

from ratekeeper.models.features import N_FEATURES

SCORE_BATCH_SIZE: Final = 4096


@dataclass(frozen=True, slots=True)
class TrainConfig:
    """Everything that determines the trained weights, given the inputs."""

    latent_dim: int = 2
    validation_fraction: float = 0.2
    batch_size: int = 32
    max_epochs: int = 100
    patience_epochs: int = 3
    learning_rate: float = 0.001
    seed: int = 20260128
    # Adamax is what experiment_testae.py uses; Adam at 0.002 is what its
    # experiment_testae_v2.py used (analysis/ad_recipe_scan.py compares them).
    optimizer: Literal["adamax", "adam"] = "adamax"

    def to_json(self) -> dict[str, Any]:
        """Return the configuration as a JSON object, for provenance."""
        return {**asdict(self), "loss": "mse", "activation": "relu"}


@dataclass(frozen=True, slots=True)
class TrainResult:
    """A trained model and how training went."""

    model: keras.Model
    epochs_run: int
    best_epoch: int
    train_loss: list[float]
    validation_loss: list[float]
    validation_rows: npt.NDArray[np.int64]


def build_autoencoder(latent_dim: int, n_features: int = N_FEATURES) -> keras.Model:
    """Dense(latent, ReLU) then Dense(n_features, ReLU)."""
    inputs = keras.Input(shape=(n_features,), name="features")
    latent = keras.layers.Dense(latent_dim, activation="relu", name="encoder")(inputs)
    outputs = keras.layers.Dense(n_features, activation="relu", name="decoder")(latent)
    return keras.Model(inputs, outputs, name=f"ae_d{latent_dim}")


def split_rows(
    n_events: int, validation_fraction: float, seed: int
) -> tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]:
    """Seeded random train and validation rows, each sorted."""
    order = np.random.default_rng(seed).permutation(n_events)
    n_val = round(n_events * validation_fraction)
    return np.sort(order[n_val:]), np.sort(order[:n_val])


def train(inputs: npt.NDArray[np.float32], config: TrainConfig) -> TrainResult:
    """Train on background events; the validation rows also serve as the test set."""
    keras.utils.set_random_seed(config.seed)
    train_rows, val_rows = split_rows(inputs.shape[0], config.validation_fraction, config.seed)
    model = build_autoencoder(config.latent_dim, inputs.shape[1])
    optimizer = (
        keras.optimizers.Adam(config.learning_rate)
        if config.optimizer == "adam"
        else keras.optimizers.Adamax(config.learning_rate)
    )
    model.compile(optimizer=optimizer, loss="mse")
    stop = keras.callbacks.EarlyStopping(
        monitor="val_loss", patience=config.patience_epochs, restore_best_weights=True
    )
    history = model.fit(
        inputs[train_rows],
        inputs[train_rows],
        validation_data=(inputs[val_rows], inputs[val_rows]),
        batch_size=config.batch_size,
        epochs=config.max_epochs,
        callbacks=[stop],
        shuffle=True,
        verbose=0,
    )
    val_loss = [float(x) for x in history.history["val_loss"]]
    return TrainResult(
        model=model,
        epochs_run=len(val_loss),
        best_epoch=int(np.argmin(val_loss)) + 1,
        train_loss=[float(x) for x in history.history["loss"]],
        validation_loss=val_loss,
        validation_rows=val_rows,
    )


def anomaly_score(model: keras.Model, inputs: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    """Mean squared reconstruction error over the 25 features, per event."""
    reconstructed = np.asarray(model.predict(inputs, batch_size=SCORE_BATCH_SIZE, verbose=0))
    return np.asarray(np.mean((inputs - reconstructed) ** 2, axis=1), dtype=np.float32)


def weights_sha256(model: keras.Model) -> str:
    """SHA-256 over every weight array in layer order, little-endian float32."""
    import hashlib  # noqa: PLC0415

    h = hashlib.sha256()
    for w in model.get_weights():
        h.update(np.ascontiguousarray(np.asarray(w, dtype="<f4")).tobytes())
    return h.hexdigest()


def load_model(path: str | os.PathLike[str]) -> keras.Model:
    """Load a model saved by ``keras.Model.save``."""
    return keras.models.load_model(path)


def latent_activity(model: keras.Model, inputs: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    """Mean activation of each latent unit; zero means the ReLU unit is dead on these inputs."""
    encoder = keras.Model(model.input, model.get_layer("encoder").output)
    latent = np.asarray(encoder.predict(inputs, batch_size=SCORE_BATCH_SIZE, verbose=0))
    return np.asarray(latent.mean(axis=0), dtype=np.float32)
