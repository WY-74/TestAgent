import asyncio

from core import run
from utils.args_loader import parse_args
from utils.yaml_loader import load_yaml, cases_format_detection


async def main(argv=None) -> int:
    args = parse_args(argv)

    # Load and validate test cases from the specified YAML file.
    cases = load_yaml(args.file)
    cases_format_detection(cases)

    run_id, reports = await run(cases)
    for report in reports:
        print(report)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
