from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import yt_dlp


class DownloadCancelledError(Exception):
    """Levantada quando o usuário cancela o download em andamento."""


def _creation_flags() -> int:
    if sys.platform == "win32":
        return subprocess.CREATE_NO_WINDOW
    return 0


def ensure_ffmpeg_tools() -> tuple[str, str]:
    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    if not ffmpeg_path or not ffprobe_path:
        raise RuntimeError(
            "FFmpeg e FFprobe não foram encontrados no PATH do sistema. "
            "Instale o FFmpeg para converter áudio para MP3."
        )
    return ffmpeg_path, ffprobe_path


def validate_url(raw_url: str) -> str:
    url = raw_url.strip()
    if not url:
        raise ValueError("Cole o link de um vídeo do YouTube.")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL inválida. Use um link completo começando com https://")
    return url


def format_duration(seconds: float | int | None) -> str:
    if not seconds or seconds <= 0:
        return "00:00"
    total = int(round(float(seconds)))
    hrs = total // 3600
    mins = (total % 3600) // 60
    secs = total % 60
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def format_bytes(num_bytes: float | int | None) -> str:
    if not num_bytes or num_bytes <= 0:
        return "0 B"
    val = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024.0 or unit == "GB":
            return f"{val:.1f} {unit}" if unit != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{val:.1f} GB"


def format_speed(bps: float | int | None) -> str:
    if not bps or bps <= 0:
        return ""
    return f"{format_bytes(bps)}/s"


@dataclass
class VideoInfo:
    url: str
    video_id: str
    title: str
    channel: str
    duration: float
    thumbnail_url: str
    best_audio_codec: str = ""
    best_audio_abr: float = 0.0
    best_audio_ext: str = ""
    is_playlist: bool = False
    playlist_count: int = 0

    @property
    def source_audio_summary(self) -> str:
        if self.is_playlist:
            return f"Playlist • {self.playlist_count} itens"
        codec = self.best_audio_codec.upper() if self.best_audio_codec else "AUDIO"
        if self.best_audio_abr > 0:
            return f"{codec} ~{int(round(self.best_audio_abr))} kbps"
        return codec


@dataclass
class DownloadOptions:
    output_dir: Path
    output_format: str = "mp3"  # "mp3" ou "original"
    bitrate_kbps: int = 320
    embed_thumbnail: bool = True
    embed_metadata: bool = True
    allow_playlist: bool = False
    cookies_from_browser: str = ""


@dataclass
class ProgressUpdate:
    stage: str  # "downloading", "converting", "finished"
    percent: float
    speed_text: str = ""
    eta_text: str = ""
    detail: str = ""


@dataclass
class OutputAudioProbe:
    path: Path
    codec_name: str
    bit_rate_kbps: int
    sample_rate: int
    channels: int
    duration: float
    has_cover_art: bool
    file_size_bytes: int

    @property
    def summary_text(self) -> str:
        codec = self.codec_name.upper() if self.codec_name else "?"
        br = f"{self.bit_rate_kbps} kbps" if self.bit_rate_kbps > 0 else "VBR"
        sr = f"{self.sample_rate / 1000:.1f} kHz" if self.sample_rate else "? kHz"
        size = format_bytes(self.file_size_bytes)
        cover = "Com capa" if self.has_cover_art else "Sem capa"
        return f"{codec}  •  {br}  •  {sr}  •  {size}  •  {cover}"


@dataclass
class DownloadResult:
    title: str
    source_codec: str
    source_abr: float
    files: list[OutputAudioProbe] = field(default_factory=list)


