from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from downloader_engine import (
    DownloadOptions,
    _clean_codec_name,
    _extract_best_audio_meta,
    build_ydl_options,
    ensure_ffmpeg_tools,
    format_bytes,
    format_duration,
    probe_output_audio,
    validate_url,
)
from themes import THEME_CLASSIC, THEME_MODERN, THEMES, get_theme, make_classic_icon


class DownloaderEngineTests(unittest.TestCase):
    def test_validate_url(self) -> None:
        self.assertEqual(
            validate_url("  https://www.youtube.com/watch?v=fprFSOPLPZw  "),
            "https://www.youtube.com/watch?v=fprFSOPLPZw",
        )
        with self.assertRaises(ValueError):
            validate_url("")
        with self.assertRaises(ValueError):
            validate_url("youtube.com/watch?v=123")

    def test_formatters(self) -> None:
        self.assertEqual(format_duration(0), "00:00")
        self.assertEqual(format_duration(185), "03:05")
        self.assertEqual(format_duration(3661), "01:01:01")
        self.assertEqual(format_bytes(512), "512 B")
        self.assertEqual(format_bytes(1024 * 1024 * 3.5), "3.5 MB")

    def test_clean_codec_and_best_audio_selection(self) -> None:
        self.assertEqual(_clean_codec_name("mp4a.40.2"), "aac")
        self.assertEqual(_clean_codec_name("opus"), "opus")
        info = {
            "formats": [
                {"acodec": "mp4a.40.2", "vcodec": "none", "abr": 128.0, "ext": "m4a"},
                {"acodec": "opus", "vcodec": "none", "abr": 160.2, "ext": "webm"},
                {"acodec": "mp4a.40.2", "vcodec": "avc1", "abr": 192.0, "ext": "mp4"},
            ]
        }
        codec, abr, ext = _extract_best_audio_meta(info)
        self.assertEqual(codec, "opus")
        self.assertAlmostEqual(abr, 160.2)
        self.assertEqual(ext, "webm")

    def test_build_ydl_options_mp3_320(self) -> None:
        opts = DownloadOptions(
            output_dir=Path("C:/tmp/out"),
            output_format="mp3",
            bitrate_kbps=320,
            embed_thumbnail=True,
            embed_metadata=True,
            allow_playlist=False,
        )
        ydl = build_ydl_options(
            options=opts,
            ffmpeg_dir="C:/ffmpeg/bin",
            progress_hook=lambda d: None,
            postprocessor_hook=lambda d: None,
        )
        self.assertEqual(ydl["format"], "bestaudio/best")
        self.assertTrue(ydl["noplaylist"])
        self.assertTrue(ydl["writethumbnail"])
        self.assertEqual(
            ydl["postprocessor_args"]["ExtractAudio"],
            ["-b:a", "320k", "-id3v2_version", "3"],
        )
        pp_keys = [pp["key"] for pp in ydl["postprocessors"]]
        self.assertEqual(
            pp_keys,
            [
                "FFmpegExtractAudio",
                "FFmpegThumbnailsConvertor",
                "FFmpegMetadata",
                "EmbedThumbnail",
            ],
        )

    def test_probe_generated_320kbps_mp3(self) -> None:
        ffmpeg, _ = ensure_ffmpeg_tools()
        with tempfile.TemporaryDirectory() as tmp:
            out_mp3 = Path(tmp) / "tone.mp3"
            proc = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=440:duration=1.5",
                    "-c:a",
                    "libmp3lame",
                    "-b:a",
                    "320k",
                    str(out_mp3),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            probed = probe_output_audio(out_mp3)
            self.assertEqual(probed.codec_name, "mp3")
            self.assertEqual(probed.bit_rate_kbps, 320)
            self.assertGreater(probed.duration, 1.0)


class ThemeAndUITests(unittest.TestCase):
    def test_themes_catalog(self) -> None:
        self.assertIn(THEME_CLASSIC, THEMES)
        self.assertIn(THEME_MODERN, THEMES)
        self.assertEqual(get_theme("inexistente").id, THEME_CLASSIC)

    def test_live_theme_switching_preserves_state(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from main import MainWindow

        app = QApplication.instance() or QApplication(sys.argv)
        self.assertIsNotNone(app)

        # Testa geração de todos os ícones vetoriais clássicos
        for icon_name in ("download", "cancel", "paste", "inspect", "folder", "play", "clear"):
            icon = make_classic_icon(icon_name)
            self.assertFalse(icon.isNull())

        win = MainWindow(initial_theme=THEME_CLASSIC)
        self.assertEqual(win.current_theme_id, THEME_CLASSIC)
        self.assertFalse(win.statusBar().isHidden())

        sample_url = "https://www.youtube.com/watch?v=fprFSOPLPZw"
        win.url_input.setText(sample_url)
        win.format_combo.setCurrentIndex(1)  # MP3 256 kbps
        win.cb_playlist.setChecked(True)

        # Troca ao vivo para Moderno
        win.set_theme(THEME_MODERN, persist=False)
        self.assertEqual(win.current_theme_id, THEME_MODERN)
        self.assertTrue(win.statusBar().isHidden())
        self.assertEqual(win.url_input.text(), sample_url)
        self.assertEqual(win.format_combo.currentIndex(), 1)
        self.assertTrue(win.cb_playlist.isChecked())

        # Volta para Clássico
        win.set_theme(THEME_CLASSIC, persist=False)
        self.assertEqual(win.current_theme_id, THEME_CLASSIC)
        self.assertFalse(win.statusBar().isHidden())
        self.assertEqual(win.url_input.text(), sample_url)
        self.assertEqual(win.format_combo.currentIndex(), 1)
        self.assertTrue(win.cb_playlist.isChecked())

        win.close()


if __name__ == "__main__":
    unittest.main()
