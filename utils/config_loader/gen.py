from configparser import ConfigParser
from pathlib import Path

_HEADER = '''
"""
Do not modify manually.
The config structure will be rewritten from config.ini when you set rewrite_config_structure = true in the config.ini.
"""
from pydantic import BaseModel

'''


def infer(value: str) -> tuple[str, str]:
    v = value.strip()
    if v.lower() in ("true", "false"):
        return "bool", True if v.lower() == "true" else False
    elif v.isdigit():
        return "int", int(v)
    else:
        try:
            float(v)
            return "float", float(v)
        except ValueError:
            return "str", v


def _render(parser: ConfigParser) -> str:
    lines = [_HEADER]
    section_classes: list[tuple[str, str]] = []  # (section原名, 类名)

    for section in parser.sections():
        cls_name = section.title()
        section_classes.append((section, cls_name))
        lines.append(f"class {cls_name}(BaseModel):")
        # lines.append('    model_config = ConfigDict(extra="allow")')
        for key, value in parser.items(section):
            ann, default = infer(value)
            lines.append(f"    {key}: {ann} = {default!r}")
        lines.append("")
        lines.append("")

    lines.append("class Config(BaseModel):")
    for section, cls_name in section_classes:
        lines.append(f"    {section}: {cls_name} = {cls_name}()")
    lines.append("")
    return "\n".join(lines)


def gen(parser: ConfigParser) -> Path:
    out_path = Path(__file__).resolve().parent / "structure.py"
    out_path.write_text(_render(parser), encoding="utf-8")