def _extract_best_audio_meta(info_dict: dict) -> tuple[str, float, str]:
    """Identifica o melhor stream de áudio real disponibilizado pela fonte."""
    formats = info_dict.get("formats") or []
    audio_only = [
        f
        for f in formats
        if f.get("acodec") not in (None, "none")
        and f.get("vcodec") in (None, "none")
    ]
    candidates = audio_only if audio_only else [
        f for f in formats if f.get("acodec") not in (None, "none")
    ]
    if not candidates:
        acodec = str(info_dict.get("acodec") or "")
        abr = float(info_dict.get("abr") or 0.0)
        ext = str(info_dict.get("ext") or "")
        return _clean_codec_name(acodec), abr, ext

    best = max(
        candidates,
        key=lambda f: (
            float(f.get("abr") or f.get("tbr") or 0.0),
            1 if "opus" in str(f.get("acodec") or "").lower() else 0,
            float(f.get("asr") or 0.0),
        ),
    )
    acodec = _clean_codec_name(str(best.get("acodec") or ""))
    abr = float(best.get("abr") or best.get("tbr") or 0.0)
    ext = str(best.get("ext") or "")
    return acodec, abr, ext


def _clean_codec_name(raw_codec: str) -> str:
    low = raw_codec.lower()
    if not low or low == "none":
        return ""
    if low.startswith("mp4a"):
        return "aac"
    if "opus" in low:
        return "opus"
    if "vorbis" in low:
        return "vorbis"
    if "mp3" in low:
        return "mp3"
    return low.split(".")[0]


def _pick_best_thumbnail(info_dict: dict) -> str:
    thumb = info_dict.get("thumbnail")
    if isinstance(thumb, str) and thumb.startswith("http"):
        return thumb
    thumbs = info_dict.get("thumbnails") or []
    for item in reversed(thumbs):
        url = item.get("url")
        if isinstance(url, str) and url.startswith("http"):
            return url
    return ""


def _base_ydl_opts(cookies_from_browser: str = "") -> dict:
    opts: dict = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
    }
    node_path = shutil.which("node")
    if node_path:
        opts["js_runtimes"] = {"node": {"path": node_path}}
    browser = cookies_from_browser.strip().lower()
    if browser:
        opts["cookiesfrombrowser"] = (browser,)
    return opts


def inspect_url(
    url: str,
    allow_playlist: bool = False,
    cookies_from_browser: str = "",
) -> VideoInfo:
    clean_url = validate_url(url)
    opts = _base_ydl_opts(cookies_from_browser)
    opts["noplaylist"] = not allow_playlist
    if allow_playlist:
        opts["extract_flat"] = "in_playlist"

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(clean_url, download=False)

    if not info:
        raise RuntimeError("Não foi possível ler as informações deste link.")

    if info.get("_type") == "playlist":
        entries = [e for e in (info.get("entries") or []) if e]
        return VideoInfo(
            url=clean_url,
            video_id=str(info.get("id") or ""),
            title=str(info.get("title") or "Playlist do YouTube"),
            channel=str(info.get("uploader") or info.get("channel") or ""),
            duration=float(sum(float(e.get("duration") or 0) for e in entries)),
            thumbnail_url=_pick_best_thumbnail(info)
            or (_pick_best_thumbnail(entries[0]) if entries else ""),
            is_playlist=True,
            playlist_count=len(entries),
        )

    acodec, abr, ext = _extract_best_audio_meta(info)
    return VideoInfo(
        url=clean_url,
        video_id=str(info.get("id") or ""),
        title=str(info.get("title") or "Vídeo sem título"),
        channel=str(info.get("artist") or info.get("channel") or info.get("uploader") or ""),
        duration=float(info.get("duration") or 0.0),
        thumbnail_url=_pick_best_thumbnail(info),
        best_audio_codec=acodec,
        best_audio_abr=abr,
        best_audio_ext=ext,
        is_playlist=False,
        playlist_count=1,
    )


