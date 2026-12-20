"""Command-line interface and desktop launcher for DS3 Guaranteed Item Drop Mod."""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import sys
from typing import Optional, Sequence

from . import __version__
from .item_lot import COVENANT_ITEMS
from .locate import find_ds3_data0_candidates
from .paths import output_dir
from .service import (
    DropModError,
    generate_mod,
    inspect_data0,
    install_generated_mod,
    parse_covenant_keys,
    parse_extra_goods,
    resolve_input_path,
    sha256_file,
)

# Re-export helpers used by existing tests.
__all__ = [
    "find_ds3_data0_candidates",
    "install_patched_data0",
    "main",
    "resolve_input_path",
    "restore_original_data0",
    "sha256_file",
]


def install_patched_data0(game_bdt, patched_bdt, mode, backup_dir=None):
    from .service import install_patched_data0 as _install

    return _install(game_bdt, patched_bdt, mode, backup_dir_override=backup_dir)


def restore_original_data0(target_path=None, backup_dir=None):
    from .service import restore_original_data0 as _restore

    result = _restore(
        target_path=target_path,
        backup_dir_override=backup_dir,
        detected_candidates=find_ds3_data0_candidates(),
    )
    return 0 if result.ok else 1


_CLI_FLAGS = {
    "-i",
    "--input",
    "-o",
    "--output",
    "-m",
    "--mode",
    "-c",
    "--covenants",
    "--extra-goods",
    "-q",
    "--quantity",
    "--inspect",
    "--install",
    "--restore",
    "--no-verify",
    "--interactive",
    "--list-covenants",
    "--help",
    "-h",
}


def _argv_list(argv: Optional[Sequence[str]]) -> list[str]:
    return list(sys.argv[1:] if argv is None else argv)


def _wants_cli(argv: Optional[Sequence[str]]) -> bool:
    args = _argv_list(argv)
    if not args:
        return False
    if "--gui" in args:
        return False
    return any(
        item in _CLI_FLAGS
        or item.startswith("--input=")
        or item.startswith("--output=")
        or item.startswith("--mode=")
        or item.startswith("-i")
        or item.startswith("-o")
        or item.startswith("-m")
        for item in args
    )


def _valid_handle(handle: object) -> bool:
    if handle is None:
        return False
    value = int(handle)
    return value not in (0, -1, 0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF)


def _open_std_handle(handle: int, mode: str):
    import msvcrt

    flags = os.O_RDONLY if "r" in mode else os.O_WRONLY
    fd = msvcrt.open_osfhandle(int(handle), flags)
    if "r" in mode:
        return os.fdopen(fd, mode, encoding="utf-8", errors="replace")
    return os.fdopen(fd, mode, encoding="utf-8", errors="replace", buffering=1)


