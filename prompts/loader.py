from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def _load_prompt(name: str) -> str:
    """读取 prompts/ 目录下的模板文件，返回去掉首尾空白后的文本。"""
    return (PROMPTS_DIR / name).read_text(encoding="utf-8").strip()


def load_system_prompt() -> str:
    return _load_prompt("system.md")


def load_user_prompt(case_detail: dict) -> str:
    """将字典转为纯文本prompt"""
    try:
        steps = "\n".join(f"{i}. {s}" for i, s in enumerate(case_detail["steps"], 1))

        prompt = _load_prompt("user.md")
        prompt = prompt.format(
            title=case_detail["title"],
            description=case_detail["description"],
            allowed_hosts=case_detail["allowed_hosts"],
            steps=steps,
            expected=case_detail["expected"],
        )
    except KeyError as e:
        raise ValueError(f"缺少用例字段: {e}")

    return prompt
