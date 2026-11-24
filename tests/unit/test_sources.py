import pytest

from video.sources.base import SourceError, SourceKind, SourceSpec


@pytest.mark.parametrize("target", ["0", "1", " 0 "])
def test_webcam_is_chosen_by_number(target):
    assert SourceSpec(SourceKind.WEBCAM, target).validated().target == target.strip()


@pytest.mark.parametrize("target", ["front", "-1", "123"])
def test_bad_webcam_numbers_are_rejected(target):
    with pytest.raises(SourceError):
        SourceSpec(SourceKind.WEBCAM, target).validated()


@pytest.mark.parametrize(
    "url", ["http://192.168.1.20:8080/video", "https://cam.local/stream", "rtsp://10.0.0.5:8554/live"]
)
def test_phone_and_network_stream_urls_are_accepted(url):
    assert SourceSpec(SourceKind.STREAM, url).validated().target == url


@pytest.mark.parametrize("url", ["192.168.1.20:8080/video", "file:///etc/passwd", "ftp://x/y", "http://"])
def test_stream_urls_without_a_supported_scheme_or_host_are_rejected(url):
    with pytest.raises(SourceError):
        SourceSpec(SourceKind.STREAM, url).validated()


def test_passwords_in_stream_urls_are_masked_for_display():
    spec = SourceSpec(SourceKind.STREAM, "http://admin:secret@192.168.1.20:8080/video")
    assert spec.display_target == "http://***@192.168.1.20:8080/video"
    assert "secret" not in spec.display_target


def test_video_files_must_exist_and_be_video(tmp_path):
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"\0")
    assert SourceSpec(SourceKind.FILE, str(clip)).validated().target == str(clip.resolve())
    with pytest.raises(SourceError, match="No video file"):
        SourceSpec(SourceKind.FILE, str(tmp_path / "missing.mp4")).validated()
    with pytest.raises(SourceError, match="must be one of"):
        SourceSpec(SourceKind.FILE, str(tmp_path / "notes.txt")).validated()