def _ensure_stdio(*, cli_mode: bool) -> None:
    frozen = bool(getattr(sys, "frozen", False))
    if not frozen and sys.stdout is not None and sys.stderr is not None:
        return

    if not cli_mode:
        if sys.stdout is None:
            sys.stdout = open(os.devnull, "w", encoding="utf-8")
        if sys.stderr is None:
            sys.stderr = open(os.devnull, "w", encoding="utf-8")
        return

    if sys.platform == "win32":
        kernel32 = ctypes.windll.kernel32
        kernel32.GetStdHandle.argtypes = [ctypes.c_int]
        kernel32.GetStdHandle.restype = ctypes.c_void_p
        kernel32.GetFileType.argtypes = [ctypes.c_void_p]
        kernel32.GetFileType.restype = wintypes.DWORD

        stdout_handle = kernel32.GetStdHandle(-11)
        stderr_handle = kernel32.GetStdHandle(-12)
        stdin_handle = kernel32.GetStdHandle(-10)
        stdout_type = int(kernel32.GetFileType(stdout_handle)) if _valid_handle(stdout_handle) else 0
        if stdout_type in (1, 3):
            try:
                sys.stdout = _open_std_handle(int(stdout_handle), "w")
                sys.stderr = _open_std_handle(int(stderr_handle), "w") if _valid_handle(stderr_handle) else sys.stdout
                if _valid_handle(stdin_handle):
                    sys.stdin = _open_std_handle(int(stdin_handle), "r")
                return
            except OSError:
                pass

        attached = bool(kernel32.AttachConsole(-1))
        if not attached:
            kernel32.AllocConsole()
        try:
            kernel32.SetConsoleOutputCP(65001)
            kernel32.SetConsoleCP(65001)
        except Exception:
            pass
        try:
            sys.stdout = open("CONOUT$", "w", encoding="utf-8", errors="replace", buffering=1)
            sys.stderr = open("CONOUT$", "w", encoding="utf-8", errors="replace", buffering=1)
            sys.stdin = open("CONIN$", "r", encoding="utf-8", errors="replace")
            return
        except OSError:
            pass

    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def _print_banner() -> None:
    print("=" * 68)
    print(f"  黑暗之魂 3 (Dark Souls III) 物品必定掉落 Mod 生成器 v{__version__}")
    print("  支持：誓约道具 100% 必掉 / 全怪物物品 100% 必掉 / 一键备份安装与还原")
    print("=" * 68)


