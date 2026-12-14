import sublime
import sublime_plugin
from datetime import date, timedelta

class DateAbbrevCompletion(sublime_plugin.EventListener):
    def on_query_completions(self, view, prefix, locations):
        pt = locations[0]
        line = view.substr(sublime.Region(view.line(pt).begin(), pt))
        if not line.endswith('@' + prefix):
            return None
        today = date.today()
        monday = today - timedelta(days=today.weekday())
        next_monday = monday + timedelta(weeks=1)
        def fmt(d): return d.strftime("%Y-%m-%d")
        last_day_this_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        last_day_next_month = ((today.replace(day=28) + timedelta(days=4)).replace(day=1)
                              .replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        completions = {
            "td": fmt(today),
            "tm": fmt(last_day_this_month),
            "tw": fmt(monday + timedelta(days=6)),
            "nd": fmt(today + timedelta(days=1)),
            "nm": fmt(last_day_next_month),
            "nw": fmt(next_monday + timedelta(days=6)),
        }
        items = []
        for k, v in completions.items():
            if k.startswith(prefix):
                items.append(('@' + k + '\t' + v, '@' + v))
                # items.append(('@' + k + '\t' + v, v))
        return items
