"""Native host for a player-supplied Tokimeki Memorial dump.

Opens a known dump, loads a dictionary, and shows the Phase 3 proof unit
in a simple window. Use --headless to print the same proof without a
window.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from session import DEFAULT_DICT, PROOF_UNIT_ID, HostError, load_proof
import disc
import serifu


def configure_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def format_proof(session: dict) -> str:
    unit = session["unit"]
    lines = [
        f"match: {session['match']}",
        f"title: {session['title']}",
        f"dict: {session['dict']}",
        f"id: {unit['id']}",
        f"language: {unit['language']}",
        f"fallback: {'yes' if unit['fallback'] else 'no'}",
        f"text: {unit['text']}",
        f"template: {unit['template']}",
        f"dump_unchanged: {'yes' if session['dump_unchanged'] else 'no'}",
    ]
    return "\n".join(lines)


def show_window(session: dict) -> None:
    import tkinter as tk
    from tkinter import ttk

    unit = session["unit"]
    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("720x420")

    frame = ttk.Frame(root, padding=16)
    frame.pack(fill=tk.BOTH, expand=True)

    ttk.Label(
        frame,
        text=f"{session['title']}  [{session['match']}]",
        font=("Segoe UI", 12, "bold"),
    ).pack(anchor=tk.W)
    ttk.Label(
        frame,
        text=f"Unit {unit['id']}  language={unit['language']}",
    ).pack(anchor=tk.W, pady=(4, 12))

    body = tk.Text(frame, wrap=tk.WORD, font=("Segoe UI", 14), height=10)
    body.pack(fill=tk.BOTH, expand=True)
    body.insert("1.0", unit["template"])
    body.configure(state=tk.DISABLED)

    ttk.Label(
        frame,
        text="Dump unchanged. Close this window to exit.",
    ).pack(anchor=tk.W, pady=(12, 0))
    root.mainloop()


def main(argv: list[str] | None = None) -> int:
    configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dump", required=True, help="Path to a .cue or Track 1 .bin")
    parser.add_argument(
        "--dict",
        default=str(DEFAULT_DICT),
        help="Dictionary folder, default translations/en-GB",
    )
    parser.add_argument(
        "--unit",
        default=PROOF_UNIT_ID,
        help="Dialogue unit ID, default the Phase 3 proof unit",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Print the proof unit and exit without opening a window",
    )
    args = parser.parse_args(argv)

    try:
        session = load_proof(Path(args.dump), Path(args.dict), args.unit)
    except (
        FileNotFoundError,
        ValueError,
        HostError,
        disc.DiscError,
        serifu.ScriptError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(format_proof(session))
    if not args.headless:
        show_window(session)
    return 0


if __name__ == "__main__":
    sys.exit(main())
