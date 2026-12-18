"""Media stays local. Only files exclusively created by this invocation can be deleted."""
from contextlib import contextmanager
import json
import math
from pathlib import Path
import re
import subprocess as sp
import sys
import time
from uuid import uuid4

from common import OPS, POLICY, checked_path, effective, header, read, run, save, sha, writable


class Media:
    def __init__(self, folder):
        self.root = writable(folder.resolve(strict=True))
        self.created = {}

    @contextmanager
    def create(self, suffix):
        if not re.fullmatch(r"\.[a-z0-9]+", suffix):
            raise ValueError("invalid extension")
        path = self.root / (uuid4().hex + suffix)
        with path.open("xb") as f:
            try:
                yield path, f
            finally:
                f.flush()
                self.created[path] = self.identity(Path(f.name), f)

    @staticmethod
    def identity(path, stream=None):
        import os
        s = os.fstat(stream.fileno()) if stream else path.lstat()
        return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns

    def delete(self, path):
        if (path not in self.created or path.parent != self.root or path.resolve(strict=True) != path
                or path.is_symlink() or not path.is_file() or self.created[path] != self.identity(path)):
            raise ValueError(f"not the file created in this run: {path}")
        path.unlink()
        self.created.pop(path)


CAPTIONS = """
import sys
from youtube_transcript_api import YouTubeTranscriptApi, NoTranscriptFound, TranscriptsDisabled
try:
    result = YouTubeTranscriptApi().fetch(sys.argv[1], languages=['ko', 'en'])
except (NoTranscriptFound, TranscriptsDisabled):
    sys.exit(6)
for snippet in result:
    print(f'[{int(snippet.start)//60:02}:{int(snippet.start)%60:02}] {snippet.text}')
"""
WHISPER = """
import sys, whisper
for s in whisper.load_model('base').transcribe(sys.argv[1], verbose=None)['segments']:
    start = int(s['start'])
    print(f'[{start//60:02}:{start%60:02}] ' + s['text'])
"""


YOUTUBE_URL = (r"(?:https?://)?(?:youtu\.be/|(?:(?:www|m)\.)?youtube\.com/(?:watch\?v=|shorts/))"
               r"([A-Za-z0-9_-]{11})(?:[?&#]\S*)?")
# Consume other hosts' paths as a unit, including any parenthesized URL inside.
URL_TOKEN = re.compile(r"""(?<![\w./%=?&#-])(?:(?:[a-zA-Z][a-zA-Z0-9+.-]*:)?//|(?:[\w-]+\.)+[\w-]+(?::\d+)?/)[^\s<>"\x60]+""")


def local_fields(o):
    return [s.strip().removeprefix("- ").strip() for s in effective(o.texts, "Input").splitlines() if s.strip()]


def extract_source(o):
    if o.h["media"] in ("frames", "audio"):
        sources = [s.removeprefix("source:").strip().strip('"\x60') for s in local_fields(o)
                   if not s.startswith(("interval:", "확정(재론 금지):"))]
        return checked_path(o.work / sources[0]) if len(sources) == 1 else None
    content = effective(o.texts, "Input") + "\n" + effective(o.texts, "Context")
    ids = {match[1] for token in URL_TOKEN.findall(content)
           if (match := re.fullmatch(YOUTUBE_URL, token.rstrip("”)]}'）’.,;:!?")))}
    return ids.pop() if len(ids) == 1 else None


def validate_extract(o, text, source):
    kind = o.h["media"]
    data = header(text)
    if data["order"] != o.h["order"] or data.get("type") != "extract" or data.get("media") != kind:
        raise ValueError("extract order, type or media mismatch")
    # The template permits a title, duration and timestamp after the source.
    returned = data.get("source")
    location = returned.partition("|")[0].strip() if isinstance(returned, str) else ""
    if kind in ("frames", "audio"):
        matches = (bool(location) and isinstance(source, Path)
                   and checked_path(o.work / location) == source)
    else:
        match = re.fullmatch(YOUTUBE_URL, location)
        matches = match and match[1] == source
    if not matches:
        raise ValueError("extract source mismatch")


