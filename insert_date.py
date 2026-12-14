import sublime
import sublime_plugin
from datetime import datetime

class InsertDateCommand(sublime_plugin.TextCommand):
    def run(self, edit):
        current_date = datetime.now().strftime("%Y-%m-%d %H:%M")
        for region in self.view.sel():
            if region.empty(): self.view.insert(edit, region.begin(), current_date)
            else: self.view.replace(edit, region, current_date)


