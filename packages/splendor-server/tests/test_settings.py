from pathlib import Path

import pytest
from splendor_server.settings import (
    SETTINGS_FILE,
    GameLimits,
    Iterations,
    QueueSettings,
    Settings,
    SettingsError,
    load_settings,
)


def write(folder: Path, text: str) -> Path:
    path = folder / "splendor.toml"
    path.write_text(text, "utf-8")
    return path


def test_missing_values_have_defaults(tmp_path: Path) -> None:
    assert load_settings(tmp_path / "splendor.toml") == Settings()
    settings = load_settings(write(tmp_path, "[iterations]\nhints = 5"))
    assert settings.iterations.hints == 5
    assert settings.iterations.mcts == Settings().iterations.mcts


def test_example_lists_every_default(tmp_path: Path) -> None:
    example = SETTINGS_FILE.with_name("splendor.example.toml")
    settings = load_settings(example)
    assert settings == Settings()
    assert settings.queue.model_fields_set == set(QueueSettings.model_fields)
    assert settings.iterations.model_fields_set == set(Iterations.model_fields)
    assert settings.limits.model_fields_set == set(GameLimits.model_fields)


def test_number_of_workers_follows_the_processors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for processors, workers in [(4, 3), (1, 1), (None, 1)]:
        monkeypatch.setattr("os.process_cpu_count", lambda count=processors: count)
        assert QueueSettings().worker_count == workers
    assert QueueSettings(workers=2).worker_count == 2


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("[iterations]\nhints = 0", "iterations.hints"),
        ("[iterations]\nhint = 5", "iterations.hint"),
        ("[queue]\nworkers = 'many'", "queue.workers"),
        ("[queue]\nabandoned_after = 1", "queue.abandoned_after"),
        ("[limits]\nminutes = 0", "limits.minutes"),
        ("[limits]\ntunnel = 'tunnel'", "limits.tunnel"),
        ("[queue", "table declaration"),
    ],
)
def test_mistakes_are_named(tmp_path: Path, text: str, name: str) -> None:
    with pytest.raises(SettingsError, match=name):
        load_settings(write(tmp_path, text))
