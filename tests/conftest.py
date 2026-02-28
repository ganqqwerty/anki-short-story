"""Mock aqt/anki so that add-on code can be imported in a normal pytest run.

__init__.py does ``from aqt import mw, gui_hooks`` and ``from aqt.qt import *``
at module level, so these modules must exist in sys.modules before any add-on
import.  conftest.py is loaded by pytest before test collection — early enough.
"""

import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

# ---------------------------------------------------------------------------
# aqt.qt: a real module (not MagicMock) so that ``from aqt.qt import *``
# doesn't choke on MagicMock's __all__.  Explicit imports like QAction are
# added as MagicMock attributes so ``from aqt.qt import QAction`` works too.
# ---------------------------------------------------------------------------
_qt = types.ModuleType("aqt.qt")
_qt.QAction = MagicMock()
_qt.qconnect = MagicMock()
# Qt widgets for reviewer_menu.py
_qt.QDialog = MagicMock()
_qt.QVBoxLayout = MagicMock()
_qt.QHBoxLayout = MagicMock()
_qt.QLabel = MagicMock()
_qt.QTextEdit = MagicMock()
_qt.QPushButton = MagicMock()
_qt.QGroupBox = MagicMock()
_qt.QScrollArea = MagicMock()
_qt.QPlainTextEdit = MagicMock()
_qt.QComboBox = MagicMock()
_qt.QLineEdit = MagicMock()
_qt.QTabWidget = MagicMock()
_qt.QDialogButtonBox = MagicMock()
_qt.QWidget = MagicMock()
_qt.QGridLayout = MagicMock()
_qt.QCheckBox = MagicMock()
_qt.QMessageBox = MagicMock()
_qt.QMenu = MagicMock()
_qt.Qt = MagicMock()
_qt.QFileDialog = MagicMock()
sys.modules.setdefault("aqt.qt", _qt)

# ---------------------------------------------------------------------------
# aqt.webview: mock for AnkiWebView used in reviewer_menu.py
# ---------------------------------------------------------------------------
_webview = types.ModuleType("aqt.webview")
_webview.AnkiWebView = MagicMock()
sys.modules.setdefault("aqt.webview", _webview)

# ---------------------------------------------------------------------------
# Everything else: MagicMock auto-creates any accessed attribute, so
# ``from aqt import mw`` and ``from aqt.utils import showInfo`` just work.
# ---------------------------------------------------------------------------
for _name in ("aqt", "aqt.utils", "aqt.gui_hooks", "aqt.browser", "aqt.sound"):
    sys.modules.setdefault(_name, MagicMock())

# ---------------------------------------------------------------------------
# Make addon/ importable:  ``from anki_short_story.problematic_cards import …``
# ---------------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "addon"))
