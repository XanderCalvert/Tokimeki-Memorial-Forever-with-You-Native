"""Native host for a player-supplied Tokimeki Memorial dump.

Opens a known dump, loads a dictionary, and shows the proof unit, a
translated scene, the daily hub, a dump minigame menu, the Rev 4 boot
path, dump audio, or a dump movie. Use --headless to print without a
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
    DEFAULT_SURNAME,
    PROOF_UNIT_ID,
    HostError,
    apply_hub_commands,
    finish_hub_sports_day,
    load_hub_slot,
    save_hub,
    start_hub_sports_day,
    load_audio,
    load_boot,
    load_hub,
    load_minigame,
    save_minigame,
    load_proof,
    load_scene,
)
import boot as boot_mod
import bs
import bustup
import cdda
import disc
import event
import exe
import calendar as calendar_mod
import gfx
import hub as hub_mod
import minigame as minigame_mod
import taiiku as taiiku_mod
import tama as tama_mod
import movie
import nbn
import player
import save as save_mod
import scene as scene_mod
import seq
import serifu
import sound
import stats as stats_mod
import strings
import tim
import vab
import xa


def continue_boot(
    session: dict,
    started: bool = False,
    surname: str = "",
    given_name: str = "",
    nickname: str = "",
) -> dict:
    dump_path = Path(session["dump"])
    dict_path = Path(session["dict"])
    dictionary = serifu.load_dictionary(dict_path)
    with disc.DiscImage.open(dump_path) as image:
        booted = boot_mod.boot_dump(
            image,
            dictionary,
            started=started,
            surname=surname,
            given_name=given_name,
            nickname=nickname,
        )
    updated = dict(session)
    updated["boot"] = booted
    return updated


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
        f"scene_source: {played.get('source') or 'mapped'}",
        f"scene_overlay: {played.get('overlay') or 'none'}",
        f"given_name: {session['given_name']}",
        f"choice: {played['choice'] if played['choice'] is not None else 'none'}",
    ]
    if played.get("event_bytecode"):
        lines.append(f"event_bytecode: {played['event_bytecode']}")
    if played.get("group_order"):
        lines.append(f"group_order: {played['group_order']}")
    if played.get("speaker_language"):
        lines.append(f"speaker_language: {played['speaker_language']}")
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
    graphics = session.get("graphics")
    if graphics:
        lines.extend(format_graphics(graphics))
    audio = session.get("audio")
    if audio:
        lines.extend(format_scene_audio(audio))
    lines.append(
        f"dump_unchanged: {'yes' if session['dump_unchanged'] else 'no'}"
    )
    return "\n".join(lines)


def format_clip(prefix: str, clip: dict) -> list[str]:
    lines = [
        f"{prefix}: {clip.get('kind', 'audio')} {clip.get('path', clip.get('source', '-'))}",
        f"{prefix}_seconds: {clip.get('seconds', 0):.3f}",
        f"{prefix}_peak: {clip.get('peak', 0)}",
    ]
    if "sample_rate" in clip:
        lines.append(f"{prefix}_rate: {clip['sample_rate']}")
    if "channel" in clip:
        lines.append(f"{prefix}_channel: {clip['channel']}")
    if "coding" in clip:
        lines.append(f"{prefix}_coding: {clip['coding']:#04x}")
    if "file_id" in clip:
        lines.append(f"{prefix}_file: {clip['file_id']}")
    return lines


def format_scene_audio(audio: dict) -> list[str]:
    lines = [
        f"audio_map: {audio['mapping']}",
        f"audio_note: {audio['note']}",
    ]
    lines.extend(format_clip("bgm", audio["bgm"]))
    if audio.get("voice"):
        lines.extend(format_clip("voice", audio["voice"]))
    return lines


def format_audio(session: dict) -> str:
    audio = session["audio"]
    lines = [
        f"match: {session['match']}",
        f"title: {session['title']}",
    ]
    if audio.get("kind") == "movie":
        info = audio["info"]
        lines.extend(
            [
                f"movie: {info['path']} {info['width']}x{info['height']}",
                f"movie_frames: {info['frames']}",
                f"movie_fps: {audio['fps']:.2f}",
                f"movie_seconds: {audio['seconds']:.3f}",
                f"movie_peak: {audio['peak']}",
                f"preview_frame: {audio['preview']['frame']}",
            ]
        )
    else:
        lines.extend(format_clip("audio", audio))
        if audio.get("source"):
            lines.append(f"audio_source: {audio['source']}")
    lines.append(
        f"dump_unchanged: {'yes' if session['dump_unchanged'] else 'no'}"
    )
    return "\n".join(lines)


def format_graphics(graphics: dict) -> list[str]:
    lines = [
        f"gfx: {graphics['kind']} {graphics['width']}x{graphics['height']}",
        f"gfx_date: {graphics['date']}",
    ]
    for key, path in graphics["sources"].items():
        lines.append(f"gfx_source: {key}={path}")
    if graphics.get("street"):
        lines.append(f"gfx_street: {graphics['street']}")
    if graphics.get("bust"):
        lines.append(f"gfx_bust: {graphics['bust']}")
    if graphics.get("room"):
        lines.append(f"gfx_room: {graphics['room']}")
    if graphics.get("night_bedroom"):
        lines.append(f"night_bedroom: {graphics['night_bedroom']}")
    return lines


def format_hub(session: dict) -> str:
    hub = session["hub"]
    lines = [
        f"match: {session['match']}",
        f"title: {session['title']}",
        f"dict: {session['dict']}",
    ]
    lines.extend(format_graphics(session["graphics"]))
    lines.extend(
        [
            f"hub_date: {hub['date']}",
            f"hub_weekday: {hub['weekday_key']}",
            f"hub_holiday: {'yes' if hub['holiday'] else 'no'}",
            f"hub_sports_day: {'yes' if hub['sports_day'] else 'no'}",
            f"hub_elapsed: {hub['elapsed']}",
            f"hub_screen: {hub['screen']['text']}",
            f"hub_screen_language: {hub['screen']['language']}",
            f"hub_prompt: {hub['prompt']['text']}",
            f"hub_prompt_language: {hub['prompt']['language']}",
            f"hub_calendar: {hub['calendar_label']['text']}",
        ]
    )
    for name, value in hub["stats"].items():
        label = hub["stat_labels"][name]["text"]
        lines.append(f"hub_stat: {name}={value} {label}")
    profile = hub.get("profile")
    if profile:
        lines.append(f"player: {profile['surname']} {profile['given_name']} ({profile['nickname']})")
        lines.append("player_birthday: {:02d}-{:02d} blood={}".format(*profile["birthday"], profile["blood"]))
        lines.append(
            "shiori_birthday: {:02d}-{:02d} blood={}".format(
                *profile["shiori_birthday"], profile["shiori_blood"]
            )
        )
    if session.get("loaded_slot"):
        lines.append(f"loaded_slot: {session['loaded_slot']}")
    if session.get("saved_slot"):
        lines.append(f"saved_slot: {session['saved_slot']}")
    if hub.get("last_command"):
        lines.append(f"hub_command: {hub['last_command']}")
        lines.append(f"hub_fail: {'yes' if hub['last_fail'] else 'no'}")
    lines.append(f"club_index: {hub['club_index']} ({hub['club_index_note']})")
    lines.append(f"birthday_biorhythm: {hub['birthday_biorhythm']}")
    if session["graphics"].get("weekday_glyph"):
        lines.append(f"weekday_glyph: {session['graphics']['weekday_glyph']}")
    lines.append(
        f"dump_unchanged: {'yes' if session['dump_unchanged'] else 'no'}"
    )
    return "\n".join(lines)


def summary_value(value: object) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def format_minigame(session: dict) -> str:
    played = session["minigame"]
    lines = [
        f"match: {session['match']}",
        f"title: {session['title']}",
        f"dict: {session['dict']}",
        f"minigame: {played['id']}",
        f"minigame_rules: {played.get('rules', 'not_confirmed')}",
    ]
    if played.get("overlay"):
        lines.append(f"minigame_overlay: {played['overlay']}")
    if played.get("overlay_map"):
        lines.append(f"minigame_overlay_map: {played['overlay_map']}")
    if played.get("text"):
        lines.append(f"minigame_text: {played['text']}")
    if played.get("note"):
        lines.append(f"minigame_note: {played['note']}")
    if played["id"] == "catalogue":
        for game in played["games"]:
            lines.append(
                f"minigame_file: {game['id']} rules={game['rules']} overlay_map={game['overlay_map']}"
            )
    if played["id"] == "sports-day":
        prompt = played["prompt"]
        lines.append(
            f"minigame_prompt: {prompt['id']} language={prompt['language']} {prompt['text']}"
        )
        lines.append(f"minigame_menu: {played['menu']}")
        choices = played["choices_b"] if played["menu"] == "b" else played["choices_a"]
        for index, option in enumerate(choices):
            lines.append(f"choice_{index}: {option}")
        if played.get("selected"):
            lines.append(f"minigame_selected: {played['selected']}")
            for key in ("pad", "pad_ask", "ready"):
                item = played[key]
                lines.append(
                    f"minigame_{key}: {item['id']} language={item['language']} {item['text']}"
                )
        race = played.get("race")
        if race:
            lines.append(f"minigame_race_frames: {race['frames']}")
            lines.append(f"minigame_race_finished: {'yes' if race['finished'] else 'no'}")
            lines.append(f"minigame_race_scroll: {race['scroll']}")
            lines.append(f"minigame_race_player_y: {race['player_y']}")
            lines.append(f"minigame_race_rank: {','.join(str(value) for value in race['rank'])}")
            lines.append(f"minigame_race_mash: {race['mash_every']}")
            if race.get("rewards"):
                lines.append(f"minigame_place: {race['place']}")
                for key, value in race["rewards"].items():
                    lines.append(f"minigame_reward_{key}: {value}")
            if "borrow_finished" in race:
                lines.append(
                    f"minigame_borrow_finished: {'yes' if race['borrow_finished'] else 'no'}"
                )
                lines.append(f"minigame_borrow_frames: {race['borrow_frames']}")
                lines.append(f"minigame_borrow_target: {race['borrow_target']}")
            if "intro_finished" in race:
                lines.append(
                    f"minigame_intro_finished: {'yes' if race['intro_finished'] else 'no'}"
                )
            if "return_finished" in race:
                lines.append(
                    f"minigame_return_finished: {'yes' if race['return_finished'] else 'no'}"
                )
            if "results_finished" in race:
                lines.append(
                    f"minigame_results_finished: {'yes' if race['results_finished'] else 'no'}"
                )
            if "aftermath_finished" in race:
                lines.append(
                    f"minigame_aftermath_finished: {'yes' if race['aftermath_finished'] else 'no'}"
                )
            if race.get("result_girl") is not None:
                lines.append(f"minigame_result_girl: {race['result_girl']}")
                lines.append(f"minigame_result_1c2: {race['girl_1c2']}")
                lines.append(f"minigame_result_1be: {race['result_delta_1be']}")
    match = played.get("match")
    if match:
        lines.append(f"minigame_club: {match['club']}")
        lines.append(f"minigame_bank: {match['bank']}")
        lines.append(f"minigame_tier: {match['tier']}")
        lines.append(f"minigame_won: {'yes' if match['won'] else 'no'}")
        lines.append(f"minigame_beats: {','.join(str(beat) for beat in match['beats'])}")
        lines.append(f"minigame_finished: {'yes' if match['finished'] else 'no'}")
        lines.append(f"minigame_guts: {match['guts']}")
        lines.append(f"minigame_stress: {match['stress']}")
        lines.append(f"minigame_girl_1be: {match['girl_1be']}")
    festival = played.get("festival")
    if festival:
        lines.append(f"minigame_finished: {'yes' if festival['finished'] else 'no'}")
        for key, value in festival["summary"].items():
            lines.append(f"minigame_{key}: {summary_value(value)}")
        for stat, delta in festival["stat_deltas"].items():
            lines.append(f"minigame_stat_{stat}: {delta:+d}")
    for line in played.get("lines") or []:
        lines.append(
            f"minigame_line: {line['id']} language={line['language']} {line['text']}"
        )
    lines.append(
        f"dump_unchanged: {'yes' if session['dump_unchanged'] else 'no'}"
    )
    return "\n".join(lines)


def show_minigame_window(session: dict) -> None:
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("720x520+40+40")
    root.lift()

    frame = ttk.Frame(root, padding=16)
    frame.pack(fill=tk.BOTH, expand=True)
    ttk.Label(
        frame,
        text=f"{session['title']}  [{session['match']}]",
        font=("Segoe UI", 12, "bold"),
    ).pack(anchor=tk.W)

    body = ttk.Label(frame, text="", wraplength=660, justify=tk.LEFT)
    body.pack(anchor=tk.W, pady=(12, 8))
    buttons = ttk.Frame(frame)
    buttons.pack(fill=tk.X, pady=(8, 0))
    note = ttk.Label(
        frame,
        text="Dump minigame text. Sports day and folk dance run from TAIIKU.EXN. Club practice matches run from RENSYU.EXN.",
    )
    note.pack(anchor=tk.W, pady=(8, 0))
    ttk.Button(frame, text="Close", command=root.destroy).pack(anchor=tk.E, pady=(8, 0))

    def clear_buttons() -> None:
        for child in buttons.winfo_children():
            child.destroy()

    def render(played: dict) -> None:
        clear_buttons()
        chunks = [f"Minigame: {played['id']}"]
        if played["id"] == "catalogue":
            chunks.extend(game["id"] for game in played["games"])
            for game in played["games"]:
                ttk.Button(
                    buttons,
                    text=game["id"],
                    command=lambda name=game["id"]: open_game(name),
                ).pack(side=tk.LEFT, padx=4)
        elif played["id"] == "sports-day":
            chunks.append(played["prompt"]["text"])
            choices = (
                played["choices_b"] if played["menu"] == "b" else played["choices_a"]
            )
            chunks.extend(choices)
            if played.get("selected"):
                chunks.append(played["selected"])
                chunks.append(played["pad"]["text"])
                chunks.append(played["pad_ask"]["text"])
                chunks.append(played["ready"]["text"])
            elif played["menu"] == "a":
                for index, option in enumerate(played["choices_a"]):
                    ttk.Button(
                        buttons,
                        text=option,
                        command=lambda choice=index: choose_sports(choice),
                    ).pack(side=tk.LEFT, padx=4)
            elif played["menu"] == "b":
                for index, option in enumerate(played["choices_b"]):
                    ttk.Button(
                        buttons,
                        text=option,
                        command=lambda event=index: choose_event(event),
                    ).pack(side=tk.LEFT, padx=4)
            race = played.get("race")
            if race:
                chunks.append(
                    f"Race frames {race['frames']} finished={race['finished']} rank={race['rank']}"
                )
            elif played["menu"] == "b":
                chunks.append("The second sports-day menu is shown from dump text.")
        else:
            for line in played.get("lines") or []:
                chunks.append(line["text"])
            match = played.get("match")
            if match:
                result = "won" if match["won"] else "lost"
                beats = " ".join("O" if beat else "X" for beat in match["beats"])
                chunks.append(
                    f"{match['club']} practice match {result}. Beats {beats}. "
                    f"Tier {match['tier']}. Guts {match['guts']}, stress {match['stress']}."
                )
            festival = played.get("festival")
            if festival:
                chunks.append(
                    ", ".join(f"{key} {summary_value(value)}" for key, value in festival["summary"].items())
                )
            if played.get("note"):
                chunks.append(played["note"])
            if session.get("kept"):
                chunks.append(session["kept"].strip())
        body.configure(text="\n".join(chunks))

    def open_game(name: str) -> None:
        loaded = load_minigame(
            Path(session["dump"]),
            Path(session["dict"]),
            name,
            run_race=False,
            sports=session.get("sports"),
            girls=session.get("girls"),
            condition=session.get("condition"),
            seed=session.get("seed"),
            names=session.get("names"),
            partner=session.get("partner", 0),
            load_slot=session.get("loaded_slot"),
            eligible=session.get("eligible"),
            save_dir=session.get("save_dir", save_mod.DEFAULT_SAVE_DIR),
            driver=play_festival_window,
        )
        session["minigame"] = loaded["minigame"]
        if loaded["saved"] is not None:
            session["saved"] = loaded["saved"]
            session["girls"] = loaded["girls"]
        session["kept"] = keep_result(session) if played_out(loaded["minigame"]) else ""
        render(session["minigame"])

    def choose_sports(choice: int) -> None:
        loaded = load_minigame(
            Path(session["dump"]),
            Path(session["dict"]),
            "sports-day",
            choice,
            run_race=False,
            sports=session.get("sports"),
            girls=session.get("girls"),
            condition=session.get("condition"),
        )
        session["minigame"] = loaded["minigame"]
        if choice == 0:
            play_spoon_window(session)
            return
        if choice == 1:
            play_scavenger_window(session)
            return
        render(session["minigame"])

    def choose_event(event: int) -> None:
        loaded = load_minigame(
            Path(session["dump"]),
            Path(session["dict"]),
            "sports-day",
            2,
            event=event,
            run_race=False,
            sports=session.get("sports"),
            girls=session.get("girls"),
            condition=session.get("condition"),
        )
        session["minigame"] = loaded["minigame"]
        if event == 0:
            play_ninin_window(session)
            return
        if event == 1:
            play_tama_window(session)
            return
        render(session["minigame"])

    render(session["minigame"])
    root.mainloop()


def format_rewards(race: dict) -> str:
    rewards = race["rewards"]
    line = f"Finished in place {race['place']}. Every girl 1BE +{rewards['all_1be']}"
    if rewards["partner_1c2"]:
        line += (
            f", partner {race['partner']} 1BE +{rewards['partner_1be']} "
            f"1C2 +{rewards['partner_1c2']}"
        )
    return line


def played_out(played: dict) -> bool:
    """Whether a minigame finished before the menu window opened."""
    return bool(played.get("festival") or played.get("match"))


def keep_result(session: dict) -> str:
    """Save a finished event when the player asked for it with --save."""
    slot = session.get("save_slot")
    if slot is None:
        return ""
    try:
        save_minigame(session, slot)
    except (HostError, save_mod.SaveError, OSError) as exc:
        return f"  not saved: {exc}"
    return f"  saved to slot {slot}"


def play_scavenger_window(session: dict) -> None:
    import tkinter as tk
    from tkinter import ttk

    dump_path = Path(session["dump"])
    with disc.DiscImage.open(dump_path) as image:
        overlay = taiiku_mod.load_overlay(image)
    hunt = taiiku_mod.KariHunt(
        overlay, session["sports"], condition=session["condition"], girls=session["girls"]
    )
    borrow = hunt.borrow
    race = hunt.race
    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("720x420+40+40")
    root.lift()
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill=tk.BOTH, expand=True)
    status = ttk.Label(frame, text="", justify=tk.LEFT)
    status.pack(anchor=tk.W)
    canvas = tk.Canvas(frame, width=640, height=240, bg="#204020", highlightthickness=0)
    canvas.pack(pady=(8, 8))
    hint = ttk.Label(
        frame,
        text="Mash Space to run. Arrows walk to the gold square and Space picks up. Then mash Space to the line.",
    )
    hint.pack(anchor=tk.W)
    ttk.Button(frame, text="Close", command=root.destroy).pack(anchor=tk.E, pady=(8, 0))
    held = {"down": False, "tap": False, "after": None, "dirs": set()}

    def press(_event=None) -> None:
        # Key repeat sends more presses. Pad trigger fires once per press.
        held["tap"] = held["tap"] or not held["down"]
        held["down"] = True

    def release(_event=None) -> None:
        held["down"] = False

    def press_dir(name: str):
        def handler(_event=None) -> None:
            held["dirs"].add(name)

        return handler

    def release_dir(name: str):
        def handler(_event=None) -> None:
            held["dirs"].discard(name)

        return handler

    root.bind("<KeyPress-space>", press)
    root.bind("<KeyRelease-space>", release)
    for key, name in (("Left", "left"), ("Right", "right"), ("Up", "up"), ("Down", "down")):
        root.bind(f"<KeyPress-{key}>", press_dir(name))
        root.bind(f"<KeyRelease-{key}>", release_dir(name))
    root.focus_force()

    def borrow_held() -> int:
        mask = 0
        if "left" in held["dirs"]:
            mask |= taiiku_mod.PAD_LEFT
        if "right" in held["dirs"]:
            mask |= taiiku_mod.PAD_RIGHT
        if "up" in held["dirs"]:
            mask |= taiiku_mod.PAD_UP
        if "down" in held["dirs"]:
            mask |= taiiku_mod.PAD_DOWN
        return mask

    def draw_borrow() -> None:
        # Squares sit where `kari_pickup_slot` looks: 32 wide, rows going up.
        canvas.delete("all")
        for row, (top, bottom) in enumerate(((-48, 10), (-64, -48), (-80, -64))):
            for column in range(10):
                x = column * 64
                fill = "#c9a227" if row * 10 + column == borrow.target else "#2f5d2f"
                canvas.create_rectangle(
                    x, 220 + top * 2, x + 64, 220 + bottom * 2, fill=fill, outline="#d0d0d0"
                )
        px = 320 + (borrow.player_x + 11) * 2
        py = 220 + min(borrow.player_y, 6) * 2
        canvas.create_oval(px - 8, py - 8, px + 8, py + 8, fill="#f2d16b")

    def draw() -> None:
        canvas.delete("all")
        for lane, runner in enumerate(race.runners):
            y = 40 + lane * 48
            canvas.create_rectangle(20, y, 620, y + 28, fill="#2f5d2f", outline="")
            x = 40 + max(0, runner.y + 160) * 2
            canvas.create_oval(x, y + 4, x + 20, y + 24, fill="#f2d16b" if lane == 0 else "#d0d0d0")
        finish = 40 + max(0, race.finish_x[0] + 160)
        canvas.create_line(finish, 20, finish, 220, fill="white")

    def step() -> None:
        trig = taiiku_mod.PAD_ACTION if held["tap"] else 0
        held["tap"] = False
        pad = trig if hunt.phase in ("intro_run", "return_run") else 0
        snap = hunt.tick(borrow_held(), trig if hunt.phase == "borrow" else 0, pad)
        if snap["phase"] == "borrow" and snap["borrow_state"] != 0:
            status.configure(
                text=(
                    f"Scavenger borrow  frame {snap['frames']}  "
                    f"x {snap['player_x']}  y {snap['player_y_walk']}  "
                    f"slot {snap['borrow_target']}  scroll {snap['scroll']}"
                )
            )
            draw_borrow()
        else:
            status.configure(
                text=(
                    f"Scavenger {snap['phase']}  frame {snap['frames']}  "
                    f"y {snap['player_y']}  scroll {snap['scroll']}  "
                    f"rank {snap['rank']}"
                )
            )
            draw()
        if snap["finished"]:
            extra = ""
            if snap.get("result_girl") is not None:
                extra = (
                    f"  girl {snap['result_girl']}  "
                    f"1C2 {snap['girl_1c2']}  1BE +{snap['result_delta_1be']}"
                )
            status.configure(text=status.cget("text") + extra + "  finished" + keep_result(session))
            return
        held["after"] = root.after(16, step)

    def close_race() -> None:
        if held["after"] is not None:
            root.after_cancel(held["after"])
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_race)
    step()
    root.mainloop()


def play_spoon_window(session: dict) -> None:
    import tkinter as tk
    from tkinter import ttk

    dump_path = Path(session["dump"])
    with disc.DiscImage.open(dump_path) as image:
        overlay = taiiku_mod.load_overlay(image)
    race = taiiku_mod.SpoonRace(
        overlay, session["sports"], condition=session["condition"], girls=session["girls"]
    )
    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("720x420+40+40")
    root.lift()
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill=tk.BOTH, expand=True)
    status = ttk.Label(frame, text="", justify=tk.LEFT)
    status.pack(anchor=tk.W)
    canvas = tk.Canvas(frame, width=640, height=240, bg="#204020", highlightthickness=0)
    canvas.pack(pady=(8, 8))
    ttk.Label(
        frame,
        text="Tap Space to run. Hold Right when the ball slides right, and Left when it slides left.",
    ).pack(anchor=tk.W)
    ttk.Button(frame, text="Close", command=root.destroy).pack(anchor=tk.E, pady=(8, 0))
    held = {"space": False, "tap": False, "left": False, "right": False, "after": None}

    def press_space(_event=None) -> None:
        held["tap"] = held["tap"] or not held["space"]
        held["space"] = True

    def release_space(_event=None) -> None:
        held["space"] = False

    def press_left(_event=None) -> None:
        held["left"] = True

    def release_left(_event=None) -> None:
        held["left"] = False

    def press_right(_event=None) -> None:
        held["right"] = True

    def release_right(_event=None) -> None:
        held["right"] = False

    root.bind("<KeyPress-space>", press_space)
    root.bind("<KeyRelease-space>", release_space)
    root.bind("<KeyPress-Left>", press_left)
    root.bind("<KeyRelease-Left>", release_left)
    root.bind("<KeyPress-Right>", press_right)
    root.bind("<KeyRelease-Right>", release_right)
    root.focus_force()

    def draw() -> None:
        canvas.delete("all")
        for lane, runner in enumerate(race.runners):
            y = 40 + lane * 48
            canvas.create_rectangle(20, y, 620, y + 28, fill="#2f5d2f", outline="")
            x = 40 + max(0, runner.y + 160) * 2
            canvas.create_oval(x, y + 4, x + 20, y + 24, fill="#f2d16b" if lane == 0 else "#d0d0d0")
            ball = race.balls[lane]
            bx = x + 10 + (race.ball_x(lane) - taiiku_mod.SPOON_CENTRE)
            by = y + 22 if ball.state else y - 6
            canvas.create_oval(bx - 4, by - 4, bx + 4, by + 4, fill="#d05050")
        # Balance bar: the ball drops past either end.
        canvas.create_rectangle(220, 226, 420, 236, fill="#183018", outline="#d0d0d0")
        ball = race.balls[0]
        if ball.state:
            canvas.create_text(320, 231, text="Dropped", fill="white")
        else:
            _shift, low, high = taiiku_mod.SPOON_NEUTRAL
            mark = 220 + 200 * (ball.offset - low) // (high - low)
            canvas.create_oval(mark - 6, 225, mark + 6, 237, fill="#d05050")
        finish = 40 + max(0, race.finish_x[0] + 160)
        canvas.create_line(finish, 20, finish, 220, fill="white")

    def step() -> None:
        pad_trig = taiiku_mod.PAD_ACTION if held["tap"] else 0
        held["tap"] = False
        pad_held = 0
        if held["left"]:
            pad_held |= taiiku_mod.PAD_MASK_5
        if held["right"]:
            pad_held |= taiiku_mod.PAD_MASK_A
        snap = race.tick(pad_trig, pad_held)
        status.configure(
            text=(
                f"Spoon relay  frame {snap['frames']}  y {snap['player_y']}  "
                f"scroll {snap['scroll']}  drops {snap['drops'][0]}  rank {snap['rank']}"
            )
        )
        draw()
        if snap["finished"]:
            status.configure(
                text=status.cget("text") + "\n" + format_rewards(snap) + keep_result(session)
            )
            return
        held["after"] = root.after(16, step)

    def close_race() -> None:
        if held["after"] is not None:
            root.after_cancel(held["after"])
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_race)
    step()
    root.mainloop()


def play_ninin_window(session: dict) -> None:
    import tkinter as tk
    from tkinter import ttk

    dump_path = Path(session["dump"])
    with disc.DiscImage.open(dump_path) as image:
        overlay = taiiku_mod.load_overlay(image)
    race = taiiku_mod.NininRace(
        overlay, session["sports"], condition=session["condition"], girls=session["girls"]
    )
    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("720x420+40+40")
    root.lift()
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill=tk.BOTH, expand=True)
    status = ttk.Label(frame, text="", justify=tk.LEFT)
    status.pack(anchor=tk.W)
    canvas = tk.Canvas(frame, width=640, height=240, bg="#204020", highlightthickness=0)
    canvas.pack(pady=(8, 8))
    ttk.Label(
        frame,
        text="Tap once per step: Left, then Right. The wrong foot makes the pair stumble.",
    ).pack(anchor=tk.W)
    ttk.Button(frame, text="Close", command=root.destroy).pack(anchor=tk.E, pady=(8, 0))
    held = {"left": False, "right": False, "pad": 0, "after": None}

    def press_left(_event=None) -> None:
        if not held["left"]:
            held["pad"] |= taiiku_mod.PAD_MASK_5
        held["left"] = True

    def release_left(_event=None) -> None:
        held["left"] = False

    def press_right(_event=None) -> None:
        if not held["right"]:
            held["pad"] |= taiiku_mod.PAD_MASK_A
        held["right"] = True

    def release_right(_event=None) -> None:
        held["right"] = False

    root.bind("<KeyPress-Left>", press_left)
    root.bind("<KeyRelease-Left>", release_left)
    root.bind("<KeyPress-Right>", press_right)
    root.bind("<KeyRelease-Right>", release_right)
    root.focus_force()

    def draw() -> None:
        canvas.delete("all")
        lanes = [("player", race.y)] + [(f"cpu{index}", cpu.y) for index, cpu in enumerate(race.cpus)]
        for lane, (_name, y) in enumerate(lanes):
            row = 40 + lane * 48
            canvas.create_rectangle(20, row, 620, row + 28, fill="#2f5d2f", outline="")
            x = 40 + max(0, y + 160) * 2
            canvas.create_oval(x, row + 4, x + 20, row + 24, fill="#f2d16b" if lane == 0 else "#d0d0d0")
        finish = 40 + max(0, race.finish_x[0] + 160)
        canvas.create_line(finish, 20, finish, 220, fill="white")

    def step() -> None:
        snap = race.tick(held["pad"])
        held["pad"] = 0
        foot = "Left" if 2 <= snap["state"] <= 5 else "Right" if 6 <= snap["state"] <= 9 else "-"
        status.configure(
            text=(
                f"Three-legged  frame {snap['frames']}  y {snap['player_y']}  "
                f"scroll {snap['scroll']}  next foot {foot}  rank {snap['rank']}"
            )
        )
        draw()
        if snap["finished"]:
            status.configure(
                text=status.cget("text") + "\n" + format_rewards(snap) + keep_result(session)
            )
            return
        held["after"] = root.after(16, step)

    def close_race() -> None:
        if held["after"] is not None:
            root.after_cancel(held["after"])
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_race)
    step()
    root.mainloop()


def play_tama_window(session: dict) -> None:
    import tkinter as tk
    from tkinter import ttk

    with disc.DiscImage.open(Path(session["dump"])) as image:
        overlay = taiiku_mod.load_overlay(image)
        table = tama_mod.load_rsin_table(image)
    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("720x560+40+40")
    root.lift()
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill=tk.BOTH, expand=True)
    status = ttk.Label(frame, text="Choose your partner.", justify=tk.LEFT, wraplength=680)
    status.pack(anchor=tk.W)
    partners = ttk.Frame(frame)
    partners.pack(anchor=tk.W, pady=(8, 0))
    canvas = tk.Canvas(frame, width=640, height=360, bg="#204020", highlightthickness=0)
    canvas.pack(pady=(8, 8))
    ttk.Label(
        frame,
        text="Stand behind the ball with the arrows and tap Space to push. Keep it off both edges.",
    ).pack(anchor=tk.W)
    keys = {
        "Left": taiiku_mod.PAD_LEFT,
        "Right": taiiku_mod.PAD_RIGHT,
        "Up": taiiku_mod.PAD_UP,
        "Down": taiiku_mod.PAD_DOWN,
    }
    held = set()
    state = {"race": None, "tap": 0, "after": None}

    def press_push(_event=None) -> None:
        # Key repeat sends more presses. Pad trigger fires once per press.
        if "space" not in held:
            state["tap"] = taiiku_mod.PAD_ACTION
        held.add("space")

    root.bind("<KeyPress-space>", press_push)
    root.bind("<KeyRelease-space>", lambda _event: held.discard("space"))
    for key in keys:
        root.bind(f"<KeyPress-{key}>", lambda _event, key=key: held.add(key))
        root.bind(f"<KeyRelease-{key}>", lambda _event, key=key: held.discard(key))

    def draw(race: tama_mod.TamaRace) -> None:
        canvas.delete("all")
        for lane, dist in enumerate([race.travelled] + [high >> 16 for high in race.rivals]):
            y = 10 + lane * 12
            canvas.create_rectangle(20, y, 620, y + 8, fill="#183018", outline="")
            width = 600 * min(max(dist, 0), tama_mod.GOAL) // tama_mod.GOAL
            fill = "#f2d16b" if lane == 0 else "#d0d0d0"
            canvas.create_rectangle(20, y, 20 + width, y + 8, fill=fill, outline="")
        # Screen pixels at double size, with the original centre at 320, 220.
        canvas.create_rectangle(64, 64, 576, 350, fill="#2f5d2f", outline="#d0d0d0")
        x, y = 320 + race.ball_x * 2, 220 + race.ball_y * 2
        canvas.create_oval(x - 100, y - 150, x + 100, y + 30, fill="#d05050", outline="white")
        for px, py, fill in ((race.px, race.py, "#e89ac0"), (race.x, race.y, "#f2d16b")):
            x, y = 320 + px * 2, 220 + py * 2
            canvas.create_oval(x - 12, y - 12, x + 12, y + 12, fill=fill)
        if race.rail:
            canvas.create_text(320 + race.banner * 2, 100, text="Off the course", fill="white")

    def step() -> None:
        race = state["race"]
        mask = 0
        for key, bit in keys.items():
            if key in held:
                mask |= bit
        snap = race.tick(mask, state["tap"])
        state["tap"] = 0
        draw(race)
        if snap["finished"]:
            status.configure(text=format_rewards(snap) + keep_result(session))
            return
        text = f"Ball rolling  {snap['phase']}  distance {snap['scroll']} of {tama_mod.GOAL}"
        if snap["place"]:
            text += f"  place {snap['place']}"
        status.configure(text=text)
        state["after"] = root.after(16, step)

    def begin(partner: int) -> None:
        partners.destroy()
        state["race"] = tama_mod.TamaRace(
            overlay, table, session["sports"], session["condition"], partner, session["girls"]
        )
        root.focus_force()
        step()

    def close_race() -> None:
        if state["after"] is not None:
            root.after_cancel(state["after"])
        root.destroy()

    ttk.Button(frame, text="Close", command=close_race).pack(anchor=tk.E, pady=(8, 0))
    root.protocol("WM_DELETE_WINDOW", close_race)
    ready = [girl for girl in range(tama_mod.PARTNER_COUNT) if session["girls"][girl].get("eligible")]
    if len(ready) == 1:
        begin(ready[0])
    else:
        for girl in ready:
            ttk.Button(
                partners,
                text="Shiori" if girl == 0 else f"Girl {girl}",
                width=8,
                command=lambda girl=girl: begin(girl),
            ).grid(row=girl // 6, column=girl % 6, padx=2, pady=2)
    root.mainloop()


FESTIVAL_KEYS = {
    "Left": 0x8000,
    "Right": 0x2000,
    "Up": 0x1000,
    "Down": 0x4000,
    "z": 0x80,
    "x": 0x40,
    "c": 0x20,
    "v": 0x10,
    "space": 0x20,
}


def play_festival_window(ctx, game) -> None:
    """Drive one frame-stepped festival minigame from the keyboard."""
    import tkinter as tk
    from tkinter import ttk

    scale = 2
    root = tk.Tk()
    root.title(f"Tokimeki Memorial: Forever with You — {game.title}")
    root.geometry("+40+40")
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill=tk.BOTH, expand=True)
    status = ttk.Label(frame, text=game.status(), justify=tk.LEFT, wraplength=game.width * scale)
    status.pack(anchor=tk.W)
    canvas = tk.Canvas(
        frame, width=game.width * scale, height=game.height * scale, bg="#101828", highlightthickness=0
    )
    canvas.pack(pady=8)
    ttk.Label(frame, text=game.controls, wraplength=game.width * scale).pack(anchor=tk.W)
    keys = {**FESTIVAL_KEYS, **getattr(game, "keys", {})}
    held: set[str] = set()
    state = {"after": None, "tap": 0, "started": False}
    shown = len(ctx.lines)
    intro = "\n".join(line["text"] for line in ctx.lines)
    if intro:
        canvas.create_text(
            game.width, game.height, text=intro + "\n\nPress Enter to start.",
            fill="white", width=game.width * scale - 40, justify=tk.LEFT,
        )

    def press(event) -> None:
        key = event.keysym if event.keysym in keys else event.keysym.lower()
        if event.keysym == "Return" and not state["started"]:
            begin()
        elif key in keys:
            if key not in held:
                state["tap"] |= keys[key]
            held.add(key)

    def release(event) -> None:
        key = event.keysym if event.keysym in keys else event.keysym.lower()
        held.discard(key)

    root.bind("<KeyPress>", press)
    root.bind("<KeyRelease>", release)

    def step() -> None:
        mask = state["tap"]
        state["tap"] = 0
        for key in held:
            mask |= keys[key]
        game.tick(mask)
        canvas.delete("all")
        for x, y, size, colour in game.sprites():
            canvas.create_oval(
                (x - size) * scale, (y - size) * scale, (x + size) * scale, (y + size) * scale,
                fill=colour, outline="",
            )
        captions = getattr(game, "captions", None)
        for x, y, text, colour in captions() if captions else ():
            canvas.create_text(
                x * scale, y * scale, text=text, fill=colour,
                font=("TkDefaultFont", 13), width=game.width * scale - 40,
            )
        status.configure(text=game.status())
        if game.finished:
            after = "" if captions else "\n".join(line["text"] for line in ctx.lines[shown:])
            canvas.create_text(
                game.width, game.height, text="Finished\n\n" + after if after else "Finished",
                fill="white", font=("TkDefaultFont", 14 if after else 20), width=game.width * scale - 40,
            )
            state["after"] = None
            return
        state["after"] = root.after(16, step)

    def begin() -> None:
        state["started"] = True
        root.focus_force()
        step()

    def close() -> None:
        if state["after"] is not None:
            root.after_cancel(state["after"])
        root.destroy()

    ttk.Button(frame, text="Close", command=close, takefocus=False).pack(anchor=tk.E, pady=(8, 0))
    root.protocol("WM_DELETE_WINDOW", close)
    if not intro:
        begin()
    root.mainloop()


def pick_festival_window(ctx, options: list[int], labels: list[str]) -> int | None:
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("+40+40")
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill=tk.BOTH, expand=True)
    prompt = ctx.lines[-1]["text"] if ctx.lines else "Choose."
    ttk.Label(frame, text=prompt, wraplength=480).pack(anchor=tk.W, pady=(0, 8))
    grid = ttk.Frame(frame)
    grid.pack(anchor=tk.W)
    chosen = {"value": None}

    def choose(value: int) -> None:
        chosen["value"] = value
        root.destroy()

    for index, (value, label) in enumerate(zip(options, labels)):
        ttk.Button(grid, text=label, command=lambda value=value: choose(value)).grid(
            row=index % 3, column=index // 3, padx=4, pady=4, sticky="ew"
        )
    root.mainloop()
    return chosen["value"]


play_festival_window.pick = pick_festival_window


def photo_from_graphics(graphics: dict, zoom: int = 2):
    import tkinter as tk

    image = tk.PhotoImage(data=gfx.ppm_bytes(graphics), format="PPM")
    if zoom != 1:
        image = image.zoom(zoom, zoom)
    return image


def format_boot(session: dict) -> str:
    booted = session["boot"]
    exe_info = booted["exe"]
    lines = [
        f"match: {session['match']}",
        f"title: {session['title']}",
        f"dict: {session['dict']}",
        f"cnf_boot: {booted['cnf']['boot']}",
        f"exe: {exe_info['path']} lba={exe_info['lba']} size={exe_info['size']}",
        f"pc0: {exe_info['pc0']}",
        f"t_addr: {exe_info['t_addr']}",
        f"t_size: {exe_info['t_size']}",
        f"stack: {exe_info['stack']}",
        f"mapped: {'yes' if exe_info['mapped'] else 'no'}",
        f"screen: {booted['screen']}",
        f"memory_card: {booted['memory_card']['id']} language={booted['memory_card']['language']}",
        f"memory_card_text: {booted['memory_card']['text']}",
    ]
    for opening in booted["opening_files"]:
        lines.append(
            f"opening_file: {opening['path']} lba={opening['lba']} size={opening['size']}"
        )
    audio = session.get("audio")
    if audio:
        konami = audio["konami"]
        opening_movie = audio["opening"]
        lines.append(
            f"movie: {konami['path']} {konami['width']}x{konami['height']} frames={konami['frames']}"
        )
        lines.append(
            f"movie: {opening_movie['path']} {opening_movie['width']}x{opening_movie['height']} frames={opening_movie['frames']}"
        )
        lines.extend(format_clip("title_audio", audio["title"]))
        lines.append(f"audio_map: {audio['mapping']}")
    if booted["screen"] == "title":
        for action in booted["title_actions"]:
            lines.append(f"title_action: {action}")
    for prompt in booted["prompts"]:
        lines.append(
            f"prompt: {prompt['id']} language={prompt['language']} {prompt['text']}"
        )
    if booted["intro"]:
        lines.append(f"surname: {booted['surname']}")
        lines.append(f"given_name: {booted['given_name']}")
        lines.append(f"nickname: {booted['nickname']}")
        lines.append(f"full_name: {booted['full_name']}")
        for unit in booted["intro"]:
            lines.append(f"intro: {unit['id']} language={unit['language']}")
            for page_index, page in enumerate(unit["pages"], start=1):
                lines.append(f"page {page_index}:")
                lines.extend(page)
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
    zoom = 2

    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("720x620+40+40")
    root.lift()

    frame = ttk.Frame(root, padding=12)
    frame.pack(fill=tk.BOTH, expand=True)

    ttk.Label(
        frame,
        text=f"{session['title']}  [{session['match']}]",
        font=("Segoe UI", 12, "bold"),
    ).pack(anchor=tk.W)
    speaker = ttk.Label(frame, text=played["speaker"], font=("Segoe UI", 12, "bold"))
    speaker.pack(anchor=tk.W, pady=(4, 2))
    status = ttk.Label(frame, text="")
    status.pack(anchor=tk.W)

    canvas = tk.Canvas(frame, width=320 * zoom, height=240 * zoom, highlightthickness=0)
    canvas.pack(pady=(8, 8))
    photo = photo_from_graphics(session["graphics"], zoom)
    canvas.photo = photo
    canvas.create_image(0, 0, image=photo, anchor=tk.NW)
    text_id = canvas.create_text(
        28 * zoom,
        192 * zoom,
        text="",
        fill="#d8f0d0",
        font=("Segoe UI", 11),
        width=250 * zoom,
        anchor=tk.NW,
    )

    buttons = ttk.Frame(frame)
    buttons.pack(fill=tk.X)
    footer = ttk.Label(frame, text="Dump unchanged. Advance with Next or a choice.")
    footer.pack(anchor=tk.W, pady=(8, 0))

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
        if state["finished"]:
            speaker.configure(text=played["speaker"])
            status.configure(text="Scene complete.")
            canvas.itemconfigure(text_id, text="The scene is finished.")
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
        canvas.itemconfigure(text_id, text="\n".join(page))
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

    def play_scene_sound() -> None:
        audio = session.get("audio")
        if not audio:
            return
        sound.play_wav(audio["bgm"]["wav"])

    def close_scene() -> None:
        sound.stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_scene)
    root.bind("<Return>", lambda _event: advance())
    root.bind("<space>", lambda _event: advance())
    play_scene_sound()
    render()
    root.mainloop()


HUB_COMMAND_LABELS = (
    ("humanities", "Humanities"),
    ("science", "Science"),
    ("arts", "Arts"),
    ("sports", "Sports"),
    ("club", "Club"),
    ("play", "Play"),
    ("fashion", "Fashion"),
    ("rest", "Rest"),
)


def pick_slot(parent, session: dict, title: str, saving: bool) -> int | None:
    """Show the 15 save slots and return the chosen one."""
    import tkinter as tk
    from tkinter import ttk

    rows = {row["slot"]: row for row in save_mod.list_saves(session["save_dir"], session["match"])}
    chosen: dict = {"slot": None}
    window = tk.Toplevel(parent)
    window.title(title)
    window.transient(parent)
    ttk.Label(window, text=title, padding=8).pack(anchor=tk.W)

    def take(slot: int) -> None:
        chosen["slot"] = slot
        window.destroy()

    for slot in range(1, save_mod.SLOT_COUNT + 1):
        row = rows.get(slot)
        if row is None:
            text = f"{slot:2d}  (empty)"
        elif "error" in row:
            text = f"{slot:2d}  {row['error']}"
        else:
            text = f"{slot:2d}  {row['date']}  {row['name']} ({row['nickname']})"
        usable = saving or (row is not None and "error" not in row)
        ttk.Button(
            window,
            text=text,
            command=lambda value=slot: take(value),
            state=tk.NORMAL if usable else tk.DISABLED,
        ).pack(fill=tk.X, padx=8, pady=1)
    ttk.Button(window, text="Cancel", command=window.destroy).pack(anchor=tk.E, padx=8, pady=8)
    window.grab_set()
    parent.wait_window(window)
    return chosen["slot"]


def show_hub_window(session: dict) -> None:
    import tkinter as tk
    from tkinter import messagebox, ttk

    zoom = 2
    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("760x790+40+40")
    root.lift()

    frame = ttk.Frame(root, padding=12)
    frame.pack(fill=tk.BOTH, expand=True)
    ttk.Label(
        frame,
        text=f"{session['title']}  [{session['match']}]",
        font=("Segoe UI", 12, "bold"),
    ).pack(anchor=tk.W)
    date_label = ttk.Label(frame, text="")
    date_label.pack(anchor=tk.W, pady=(4, 2))

    canvas = tk.Canvas(frame, width=320 * zoom, height=240 * zoom, highlightthickness=0)
    canvas.pack(pady=(8, 8))
    prompt = canvas.create_text(
        28 * zoom,
        188 * zoom,
        text="",
        fill="#d8f0d0",
        font=("Segoe UI", 11),
        width=250 * zoom,
        anchor=tk.NW,
    )
    status = ttk.Label(frame, text="")
    status.pack(anchor=tk.W)
    buttons = ttk.Frame(frame)
    buttons.pack(fill=tk.X, pady=(8, 0))

    def render() -> None:
        hub = session["hub"]
        photo = photo_from_graphics(session["graphics"], zoom)
        canvas.photo = photo
        canvas.delete("screen")
        canvas.create_image(0, 0, image=photo, anchor=tk.NW, tags="screen")
        canvas.tag_raise(prompt)
        canvas.itemconfigure(prompt, text=hub["prompt"]["text"])
        profile = hub["profile"]
        who = f"  {profile['surname']} {profile['given_name']}" if profile else ""
        date_label.configure(
            text=f"Hub  {hub['date']}  {hub['weekday_key']}{who}"
        )
        shown = "  ".join(
            f"{hub['stat_labels'][name]['text']} {value}"
            for name, value in hub["stats"].items()
        )
        extra = ""
        if hub.get("last_command"):
            extra = f"  last {hub['last_command']}"
        status.configure(text=shown + extra)

    def open_sports_day() -> None:
        if not session["hub"]["sports_day"]:
            return
        root.withdraw()
        played = start_hub_sports_day(session)
        show_minigame_window(played)
        finish_hub_sports_day(session, played.get("girls"))
        root.deiconify()
        render()

    def choose(command: str) -> None:
        apply_hub_commands(session, [command])
        render()
        open_sports_day()

    def save_game() -> None:
        labels = session["hub"]["save_labels"]
        slot = pick_slot(root, session, labels["save_prompt"]["text"], saving=True)
        if slot is None:
            return
        if save_mod.slot_path(session["save_dir"], slot).is_file() and not messagebox.askyesno(
            labels["save"]["text"], f"Replace the save in slot {slot}?", parent=root
        ):
            return
        try:
            save_hub(session, slot)
        except (save_mod.SaveError, OSError) as exc:
            messagebox.showerror(labels["save"]["text"], str(exc), parent=root)
            return
        status.configure(text=f"Saved to slot {slot}.")

    def load_game() -> None:
        labels = session["hub"]["save_labels"]
        slot = pick_slot(root, session, labels["load_prompt"]["text"], saving=False)
        if slot is None or not messagebox.askyesno(
            labels["load"]["text"], labels["continue_prompt"]["text"], parent=root
        ):
            return
        try:
            load_hub_slot(session, slot)
        except (save_mod.SaveError, OSError) as exc:
            messagebox.showerror(labels["load"]["text"], str(exc), parent=root)
            return
        render()

    for index, (command, label) in enumerate(HUB_COMMAND_LABELS):
        ttk.Button(
            buttons,
            text=label,
            command=lambda chosen=command: choose(chosen),
        ).grid(row=index // 4, column=index % 4, padx=4, pady=4, sticky=tk.EW)
    for column in range(4):
        buttons.columnconfigure(column, weight=1)
    files = ttk.Frame(frame)
    files.pack(fill=tk.X, pady=(4, 0))
    save_button = ttk.Button(files, text=session["hub"]["save_labels"]["save"]["text"], command=save_game)
    save_button.pack(side=tk.LEFT, padx=4)
    if not session["hub"]["profile"]:
        save_button.configure(state=tk.DISABLED)
    ttk.Button(
        files, text=session["hub"]["save_labels"]["load"]["text"], command=load_game
    ).pack(side=tk.LEFT, padx=4)
    ttk.Label(
        frame,
        text="Dump art from the player's disc. Night bedroom lighting is not Confirmed.",
    ).pack(anchor=tk.W, pady=(8, 0))
    ttk.Button(frame, text="Close", command=root.destroy).pack(anchor=tk.E, pady=(8, 0))
    render()
    if session["hub"]["sports_day"]:
        root.after(0, open_sports_day)
    root.mainloop()


def show_boot_window(session: dict) -> dict | None:
    """Run title and name entry. Return the hub request, or None when closed."""
    import tkinter as tk
    from tkinter import messagebox, ttk

    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("760x520+40+40")
    root.lift()

    frame = ttk.Frame(root, padding=16)
    frame.pack(fill=tk.BOTH, expand=True)

    ttk.Label(
        frame,
        text=f"{session['title']}  [{session['match']}]",
        font=("Segoe UI", 12, "bold"),
    ).pack(anchor=tk.W)
    status = ttk.Label(frame, text="")
    status.pack(anchor=tk.W, pady=(8, 4))
    body = tk.Text(frame, wrap=tk.WORD, font=("Segoe UI", 14), height=10)
    body.pack(fill=tk.BOTH, expand=True, pady=(8, 8))
    form = ttk.Frame(frame)
    form.pack(fill=tk.X)
    buttons = ttk.Frame(frame)
    buttons.pack(fill=tk.X, pady=(8, 0))
    footer = ttk.Label(
        frame,
        text="Dump unchanged. Play movies from the title screen.",
    )
    footer.pack(anchor=tk.W, pady=(12, 0))

    state = {
        "session": session,
        "page_index": 0,
        "intro_index": 0,
        "fields": {},
        "names": {},
        "result": None,
    }

    def clear(widget) -> None:
        for child in widget.winfo_children():
            child.destroy()

    def set_body(text: str) -> None:
        body.configure(state=tk.NORMAL)
        body.delete("1.0", tk.END)
        body.insert("1.0", text)
        body.configure(state=tk.DISABLED)

    def show_title() -> None:
        clear(form)
        clear(buttons)
        booted = state["session"]["boot"]
        status.configure(text="Title")
        movies = ", ".join(item["path"] for item in booted["opening_files"])
        set_body(
            f"{booted['memory_card']['text']}\n\n"
            f"Executable {booted['exe']['path']} loaded at {booted['exe']['t_addr']}.\n"
            f"Opening files present: {movies}."
        )
        ttk.Button(buttons, text="Game start", command=start_game).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        if save_mod.list_saves(session["save_dir"], session["match"]):
            ttk.Button(buttons, text="Continue", command=continue_game).pack(
                side=tk.LEFT, padx=(0, 8)
            )
        ttk.Button(buttons, text="Play movies", command=play_opening_movies).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Button(buttons, text="Options", command=show_options).pack(side=tk.LEFT)
        title_audio = state["session"].get("audio", {}).get("title")
        if title_audio:
            sound.play_wav(title_audio["wav"])

    def show_options() -> None:
        clear(form)
        clear(buttons)
        overlay = state["session"]["boot"]["options_overlay"]
        status.configure(text="Options")
        set_body(
            f"{overlay['path']} is on the dump. The options screen comes later."
        )
        ttk.Button(buttons, text="Back", command=show_title).pack(side=tk.RIGHT)

    def play_opening_movies() -> None:
        sound.stop()
        play_movie_sequence(
            Path(state["session"]["dump"]),
            ["konami", "open"],
        )

    def finish(result: dict) -> None:
        state["result"] = result
        close_boot()

    def continue_game() -> None:
        slot = pick_slot(root, session, "Continue", saving=False)
        if slot is not None:
            finish({"load_slot": slot})

    def start_game() -> None:
        sound.stop()
        state["session"] = continue_boot(state["session"], started=True)
        show_name_entry()

    def show_name_entry() -> None:
        clear(form)
        clear(buttons)
        booted = state["session"]["boot"]
        status.configure(text="Name entry")
        prompt_text = "\n".join(item["text"] for item in booted["prompts"])
        set_body(prompt_text)
        labels = ("Surname", "Given name", "Nickname")
        defaults = (DEFAULT_SURNAME, DEFAULT_GIVEN_NAME, DEFAULT_GIVEN_NAME)
        state["fields"] = {}
        for label, default in zip(labels, defaults):
            row = ttk.Frame(form)
            row.pack(fill=tk.X, pady=2)
            ttk.Label(row, text=label, width=12).pack(side=tk.LEFT)
            entry = ttk.Entry(row)
            entry.insert(0, default)
            entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
            state["fields"][label] = entry
        blood_types = ("", *player.BLOOD_TYPES)
        for label in ("Your birthday", "Shiori's birthday"):
            row = ttk.Frame(form)
            row.pack(fill=tk.X, pady=2)
            ttk.Label(row, text=label, width=16).pack(side=tk.LEFT)
            entry = ttk.Entry(row, width=8)
            entry.pack(side=tk.LEFT)
            ttk.Label(row, text="MM-DD   Blood type").pack(side=tk.LEFT, padx=6)
            blood = ttk.Combobox(row, values=blood_types, width=4, state="readonly")
            blood.pack(side=tk.LEFT)
            ttk.Label(row, text="blank picks one at random").pack(side=tk.LEFT, padx=6)
            state["fields"][label] = (entry, blood)
        ttk.Button(buttons, text="Confirm", command=confirm_names).pack(side=tk.RIGHT)

    def confirm_names() -> None:
        surname = state["fields"]["Surname"].get()
        given_name = state["fields"]["Given name"].get()
        nickname = state["fields"]["Nickname"].get()
        names = {}
        try:
            for label, prefix in (("Your birthday", ""), ("Shiori's birthday", "shiori_")):
                entry, blood = state["fields"][label]
                text = entry.get().strip()
                names[f"{prefix}birthday"] = player.parse_birthday(text) if text else None
                names[f"{prefix}blood"] = blood.get() or None
        except player.PlayerError as exc:
            messagebox.showerror("Name entry", str(exc), parent=root)
            return
        # Settle empty fields now so the narration and the save agree.
        with disc.DiscImage.open(Path(session["dump"])) as image:
            profile = player.make_profile(
                player.load_tables(image),
                stats_mod.new_rng(),
                surname=surname,
                given_name=given_name,
                nickname=nickname,
                **names,
            )
        state["names"] = profile
        surname, given_name, nickname = (
            profile[key] for key in ("surname", "given_name", "nickname")
        )
        state["session"] = continue_boot(
            state["session"],
            started=True,
            surname=surname,
            given_name=given_name,
            nickname=nickname,
        )
        state["intro_index"] = 0
        state["page_index"] = 0
        show_intro()

    def show_intro() -> None:
        clear(form)
        clear(buttons)
        booted = state["session"]["boot"]
        if booted["screen"] != "opening":
            show_name_entry()
            return
        units = booted["intro"]
        unit = units[state["intro_index"]]
        pages = unit["pages"] or [[]]
        page = pages[state["page_index"]]
        status.configure(
            text=(
                f"Opening {unit['id']}  language={unit['language']}  "
                f"page {state['page_index'] + 1}/{len(pages)}"
            )
        )
        set_body("\n".join(page))
        ttk.Button(buttons, text="Next", command=advance_intro).pack(side=tk.RIGHT)

    def advance_intro() -> None:
        booted = state["session"]["boot"]
        units = booted["intro"]
        unit = units[state["intro_index"]]
        if state["page_index"] < len(unit["pages"]) - 1:
            state["page_index"] += 1
            show_intro()
            return
        if state["intro_index"] < len(units) - 1:
            state["intro_index"] += 1
            state["page_index"] = 0
            show_intro()
            return
        clear(form)
        clear(buttons)
        status.configure(text="Opening complete")
        set_body("The opening narration is finished.")
        ttk.Button(buttons, text="Close", command=root.destroy).pack(side=tk.RIGHT)
        ttk.Button(
            buttons, text="Start", command=lambda: finish({"names": state["names"]})
        ).pack(side=tk.RIGHT, padx=(0, 8))

    def on_advance(_event=None) -> None:
        screen = state["session"]["boot"]["screen"]
        if screen == "opening":
            advance_intro()
        elif screen == "name_entry":
            confirm_names()

    root.bind("<Return>", on_advance)
    root.bind("<space>", lambda _event: on_advance() if state["session"]["boot"]["screen"] == "opening" else None)
    def close_boot() -> None:
        sound.stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_boot)
    show_title()
    root.mainloop()
    return state["result"]


def photo_from_rgb(frame: dict, zoom: int = 2):
    import tkinter as tk

    image = tk.PhotoImage(
        data=gfx.ppm_bytes(
            {
                "width": frame["width"],
                "height": frame["height"],
                "rgb": frame["rgb"],
            }
        ),
        format="PPM",
    )
    if zoom != 1:
        image = image.zoom(zoom, zoom)
    return image


def play_movie_sequence(dump_path: Path, names: list[str]) -> None:
    import tkinter as tk
    from tkinter import ttk

    zoom = 2
    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.lift()
    frame = ttk.Frame(root, padding=12)
    frame.pack(fill=tk.BOTH, expand=True)
    status = ttk.Label(frame, text="")
    status.pack(anchor=tk.W)
    canvas = tk.Canvas(frame, width=320 * zoom, height=240 * zoom, highlightthickness=0, bg="black")
    canvas.pack(pady=(8, 8))
    image_id = canvas.create_image(0, 0, anchor=tk.NW)
    ttk.Button(frame, text="Close", command=lambda: close_movie()).pack(anchor=tk.E)

    state = {"names": list(names), "index": 0, "after": None, "image": None, "frames": None}

    def close_movie() -> None:
        if state["after"] is not None:
            root.after_cancel(state["after"])
        if state["frames"] is not None:
            state["frames"].close()
        if state["image"] is not None:
            state["image"].close()
        sound.stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_movie)

    def play_next() -> None:
        if state["frames"] is not None:
            state["frames"].close()
            state["frames"] = None
        if state["image"] is not None:
            state["image"].close()
            state["image"] = None
        if state["index"] >= len(state["names"]):
            status.configure(text="Movies finished.")
            return
        name = state["names"][state["index"]]
        state["index"] += 1
        image = disc.DiscImage.open(dump_path)
        state["image"] = image
        loaded = movie.load_movie(image, name)
        status.configure(
            text=(
                f"{loaded['path']}  {loaded['info']['width']}x{loaded['info']['height']}  "
                f"{loaded['info']['frames']} frames"
            )
        )
        sound.play_wav(loaded["wav"])
        delay = max(1, int(1000 / max(loaded["fps"], 1)))
        canvas.configure(
            width=loaded["info"]["width"] * zoom,
            height=loaded["info"]["height"] * zoom,
        )
        frames = movie.iter_frames(image, loaded["path"])
        state["frames"] = frames

        def show_frame() -> None:
            try:
                frame = next(frames)
            except StopIteration:
                sound.stop()
                play_next()
                return
            photo = photo_from_rgb(frame, zoom)
            canvas.photo = photo
            canvas.itemconfigure(image_id, image=photo)
            state["after"] = root.after(delay, show_frame)

        show_frame()

    play_next()
    root.mainloop()


def show_audio_window(session: dict) -> None:
    import tkinter as tk
    from tkinter import ttk

    audio = session["audio"]
    root = tk.Tk()
    root.title("Tokimeki Memorial: Forever with You — Native")
    root.geometry("640x240+40+40")
    root.lift()
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill=tk.BOTH, expand=True)
    ttk.Label(
        frame,
        text=f"{session['title']}  [{session['match']}]",
        font=("Segoe UI", 12, "bold"),
    ).pack(anchor=tk.W)
    ttk.Label(frame, text=format_audio(session), justify=tk.LEFT).pack(
        anchor=tk.W, pady=(8, 8)
    )
    if audio.get("wav"):
        sound.play_wav(audio["wav"])
    ttk.Button(frame, text="Close", command=root.destroy).pack(anchor=tk.E)

    def close_audio() -> None:
        sound.stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", close_audio)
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
        const="dump",
        default=None,
        help="Play the dump Shiori encounter, or a scene file path",
    )
    parser.add_argument(
        "--given-name",
        default=DEFAULT_GIVEN_NAME,
        help="Given name inserted at the 0x50 opcode",
    )
    parser.add_argument(
        "--choice",
        type=int,
        help="Headless branch choice for a scene or sports-day menu",
    )
    parser.add_argument(
        "--event",
        type=int,
        help="Sports-day second-menu choice after --choice 2, fortune companion, RPG club skill, or practice-match club strength",
    )
    parser.add_argument(
        "--minigame",
        nargs="?",
        const="catalogue",
        default=None,
        help="List dump minigames, or open one such as sports-day",
    )
    parser.add_argument(
        "--club",
        default="baseball",
        help="Practice-match club: baseball, soccer, tennis, swim, basketball",
    )
    parser.add_argument(
        "--mash",
        type=int,
        default=8,
        help="Headless spoon or scavenger mash interval in frames, default 8",
    )
    parser.add_argument(
        "--sports",
        type=int,
        help="Sports stat for sports day, default the save's value or new-game 40",
    )
    parser.add_argument(
        "--partner",
        type=int,
        default=0,
        help="Headless ball-rolling partner, girl 0 to 10, default 0",
    )
    parser.add_argument(
        "--girls",
        help="With --minigame, the eligible girls as a comma list such as 0,1,2",
    )
    parser.add_argument(
        "--hub",
        action="store_true",
        help="Run the daily hub from dump calendar, stats, and commands",
    )
    parser.add_argument(
        "--command",
        action="append",
        default=[],
        help="Hub command to run, such as humanities or rest; repeat to advance days",
    )
    parser.add_argument(
        "--seed",
        type=int,
        help="Host RNG seed for the hub success roll",
    )
    parser.add_argument(
        "--boot",
        action="store_true",
        help="Boot Rev 4 and reach the title screen",
    )
    parser.add_argument(
        "--cdda",
        action="store_true",
        help="Play Track 2 CD-DA from the dump",
    )
    parser.add_argument(
        "--xa",
        nargs="?",
        const="FUJISAKI",
        help="Play XA voice from Track 1, default FUJISAKI",
    )
    parser.add_argument(
        "--seq",
        nargs="?",
        const="FUJI_VOL",
        help="Play sequenced music, default FUJI_VOL",
    )
    parser.add_argument(
        "--sfx",
        action="store_true",
        help="Play a COM_MIX sound effect from the dump",
    )
    parser.add_argument(
        "--movie",
        nargs="?",
        const="konami",
        help="Play a dump movie, default konami; use open for OPENXA",
    )
    parser.add_argument(
        "--start",
        action="store_true",
        help="With --boot, take Game start into name entry",
    )
    parser.add_argument(
        "--surname",
        default="",
        help="Surname for the opening name insert",
    )
    parser.add_argument(
        "--nickname",
        default="",
        help="Nickname collected at name entry",
    )
    parser.add_argument("--birthday", help="Player birthday as MM-DD")
    parser.add_argument("--blood", choices=list(player.BLOOD_TYPES), help="Player blood type")
    parser.add_argument("--shiori-birthday", help="Shiori's birthday as MM-DD")
    parser.add_argument(
        "--shiori-blood", choices=list(player.BLOOD_TYPES), help="Shiori's blood type"
    )
    parser.add_argument(
        "--save",
        type=int,
        metavar="SLOT",
        help="With --hub, save after the commands run; with --minigame, save the result",
    )
    parser.add_argument(
        "--load",
        type=int,
        metavar="SLOT",
        help="With --hub or --minigame, start from a saved slot",
    )
    parser.add_argument(
        "--save-dir",
        default=str(save_mod.DEFAULT_SAVE_DIR),
        help="Folder for PC saves, default saves/",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Print without opening a window",
    )
    args = parser.parse_args(argv)

    try:
        if args.hub:
            names = None
            if args.surname:
                names = {
                    "surname": args.surname,
                    "given_name": args.given_name,
                    "nickname": args.nickname,
                    "birthday": args.birthday and player.parse_birthday(args.birthday),
                    "blood": args.blood,
                    "shiori_birthday": args.shiori_birthday
                    and player.parse_birthday(args.shiori_birthday),
                    "shiori_blood": args.shiori_blood,
                }
            session = load_hub(
                Path(args.dump),
                Path(args.dict),
                seed=args.seed,
                names=names,
                load_slot=args.load,
                save_dir=Path(args.save_dir),
            )
            if args.command:
                apply_hub_commands(session, args.command)
            if args.save is not None:
                save_hub(session, args.save)
        elif args.command:
            raise HostError("--command needs --hub")
        elif args.minigame is None and (args.save is not None or args.load is not None):
            raise HostError("--save and --load need --hub or --minigame")
        elif args.minigame is not None and args.save is not None and args.load is None:
            raise HostError("--minigame --save needs --load")
        elif args.movie:
            movie_name = "konami" if args.movie == "all" else args.movie
            session = load_audio(Path(args.dump), "movie", movie_name)
        elif args.cdda:
            session = load_audio(Path(args.dump), "cdda")
        elif args.xa:
            session = load_audio(Path(args.dump), "xa", args.xa)
        elif args.seq:
            session = load_audio(Path(args.dump), "seq", args.seq)
        elif args.sfx:
            session = load_audio(Path(args.dump), "sfx")
        elif args.boot:
            session = load_boot(
                Path(args.dump),
                Path(args.dict),
                started=args.start or bool(args.surname),
                surname=args.surname,
                given_name=args.given_name if args.start or args.surname else "",
                nickname=args.nickname,
            )
            session["save_dir"] = Path(args.save_dir)
        elif args.minigame is not None:
            session = load_minigame(
                Path(args.dump),
                Path(args.dict),
                None if args.minigame == "catalogue" else args.minigame,
                args.choice,
                args.club,
                args.mash,
                args.sports,
                bool(args.headless),
                args.event,
                args.partner,
                args.load,
                Path(args.save_dir),
                seed=args.seed,
                eligible=None
                if args.girls is None
                else [int(part) for part in args.girls.split(",") if part.strip()],
                names={
                    "surname": args.surname,
                    "given_name": args.given_name,
                    "nickname": args.nickname,
                    "birthday": args.birthday and player.parse_birthday(args.birthday),
                    "blood": args.blood,
                    "shiori_birthday": args.shiori_birthday
                    and player.parse_birthday(args.shiori_birthday),
                    "shiori_blood": args.shiori_blood,
                }
                if args.surname or args.blood or args.birthday or args.shiori_blood
                else None,
                driver=None if args.headless else play_festival_window,
            )
            session["save_slot"] = args.save
            if args.save is not None and args.headless:
                save_minigame(session, args.save)
        elif args.scene is not None:
            if args.choice not in (None, 0, 1):
                raise HostError("--choice for a scene must be 0 or 1")
            session = load_scene(
                Path(args.dump),
                Path(args.dict),
                None if args.scene == "dump" else Path(args.scene),
                args.given_name,
                args.choice,
            )
        else:
            session = load_proof(Path(args.dump), Path(args.dict), args.unit)
    except (
        FileNotFoundError,
        ValueError,
        HostError,
        boot_mod.BootError,
        exe.ExeError,
        strings.StringError,
        scene_mod.SceneError,
        event.EventError,
        disc.DiscError,
        serifu.ScriptError,
        bs.BsError,
        bustup.BustupError,
        nbn.NbnError,
        tim.TimError,
        gfx.GfxError,
        hub_mod.HubError,
        player.PlayerError,
        save_mod.SaveError,
        OSError,
        minigame_mod.MinigameError,
        taiiku_mod.TaiikuError,
        calendar_mod.CalendarError,
        stats_mod.StatsError,
        cdda.CddaError,
        xa.XaError,
        vab.VabError,
        seq.SeqError,
        movie.MovieError,
        sound.SoundError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.hub:
        print(format_hub(session), flush=True)
        if session["hub"]["sports_day"] and args.headless:
            played = start_hub_sports_day(
                session,
                args.choice,
                args.event,
                args.partner,
                args.mash,
                run_race=args.choice is not None,
            )
            print(format_minigame(played), flush=True)
            finish_hub_sports_day(session, played.get("girls"))
            print(f"hub_date_after_sports_day: {session['hub']['date']}", flush=True)
        if not args.headless:
            show_hub_window(session)
    elif args.minigame is not None:
        print(format_minigame(session), flush=True)
        if not args.headless:
            if (
                session["minigame"]["id"] == "sports-day"
                and session["minigame"].get("choice") == 0
            ):
                play_spoon_window(session)
            elif (
                session["minigame"]["id"] == "sports-day"
                and session["minigame"].get("choice") == 1
            ):
                play_scavenger_window(session)
            elif (
                session["minigame"]["id"] == "sports-day"
                and session["minigame"].get("choice") == 2
                and session["minigame"].get("event") == 0
            ):
                play_ninin_window(session)
            elif (
                session["minigame"]["id"] == "sports-day"
                and session["minigame"].get("choice") == 2
                and session["minigame"].get("event") == 1
            ):
                play_tama_window(session)
            else:
                if played_out(session["minigame"]):
                    session["kept"] = keep_result(session)
                show_minigame_window(session)
    elif args.boot:
        print(format_boot(session), flush=True)
        request = None if args.headless else show_boot_window(session)
        if request:
            try:
                hub_session = load_hub(
                    Path(args.dump),
                    Path(args.dict),
                    seed=args.seed,
                    save_dir=Path(args.save_dir),
                    **request,
                )
            except (HostError, player.PlayerError, save_mod.SaveError, OSError) as exc:
                print(f"error: {exc}", file=sys.stderr)
                return 2
            show_hub_window(hub_session)
    elif args.scene:
        print(format_scene(session), flush=True)
        if not args.headless:
            show_scene_window(session)
    elif args.movie or args.cdda or args.xa or args.seq or args.sfx:
        print(format_audio(session), flush=True)
        if not args.headless:
            if args.movie:
                names = ["konami", "open"] if args.movie == "all" else [args.movie]
                play_movie_sequence(Path(args.dump), names)
            else:
                show_audio_window(session)
    else:
        print(format_proof(session), flush=True)
        if not args.headless:
            show_window(session)
    return 0


if __name__ == "__main__":
    sys.exit(main())
