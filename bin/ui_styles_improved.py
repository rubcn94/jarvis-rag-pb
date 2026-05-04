"""Improved UI Styles for JARVIS Desktop App.

Modern, professional color scheme with better contrast and accessibility.
Palette: Blue-based with green accents, softer borders.
"""

# Color Palette
COLORS = {
    # Primary colors
    'bg_dark': '#0f172a',        # Slate 900 - Main background
    'bg_medium': '#1e293b',      # Slate 800 - Surface
    'bg_light': '#334155',       # Slate 700 - Elevated surface

    # Accent colors
    'primary': '#3b82f6',        # Blue 500 - Primary actions
    'primary_hover': '#60a5fa',  # Blue 400 - Hover state
    'primary_dark': '#2563eb',   # Blue 600 - Active state

    'secondary': '#10b981',      # Emerald 500 - Success/secondary
    'secondary_hover': '#34d399', # Emerald 400

    # Text colors
    'text_primary': '#f1f5f9',   # Slate 100 - Main text
    'text_secondary': '#94a3b8',  # Slate 400 - Secondary text
    'text_disabled': '#64748b',   # Slate 500 - Disabled

    # Border colors
    'border': '#334155',          # Slate 700 - Default border
    'border_focus': '#3b82f6',    # Blue 500 - Focus border
    'border_hover': '#475569',    # Slate 600 - Hover border

    # Status colors
    'success': '#10b981',         # Emerald 500
    'warning': '#f59e0b',         # Amber 500
    'error': '#ef4444',           # Red 500
    'info': '#3b82f6',            # Blue 500
}

