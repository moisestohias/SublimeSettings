import os
import re
import shlex
import time
import sublime
import sublime_plugin

MANIM_CMD = "manimgl"


def get_manim_command(view, window):
    vars_ = window.extract_variables()
    if "file_path" not in vars_ or "file_name" not in vars_:
        sublime.status_message("Manim: save the file before running.")
        return None, False

    file_path = os.path.join(vars_["file_path"], vars_["file_name"])

    contents = view.substr(sublime.Region(0, view.size()))
    all_lines = contents.split("\n")

    class_lines = [
        (line, i)
        for i, line in enumerate(all_lines)
        if re.match(r"class (.+?)\((.+?)\):", line)
    ]

    row, _ = view.rowcol(view.sel()[0].begin())

    try:
        matching_class_str, scene_line_no = next(
            cl for cl in reversed(class_lines) if cl[1] <= row
        )
    except StopIteration:
        sublime.status_message("Manim: no Scene class found above cursor.")
        return None, False

    scene_name = matching_class_str[len("class "):matching_class_str.index("(")]

    cmds = [MANIM_CMD, shlex.quote(file_path), scene_name]
    enter = False

    if row != scene_line_no:
        cmds.append(f"-se {row + 1}")
        enter = True

    return " ".join(cmds), enter


def find_terminus_sheet(terminal_name="Manim"):
    for win in sublime.windows():
        for sheet in win.sheets():
            if sheet.view().name() == terminal_name:
                return sheet
    return None


def send_terminus_command(
    command,
    clear=True,
    center=True,
    enter=True,
    terminal_name="Manim",
):
    terminal_sheet = find_terminus_sheet(terminal_name)
    if terminal_sheet is None:
        return
    window = terminal_sheet.window()
    view = terminal_sheet.view()

    window.focus_view(view)

    def send_after_focus():
        _, col = view.rowcol(view.size())
        full_command = "".join([
            "\x7F" * col if clear else "",
            "\x0C" if center else "",
            command,
            "\n" if enter else "",
        ])
        window.run_command("terminus_send_string", {"string": full_command})

    sublime.set_timeout(send_after_focus, 50)


def is_terminal_in_ipython(terminal_name="Manim"):
    terminal_sheet = find_terminus_sheet(terminal_name)
    if terminal_sheet is None:
        return False

    view = terminal_sheet.view()
    tail = view.substr(sublime.Region(max(0, view.size() - 500), view.size()))
    last_non_empty = next(
        (line.strip() for line in reversed(tail.splitlines()) if line.strip()),
        "",
    )
    return bool(re.match(r"^In\s*\[\d*\]:\s*$", last_non_empty))


def ensure_terminus_tab_exists(terminal_name="Manim", cwd=None):
    if find_terminus_sheet(terminal_name) is None:
        sublime.run_command("new_window")
        new_window = next(reversed(sublime.windows()))
        args = {"title": terminal_name}
        if cwd:
            args["cwd"] = cwd
        new_window.run_command("terminus_open", args)
        return 700
    return 0


def checkpoint_paste_wrapper(view, arg_str="", terminal_name="Manim"):
    window = view.window()
    sel = view.sel()
    window.run_command("copy")

    selected = sel[0]
    lines = view.substr(view.line(selected)).split("\n")
    first_line = lines[0].lstrip()
    starts_with_comment = first_line.startswith("#")

    if len(lines) == 1 and not starts_with_comment:
        command = view.substr(selected) if selected else first_line
    else:
        comment = first_line if starts_with_comment else "#"
        command = f"checkpoint_paste({arg_str}) {comment} ({len(lines)} lines)"

    pos = selected.begin()
    sel.clear()
    sel.add(sublime.Region(pos))

    send_terminus_command(command, terminal_name=terminal_name)
    sublime.set_timeout(lambda: window.focus_view(view), 100)


class ManimRunScene(sublime_plugin.TextCommand):
    def run(self, edit):
        view = self.view
        window = view.window()
        window.run_command("save")

        if is_terminal_in_ipython("Manim"):
            row, _ = view.rowcol(view.sel()[0].begin())
            send_terminus_command(f"reload({row + 1})", terminal_name="Manim")
            sublime.set_timeout(lambda: window.focus_view(view), 100)
            return

        command, enter = get_manim_command(view, window)
        if not command:
            return

        cwd = window.extract_variables().get("file_path")
        timeout = ensure_terminus_tab_exists("Manim", cwd=cwd)
        sublime.set_timeout(
            lambda: send_terminus_command(command, enter=enter, terminal_name="Manim"),
            timeout,
        )


class ManimExit(sublime_plugin.TextCommand):
    def run(self, edit):
        send_terminus_command("\x03quit\n", center=False, terminal_name="Manim")
        time.sleep(0.01)
        send_terminus_command("", clear=False, center=True, enter=False, terminal_name="Manim")


class ManimCheckpointPaste(sublime_plugin.TextCommand):
    def run(self, edit):
        self.view.window().run_command("save")
        checkpoint_paste_wrapper(self.view)


class ManimRecordedCheckpointPaste(sublime_plugin.TextCommand):
    def run(self, edit):
        checkpoint_paste_wrapper(self.view, arg_str="record=True, progress_bar=False")


class ManimSkippedCheckpointPaste(sublime_plugin.TextCommand):
    def run(self, edit):
        checkpoint_paste_wrapper(self.view, arg_str="skip=True")


class ManimReload(sublime_plugin.TextCommand):
    def run(self, edit):
        self.view.window().run_command("save")
        row, _ = self.view.rowcol(self.view.sel()[0].begin())
        send_terminus_command(f"reload({row + 1})", terminal_name="Manim")


class ManimRender(sublime_plugin.TextCommand):
    def run(self, edit):
        view = self.view
        window = view.window()

        command, _ = get_manim_command(view, window)
        if not command:
            return

        full_command = command + " --prerun -w"
        sublime.set_clipboard(full_command)

        cwd = window.extract_variables().get("file_path")
        timeout = ensure_terminus_tab_exists("Rendering", cwd=cwd)
        sublime.set_timeout(
            lambda: send_terminus_command(full_command, terminal_name="Rendering", enter=False),
            timeout,
        )
