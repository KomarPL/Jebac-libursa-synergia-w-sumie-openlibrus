import re
from collections import defaultdict

import kivy
from kivy.app import App
from kivy.animation import Animation
from kivy.metrics import dp
from kivy.properties import ListProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.graphics import Color, Rectangle
from kivy.uix.screenmanager import Screen

from src.database import (
    get_detailed_grades_by_subject,
    get_subjects_with_recent_grades,
    get_setting,
    set_setting,
    SETTING_AVG_METHOD,
    SETTING_PLUS_VALUE,
    SETTING_MINUS_VALUE,
    AVG_METHOD_BOTH_IMPROVED,
    AVG_METHOD_SECOND,
    AVG_METHOD_BETTER,
    DEFAULT_PLUS_VALUE,
    DEFAULT_MINUS_VALUE,
)


# ────────────────────────────────────────────────────── grade interpretation

def get_plus_value():
    """Get the + modifier value from settings."""
    return float(get_setting(SETTING_PLUS_VALUE, DEFAULT_PLUS_VALUE))


def get_minus_value():
    """Get the - modifier value from settings."""
    return float(get_setting(SETTING_MINUS_VALUE, DEFAULT_MINUS_VALUE))


def set_plus_value(val):
    set_setting(SETTING_PLUS_VALUE, str(val))


def set_minus_value(val):
    set_setting(SETTING_MINUS_VALUE, str(val))


def is_valid_grade(grade_str):
    """
    Check if a grade string is an actual numeric grade (1-6 scale).
    Excludes: percentages (85%), attendance (nb, ob, u, sp, zw),
    standalone +/-, dashes, empty strings, numbers > 6 (like 99, 100).
    Valid grades: 1, 2, 3, 4, 5, 6, 4+, 5-, 3+, etc.
    """
    if not grade_str:
        return False
    s = str(grade_str).strip()
    if not s:
        return False
    # Must contain at least one digit
    if not re.search(r'\d', s):
        return False
    # Exclude pure percentages like "85%", "100%"
    if re.match(r'^\d+%$', s):
        return False
    # Extract the base digit — must be 1-6 (Polish grade scale)
    match = re.match(r'^(\d+)', s)
    if not match:
        return False
    base = int(match.group(1))
    if base < 1 or base > 6:
        return False
    return True


def grade_to_value(grade_str):
    """
    Convert a grade string like '5', '4+', '3-' to a numeric value.
    Returns None if the string is not a valid grade.
    Uses the configured + and - modifier values from settings.
    """
    if not is_valid_grade(grade_str):
        return None

    s = str(grade_str).strip()
    base = None
    has_plus = False
    has_minus = False

    for ch in s:
        if ch.isdigit() and base is None:
            base = int(ch)
        elif ch == '+':
            has_plus = True
        elif ch == '-':
            has_minus = True

    if base is None:
        return None

    value = float(base)
    if has_plus:
        value += get_plus_value()
    if has_minus:
        value += get_minus_value()
    return value


# ────────────────────────────────────────────────────────── average calculation

def get_avg_method():
    return get_setting(SETTING_AVG_METHOD, AVG_METHOD_BETTER)


def set_avg_method(method):
    set_setting(SETTING_AVG_METHOD, method)


def calculate_average(subject):
    """
    Calculate the average grade for a subject using the configured method.
    Only counts valid numeric grades (skips nb, %, standalone +/-, etc.).
    """
    method = get_avg_method()
    rows = get_detailed_grades_by_subject(subject)

    if not rows:
        return 0.0

    # Group grades by category to find improvement pairs
    groups = defaultdict(list)
    unpaired = []

    for row in rows:
        grade_str = row[0]
        category = (row[1] or "").strip().lower()
        if category:
            groups[category].append(grade_str)
        else:
            unpaired.append(grade_str)

    values = []

    if method == AVG_METHOD_BETTER:
        for key, grades in groups.items():
            vals = [grade_to_value(g) for g in grades]
            vals = [v for v in vals if v is not None]
            if vals:
                values.append(max(vals))
        for g in unpaired:
            v = grade_to_value(g)
            if v is not None:
                values.append(v)

    elif method == AVG_METHOD_SECOND:
        for key, grades in groups.items():
            vals = [grade_to_value(g) for g in grades]
            vals = [v for v in vals if v is not None]
            if vals:
                values.append(vals[-1])
        for g in unpaired:
            v = grade_to_value(g)
            if v is not None:
                values.append(v)

    else:  # both_improved
        for row in rows:
            v = grade_to_value(row[0])
            if v is not None:
                values.append(v)

    if not values:
        return 0.0
    return round(sum(values) / len(values), 2)


