from pathlib import Path
from configparser import ConfigParser

from utils.config_loader.gen import gen, infer


def load_config():
    cpath = Path(__file__).resolve().parent.parent.parent / "config.ini"

    parser = ConfigParser()
    parser.read(cpath, encoding="utf-8")

    if parser["settings"].getboolean("rewrite_config_structure"):
        gen(parser)

    from utils.config_loader.structure import Config

    data = {section: {key: infer(value)[-1] for key, value in parser.items(section)} for section in parser.sections()}
    return Config.model_validate(data)


def structure_is_initialized() -> bool:
    """Return whether the generated configuration structure exists."""
    structure_path = Path(__file__).resolve().parent / "structure.py"
    return structure_path.exists()
