import re
import yaml
from pathlib import Path
from typing import Any
from utils.error import YamlLoadError, YamlCasesFormatError


class _VarLoader(yaml.SafeLoader):
    """在 compose 阶段收集锚点(&name value), 供 &{name} 字符串替换使用。

    之所以要自定义 Loader: PyYAML 会在每个文档 compose 结束时清空内部 anchors，
    且锚点信息不会挂在 node 上，因此需要在这里单独记录「锚点名 -> node」。
    """

    def __init__(self, stream):
        super().__init__(stream)
        self.vars: dict[str, Any] = {}  # 锚点名 -> node（加载后解析出实际值）

    def _record(self, anchor, node):
        if anchor is not None:
            self.vars[anchor] = node
        return node

    def compose_scalar_node(self, anchor):
        return self._record(anchor, super().compose_scalar_node(anchor))

    def compose_sequence_node(self, anchor):
        return self._record(anchor, super().compose_sequence_node(anchor))

    def compose_mapping_node(self, anchor):
        return self._record(anchor, super().compose_mapping_node(anchor))


def _resolve(text: str, vars: dict[str, Any]) -> str:
    """把字符串里的所有 &{} 占位符替换成变量值"""
    _var_pattern = re.compile(r"&\{([^{}]+)\}")  # 匹配 &{变量名}

    def repl(match):
        key = match.group(1)
        if key not in vars:
            raise YamlLoadError(f"引用了未定义的变量: {key}")
        return str(vars[key])

    return _var_pattern.sub(repl, text)


def _resolve_vars(data: Any, vars: dict[str, Any]) -> Any:
    """递归替换 data 中所有字符串里的 &{} 占位符"""
    if isinstance(data, str):
        return _resolve(data, vars)
    if isinstance(data, list):
        return [_resolve_vars(item, vars) for item in data]
    if isinstance(data, dict):
        return {key: _resolve_vars(value, vars) for key, value in data.items()}
    return data


def load_yaml(file_path: str | Path) -> Any:
    """读取并解析 YAML 文件"""
    allowed_suffixes = (".yaml", ".yml")
    path = Path(file_path)
    if not path.is_file():
        raise YamlLoadError(f"文件不存在: {path}")
    if path.suffix.lower() not in allowed_suffixes:
        raise YamlLoadError(f"-f 参数仅支持.yaml/.yml 文件")

    try:
        loader = _VarLoader(path.read_text(encoding="utf-8"))
        try:
            data = loader.get_single_data()
            vars = {name: loader.construct_object(node) for name, node in loader.vars.items()}
        finally:
            loader.dispose()
    except yaml.YAMLError as exc:
        raise YamlLoadError(f"YAML 解析失败: {exc}") from exc

    if data is None:
        return None

    return _resolve_vars(data, vars)


def cases_format_detection(cases: list) -> bool:
    if not isinstance(cases, list) or not cases:
        raise YamlCasesFormatError("The top level of the YAML must be a non-empty list of cases.")

    if not all(isinstance(case, dict) and len(case) == 1 for case in cases):
        raise YamlCasesFormatError("Each case must be a mapping containing only one case_id.")

    for case in cases:
        ((_, detail),) = case.items()
        required = {"title", "description", "steps", "expected"}
        missing = required - detail.keys()

        if not isinstance(detail, dict):
            raise YamlCasesFormatError(f"Case must be a mapping.")

        if missing:
            raise YamlCasesFormatError(f"Missing required fields: {missing}")

    return True
