from pathlib import Path
from configparser import ConfigParser
from argparse import Namespace, ArgumentParser

from utils.config_loader.gen import gen


def parse_args(argv=None) -> Namespace:
    parser = ArgumentParser(prog="python .", description="TestAgent")
    parser.add_argument("-f", "--file", metavar="FILE", help="测试用例路径(仅支持 .yaml/.yml)")

    sub = parser.add_subparsers(dest="command", required=False)
    p_init = sub.add_parser("init", help="初始化或重置系统")
    p_init.set_defaults(func=_init)

    args = parser.parse_args(argv)
    if args.command is None and args.file is None:
        parser.error("Need -f/--file when no command is specified")
    return args


def _init():
    # Currently not in use
    cpath = Path(__file__).resolve().parent.parent / "config.ini"

    parser = ConfigParser()
    parser.read(cpath, encoding="utf-8")
    gen(parser)