# Complete stylesheet
STYLESHEET = f"""
    /* ========== GLOBAL STYLES ========== */
    QMainWindow {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
            stop:0 {COLORS['bg_dark']}, stop:1 {COLORS['bg_medium']});
    }}

    QWidget {{
        background-color: {COLORS['bg_medium']};
        color: {COLORS['text_primary']};
        font-family: 'Segoe UI', 'Inter', -apple-system, system-ui, sans-serif;
        font-size: 13px;
    }}

    /* ========== TAB WIDGET ========== */
    QTabWidget::pane {{
        border: 1px solid {COLORS['border']};
        border-radius: 12px;
        background-color: {COLORS['bg_medium']};
        padding: 4px;
    }}

    QTabBar::tab {{
        background: {COLORS['bg_dark']};
        color: {COLORS['text_secondary']};
        padding: 12px 24px;
        margin: 2px 1px 0px 1px;
        border-top-left-radius: 8px;
        border-top-right-radius: 8px;
        border: 1px solid {COLORS['border']};
        border-bottom: none;
        font-weight: 600;
        min-width: 100px;
    }}

    QTabBar::tab:selected {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {COLORS['primary']}, stop:1 {COLORS['primary_dark']});
        color: white;
        border-color: {COLORS['primary']};
    }}

    QTabBar::tab:hover:!selected {{
        background: {COLORS['bg_light']};
        color: {COLORS['text_primary']};
        border-color: {COLORS['border_hover']};
    }}

    /* ========== LABELS ========== */
    QLabel {{
        color: {COLORS['text_primary']};
        background: transparent;
        padding: 2px;
    }}

    /* ========== INPUT FIELDS ========== */
    QLineEdit, QTextEdit, QPlainTextEdit {{
        background-color: {COLORS['bg_dark']};
        color: {COLORS['text_primary']};
        border: 1px solid {COLORS['border']};
        border-radius: 8px;
        padding: 10px 12px;
        selection-background-color: {COLORS['primary']};
        selection-color: white;
    }}

    QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover {{
        border-color: {COLORS['border_hover']};
    }}

    QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
        border: 2px solid {COLORS['border_focus']};
        background-color: {COLORS['bg_medium']};
        padding: 9px 11px;  /* Compensate for thicker border */
    }}

    /* ========== BUTTONS ========== */
    QPushButton {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {COLORS['primary']}, stop:1 {COLORS['primary_dark']});
        color: white;
        border: none;
        padding: 10px 20px;
        border-radius: 8px;
        font-weight: 600;
        min-height: 20px;
    }}

    QPushButton:hover {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {COLORS['primary_hover']}, stop:1 {COLORS['primary']});
    }}

    QPushButton:pressed {{
        background: {COLORS['primary_dark']};
        padding: 11px 19px 9px 21px;  /* Subtle press effect */
    }}

    QPushButton:disabled {{
        background: {COLORS['bg_light']};
        color: {COLORS['text_disabled']};
    }}

    /* ========== LISTS & TREES ========== */
    QListWidget, QTreeWidget {{
        background-color: {COLORS['bg_dark']};
        color: {COLORS['text_primary']};
        border: 1px solid {COLORS['border']};
        border-radius: 8px;
        padding: 4px;
        outline: none;
    }}

    QListWidget::item, QTreeWidget::item {{
        padding: 8px;
        border-radius: 6px;
        margin: 1px 0px;
    }}

    QListWidget::item:selected, QTreeWidget::item:selected {{
        background-color: {COLORS['primary']};
        color: white;
    }}

    QListWidget::item:hover:!selected, QTreeWidget::item:hover:!selected {{
        background-color: {COLORS['bg_light']};
    }}

    /* ========== COMBO BOX ========== */
    QComboBox {{
        background-color: {COLORS['bg_dark']};
        color: {COLORS['text_primary']};
        border: 1px solid {COLORS['border']};
        border-radius: 8px;
        padding: 8px 12px;
        min-height: 20px;
    }}

    QComboBox:hover {{
        border-color: {COLORS['border_hover']};
    }}

    QComboBox:focus {{
        border: 2px solid {COLORS['border_focus']};
        padding: 7px 11px;
    }}

    QComboBox::drop-down {{
        border: none;
        background: {COLORS['primary']};
        border-top-right-radius: 8px;
        border-bottom-right-radius: 8px;
        width: 30px;
    }}

    QComboBox::drop-down:hover {{
        background: {COLORS['primary_hover']};
    }}

    QComboBox::down-arrow {{
        image: none;
        border-style: solid;
        border-width: 5px 4px 0 4px;
        border-color: white transparent transparent transparent;
    }}

    QComboBox QAbstractItemView {{
        background-color: {COLORS['bg_dark']};
        color: {COLORS['text_primary']};
        border: 1px solid {COLORS['border']};
        border-radius: 8px;
        selection-background-color: {COLORS['primary']};
        selection-color: white;
        padding: 4px;
    }}

    /* ========== SLIDERS ========== */
    QSlider::groove:horizontal {{
        background: {COLORS['border']};
        height: 6px;
        border-radius: 3px;
    }}

    QSlider::handle:horizontal {{
        background: {COLORS['primary']};
        width: 18px;
        height: 18px;
        margin: -6px 0;
        border-radius: 9px;
        border: 2px solid white;
    }}

    QSlider::handle:horizontal:hover {{
        background: {COLORS['primary_hover']};
    }}

    QSlider::sub-page:horizontal {{
        background: {COLORS['primary']};
        border-radius: 3px;
    }}

    /* ========== CHECKBOXES ========== */
    QCheckBox {{
        color: {COLORS['text_primary']};
        spacing: 8px;
    }}

    QCheckBox::indicator {{
        width: 20px;
        height: 20px;
        border: 2px solid {COLORS['border']};
        border-radius: 6px;
        background: {COLORS['bg_dark']};
    }}

    QCheckBox::indicator:hover {{
        border-color: {COLORS['border_hover']};
    }}

    QCheckBox::indicator:checked {{
        background: {COLORS['primary']};
        border-color: {COLORS['primary']};
        image: none;
    }}

    QCheckBox::indicator:checked:hover {{
        background: {COLORS['primary_hover']};
    }}

    /* ========== SPIN BOX ========== */
    QSpinBox {{
        background-color: {COLORS['bg_dark']};
        color: {COLORS['text_primary']};
        border: 1px solid {COLORS['border']};
        border-radius: 8px;
        padding: 8px 12px;
    }}

    QSpinBox:hover {{
        border-color: {COLORS['border_hover']};
    }}

    QSpinBox:focus {{
        border: 2px solid {COLORS['border_focus']};
        padding: 7px 11px;
    }}

    QSpinBox::up-button, QSpinBox::down-button {{
        background: {COLORS['primary']};
        border: none;
        width: 20px;
    }}

    QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
        background: {COLORS['primary_hover']};
    }}

    /* ========== SCROLL BARS ========== */
    QScrollBar:vertical {{
        background: {COLORS['bg_dark']};
        width: 12px;
        border-radius: 6px;
        margin: 0px;
    }}

    QScrollBar::handle:vertical {{
        background: {COLORS['primary']};
        border-radius: 6px;
        min-height: 30px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {COLORS['primary_hover']};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background: {COLORS['bg_dark']};
        height: 12px;
        border-radius: 6px;
        margin: 0px;
    }}

    QScrollBar::handle:horizontal {{
        background: {COLORS['primary']};
        border-radius: 6px;
        min-width: 30px;
    }}

    QScrollBar::handle:horizontal:hover {{
        background: {COLORS['primary_hover']};
    }}

    /* ========== PROGRESS BAR ========== */
    QProgressBar {{
        background-color: {COLORS['bg_dark']};
        border: 1px solid {COLORS['border']};
        border-radius: 8px;
        text-align: center;
        color: {COLORS['text_primary']};
        padding: 2px;
    }}

    QProgressBar::chunk {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
            stop:0 {COLORS['primary']}, stop:1 {COLORS['secondary']});
        border-radius: 6px;
    }}

    /* ========== GROUP BOX ========== */
    QGroupBox {{
        background-color: {COLORS['bg_medium']};
        border: 1px solid {COLORS['border']};
        border-radius: 8px;
        margin-top: 12px;
        padding-top: 16px;
        font-weight: 600;
    }}

    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        left: 12px;
        padding: 4px 8px;
        background-color: {COLORS['bg_medium']};
        color: {COLORS['text_primary']};
    }}

    /* ========== MENU & MENU BAR ========== */
    QMenuBar {{
        background-color: {COLORS['bg_dark']};
        color: {COLORS['text_primary']};
        border-bottom: 1px solid {COLORS['border']};
    }}

    QMenuBar::item:selected {{
        background-color: {COLORS['primary']};
        color: white;
    }}

    QMenu {{
        background-color: {COLORS['bg_dark']};
        color: {COLORS['text_primary']};
        border: 1px solid {COLORS['border']};
        border-radius: 8px;
        padding: 4px;
    }}

    QMenu::item {{
        padding: 8px 24px;
        border-radius: 6px;
    }}

    QMenu::item:selected {{
        background-color: {COLORS['primary']};
        color: white;
    }}

    /* ========== TOOLTIP ========== */
    QToolTip {{
        background-color: {COLORS['bg_dark']};
        color: {COLORS['text_primary']};
        border: 1px solid {COLORS['border']};
        border-radius: 6px;
        padding: 6px 10px;
    }}

    /* ========== STATUS BAR ========== */
    QStatusBar {{
        background-color: {COLORS['bg_dark']};
        color: {COLORS['text_secondary']};
        border-top: 1px solid {COLORS['border']};
    }}
"""

# Button variants
BUTTON_SUCCESS = f"""
    QPushButton {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {COLORS['secondary']}, stop:1 #059669);
    }}
    QPushButton:hover {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {COLORS['secondary_hover']}, stop:1 {COLORS['secondary']});
    }}
"""

BUTTON_WARNING = f"""
    QPushButton {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {COLORS['warning']}, stop:1 #d97706);
    }}
    QPushButton:hover {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #fbbf24, stop:1 {COLORS['warning']});
    }}
"""

BUTTON_DANGER = f"""
    QPushButton {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 {COLORS['error']}, stop:1 #dc2626);
    }}
    QPushButton:hover {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #f87171, stop:1 {COLORS['error']});
    }}
"""