def extract(o, roster, args, log):
    media = Media(o.folder)
    until = time.monotonic() + o.budget

    def call(argv, out=sp.PIPE, allowed=(0,), prompt=""):
        o.recheck()
        left = until - time.monotonic()
        if left <= 0:
            raise TimeoutError("extract budget")
        result = run(argv, o.folder, prompt, left, out, log)
        rc, raw = result[:2] if isinstance(result, tuple) else (result, b"")
        if rc not in allowed:
            raise OSError(f"{argv[0]} exit {rc}")
        return rc, raw.decode("utf-8-sig")

    def download(fmt):
        with media.create(".media") as (path, stream):
            call(["yt-dlp", "--ignore-config", "--no-playlist", "--no-cache-dir", "--no-part",
                  "-f", fmt, "-o", "-", url], stream)
        return path

    def transcribe(path):
        python = OPS.parent / "whisper_env/Scripts/python.exe"
        return call([str(python), "-B", "-c", WHISPER, str(path)])[1]

    def local(source, interval):
        images = []
        if interval is not None:
            _, duration = call(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", str(source)])
            for i in range(math.ceil(float(duration) / interval)):
                with media.create(".jpg") as (frame, stream):
                    call(["ffmpeg", "-v", "error", "-ss", str(i * interval), "-i", str(source),
                          "-frames:v", "1", "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1"], stream)
                if not frame.stat().st_size:
                    raise OSError(f"empty frame at {i * interval}s")
                images.extend(["-i", frame.name])
            if not images:
                raise OSError("no frames")
        with media.create(".txt") as (words, stream):
            stream.write(transcribe(source).encode())
        prompt = (f"Read only {words.name} and the attached frames in order. No edits. "
                  f"Frame interval in seconds: {interval}. Return complete Markdown starting with --- "
                  f"for order {o.h['order']}, media {o.h['media']}, source {source.as_posix()}.\n" +
                  read(POLICY / "templates/extract.md"))
        return call([*args, *images, "-"], prompt=prompt)[1]

    def youtube(url, video_id):
        if kind == "transcript" and not transcript.exists():
            rc, text = call([sys.executable, "-B", "-c", CAPTIONS, video_id], allowed=(0, 6))
            if rc == 6:
                text = transcribe(download("bestaudio"))
            save(transcript, text)
            save(receipt, f"{video_id} {sha(transcript)}\n", "a")
        if kind == "transcript":
            files = [transcript.name]
        elif kind == "video":
            video = download("worst[height>=240]")
            files = [video.name]
            if video.stat().st_size > 10_000_000:
                _, duration = call(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                    "-of", "csv=p=0", str(video)])
                files = []
                for start in range(0, math.ceil(float(duration)), 90):
                    with media.create(".mp4") as (part, stream):
                        call(["ffmpeg", "-v", "error", "-ss", str(start), "-i", str(video), "-t", "90",
                              "-c:v", "libx264", "-b:v", "500k", "-maxrate", "600k", "-bufsize", "600k",
                              "-c:a", "aac", "-b:a", "96k", "-movflags", "frag_keyframe+empty_moov",
                              "-f", "mp4", "pipe:1"], stream)
                    if not 0 < part.stat().st_size <= 10_000_000:
                        raise OSError("invalid video segment size")
                    files.append(part.name)
        else:
            raise OSError("unsupported media")
        prompt = (f"Read only {files} in order. No edits. Return complete Markdown starting with --- "
                  f"for order {o.h['order']}, media {o.h['media']}, source {url}.\n" +
                  read(POLICY / "templates/extract.md"))
        _, raw = call([*args[:-1], "--print=" + prompt])
        payload = json.loads(raw)
        return payload.get("result") or payload.get("response") or payload.get("text")

    kind = o.h["media"]
    source = extract_source(o)
    if kind in ("frames", "audio"):
        if source is None:
            return o.hold("ambiguity", "Input에 원본 파일 경로 하나가 필요합니다.")
        if not source.is_file():
            return o.hold("access", f"원본 파일을 읽을 수 없습니다. {source}")
        interval = None
        if kind == "frames":
            intervals = [s for s in local_fields(o) if s.startswith("interval:")]
            match = re.fullmatch(r"interval:\s*(\d+(?:\.\d+)?)\s*(?:s|초)?", " ".join(intervals))
            if not match or not 0 < float(match[1]) < math.inf:
                return o.hold("ambiguity", "Input에 interval: 양수(초)가 필요합니다.")
            interval = float(match[1])
    else:
        if source is None:
            return o.hold("ambiguity", "YouTube URL 하나가 필요합니다.")
        video_id = source
        url = "https://www.youtube.com/watch?v=" + video_id
        transcript = o.folder / "transcript.txt"
        receipt = o.log / "transcript.log"
        if kind == "transcript" and transcript.exists() and (
                not receipt.is_file() or transcript.resolve() != transcript or
                read(receipt).strip() != f"{video_id} {sha(transcript)}"):
            return o.hold("ambiguity", "기존 자막의 출처 또는 해시를 확인할 수 없습니다.")
    try:
        text = local(source, interval) if kind in ("frames", "audio") else youtube(url, video_id)
        if not isinstance(text, str) or not text:
            raise OSError("empty extract")
        validate_extract(o, text, source)
    finally:
        for path in list(media.created):
            try:
                o.recheck()
                media.delete(path)
                save(o.log / "delete.log", f"{path}\n", "a")
            except Exception as exc:
                remaining = "\n".join(map(str, media.created))
                raise OSError(f"삭제 중단 {exc}\n{remaining}") from exc
    save(o.folder / "extract.md", text)
    return 0