def _interactive_wizard(prefilled_input: Optional[Path] = None) -> argparse.Namespace:
    _print_banner()
    print()

    input_path = prefilled_input
    if input_path is None:
        print("[步骤 1/4] 正在自动扫描 Steam 游戏目录中的 Data0.bdt ...")
        detected = find_ds3_data0_candidates()
        if detected:
            print("  已自动找到以下黑魂 3 路径：")
            for idx, cand in enumerate(detected, 1):
                print(f"    [{idx}] {cand}")
            choice = input("  直接按回车使用第 1 项，或手动粘贴 Data0.bdt 路径: ").strip()
            if not choice:
                input_path = detected[0]
            elif choice.isdigit() and 1 <= int(choice) <= len(detected):
                input_path = detected[int(choice) - 1]
            else:
                input_path = resolve_input_path(choice)
        else:
            print("  未自动扫描到默认 Steam 路径。")
            raw = input("  请粘贴或拖入黑魂 3 的 Game\\Data0.bdt 路径 (或 Game 文件夹): ").strip()
            input_path = resolve_input_path(raw)
    else:
        print(f"[步骤 1/4] 已指定源文件: {input_path}")

    if input_path is None or not input_path.is_file():
        print(f"\n[错误] 找不到有效的 Data0.bdt 文件: {input_path}")
        sys.exit(1)

    print("\n[步骤 2/4] 请选择掉落模式：")
    print("  [1] 仅誓约道具 100% 必掉 (推荐！只改 7 种誓约道具)")
    print("  [2] 全物品 100% 必掉 - 誓约优先 (所有小怪必掉东西，含誓约组 100% 出誓约)")
    print("  [3] 全物品 100% 必掉 - 保留原权重 (所有小怪必掉东西，适合刷武器/防具)")
    mode_choice = input("  请输入序号 [1-3，默认 1]: ").strip() or "1"
    mode = {"1": "covenant", "2": "all", "3": "all-fair"}.get(mode_choice, "covenant")

    covenants_arg: Optional[str] = None
    quantity_arg: Optional[int] = None
    if mode in ("covenant", "all"):
        print("\n[步骤 3/4] 誓约道具范围与单次掉落数量：")
        print("  内置的 7 种可刷誓约道具：")
        for c in COVENANT_ITEMS:
            print(f"    - {c.key:<10} : {c.name_zh} ({c.enemy_hint_zh})")
        cov_in = input("  直接回车全选，或输入英文代号并用逗号分隔 (如 concord,shackle): ").strip()
        if cov_in:
            covenants_arg = cov_in

        qty_in = input("  每次击杀掉落的誓约道具数量 [1-30，默认 1 (最自然安全)]: ").strip()
        if qty_in:
            try:
                qty_val = int(qty_in)
                if 1 <= qty_val <= 99:
                    quantity_arg = qty_val
                else:
                    print("  数量超出范围 (1-99)，将保持默认 1。")
            except ValueError:
                print("  输入无效，将保持默认 1。")
    else:
        print("\n[步骤 3/4] 当前为全物品保留权重模式，跳过誓约数量设置。")

    print("\n[步骤 4/4] 请选择安装方式：")
    print("  [1] 仅生成到 output\\ 文件夹 (配合 Mod Engine 外挂加载，默认离线，不改动游戏目录)")
    print("  [2] 自动备份原版并直接安装到游戏目录 (游玩前必须在 Steam 切离线模式)")
    install_choice = input("  请输入序号 [1-2，默认 1]: ").strip() or "1"
    do_install = install_choice == "2"

    return argparse.Namespace(
        input=str(input_path),
        output=str(output_dir()),
        mode=mode,
        covenants=covenants_arg,
        extra_goods=None,
        quantity=quantity_arg,
        inspect=False,
        install=do_install,
        restore=False,
        no_verify=False,
        interactive=False,
        list_covenants=False,
        gui=False,
    )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ds3_guaranteed_drop.py",
        description="黑暗之魂 3 (Dark Souls III) 物品必定掉落 Mod 生成器",
    )
    parser.add_argument("-i", "--input", help="黑魂 3 原版 Data0.bdt 路径 (也可传入 Game 文件夹路径)")
    parser.add_argument("-o", "--output", default=None, help="生成 Mod 的输出目录 (默认: 程序目录下的 output)")
    parser.add_argument(
        "-m",
        "--mode",
        choices=("covenant", "all", "all-fair"),
        default="covenant",
        help="修改模式: covenant=仅誓约道具必掉(默认), all=全物品必掉(誓约优先), all-fair=全物品必掉(保留权重)",
    )
    parser.add_argument("-c", "--covenants", help="指定要修改的誓约道具代号，逗号分隔，默认全部 7 种")
    parser.add_argument("--extra-goods", help="额外指定必定掉落的消耗品/道具 Goods ID，逗号分隔")
    parser.add_argument("-q", "--quantity", type=int, default=None, help="修改誓约道具每次掉落的数量 (1-99)")
    parser.add_argument("--inspect", action="store_true", help="只读分析当前誓约道具掉率，不生成文件")
    parser.add_argument("--install", action="store_true", help="生成后自动备份原版并直接安装到游戏目录")
    parser.add_argument("--restore", action="store_true", help="一键从备份还原原版 Data0.bdt 并校验 SHA-256")
    parser.add_argument("--no-verify", action="store_true", help="跳过生成后的二次解密回环校验 (不推荐)")
    parser.add_argument("--interactive", action="store_true", help="进入命令行交互向导")
    parser.add_argument("--gui", action="store_true", help="打开桌面窗口界面")
    parser.add_argument("--list-covenants", action="store_true", help="列出所有内置的誓约道具名称、ID 与对应刷取怪物")
    return parser


def _print_covenant_table() -> None:
    print("黑魂 3 内置可刷誓约道具列表 (EquipParamGoods, Category = 0x40000000):")
    print("-" * 86)
    print(f"{'代号':<12} {'ID(Dec/Hex)':<14} {'中文名':<14} {'英文名':<26} {'掉落怪物'}")
    print("-" * 86)
    for c in COVENANT_ITEMS:
        id_str = f"{c.item_id} (0x{c.item_id:X})"
        print(f"{c.key:<12} {id_str:<14} {c.name_zh:<14} {c.name_en:<26} {c.enemy_hint_zh}")