def probe_output_audio(file_path: Path) -> OutputAudioProbe:
    _, ffprobe_path = ensure_ffmpeg_tools()
    cmd = [
        ffprobe_path,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(file_path),
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=_creation_flags(),
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFprobe falhou ao inspecionar {file_path.name}.")

    data = json.loads(proc.stdout or "{}")
    streams = data.get("streams") or []
    fmt = data.get("format") or {}

    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})
    has_cover = any(
        s.get("codec_type") == "video"
        and (s.get("disposition") or {}).get("attached_pic") == 1
        for s in streams
    )

    raw_br = audio_stream.get("bit_rate") or fmt.get("bit_rate") or 0
    try:
        bit_rate_kbps = int(round(int(raw_br) / 1000))
    except (TypeError, ValueError):
        bit_rate_kbps = 0

    try:
        sample_rate = int(audio_stream.get("sample_rate") or 0)
    except (TypeError, ValueError):
        sample_rate = 0

    try:
        channels = int(audio_stream.get("channels") or 0)
    except (TypeError, ValueError):
        channels = 0

    try:
        duration = float(fmt.get("duration") or audio_stream.get("duration") or 0.0)
    except (TypeError, ValueError):
        duration = 0.0

    size_bytes = file_path.stat().st_size if file_path.exists() else 0

    return OutputAudioProbe(
        path=file_path,
        codec_name=str(audio_stream.get("codec_name") or file_path.suffix.lstrip(".")),
        bit_rate_kbps=bit_rate_kbps,
        sample_rate=sample_rate,
        channels=channels,
        duration=duration,
        has_cover_art=has_cover,
        file_size_bytes=size_bytes,
    )


def build_ydl_options(
    options: DownloadOptions,
    ffmpeg_dir: str,
    progress_hook: Callable[[dict], None],
    postprocessor_hook: Callable[[dict], None],
) -> dict:
    opts = _base_ydl_opts(options.cookies_from_browser)
    opts.update(
        {
            "format": "bestaudio/best",
            "outtmpl": str(options.output_dir / "%(title)s.%(ext)s"),
            "windowsfilenames": True,
            "noplaylist": not options.allow_playlist,
            "ffmpeg_location": ffmpeg_dir,
            "progress_hooks": [progress_hook],
            "postprocessor_hooks": [postprocessor_hook],
            "overwrites": True,
        }
    )

    postprocessors: list[dict] = []
    if options.output_format == "mp3":
        postprocessors.append(
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": str(options.bitrate_kbps),
            }
        )
        opts["postprocessor_args"] = {
            "ExtractAudio": [
                "-b:a",
                f"{options.bitrate_kbps}k",
                "-id3v2_version",
                "3",
            ]
        }

    if options.embed_thumbnail and options.output_format == "mp3":
        opts["writethumbnail"] = True
        postprocessors.append(
            {
                "key": "FFmpegThumbnailsConvertor",
                "format": "jpg",
            }
        )

    if options.embed_metadata:
        postprocessors.append(
            {
                "key": "FFmpegMetadata",
                "add_metadata": True,
            }
        )

    if options.embed_thumbnail and options.output_format == "mp3":
        postprocessors.append(
            {
                "key": "EmbedThumbnail",
                "already_have_thumbnail": False,
            }
        )

    if postprocessors:
        opts["postprocessors"] = postprocessors

    return opts