# ──────────────────────────────────────────────────────────────────── widgets

class GradeRow(BoxLayout):
    grade = StringProperty("")
    category = StringProperty("")
    date = StringProperty("")
    desc = StringProperty("")
    teacher = StringProperty("")


class GradeLabel(Label):
    pass


class SubjectCard(ButtonBehavior, BoxLayout):
    subject_name = StringProperty("")
    average = StringProperty("0.00")
    recent_grades = ListProperty([])

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._build_compact_layout()
        self.add_widget(self._compact_layout)
        # Bind average property → label text so it updates when average changes
        self.bind(average=self._on_average_changed)

    def _on_average_changed(self, instance, value):
        """Called when the average StringProperty changes."""
        if hasattr(self, '_avg_label'):
            self._avg_label.text = str(value)

    def on_release(self):
        app = App.get_running_app()
        if app and app.root:
            screen = app.root.current_screen
            if isinstance(screen, GradesView):
                screen.show_detail(self.subject_name)

    def _build_compact_layout(self):
        box = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(72),
            padding="12dp",
            spacing="10dp",
        )

        left = BoxLayout(orientation="vertical", size_hint_x=0.78, spacing="4dp")

        name_label = Label(
            text=self.subject_name,
            font_size="18sp",
            bold=True,
            size_hint_y=None,
            height=dp(28),
            halign="left",
            valign="middle",
            color=(0.95, 0.95, 0.95, 1),
        )
        name_label.bind(size=lambda i, v: setattr(name_label, "text_size", v))
        left.add_widget(name_label)

        chips = BoxLayout(spacing="4dp", size_hint_y=None, height=dp(20))
        for i in range(10):
            chips.add_widget(
                GradeLabel(
                    text=self.recent_grades[i] if i < len(self.recent_grades) else ""
                )
            )
        left.add_widget(chips)
        box.add_widget(left)

        self._avg_label = Label(
            text=str(self.average),
            font_size="22sp",
            bold=True,
            size_hint_x=0.22,
            color=(0, 1, 0.5, 1),
        )
        box.add_widget(self._avg_label)

        self._compact_layout = box


class _DismissArea(ButtonBehavior, FloatLayout):
    pass


class AvgMethodButton(ButtonBehavior, Label):
    method_value = StringProperty("")


class BottomTab(ButtonBehavior, BoxLayout):
    """A single tab in the bottom navigation bar."""
    icon_text = StringProperty("?")
    tab_name = StringProperty("")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "vertical"
        self.size_hint_x = 0.2
        self.size_hint_y = 1
        self.padding = "4dp"
        self.spacing = "2dp"

        self._icon = Label(
            text=self.icon_text,
            font_size="20sp",
            size_hint_y=0.6,
            color=(0.6, 0.6, 0.6, 1),
        )
        self._name = Label(
            text=self.tab_name,
            font_size="9sp",
            size_hint_y=0.4,
            color=(0.5, 0.5, 0.5, 1),
        )
        self.add_widget(self._icon)
        self.add_widget(self._name)

        # Bind updates
        self.bind(icon_text=lambda i, v: setattr(self._icon, 'text', v))
        self.bind(tab_name=lambda i, v: setattr(self._name, 'text', v))


class _SettingsToggle(ButtonBehavior, BoxLayout):
    """Invisible button overlay that catches taps to close settings."""
    pass


# ──────────────────────────────────────────────────────────────── GradesView