def _restore_cli(target: Optional[Path]) -> int:
    from .service import restore_original_data0 as restore_service

    result = restore_service(
        target_path=target,
        detected_candidates=find_ds3_data0_candidates(),
    )
    for line in result.logs:
        print(f"[*] {line}")
    if result.ok:
        print("[成功] 已将原版 Data0.bdt 完整还原并通过 SHA-256 校验！")
        print(f"       SHA-256: {result.sha256}")
        print("       现在可以在 Steam 中切回在线模式，安全恢复联机。")
        return 0
    print(f"[错误] {result.message}", file=sys.stderr)
    return 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    wants_cli = _wants_cli(argv)
    _ensure_stdio(cli_mode=wants_cli)

    if not wants_cli:
        from .gui import run_gui

        raw_args = _argv_list(argv)
        prefilled = None
        if "--input" in raw_args:
            idx = raw_args.index("--input")
            if idx + 1 < len(raw_args):
                prefilled = resolve_input_path(raw_args[idx + 1])
        elif "-i" in raw_args:
            idx = raw_args.index("-i")
            if idx + 1 < len(raw_args):
                prefilled = resolve_input_path(raw_args[idx + 1])
        run_gui(prefilled_input=prefilled)
        return 0

    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.list_covenants:
        _print_covenant_table()
        return 0

    if args.restore:
        target = resolve_input_path(args.input) if args.input else None
        return _restore_cli(target)

    if args.interactive:
        prefilled = resolve_input_path(args.input) if args.input else None
        args = _interactive_wizard(prefilled)

    input_path = resolve_input_path(args.input)
    if input_path is None or not input_path.is_file():
        if args.inspect and input_path is None:
            detected = find_ds3_data0_candidates()
            input_path = detected[0] if detected else None
        if input_path is None or not input_path.is_file():
            print(f"[错误] 找不到有效的 Data0.bdt 文件: {args.input}", file=sys.stderr)
            return 1

    try:
        if args.inspect:
            report = inspect_data0(input_path)
            print(report.text, end="")
            return 0

        out = Path(args.output) if args.output else output_dir()
        print(f"\n[*] 正在读取: {input_path} ({input_path.stat().st_size:,} 字节)")
        generated = generate_mod(
            input_path,
            output=out,
            mode=args.mode,
            covenant_keys=parse_covenant_keys(args.covenants),
            extra_goods_ids=parse_extra_goods(args.extra_goods),
            quantity=args.quantity,
            verify_roundtrip=not args.no_verify,
        )
        if generated.used_backup:
            print(f"[*] 检测到已有原版备份，将基于干净的原版备份重新生成: {generated.source_path}")
        print(f"[*] 正在解密、解析并修改 ItemLotParam (模式: {args.mode}) ...")
        print("\n" + generated.report_text)
        print("[成功] Mod 已生成完毕！输出文件如下：")
        print(f"  1. 修改后的参数文件 : {generated.patched_bdt.resolve()}")
        print(f"  2. Mod Engine 配置  : {generated.modengine_ini.resolve()}")
        print(f"  3. 详细修改报告     : {generated.report_path.resolve()}")

        if args.install:
            print("\n[*] 正在自动备份原版并安装到游戏目录 ...")
            installed = install_generated_mod(input_path, generated)
            print("[安装完成] 已安全备份原版并完成安装与哈希校验！")
            print(f"  - 原版备份 : {installed.manifest['local_backup_path']}")
            print(f"  - 游戏文件 : {installed.manifest['game_bdt_path']}")
            print("\n[启动前防封号提醒]")
            print("  1. 请先在 Steam 左上角切到【离线模式】后再启动游戏！")
            print("  2. 刷完誓约后退出游戏，使用还原功能恢复原版后再联机。")
        else:
            print("\n[下一步安装说明]")
            print("  方式 A (推荐，Mod Engine 无损加载): 将 dinput8.dll、output\\modengine.ini 与 output\\mod 复制到 Game 目录。")
            print("  方式 B (离线直接替换): 使用 --install，并在 Steam 离线模式下启动游戏。")
        return 0
    except (DropModError, ValueError) as exc:
        print(f"[错误] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
