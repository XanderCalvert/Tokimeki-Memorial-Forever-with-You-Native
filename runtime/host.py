"""Native host for a player-supplied Tokimeki Memorial dump.

Opens a known dump, loads a dictionary, and shows either the Phase 3
proof unit or a translated scene. Use --headless to print without a
window.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from session import (
    DEFAULT_DICT,
    DEFAULT_GIVEN_NAME,
    PROOF_UNIT_ID,
    HostError,
    load_proof,
    load_scene,
)
import disc
import scene as scene_mod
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


def format_scene(session: dict) -> str:
    played = session["scene"]
    lines = [
        f"match: {session['match']}",
        f"title: {session['title']}",
        f"dict: {session['dict']}",
        f"scene: {played['id']}",
        f"speaker: {played['speaker']}",
        f"given_name: {session['given_name']}",
        f"choice: {played['choice'] if played['choice'] is not None else 'none'}",
    ]
    for unit in played["units"]:
        lines.append(f"unit: {unit['id']} language={unit['language']}")
        if unit.get("choices"):
            for index, option in enumerate(unit["choices"]):
                lines.append(f"choice_{index}: {option}")
        for page_index, page in enumerate(unit["pages"], start=1):
            lines.append(f"page {page_index}:")
            lines.extend(page)
        lines.append(f"pages: {len(unit['pages'])}")
        lines.append(f"controls: {','.join(unit['controls']) or '-'}")
    lines.append(
        f"dump_unchanged: {'yes' if session['dump_unchanged'] else 'no'}"
    )
    return "\n".join(lines)


def show_window(session: dict) -> None:
    import tkinter as tk
    from tkinter import ttk

    unit = session["unit"]
    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("720x420+40+40")
    root.lift()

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


def show_scene_window(session: dict) -> None:
    import tkinter as tk
    from tkinter import ttk

    played = session["scene"]
    dump_path = Path(session["dump"])
    dict_path = Path(session["dict"])
    given_name = session["given_name"]

    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("760x460+40+40")
    root.lift()

    frame = ttk.Frame(root, padding=16)
    frame.pack(fill=tk.BOTH, expand=True)

    ttk.Label(
        frame,
        text=f"{session['title']}  [{session['match']}]",
        font=("Segoe UI", 12, "bold"),
    ).pack(anchor=tk.W)
    speaker = ttk.Label(frame, text=played["speaker"], font=("Segoe UI", 12, "bold"))
    speaker.pack(anchor=tk.W, pady=(8, 4))
    status = ttk.Label(frame, text="")
    status.pack(anchor=tk.W)

    body = tk.Text(frame, wrap=tk.WORD, font=("Segoe UI", 14), height=8)
    body.pack(fill=tk.BOTH, expand=True, pady=(8, 8))

    buttons = ttk.Frame(frame)
    buttons.pack(fill=tk.X)
    footer = ttk.Label(frame, text="Dump unchanged. Advance with Next or a choice.")
    footer.pack(anchor=tk.W, pady=(12, 0))

    state = {
        "units": list(played["opening"]),
        "unit_index": 0,
        "page_index": 0,
        "awaiting_choice": False,
        "finished": False,
    }

    def current_unit() -> dict:
        return state["units"][state["unit_index"]]

    def render() -> None:
        for child in buttons.winfo_children():
            child.destroy()
        body.configure(state=tk.NORMAL)
        body.delete("1.0", tk.END)
        if state["finished"]:
            speaker.configure(text=played["speaker"])
            status.configure(text="Scene complete.")
            body.insert("1.0", "The scene is finished.")
            body.configure(state=tk.DISABLED)
            ttk.Button(buttons, text="Close", command=root.destroy).pack(side=tk.RIGHT)
            return
        unit = current_unit()
        speaker.configure(text=played["speaker"])
        pages = unit["pages"] or [[]]
        page = pages[state["page_index"]]
        status.configure(
            text=(
                f"Unit {unit['id']}  language={unit['language']}  "
                f"page {state['page_index'] + 1}/{len(pages)}"
            )
        )
        body.insert("1.0", "\n".join(page))
        body.configure(state=tk.DISABLED)
        at_last_page = state["page_index"] >= len(pages) - 1
        if unit.get("choices") and at_last_page:
            state["awaiting_choice"] = True
            for index, option in enumerate(unit["choices"]):
                ttk.Button(
                    buttons,
                    text=option,
                    command=lambda choice=index: choose(choice),
                ).pack(fill=tk.X, pady=2)
            return
        state["awaiting_choice"] = False
        ttk.Button(buttons, text="Next", command=advance).pack(side=tk.RIGHT)

    def advance() -> None:
        if state["finished"] or state["awaiting_choice"]:
            return
        unit = current_unit()
        if state["page_index"] < len(unit["pages"]) - 1:
            state["page_index"] += 1
            render()
            return
        if state["unit_index"] < len(state["units"]) - 1:
            state["unit_index"] += 1
            state["page_index"] = 0
            render()
            return
        state["finished"] = True
        render()

    def choose(choice: int) -> None:
        loaded = load_scene(
            dump_path,
            dict_path,
            given_name=given_name,
            choice=choice,
        )
        state["units"] = loaded["scene"]["units"]
        state["unit_index"] = len(loaded["scene"]["opening"])
        state["page_index"] = 0
        state["awaiting_choice"] = False
        if state["unit_index"] >= len(state["units"]):
            state["finished"] = True
        render()

    root.bind("<Return>", lambda _event: advance())
    root.bind("<space>", lambda _event: advance())
    render()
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
        "--scene",
        nargs="?",
        const=str(scene_mod.DEFAULT_SCENE),
        help="Play a scene file, default the Shiori first encounter",
    )
    parser.add_argument(
        "--given-name",
        default=DEFAULT_GIVEN_NAME,
        help="Given name inserted at the 0x50 opcode",
    )
    parser.add_argument(
        "--choice",
        type=int,
        choices=(0, 1),
        help="Headless branch choice for a scene",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Print without opening a window",
    )
    args = parser.parse_args(argv)

    try:
        if args.scene:
            session = load_scene(
                Path(args.dump),
                Path(args.dict),
                Path(args.scene),
                args.given_name,
                args.choice,
            )
        else:
            session = load_proof(Path(args.dump), Path(args.dict), args.unit)
    except (
        FileNotFoundError,
        ValueError,
        HostError,
        scene_mod.SceneError,
        disc.DiscError,
        serifu.ScriptError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.scene:
        print(format_scene(session), flush=True)
        if not args.headless:
            show_scene_window(session)
    else:
        print(format_proof(session), flush=True)
        if not args.headless:
            show_window(session)
    return 0


if __name__ == "__main__":
    sys.exit(main())