class GradesView(Screen):
    _active_subject = None
    _anim = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._subject_cards = {}

    def on_enter(self):
        container = self.ids.subjects_container
        container.clear_widgets()
        self._subject_cards.clear()

        subjects = get_subjects_with_recent_grades()
        for sub in subjects:
            avg = calculate_average(sub["name"])
            card = SubjectCard(
                subject_name=sub["name"],
                average=f"{avg:.2f}",
                recent_grades=sub.get("recent_grades", []),
            )
            container.add_widget(card)
            self._subject_cards[sub["name"]] = card

    # ──────────────────────────────────────────────────── settings
    def toggle_settings(self):
        panel = self.ids.settings_panel
        if panel.opacity > 0:
            self._hide_settings()
        else:
            self._show_settings()

    def _show_settings(self):
        panel = self.ids.settings_panel
        dismiss = self.ids.settings_dismiss

        # Sync radio buttons
        method = get_avg_method()
        for btn in self.ids.avg_method_buttons.children:
            btn.state = "down" if btn.method_value == method else "normal"

        # Sync +/- value inputs
        self.ids.plus_value_input.text = f"{get_plus_value():.2f}"
        self.ids.minus_value_input.text = f"{get_minus_value():.2f}"

        dismiss.size_hint = (1, 1)
        dismiss.opacity = 1
        panel.opacity = 0
        self._anim = Animation(opacity=1, d=0.25, t="in_out_quad")
        self._anim.start(panel)
        self._anim.bind(on_complete=lambda *a: setattr(self, "_anim", None))

    def _hide_settings(self):
        panel = self.ids.settings_panel
        dismiss = self.ids.settings_dismiss
        if self._anim:
            self._anim.cancel(panel)
        self._anim = Animation(opacity=0, d=0.2, t="in_out_quad")
        self._anim.start(panel)

        def _cleanup(*a):
            dismiss.size_hint = (0, 0)
            dismiss.opacity = 0
            setattr(self, "_anim", None)
            # Recalculate all averages when closing settings
            self._recalc_all()

        self._anim.bind(on_complete=_cleanup)

    def on_avg_method_change(self, method_value):
        set_avg_method(method_value)
        for sub_name, card in self._subject_cards.items():
            card.average = f"{calculate_average(sub_name):.2f}"

    def on_plus_text_input(self, text):
        try:
            text = text.strip()
            if not text or text == '-' or text == '.' or text == '-.':
                return
            val = float(text)
            if -5.0 <= val <= 5.0:
                set_plus_value(val)
                self._recalc_all()
        except ValueError:
            pass

    def on_minus_text_input(self, text):
        try:
            text = text.strip()
            if not text or text == '-' or text == '.' or text == '-.':
                return
            val = float(text)
            if -5.0 <= val <= 5.0:
                set_minus_value(val)
                self._recalc_all()
        except ValueError:
            pass

    def _recalc_all(self):
        for sub_name, card in self._subject_cards.items():
            card.average = f"{calculate_average(sub_name):.2f}"

    # ──────────────────────────────────────────────────── bottom tabs
    def on_tab_select(self, tab_name):
        """Handle bottom navigation tab selection."""
        # TODO: switch to the appropriate view
        print(f"Tab selected: {tab_name}")

    # ──────────────────────────────────────────────────── detail overlay
    def show_detail(self, subject_name):
        if self._active_subject == subject_name:
            self._hide_detail()
            return

        if self._anim is not None:
            self._anim.cancel(self)

        overlay = self.ids.detail_overlay
        dismiss_area = self.ids.dismiss_area

        overlay.clear_widgets()
        grades = get_detailed_grades_by_subject(subject_name)

        # ── Header ──
        header_row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(48),
            padding=["12dp", "6dp"],
            spacing="8dp",
        )
        header = Label(
            text=subject_name,
            font_size="22sp",
            bold=True,
            size_hint_x=0.85,
            color=(0, 1, 0.5, 1),
            halign="left",
            valign="middle",
        )
        header.bind(size=lambda i, v: setattr(header, "text_size", v))
        header_row.add_widget(header)

        close_btn = Label(
            text="✕",
            font_size="20sp",
            bold=True,
            size_hint_x=0.15,
            color=(0.6, 0.6, 0.6, 1),
            halign="right",
            valign="middle",
        )
        close_btn.bind(size=lambda i, v: setattr(close_btn, "text_size", v))
        header_row.add_widget(close_btn)
        overlay.add_widget(header_row)

        # ── Separator ──
        sep = Label(text="", size_hint_y=None, height=dp(2))
        with sep.canvas.before:
            Color(0.3, 0.3, 0.3, 0.6)
            sep.bg_rect = Rectangle(pos=sep.pos, size=sep.size)
        sep.bind(
            pos=lambda i, v: setattr(sep.bg_rect, "pos", v),
            size=lambda i, v: setattr(sep.bg_rect, "size", v),
        )
        overlay.add_widget(sep)

        # ── Column headers ──
        col_headers = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(28),
            padding=["12dp", "0dp"],
            spacing="10dp",
        )
        for text, w in [
            ("Ocena", 0.1), ("Kategoria", 0.15), ("Data", 0.12),
            ("Nauczyciel", 0.2), ("Opis", 0.43),
        ]:
            hdr = Label(
                text=text,
                font_size="11sp",
                bold=True,
                color=(0.5, 0.5, 0.5, 1),
                halign="left",
                valign="middle",
            )
            hdr.bind(size=lambda i, v: setattr(i, "text_size", v))
            col_headers.add_widget(hdr)
        overlay.add_widget(col_headers)

        # ── Average ──
        avg = calculate_average(subject_name)
        avg_row = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(32),
            padding=["12dp", "0dp"],
        )
        avg_label = Label(
            text=f"Średnia: {avg:.2f}",
            font_size="14sp",
            bold=True,
            color=(0, 1, 0.5, 1),
            halign="left",
            valign="middle",
        )
        avg_label.bind(size=lambda i, v: setattr(avg_label, "text_size", v))
        avg_row.add_widget(avg_label)
        overlay.add_widget(avg_row)

        # ── Grade rows ──
        inner = BoxLayout(orientation="vertical", size_hint_y=None, spacing="2dp")
        inner.bind(minimum_height=inner.setter("height"))

        for grade_data in grades:
            inner.add_widget(
                GradeRow(
                    grade=grade_data[0] or "",
                    category=grade_data[1] or "",
                    date=grade_data[2] or "",
                    desc=grade_data[3] or "",
                    teacher=grade_data[4] or "",
                )
            )

        scroll = ScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            scroll_type=["bars", "content"],
            bar_width="6dp",
            bar_inactive_color=(0.4, 0.4, 0.4, 0.3),
            bar_color=(0, 0.8, 0.5, 0.5),
            scroll_timeout=150,
        )
        scroll.add_widget(inner)
        overlay.add_widget(scroll)

        # ── Dynamic height ──
        total_rows = len(grades)
        fixed_h = dp(48) + dp(2) + dp(28) + dp(32)
        rows_h = total_rows * dp(44)
        raw_h = fixed_h + rows_h + dp(16)
        app = App.get_running_app()
        screen_h = app.root.height if app and app.root else dp(600)
        max_h = screen_h * 0.8
        min_h = screen_h * 0.3
        target_h = max(min_h, min(raw_h, max_h))
        overlay.size_hint_y = None
        overlay.height = target_h

        # ── Show ──
        dismiss_area.size_hint = (1, 1)
        dismiss_area.pos_hint = {"x": 0, "y": 0}
        dismiss_area.opacity = 1
        overlay.opacity = 0

        self._active_subject = subject_name
        self._anim = Animation(opacity=1, d=0.25, t="in_out_quad")
        self._anim.start(overlay)
        self._anim.bind(on_complete=lambda *a: setattr(self, "_anim", None))

    def _hide_detail(self):
        overlay = self.ids.detail_overlay
        dismiss_area = self.ids.dismiss_area
        if self._anim is not None:
            self._anim.cancel(overlay)

        self._anim = Animation(opacity=0, d=0.2, t="in_out_quad")
        self._anim.start(overlay)
        self._active_subject = None

        def _cleanup(*a):
            dismiss_area.size_hint = (0, 0)
            dismiss_area.opacity = 0
            overlay.clear_widgets()
            setattr(self, "_anim", None)

        self._anim.bind(on_complete=_cleanup)