def download_audio(
    url: str,
    options: DownloadOptions,
    on_progress: Callable[[ProgressUpdate], None] | None = None,
    cancel_event: threading.Event | None = None,
) -> DownloadResult:
    clean_url = validate_url(url)
    ffmpeg_path, _ = ensure_ffmpeg_tools()
    ffmpeg_dir = str(Path(ffmpeg_path).parent)
    resolved_output_dir = options.output_dir.resolve()
    resolved_output_dir.mkdir(parents=True, exist_ok=True)
    effective_options = DownloadOptions(
        output_dir=resolved_output_dir,
        output_format=options.output_format,
        bitrate_kbps=options.bitrate_kbps,
        embed_thumbnail=options.embed_thumbnail,
        embed_metadata=options.embed_metadata,
        allow_playlist=options.allow_playlist,
        cookies_from_browser=options.cookies_from_browser,
    )

    collected_paths: list[Path] = []

    def _register_path(candidate: Path) -> None:
        resolved = candidate.resolve()
        if resolved.exists():
            collected_paths[:] = [x for x in collected_paths if x != resolved and x.stem != resolved.stem]
            collected_paths.append(resolved)

    def _check_cancel() -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise DownloadCancelledError("Download cancelado pelo usuário.")

    def _progress_hook(data: dict) -> None:
        _check_cancel()
        status = data.get("status")
        if status == "downloading":
            downloaded = float(data.get("downloaded_bytes") or 0)
            total = float(data.get("total_bytes") or data.get("total_bytes_estimate") or 0)
            pct = (downloaded / total * 100.0) if total > 0 else 0.0
            speed_txt = format_speed(data.get("speed"))
            eta = data.get("eta")
            eta_txt = format_duration(eta) if eta else ""
            if on_progress:
                on_progress(
                    ProgressUpdate(
                        stage="downloading",
                        percent=min(99.0, max(0.0, pct)),
                        speed_text=speed_txt,
                        eta_text=eta_txt,
                        detail=f"Baixando áudio ({format_bytes(downloaded)} / {format_bytes(total)})"
                        if total > 0
                        else f"Baixando áudio ({format_bytes(downloaded)})",
                    )
                )
        elif status == "finished":
            filename = data.get("filename")
            if filename and effective_options.output_format == "original":
                _register_path(Path(filename))
            if on_progress:
                msg = (
                    f"Convertendo para MP3 {effective_options.bitrate_kbps} kbps..."
                    if effective_options.output_format == "mp3"
                    else "Finalizando arquivo original..."
                )
                on_progress(
                    ProgressUpdate(
                        stage="converting",
                        percent=100.0,
                        detail=msg,
                    )
                )

    def _postprocessor_hook(data: dict) -> None:
        _check_cancel()
        status = data.get("status")
        pp_name = str(data.get("postprocessor") or "")
        info_dict = data.get("info_dict") or {}

        if status == "started" and on_progress:
            label_map = {
                "FFmpegExtractAudio": f"Convertendo para MP3 {effective_options.bitrate_kbps} kbps (FFmpeg)...",
                "FFmpegMetadata": "Gravando metadados ID3...",
                "EmbedThumbnail": "Embutindo capa no arquivo...",
                "FFmpegThumbnailsConvertor": "Convertendo capa para JPEG...",
            }
            on_progress(
                ProgressUpdate(
                    stage="converting",
                    percent=100.0,
                    detail=label_map.get(pp_name, f"Processando ({pp_name})..."),
                )
            )
        elif status == "finished":
            fp = info_dict.get("filepath")
            if fp:
                _register_path(Path(fp))

    ydl_opts = build_ydl_options(
        options=effective_options,
        ffmpeg_dir=ffmpeg_dir,
        progress_hook=_progress_hook,
        postprocessor_hook=_postprocessor_hook,
    )

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(clean_url, download=True)

        if not info:
            raise RuntimeError("Nenhum dado retornado pelo YouTube.")

        entries = info.get("entries") if info.get("_type") == "playlist" else [info]
        for entry in entries or []:
            if not entry:
                continue
            found_for_entry = False
            req_downloads = entry.get("requested_downloads") or []
            for req in req_downloads:
                fp = req.get("filepath")
                if fp and Path(fp).exists():
                    _register_path(Path(fp))
                    found_for_entry = True
            if not found_for_entry:
                prepared = Path(ydl.prepare_filename(entry))
                candidate = (
                    prepared.with_suffix(".mp3")
                    if effective_options.output_format == "mp3"
                    else prepared
                )
                if candidate.exists():
                    _register_path(candidate)

    probed_files: list[OutputAudioProbe] = []
    for p in collected_paths:
        if p.exists():
            probed_files.append(probe_output_audio(p))

    if not probed_files:
        raise RuntimeError("O download terminou, mas o arquivo final não foi encontrado.")

    first_entry = (
        (info.get("entries") or [info])[0] if info.get("_type") == "playlist" else info
    )
    acodec, abr, _ = _extract_best_audio_meta(first_entry or info)

    if on_progress:
        on_progress(
            ProgressUpdate(
                stage="finished",
                percent=100.0,
                detail="Concluído!",
            )
        )

    return DownloadResult(
        title=str(info.get("title") or probed_files[0].path.stem),
        source_codec=acodec,
        source_abr=abr,
        files=probed_files,
    )
