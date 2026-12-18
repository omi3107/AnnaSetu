import json

import pytest

from annasetu.config.loader import (
    ConfigError,
    ConfigFormatError,
    ConfigNotFoundError,
    load_config,
)


def write(tmp_path, name, content):
    path = tmp_path / f"{name}.json"
    path.write_text(content if isinstance(content, str) else json.dumps(content), "utf-8")
    return path


def test_loads_file_and_exposes_version_and_data(tmp_path):
    write(tmp_path, "thresholds", {"version": "3", "offer_timeout_min": 10})

    config = load_config("thresholds", config_dir=tmp_path)

    assert config.name == "thresholds"
    assert config.version == "3"
    assert config.data == {"offer_timeout_min": 10}


def test_data_is_read_only(tmp_path):
    write(tmp_path, "thresholds", {"version": "1", "a": 1})

    config = load_config("thresholds", config_dir=tmp_path)

    with pytest.raises(TypeError):
        config.data["a"] = 2


def test_missing_file_fails_clearly(tmp_path):
    with pytest.raises(ConfigNotFoundError, match=r"nope\.json"):
        load_config("nope", config_dir=tmp_path)


def test_missing_file_in_packaged_config_dir_fails_clearly():
    with pytest.raises(ConfigNotFoundError, match="does_not_exist"):
        load_config("does_not_exist")


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        ("{not json", "invalid JSON"),
        ("[1, 2]", "JSON object"),
        ({"a": 1}, "version"),
        ({"version": ""}, "version"),
        ({"version": 2}, "version"),
    ],
)
def test_malformed_file_fails_clearly(tmp_path, content, reason):
    path = write(tmp_path, "rules", content)

    with pytest.raises(ConfigFormatError, match=reason) as exc:
        load_config("rules", config_dir=tmp_path)

    assert str(path) in str(exc.value)


@pytest.mark.parametrize("name", ["../secrets", "a/b", "", "Rules.json"])
def test_rejects_unsafe_names(tmp_path, name):
    with pytest.raises(ConfigError, match="name"):
        load_config(name, config_dir=tmp_path)


def test_errors_share_one_base_class():
    assert issubclass(ConfigNotFoundError, ConfigError)
    assert issubclass(ConfigFormatError, ConfigError)
