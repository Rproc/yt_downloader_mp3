from __future__ import annotations

import os
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt, QThread, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from downloader_engine import (
    DownloadCancelledError,
    DownloadOptions,
    DownloadResult,
    OutputAudioProbe,
    ProgressUpdate,
    VideoInfo,
    download_audio,
    ensure_ffmpeg_tools,
    format_duration,
    inspect_url,
    validate_url,
)
from themes import (
    THEME_CLASSIC,
    THEMES,
    build_qt_palette,
    get_theme,
    make_classic_icon,
)


def _resource_path(filename: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / filename


def _reveal_in_explorer(path: Path) -> None:
    if not path.exists():
        return
    if sys.platform == "win32":
        if path.is_file():
            subprocess.Popen(["explorer", f"/select,{str(path)}"])
        else:
            os.startfile(str(path))
    else:
        subprocess.Popen(["xdg-open", str(path.parent if path.is_file() else path)])


def _open_file_default(path: Path) -> None:
    if not path.exists():
        return
    if sys.platform == "win32":
        os.startfile(str(path))
    else:
        subprocess.Popen(["xdg-open", str(path)])


class InspectWorker(QThread):
    loaded = Signal(object, bytes)  # VideoInfo, thumbnail_bytes
    failed = Signal(str)

    def __init__(self, url: str, allow_playlist: bool, cookies_browser: str) -> None:
        super().__init__()
        self.url = url
        self.allow_playlist = allow_playlist
        self.cookies_browser = cookies_browser

    def run(self) -> None:
        try:
            info = inspect_url(
                self.url,
                allow_playlist=self.allow_playlist,
                cookies_from_browser=self.cookies_browser,
            )
            thumb_bytes = b""
            if info.thumbnail_url:
                try:
                    req = urllib.request.Request(
                        info.thumbnail_url,
                        headers={"User-Agent": "Mozilla/5.0"},
                    )
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        thumb_bytes = resp.read()
                except Exception:
                    thumb_bytes = b""
            self.loaded.emit(info, thumb_bytes)
        except Exception as exc:
            self.failed.emit(str(exc))


class DownloadWorker(QThread):
    progress = Signal(object)  # ProgressUpdate
    finished_ok = Signal(object)  # DownloadResult
    cancelled = Signal()
    failed = Signal(str)

    def __init__(self, url: str, options: DownloadOptions) -> None:
        super().__init__()
        self.url = url
        self.options = options
        self._cancel_event = threading.Event()

    def request_cancel(self) -> None:
        self._cancel_event.set()

    def run(self) -> None:
        try:
            result = download_audio(
                url=self.url,
                options=self.options,
                on_progress=lambda upd: self.progress.emit(upd),
                cancel_event=self._cancel_event,
            )
            self.finished_ok.emit(result)
        except DownloadCancelledError:
            self.cancelled.emit()
        except Exception as exc:
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    SETTINGS_ORG = "Musicas"
    SETTINGS_APP = "YouTubeMP3Downloader"
    SETTINGS_THEME_KEY = "ui/theme"

    FORMAT_PRESETS = [
        ("MP3 — 320 kbps (CBR — Máxima qualidade MP3)", "mp3", 320),
        ("MP3 — 256 kbps (CBR)", "mp3", 256),
        ("MP3 — 192 kbps (CBR)", "mp3", 192),
        ("Áudio original (Sem recodificação — Opus/M4A)", "original", 0),
    ]

    COOKIE_OPTIONS = [
        ("Nenhum (padrão)", ""),
        ("Google Chrome", "chrome"),
        ("Microsoft Edge", "edge"),
        ("Mozilla Firefox", "firefox"),
        ("Brave", "brave"),
    ]

    def __init__(self, initial_url: str = "", initial_theme: str | None = None) -> None:
        super().__init__()
        self.setWindowTitle("YouTube → MP3 320 kbps")
        self.setMinimumSize(780, 620)
        self.resize(860, 700)

        icon_path = _resource_path("app_icon.ico")
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.settings = QSettings(self.SETTINGS_ORG, self.SETTINGS_APP)

        # Estado preservado entre trocas de tema
        self._url_text: str = initial_url.strip()
        self._output_dir_text: str = self._load_initial_output_dir()
        self._format_idx: int = self._load_initial_format_idx()
        self._cookies_idx: int = 0
        self._embed_cover: bool = self.settings.value("embed_cover", True, type=bool)
        self._embed_meta: bool = self.settings.value("embed_meta", True, type=bool)
        self._allow_playlist: bool = False

        self.current_info: VideoInfo | None = None
        self._thumb_bytes: bytes = b""
        self._video_title_text: str = "Cole um link do YouTube acima para analisar"
        self._video_meta_text: str = "Canal • Duração"
        self._source_badge_text: str = "Fonte YouTube: aguardando análise"
        self._status_text: str = "Pronto para baixar."
        self._speed_text: str = ""
        self._progress_value: int = 0
        self._progress_indeterminate: bool = False
        self._is_busy: bool = False
        self._is_downloading: bool = False

        self.last_output_path: Path | None = None
        self._history_entries: list[tuple[str, str]] = []  # (display_text, path_str)

        self.inspect_worker: InspectWorker | None = None
        self.download_worker: DownloadWorker | None = None

        self._statusbar_widgets: list[QWidget] = []
        self._theme_actions: dict[str, QAction] = {}
        self._current_theme_id: str = self._resolve_initial_theme(initial_theme)

        self._build_menu_bar()
        self._setup_shortcuts()
        self.set_theme(self._current_theme_id, persist=False)
        self._check_ffmpeg_startup()

        if self._url_text:
            self._start_inspect()

    @property
    def current_theme_id(self) -> str:
        return self._current_theme_id

    def _default_output_dir(self) -> Path:
        if getattr(sys, "frozen", False):
            base_dir = Path(sys.executable).resolve().parent / "downloads"
        else:
            base_dir = Path(__file__).resolve().parent / "downloads"
        base_dir.mkdir(parents=True, exist_ok=True)
        return base_dir

    def _load_initial_output_dir(self) -> str:
        saved_dir = str(self.settings.value("output_dir", "") or "").strip()
        if saved_dir and Path(saved_dir).exists():
            return saved_dir
        return str(self._default_output_dir())

    def _load_initial_format_idx(self) -> int:
        try:
            idx = int(self.settings.value("format_idx", 0) or 0)
        except (TypeError, ValueError):
            idx = 0
        return idx if 0 <= idx < len(self.FORMAT_PRESETS) else 0

    def _resolve_initial_theme(self, initial_theme: str | None) -> str:
        if initial_theme in THEMES:
            return initial_theme
        saved = str(self.settings.value(self.SETTINGS_THEME_KEY, THEME_CLASSIC) or THEME_CLASSIC)
        return saved if saved in THEMES else THEME_CLASSIC

    def _save_settings(self) -> None:
        raw_out = self._output_dir_text.strip()
        try:
            is_default_dir = bool(raw_out) and Path(raw_out).resolve() == self._default_output_dir().resolve()
        except OSError:
            is_default_dir = False
        self.settings.setValue("output_dir", "" if is_default_dir else raw_out)
        self.settings.setValue("format_idx", self._format_idx)
        self.settings.setValue("embed_cover", self._embed_cover)
        self.settings.setValue("embed_meta", self._embed_meta)
        self.settings.setValue(self.SETTINGS_THEME_KEY, self._current_theme_id)

    # --- Menu Bar (inclui menu de Tema, no mesmo padrão do Audio Trimmer) ---
    def _build_menu_bar(self) -> None:
        menu_bar = self.menuBar()

        # Arquivo
        file_menu = menu_bar.addMenu("&Arquivo")
        self.act_paste = QAction("Colar Link e Analisar", self)
        self.act_paste.setShortcut(QKeySequence("Ctrl+Shift+V"))
        self.act_paste.triggered.connect(self._paste_and_inspect)
        file_menu.addAction(self.act_paste)

        self.act_inspect = QAction("Analisar Link", self)
        self.act_inspect.triggered.connect(self._start_inspect)
        file_menu.addAction(self.act_inspect)

        self.act_download = QAction("Baixar e Extrair Áudio", self)
        self.act_download.setShortcut(QKeySequence("Ctrl+Return"))
        self.act_download.triggered.connect(self._start_download)
        file_menu.addAction(self.act_download)

        self.act_cancel = QAction("Cancelar Download", self)
        self.act_cancel.setEnabled(False)
        self.act_cancel.triggered.connect(self._cancel_download)
        file_menu.addAction(self.act_cancel)

        file_menu.addSeparator()
        self.act_choose_dir = QAction("Escolher Pasta de Destino...", self)
        self.act_choose_dir.triggered.connect(self._choose_output_dir)
        file_menu.addAction(self.act_choose_dir)

        self.act_open_dir = QAction("Abrir Pasta de Destino", self)
        self.act_open_dir.triggered.connect(self._open_output_dir)
        file_menu.addAction(self.act_open_dir)

        file_menu.addSeparator()
        self.act_exit = QAction("Sair", self)
        self.act_exit.setShortcut(QKeySequence("Alt+F4"))
        self.act_exit.triggered.connect(self.close)
        file_menu.addAction(self.act_exit)

        # Opções
        opts_menu = menu_bar.addMenu("&Opções")
        self.act_cover = QAction("Embutir capa (thumbnail)", self)
        self.act_cover.setCheckable(True)
        self.act_cover.setChecked(self._embed_cover)
        self.act_cover.toggled.connect(self._set_embed_cover)
        opts_menu.addAction(self.act_cover)

        self.act_meta = QAction("Incluir metadados (título / artista)", self)
        self.act_meta.setCheckable(True)
        self.act_meta.setChecked(self._embed_meta)
        self.act_meta.toggled.connect(self._set_embed_meta)
        opts_menu.addAction(self.act_meta)

        self.act_playlist = QAction("Baixar playlist completa", self)
        self.act_playlist.setCheckable(True)
        self.act_playlist.setChecked(self._allow_playlist)
        self.act_playlist.toggled.connect(self._set_allow_playlist)
        opts_menu.addAction(self.act_playlist)

        # Tema
        theme_menu = menu_bar.addMenu("&Tema")
        theme_group = QActionGroup(self)
        theme_group.setExclusive(True)
        for theme_id, spec in THEMES.items():
            act = QAction(spec.name, self)
            act.setCheckable(True)
            act.setStatusTip(spec.description)
            act.setToolTip(spec.description)
            act.triggered.connect(
                lambda checked, tid=theme_id: checked and self.set_theme(tid)
            )
            theme_group.addAction(act)
            theme_menu.addAction(act)
            self._theme_actions[theme_id] = act

    def _setup_shortcuts(self) -> None:
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self._focus_url)

    def _focus_url(self) -> None:
        self.url_input.setFocus()
        self.url_input.selectAll()

    # --- Alternância de temas ao vivo ---
    def set_theme(self, theme_id: str, persist: bool = True) -> None:
        spec = get_theme(theme_id)
        if self.centralWidget() is not None and spec.id == self._current_theme_id:
            return

        if hasattr(self, "url_input") and self.url_input is not None:
            self._url_text = self.url_input.text()
        if hasattr(self, "dir_input") and self.dir_input is not None:
            self._output_dir_text = self.dir_input.text()

        self._current_theme_id = spec.id
        for tid, act in self._theme_actions.items():
            act.blockSignals(True)
            act.setChecked(tid == spec.id)
            act.blockSignals(False)

        app = QApplication.instance()
        if isinstance(app, QApplication):
            app.setPalette(build_qt_palette(spec.id))
            app.setStyleSheet(spec.stylesheet)
        else:
            self.setPalette(build_qt_palette(spec.id))
            self.setStyleSheet(spec.stylesheet)

        self._clear_status_bar()
        if spec.id == THEME_CLASSIC:
            self._build_classic_ui()
        else:
            self._build_modern_ui()

        self._restore_ui_state()

        if persist:
            self._save_settings()

    def _clear_status_bar(self) -> None:
        sb = self.statusBar()
        for w in self._statusbar_widgets:
            sb.removeWidget(w)
            w.deleteLater()
        self._statusbar_widgets.clear()
        sb.clearMessage()

    def _make_classic_divider(self) -> QFrame:
        div = QFrame()
        div.setObjectName("ClassicDivider")
        div.setFrameShape(QFrame.Shape.VLine)
        div.setFixedHeight(20)
        return div

    # --- UI 1: Clássica (VLC / MPC) ---
    def _build_classic_ui(self) -> None:
        root = QWidget(self)
        self.setCentralWidget(root)
        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(6, 6, 6, 4)
        main_layout.setSpacing(6)

        icon_sz = QSize(14, 14)

        # Barra superior de URL estilo utilitário clássico
        top_bar = QFrame()
        top_bar.setObjectName("ClassicHeaderBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(6, 5, 6, 5)
        top_layout.setSpacing(5)

        lbl_url = QLabel("URL:")
        lbl_url.setStyleSheet("background: transparent; font-weight: 600;")
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.url_input.textChanged.connect(self._on_url_text_changed)
        self.url_input.returnPressed.connect(self._start_inspect)

        self.paste_btn = QPushButton("Colar")
        self.paste_btn.setObjectName("ClassicToolButton")
        self.paste_btn.setIcon(make_classic_icon("paste"))
        self.paste_btn.setIconSize(icon_sz)
        self.paste_btn.setToolTip("Colar link da área de transferência e analisar (Ctrl+Shift+V)")
        self.paste_btn.clicked.connect(self._paste_and_inspect)

        self.inspect_btn = QPushButton("Analisar")
        self.inspect_btn.setObjectName("ClassicToolButton")
        self.inspect_btn.setIcon(make_classic_icon("inspect"))
        self.inspect_btn.setIconSize(icon_sz)
        self.inspect_btn.setToolTip("Consultar título, capa e stream de áudio original")
        self.inspect_btn.clicked.connect(self._start_inspect)

        self.download_btn = QPushButton("Baixar MP3 (320 kbps)")
        self.download_btn.setObjectName("PrimaryButton")
        self.download_btn.setIcon(make_classic_icon("download"))
        self.download_btn.setIconSize(icon_sz)
        self.download_btn.setToolTip("Baixar e extrair áudio (Ctrl+Enter)")
        self.download_btn.clicked.connect(self._start_download)

        self.cancel_btn = QPushButton("Cancelar")
        self.cancel_btn.setObjectName("DangerButton")
        self.cancel_btn.setIcon(make_classic_icon("cancel"))
        self.cancel_btn.setIconSize(icon_sz)
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._cancel_download)

        top_layout.addWidget(lbl_url)
        top_layout.addWidget(self.url_input, 1)
        top_layout.addWidget(self.paste_btn)
        top_layout.addWidget(self.inspect_btn)
        top_layout.addWidget(self._make_classic_divider())
        top_layout.addWidget(self.cancel_btn)
        top_layout.addWidget(self.download_btn)
        main_layout.addWidget(top_bar)

        # Grupo 1: Prévia da mídia (thumbnail em viewport rebaixado escuro estilo MPC/VLC)
        preview_group = QGroupBox("Prévia da Mídia")
        preview_layout = QHBoxLayout(preview_group)
        preview_layout.setContentsMargins(8, 8, 8, 6)
        preview_layout.setSpacing(10)

        viewport = QFrame()
        viewport.setObjectName("ClassicViewport")
        vp_layout = QVBoxLayout(viewport)
        vp_layout.setContentsMargins(1, 1, 1, 1)
        vp_layout.setSpacing(0)

        self.thumb_label = QLabel("Sem prévia")
        self.thumb_label.setObjectName("ThumbLabel")
        self.thumb_label.setFixedSize(176, 99)
        self.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vp_layout.addWidget(self.thumb_label)
        preview_layout.addWidget(viewport, 0)

        info_col = QVBoxLayout()
        info_col.setSpacing(5)
        self.video_title_lbl = QLabel()
        self.video_title_lbl.setObjectName("VideoTitleLabel")
        self.video_title_lbl.setWordWrap(True)
        info_col.addWidget(self.video_title_lbl)

        self.video_meta_lbl = QLabel()
        self.video_meta_lbl.setObjectName("MetaLabel")
        info_col.addWidget(self.video_meta_lbl)

        badge_row = QHBoxLayout()
        self.source_badge = QLabel()
        self.source_badge.setObjectName("ClassicLcd")
        badge_row.addWidget(self.source_badge, 0)
        badge_row.addStretch(1)
        info_col.addLayout(badge_row)
        info_col.addStretch(1)

        preview_layout.addLayout(info_col, 1)
        main_layout.addWidget(preview_group)

        # Grupo 2: Configurações de extração
        cfg_group = QGroupBox("Configurações de Extração")
        cfg_grid = QGridLayout(cfg_group)
        cfg_grid.setContentsMargins(8, 8, 8, 6)
        cfg_grid.setHorizontalSpacing(8)
        cfg_grid.setVerticalSpacing(6)

        cfg_grid.addWidget(QLabel("Salvar em:"), 0, 0)
        self.dir_input = QLineEdit()
        self.dir_input.setReadOnly(True)
        cfg_grid.addWidget(self.dir_input, 0, 1)

        dir_btns = QHBoxLayout()
        dir_btns.setSpacing(4)
        self.browse_btn = QPushButton("Procurar...")
        self.browse_btn.setIcon(make_classic_icon("folder"))
        self.browse_btn.setIconSize(icon_sz)
        self.browse_btn.clicked.connect(self._choose_output_dir)
        dir_btns.addWidget(self.browse_btn)

        self.open_dir_btn = QPushButton("Abrir Pasta")
        self.open_dir_btn.clicked.connect(self._open_output_dir)
        dir_btns.addWidget(self.open_dir_btn)
        cfg_grid.addLayout(dir_btns, 0, 2)

        cfg_grid.addWidget(QLabel("Formato / Bitrate:"), 1, 0)
        self.format_combo = QComboBox()
        for label, _, _ in self.FORMAT_PRESETS:
            self.format_combo.addItem(label)
        self.format_combo.currentIndexChanged.connect(self._on_format_changed)
        cfg_grid.addWidget(self.format_combo, 1, 1, 1, 2)

        cfg_grid.addWidget(QLabel("Cookies (opcional):"), 2, 0)
        self.cookies_combo = QComboBox()
        for label, _ in self.COOKIE_OPTIONS:
            self.cookies_combo.addItem(label)
        self.cookies_combo.setToolTip(
            "Opcional: usa a sessão logada do navegador para vídeos restritos ou áudio 256 kbps do YouTube Premium."
        )
        self.cookies_combo.currentIndexChanged.connect(self._on_cookies_changed)
        cfg_grid.addWidget(self.cookies_combo, 2, 1, 1, 2)

        checks_row = QHBoxLayout()
        checks_row.setSpacing(16)
        self.cb_cover = QCheckBox("Embutir capa (thumbnail)")
        self.cb_cover.toggled.connect(self._set_embed_cover)
        checks_row.addWidget(self.cb_cover)

        self.cb_meta = QCheckBox("Incluir metadados (título / artista)")
        self.cb_meta.toggled.connect(self._set_embed_meta)
        checks_row.addWidget(self.cb_meta)

        self.cb_playlist = QCheckBox("Baixar playlist completa")
        self.cb_playlist.toggled.connect(self._set_allow_playlist)
        checks_row.addWidget(self.cb_playlist)
        checks_row.addStretch(1)
        cfg_grid.addLayout(checks_row, 3, 0, 1, 3)

        cfg_grid.setColumnStretch(1, 1)
        main_layout.addWidget(cfg_group)

        # Grupo 3: Downloads concluídos + barra de ações do arquivo
        hist_group = QGroupBox("Downloads Concluídos (duplo clique para abrir no Explorer)")
        hist_layout = QVBoxLayout(hist_group)
        hist_layout.setContentsMargins(8, 8, 8, 6)
        hist_layout.setSpacing(6)

        self.history_list = QListWidget()
        self.history_list.setMinimumHeight(110)
        self.history_list.itemDoubleClicked.connect(self._on_history_double_click)
        hist_layout.addWidget(self.history_list, 1)

        hist_bar = QHBoxLayout()
        hist_bar.setSpacing(5)
        self.open_last_btn = QPushButton("Tocar Último")
        self.open_last_btn.setIcon(make_classic_icon("play"))
        self.open_last_btn.setIconSize(icon_sz)
        self.open_last_btn.clicked.connect(self._play_last_file)
        hist_bar.addWidget(self.open_last_btn)

        self.reveal_last_btn = QPushButton("Mostrar no Explorer")
        self.reveal_last_btn.setIcon(make_classic_icon("folder"))
        self.reveal_last_btn.setIconSize(icon_sz)
        self.reveal_last_btn.clicked.connect(self._reveal_last_file)
        hist_bar.addWidget(self.reveal_last_btn)

        hist_bar.addStretch(1)

        self.clear_hist_btn = QPushButton("Limpar Lista")
        self.clear_hist_btn.setIcon(make_classic_icon("clear"))
        self.clear_hist_btn.setIconSize(icon_sz)
        self.clear_hist_btn.clicked.connect(self._clear_history)
        hist_bar.addWidget(self.clear_hist_btn)
        hist_layout.addLayout(hist_bar)

        main_layout.addWidget(hist_group, 1)

        # Barra de status clássica (estilo MPC-HC / VLC)
        sb = self.statusBar()
        sb.setVisible(True)
        sb.setSizeGripEnabled(True)

        self.status_lbl = QLabel()
        self.status_lbl.setObjectName("StatusCell")

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setFixedWidth(155)
        self.progress_bar.setTextVisible(True)

        self.speed_lbl = QLabel()
        self.speed_lbl.setObjectName("StatusTimeCell")

        self.quality_badge = QLabel()
        self.quality_badge.setObjectName("BadgeQuality")

        sb.addWidget(self.status_lbl, 1)
        sb.addPermanentWidget(self.progress_bar)
        sb.addPermanentWidget(self.speed_lbl)
        sb.addPermanentWidget(self.quality_badge)

        self._statusbar_widgets = [
            self.status_lbl,
            self.progress_bar,
            self.speed_lbl,
            self.quality_badge,
        ]

    # --- UI 2: Moderna (Escura) ---
    def _build_modern_ui(self) -> None:
        self.statusBar().setVisible(False)

        central = QWidget(self)
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 14, 18, 16)
        root.setSpacing(12)

        # Header
        header_row = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title_lbl = QLabel("YouTube → MP3 320 kbps")
        title_lbl.setObjectName("TitleLabel")
        subtitle_lbl = QLabel(
            "Baixa o melhor stream de áudio disponível e converte com FFmpeg"
        )
        subtitle_lbl.setObjectName("MetaLabel")
        title_box.addWidget(title_lbl)
        title_box.addWidget(subtitle_lbl)
        header_row.addLayout(title_box, 1)

        self.quality_badge = QLabel("MP3 320 kbps CBR")
        self.quality_badge.setObjectName("BadgeQuality")
        header_row.addWidget(self.quality_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(header_row)

        # Card 1: Link do YouTube
        url_card = QFrame()
        url_card.setObjectName("Card")
        url_layout = QVBoxLayout(url_card)
        url_layout.setContentsMargins(14, 12, 14, 12)
        url_layout.setSpacing(8)

        url_sec = QLabel("Link do vídeo ou playlist")
        url_sec.setObjectName("SectionLabel")
        url_layout.addWidget(url_sec)

        url_row = QHBoxLayout()
        url_row.setSpacing(8)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("https://www.youtube.com/watch?v=...")
        self.url_input.textChanged.connect(self._on_url_text_changed)
        self.url_input.returnPressed.connect(self._start_inspect)
        url_row.addWidget(self.url_input, 1)

        self.paste_btn = QPushButton("Colar")
        self.paste_btn.clicked.connect(self._paste_and_inspect)
        url_row.addWidget(self.paste_btn)

        self.inspect_btn = QPushButton("Analisar")
        self.inspect_btn.clicked.connect(self._start_inspect)
        url_row.addWidget(self.inspect_btn)
        url_layout.addLayout(url_row)
        root.addWidget(url_card)

        # Card 2: Preview do vídeo
        preview_card = QFrame()
        preview_card.setObjectName("Card")
        preview_layout = QHBoxLayout(preview_card)
        preview_layout.setContentsMargins(14, 12, 14, 12)
        preview_layout.setSpacing(14)

        self.thumb_label = QLabel("Sem prévia")
        self.thumb_label.setObjectName("ThumbLabel")
        self.thumb_label.setFixedSize(192, 108)
        self.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_layout.addWidget(self.thumb_label, 0)

        info_col = QVBoxLayout()
        info_col.setSpacing(6)
        self.video_title_lbl = QLabel()
        self.video_title_lbl.setObjectName("VideoTitleLabel")
        self.video_title_lbl.setWordWrap(True)
        info_col.addWidget(self.video_title_lbl)

        self.video_meta_lbl = QLabel()
        self.video_meta_lbl.setObjectName("MetaLabel")
        info_col.addWidget(self.video_meta_lbl)

        badge_row = QHBoxLayout()
        self.source_badge = QLabel()
        self.source_badge.setObjectName("BadgeSource")
        badge_row.addWidget(self.source_badge, 0)
        badge_row.addStretch(1)
        info_col.addLayout(badge_row)

        info_col.addStretch(1)
        preview_layout.addLayout(info_col, 1)
        root.addWidget(preview_card)

        # Card 3: Configurações de saída
        cfg_card = QFrame()
        cfg_card.setObjectName("Card")
        cfg_grid = QGridLayout(cfg_card)
        cfg_grid.setContentsMargins(14, 12, 14, 12)
        cfg_grid.setHorizontalSpacing(12)
        cfg_grid.setVerticalSpacing(10)

        cfg_sec = QLabel("Configurações de extração")
        cfg_sec.setObjectName("SectionLabel")
        cfg_grid.addWidget(cfg_sec, 0, 0, 1, 3)

        cfg_grid.addWidget(QLabel("Pasta de destino:"), 1, 0)
        self.dir_input = QLineEdit()
        self.dir_input.setReadOnly(True)
        cfg_grid.addWidget(self.dir_input, 1, 1)

        dir_btns = QHBoxLayout()
        dir_btns.setSpacing(6)
        self.browse_btn = QPushButton("Escolher...")
        self.browse_btn.clicked.connect(self._choose_output_dir)
        dir_btns.addWidget(self.browse_btn)

        self.open_dir_btn = QPushButton("Abrir pasta")
        self.open_dir_btn.clicked.connect(self._open_output_dir)
        dir_btns.addWidget(self.open_dir_btn)
        cfg_grid.addLayout(dir_btns, 1, 2)

        cfg_grid.addWidget(QLabel("Formato / Bitrate:"), 2, 0)
        self.format_combo = QComboBox()
        for label, _, _ in self.FORMAT_PRESETS:
            self.format_combo.addItem(label)
        self.format_combo.currentIndexChanged.connect(self._on_format_changed)
        cfg_grid.addWidget(self.format_combo, 2, 1, 1, 2)

        cfg_grid.addWidget(QLabel("Cookies (opcional):"), 3, 0)
        self.cookies_combo = QComboBox()
        for label, _ in self.COOKIE_OPTIONS:
            self.cookies_combo.addItem(label)
        self.cookies_combo.setToolTip(
            "Opcional: usa a sessão logada do navegador para vídeos restritos ou áudio 256 kbps do YouTube Premium."
        )
        self.cookies_combo.currentIndexChanged.connect(self._on_cookies_changed)
        cfg_grid.addWidget(self.cookies_combo, 3, 1, 1, 2)

        checks_row = QHBoxLayout()
        checks_row.setSpacing(18)
        self.cb_cover = QCheckBox("Embutir capa (thumbnail)")
        self.cb_cover.toggled.connect(self._set_embed_cover)
        checks_row.addWidget(self.cb_cover)

        self.cb_meta = QCheckBox("Incluir metadados (título / artista)")
        self.cb_meta.toggled.connect(self._set_embed_meta)
        checks_row.addWidget(self.cb_meta)

        self.cb_playlist = QCheckBox("Baixar playlist completa")
        self.cb_playlist.toggled.connect(self._set_allow_playlist)
        checks_row.addWidget(self.cb_playlist)
        checks_row.addStretch(1)
        cfg_grid.addLayout(checks_row, 4, 0, 1, 3)

        cfg_grid.setColumnStretch(1, 1)
        root.addWidget(cfg_card)

        # Card 4: Progresso e ações
        action_card = QFrame()
        action_card.setObjectName("Card")
        action_layout = QVBoxLayout(action_card)
        action_layout.setContentsMargins(14, 12, 14, 12)
        action_layout.setSpacing(8)

        status_row = QHBoxLayout()
        self.status_lbl = QLabel()
        self.status_lbl.setObjectName("MetaLabel")
        status_row.addWidget(self.status_lbl, 1)

        self.speed_lbl = QLabel()
        self.speed_lbl.setObjectName("MetaLabel")
        status_row.addWidget(self.speed_lbl, 0)
        action_layout.addLayout(status_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        action_layout.addWidget(self.progress_bar)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.open_last_btn = QPushButton("Tocar último")
        self.open_last_btn.clicked.connect(self._play_last_file)
        btn_row.addWidget(self.open_last_btn)

        self.reveal_last_btn = QPushButton("Mostrar no Explorer")
        self.reveal_last_btn.clicked.connect(self._reveal_last_file)
        btn_row.addWidget(self.reveal_last_btn)

        btn_row.addStretch(1)

        self.cancel_btn = QPushButton("Cancelar")
        self.cancel_btn.setObjectName("DangerButton")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._cancel_download)
        btn_row.addWidget(self.cancel_btn)

        self.download_btn = QPushButton("Baixar e Extrair MP3")
        self.download_btn.setObjectName("PrimaryButton")
        self.download_btn.clicked.connect(self._start_download)
        btn_row.addWidget(self.download_btn)

        action_layout.addLayout(btn_row)
        root.addWidget(action_card)

        # Card 5: Histórico da sessão
        hist_card = QFrame()
        hist_card.setObjectName("Card")
        hist_layout = QVBoxLayout(hist_card)
        hist_layout.setContentsMargins(14, 10, 14, 12)
        hist_layout.setSpacing(6)

        hist_header = QHBoxLayout()
        hist_sec = QLabel("Downloads concluídos (duplo clique para abrir pasta)")
        hist_sec.setObjectName("SectionLabel")
        hist_header.addWidget(hist_sec, 1)

        self.clear_hist_btn = QPushButton("Limpar")
        self.clear_hist_btn.clicked.connect(self._clear_history)
        hist_header.addWidget(self.clear_hist_btn)
        hist_layout.addLayout(hist_header)

        self.history_list = QListWidget()
        self.history_list.setMinimumHeight(110)
        self.history_list.itemDoubleClicked.connect(self._on_history_double_click)
        hist_layout.addWidget(self.history_list, 1)
        root.addWidget(hist_card, 1)

    def _restore_ui_state(self) -> None:
        self.url_input.blockSignals(True)
        self.url_input.setText(self._url_text)
        self.url_input.blockSignals(False)

        self.dir_input.setText(self._output_dir_text)

        self.format_combo.blockSignals(True)
        self.format_combo.setCurrentIndex(self._format_idx)
        self.format_combo.blockSignals(False)

        self.cookies_combo.blockSignals(True)
        self.cookies_combo.setCurrentIndex(self._cookies_idx)
        self.cookies_combo.blockSignals(False)

        self.cb_cover.blockSignals(True)
        self.cb_cover.setChecked(self._embed_cover)
        self.cb_cover.blockSignals(False)

        self.cb_meta.blockSignals(True)
        self.cb_meta.setChecked(self._embed_meta)
        self.cb_meta.blockSignals(False)

        self.cb_playlist.blockSignals(True)
        self.cb_playlist.setChecked(self._allow_playlist)
        self.cb_playlist.blockSignals(False)

        self.video_title_lbl.setText(self._video_title_text)
        self.video_meta_lbl.setText(self._video_meta_text)
        self.source_badge.setText(self._source_badge_text)
        self._apply_thumbnail_pixmap()

        self.status_lbl.setText(self._status_text)
        self.speed_lbl.setText(self._speed_text)
        if self._progress_indeterminate:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(self._progress_value)

        has_last = self.last_output_path is not None and self.last_output_path.exists()
        self.open_last_btn.setEnabled(has_last)
        self.reveal_last_btn.setEnabled(has_last)

        self.history_list.clear()
        for display_text, path_str in self._history_entries:
            item = QListWidgetItem(display_text)
            item.setData(Qt.ItemDataRole.UserRole, path_str)
            self.history_list.addItem(item)
        self.clear_hist_btn.setEnabled(bool(self._history_entries))

        self._refresh_format_labels()
        self._set_busy(self._is_busy, downloading=self._is_downloading)

    def _apply_thumbnail_pixmap(self) -> None:
        if self._thumb_bytes:
            pix = QPixmap()
            if pix.loadFromData(self._thumb_bytes):
                scaled = pix.scaled(
                    self.thumb_label.size(),
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.thumb_label.setPixmap(scaled)
                return
        self.thumb_label.setPixmap(QPixmap())
        self.thumb_label.setText("Sem prévia")

    def _check_ffmpeg_startup(self) -> None:
        try:
            ensure_ffmpeg_tools()
        except Exception as exc:
            self._set_status(f"Atenção: {exc}")
            QMessageBox.warning(self, "FFmpeg não encontrado", str(exc))

    def _on_url_text_changed(self, text: str) -> None:
        self._url_text = text

    def _on_cookies_changed(self, idx: int) -> None:
        self._cookies_idx = idx

    def _set_embed_cover(self, checked: bool) -> None:
        self._embed_cover = bool(checked)
        if hasattr(self, "cb_cover") and self.cb_cover.isChecked() != self._embed_cover:
            self.cb_cover.blockSignals(True)
            self.cb_cover.setChecked(self._embed_cover)
            self.cb_cover.blockSignals(False)
        if self.act_cover.isChecked() != self._embed_cover:
            self.act_cover.blockSignals(True)
            self.act_cover.setChecked(self._embed_cover)
            self.act_cover.blockSignals(False)

    def _set_embed_meta(self, checked: bool) -> None:
        self._embed_meta = bool(checked)
        if hasattr(self, "cb_meta") and self.cb_meta.isChecked() != self._embed_meta:
            self.cb_meta.blockSignals(True)
            self.cb_meta.setChecked(self._embed_meta)
            self.cb_meta.blockSignals(False)
        if self.act_meta.isChecked() != self._embed_meta:
            self.act_meta.blockSignals(True)
            self.act_meta.setChecked(self._embed_meta)
            self.act_meta.blockSignals(False)

    def _set_allow_playlist(self, checked: bool) -> None:
        self._allow_playlist = bool(checked)
        if hasattr(self, "cb_playlist") and self.cb_playlist.isChecked() != self._allow_playlist:
            self.cb_playlist.blockSignals(True)
            self.cb_playlist.setChecked(self._allow_playlist)
            self.cb_playlist.blockSignals(False)
        if self.act_playlist.isChecked() != self._allow_playlist:
            self.act_playlist.blockSignals(True)
            self.act_playlist.setChecked(self._allow_playlist)
            self.act_playlist.blockSignals(False)

    def _on_format_changed(self) -> None:
        self._format_idx = self.format_combo.currentIndex()
        self._refresh_format_labels()

    def _refresh_format_labels(self) -> None:
        _, fmt, bitrate = self.FORMAT_PRESETS[self._format_idx]
        is_mp3 = fmt == "mp3"
        self.cb_cover.setEnabled(not self._is_busy and is_mp3)
        self.act_cover.setEnabled(not self._is_busy and is_mp3)
        if is_mp3:
            self.quality_badge.setText(f"MP3 {bitrate} kbps CBR")
            if self._current_theme_id == THEME_CLASSIC:
                self.download_btn.setText(f"Baixar MP3 ({bitrate}k)")
            else:
                self.download_btn.setText(f"Baixar e Extrair MP3 ({bitrate} kbps)")
        else:
            self.quality_badge.setText("Áudio Original (Sem Re-encode)")
            self.download_btn.setText("Baixar Original" if self._current_theme_id == THEME_CLASSIC else "Baixar Áudio Original")

        if self.current_info is not None:
            out_label = f"MP3 {bitrate} kbps CBR" if is_mp3 else "Áudio original"
            self._source_badge_text = (
                f"Fonte YouTube: {self.current_info.source_audio_summary}  →  Saída: {out_label}"
            )
            self.source_badge.setText(self._source_badge_text)

    def _set_status(self, text: str, speed: str | None = None) -> None:
        self._status_text = text
        self.status_lbl.setText(text)
        if speed is not None:
            self._speed_text = speed
            self.speed_lbl.setText(speed)

    def _choose_output_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Escolher pasta de destino",
            self._output_dir_text or str(Path.home()),
        )
        if chosen:
            self._output_dir_text = chosen
            self.dir_input.setText(chosen)
            self._save_settings()

    def _open_output_dir(self) -> None:
        p = Path(self._output_dir_text.strip() or str(self._default_output_dir()))
        p.mkdir(parents=True, exist_ok=True)
        _reveal_in_explorer(p)

    def _paste_and_inspect(self) -> None:
        text = QApplication.clipboard().text().strip()
        if text:
            self._url_text = text
            self.url_input.setText(text)
            self._start_inspect()

    def _set_busy(self, busy: bool, downloading: bool = False) -> None:
        self._is_busy = busy
        self._is_downloading = downloading
        is_mp3 = self._selected_format()[0] == "mp3"

        self.url_input.setEnabled(not busy)
        self.paste_btn.setEnabled(not busy)
        self.inspect_btn.setEnabled(not busy)
        self.browse_btn.setEnabled(not busy)
        self.format_combo.setEnabled(not busy)
        self.cookies_combo.setEnabled(not busy)
        self.cb_cover.setEnabled(not busy and is_mp3)
        self.cb_meta.setEnabled(not busy)
        self.cb_playlist.setEnabled(not busy)
        self.download_btn.setEnabled(not busy)
        self.cancel_btn.setVisible(downloading)
        self.cancel_btn.setEnabled(downloading)

        self.act_paste.setEnabled(not busy)
        self.act_inspect.setEnabled(not busy)
        self.act_download.setEnabled(not busy)
        self.act_cancel.setEnabled(downloading)
        self.act_choose_dir.setEnabled(not busy)
        self.act_cover.setEnabled(not busy and is_mp3)
        self.act_meta.setEnabled(not busy)
        self.act_playlist.setEnabled(not busy)

    def _selected_format(self) -> tuple[str, int]:
        _, fmt, br = self.FORMAT_PRESETS[self._format_idx]
        return fmt, br

    def _selected_cookies(self) -> str:
        _, browser = self.COOKIE_OPTIONS[self._cookies_idx]
        return browser

    def _start_inspect(self) -> None:
        raw_url = self.url_input.text().strip()
        try:
            clean_url = validate_url(raw_url)
        except ValueError as exc:
            QMessageBox.information(self, "Link inválido", str(exc))
            return

        self._set_busy(True, downloading=False)
        self._set_status("Consultando informações do vídeo no YouTube...", "")
        self._progress_indeterminate = True
        self.progress_bar.setRange(0, 0)

        self.inspect_worker = InspectWorker(
            url=clean_url,
            allow_playlist=self._allow_playlist,
            cookies_browser=self._selected_cookies(),
        )
        self.inspect_worker.loaded.connect(self._on_inspect_loaded)
        self.inspect_worker.failed.connect(self._on_inspect_failed)
        self.inspect_worker.start()

    def _on_inspect_loaded(self, info: VideoInfo, thumb_bytes: bytes) -> None:
        self.current_info = info
        self._thumb_bytes = thumb_bytes
        self._set_busy(False)
        self._progress_indeterminate = False
        self._progress_value = 0
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)

        self._video_title_text = info.title
        self.video_title_lbl.setText(self._video_title_text)

        channel_txt = info.channel or "YouTube"
        dur_txt = format_duration(info.duration)
        if info.is_playlist:
            self._video_meta_text = (
                f"{channel_txt}  •  {info.playlist_count} vídeos  •  Duração total: {dur_txt}"
            )
        else:
            self._video_meta_text = f"{channel_txt}  •  Duração: {dur_txt}"
        self.video_meta_lbl.setText(self._video_meta_text)

        fmt, br = self._selected_format()
        out_label = f"MP3 {br} kbps CBR" if fmt == "mp3" else "Áudio original"
        self._source_badge_text = (
            f"Fonte YouTube: {info.source_audio_summary}  →  Saída: {out_label}"
        )
        self.source_badge.setText(self._source_badge_text)
        self._apply_thumbnail_pixmap()

        self._set_status("Pronto para baixar.", "")

    def _on_inspect_failed(self, err: str) -> None:
        self._set_busy(False)
        self._progress_indeterminate = False
        self._progress_value = 0
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self._set_status("Falha ao analisar link.", "")
        QMessageBox.critical(self, "Erro ao analisar vídeo", err)

    def _start_download(self) -> None:
        raw_url = self.url_input.text().strip()
        try:
            clean_url = validate_url(raw_url)
        except ValueError as exc:
            QMessageBox.information(self, "Link inválido", str(exc))
            return

        out_dir = Path(self._output_dir_text.strip() or str(self._default_output_dir()))
        fmt, br = self._selected_format()
        self._save_settings()

        options = DownloadOptions(
            output_dir=out_dir,
            output_format=fmt,
            bitrate_kbps=br,
            embed_thumbnail=self._embed_cover,
            embed_metadata=self._embed_meta,
            allow_playlist=self._allow_playlist,
            cookies_from_browser=self._selected_cookies(),
        )

        self._set_busy(True, downloading=True)
        self._progress_indeterminate = False
        self._progress_value = 0
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self._set_status("Iniciando download...", "")

        self.download_worker = DownloadWorker(clean_url, options)
        self.download_worker.progress.connect(self._on_download_progress)
        self.download_worker.finished_ok.connect(self._on_download_finished)
        self.download_worker.cancelled.connect(self._on_download_cancelled)
        self.download_worker.failed.connect(self._on_download_failed)
        self.download_worker.start()

    def _cancel_download(self) -> None:
        if self.download_worker is not None:
            self.cancel_btn.setEnabled(False)
            self.act_cancel.setEnabled(False)
            self._set_status("Cancelando...")
            self.download_worker.request_cancel()

    def _on_download_progress(self, upd: ProgressUpdate) -> None:
        if upd.stage == "converting":
            self._progress_indeterminate = True
            self.progress_bar.setRange(0, 0)
            self._set_status(upd.detail, "FFmpeg")
        else:
            self._progress_indeterminate = False
            if self.progress_bar.maximum() == 0:
                self.progress_bar.setRange(0, 100)
            self._progress_value = int(round(upd.percent))
            self.progress_bar.setValue(self._progress_value)
            parts = []
            if upd.speed_text:
                parts.append(upd.speed_text)
            if upd.eta_text:
                parts.append(f"ETA {upd.eta_text}")
            self._set_status(upd.detail, "  •  ".join(parts))

    def _on_download_finished(self, result: DownloadResult) -> None:
        self._set_busy(False)
        self._progress_indeterminate = False
        self._progress_value = 100
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)

        if result.files:
            first: OutputAudioProbe = result.files[0]
            self.last_output_path = first.path
            self.open_last_btn.setEnabled(True)
            self.reveal_last_btn.setEnabled(True)

            if len(result.files) == 1:
                self._set_status(f"Salvo: {first.path.name} ({first.summary_text})", "Concluído")
            else:
                self._set_status(f"{len(result.files)} arquivos salvos com sucesso!", "Concluído")

            for probed in result.files:
                item_text = f"✓  {probed.path.name}\n     {probed.summary_text}"
                path_str = str(probed.path)
                self._history_entries.insert(0, (item_text, path_str))
                item = QListWidgetItem(item_text)
                item.setData(Qt.ItemDataRole.UserRole, path_str)
                self.history_list.insertItem(0, item)
            self.clear_hist_btn.setEnabled(True)

            if self.current_info is None or self.current_info.title != result.title:
                self._video_title_text = result.title
                self.video_title_lbl.setText(self._video_title_text)
            if result.source_codec:
                src = (
                    f"{result.source_codec.upper()} ~{int(round(result.source_abr))} kbps"
                    if result.source_abr > 0
                    else result.source_codec.upper()
                )
                self._source_badge_text = (
                    f"Fonte YouTube: {src}  →  Verificado: {first.codec_name.upper()} {first.bit_rate_kbps} kbps"
                )
                self.source_badge.setText(self._source_badge_text)

    def _on_download_cancelled(self) -> None:
        self._set_busy(False)
        self._progress_indeterminate = False
        self._progress_value = 0
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self._set_status("Download cancelado.", "")

    def _on_download_failed(self, err: str) -> None:
        self._set_busy(False)
        self._progress_indeterminate = False
        self._progress_value = 0
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self._set_status("Erro durante o download.", "")
        QMessageBox.critical(self, "Erro ao baixar áudio", err)

    def _play_last_file(self) -> None:
        if self.last_output_path:
            _open_file_default(self.last_output_path)

    def _reveal_last_file(self) -> None:
        if self.last_output_path:
            _reveal_in_explorer(self.last_output_path)

    def _clear_history(self) -> None:
        self._history_entries.clear()
        self.history_list.clear()
        self.clear_hist_btn.setEnabled(False)

    def _on_history_double_click(self, item: QListWidgetItem) -> None:
        path_str = item.data(Qt.ItemDataRole.UserRole)
        if path_str:
            _reveal_in_explorer(Path(path_str))

    def closeEvent(self, event) -> None:
        self._save_settings()
        if self.download_worker and self.download_worker.isRunning():
            self.download_worker.request_cancel()
            self.download_worker.wait(2000)
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("YouTubeMP3Downloader")

    icon_path = _resource_path("app_icon.ico")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    initial_url = sys.argv[1] if len(sys.argv) > 1 else ""
    win = MainWindow(initial_url=initial_url)
    if icon_path.exists():
        win.setWindowIcon(QIcon(str(icon_path)))
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
