"""audio2md must hand pyannote preloaded audio, not a file path.

pyannote's own decoder returns short chunks for compressed formats like .m4a
("resulted in 477888 samples instead of the expected 480000"), so speaker
detection always failed. Run under the md2pdf venv.
"""
import importlib.machinery
import importlib.util
import os
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

import torch

REPO_ROOT = Path(__file__).resolve().parent.parent
DURATION_SECONDS = 1


def load_audio2md():
    """audio2md has no .py extension, so it is loaded with an explicit source loader."""
    sys.dont_write_bytecode = True
    loader = importlib.machinery.SourceFileLoader("audio2md", str(REPO_ROOT / "audio2md"))
    spec = importlib.util.spec_from_loader("audio2md", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


audio2md = load_audio2md()


class RunPyannoteTest(unittest.TestCase):
    def test_passes_preloaded_mono_waveform(self):
        rate = audio2md.PYANNOTE_SAMPLE_RATE
        pipeline = mock.Mock(return_value="diarization")
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "silence.wav"
            with wave.open(str(wav_path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(rate)
                wav.writeframes(b"\x00\x00" * rate * DURATION_SECONDS)

            with mock.patch("pyannote.audio.Pipeline.from_pretrained", return_value=pipeline):
                result = audio2md._run_pyannote(wav_path, "hf-token")

        self.assertEqual(result, "diarization")
        (audio_input,), _ = pipeline.call_args
        self.assertEqual(audio_input["sample_rate"], rate)
        self.assertEqual(tuple(audio_input["waveform"].shape), (1, rate * DURATION_SECONDS))

    def test_moves_pipeline_to_mps_when_available(self):
        rate = audio2md.PYANNOTE_SAMPLE_RATE
        pipeline = mock.Mock(return_value="diarization")
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "silence.wav"
            with wave.open(str(wav_path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(rate)
                wav.writeframes(b"\x00\x00" * rate * DURATION_SECONDS)

            with mock.patch("pyannote.audio.Pipeline.from_pretrained", return_value=pipeline), \
                 mock.patch.object(torch.backends.mps, "is_available", return_value=True):
                audio2md._run_pyannote(wav_path, "hf-token")

        pipeline.to.assert_called_once_with(torch.device("mps"))

    def test_stays_on_cpu_when_mps_unavailable(self):
        rate = audio2md.PYANNOTE_SAMPLE_RATE
        pipeline = mock.Mock(return_value="diarization")
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = Path(tmp) / "silence.wav"
            with wave.open(str(wav_path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(rate)
                wav.writeframes(b"\x00\x00" * rate * DURATION_SECONDS)

            with mock.patch("pyannote.audio.Pipeline.from_pretrained", return_value=pipeline), \
                 mock.patch.object(torch.backends.mps, "is_available", return_value=False):
                audio2md._run_pyannote(wav_path, "hf-token")

        pipeline.to.assert_not_called()


class CloudUploadConsentTest(unittest.TestCase):
    def test_confirm_cloud_upload_returns_true_only_on_explicit_upload_button(self):
        with mock.patch.object(audio2md.subprocess, "run") as run:
            run.return_value = mock.Mock(returncode=0, stdout="Upload to ElevenLabs\n")
            self.assertTrue(audio2md.confirm_cloud_upload("meeting.m4a", n_speakers=2))

            run.return_value = mock.Mock(returncode=0, stdout="Keep Local\n")
            self.assertFalse(audio2md.confirm_cloud_upload("meeting.m4a", n_speakers=2))

            run.return_value = mock.Mock(returncode=1, stdout="")
            self.assertFalse(audio2md.confirm_cloud_upload("meeting.m4a", n_speakers=2))

    def _fake_diarization(self):
        diar = mock.Mock()
        diar.itertracks.return_value = [
            (mock.Mock(start=0.0, end=1.0), None, "SPEAKER_00"),
            (mock.Mock(start=1.0, end=2.0), None, "SPEAKER_01"),
        ]
        return diar

    def test_declining_upload_keeps_multi_speaker_transcription_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio_file = Path(tmp) / "sensitive.m4a"
            audio_file.write_bytes(b"fake")
            fake_seg = mock.Mock(start=0.0, text="hello")
            env = {"HUGGINGFACE_TOKEN": "hf_x", "ELEVENLABS_API_KEY": "el_x"}
            with mock.patch.dict(os.environ, env, clear=True), \
                 mock.patch.object(audio2md, "whisper_transcribe", return_value=([fake_seg], 2.0)), \
                 mock.patch.object(audio2md, "_run_pyannote", return_value=self._fake_diarization()), \
                 mock.patch.object(audio2md, "confirm_cloud_upload", return_value=False) as confirm, \
                 mock.patch.object(audio2md, "transcribe_elevenlabs") as cloud_tx, \
                 mock.patch.object(audio2md, "_merge_whisper_diarization",
                                   return_value=([("SPEAKER_00", 0.0, 1.0, "hi"), ("SPEAKER_01", 1.0, 2.0, "hey")], 2.0)) as local_merge, \
                 mock.patch.object(audio2md, "notify"):
                audio2md.process_file(str(audio_file))

            confirm.assert_called_once_with("sensitive.m4a", n_speakers=2)
            cloud_tx.assert_not_called()
            local_merge.assert_called_once()
            md = audio_file.with_suffix(".md").read_text(encoding="utf-8")
            self.assertIn("speaker diarization", md)
            self.assertNotIn("ElevenLabs", md)

    def test_approving_upload_uses_elevenlabs(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio_file = Path(tmp) / "interview.m4a"
            audio_file.write_bytes(b"fake")
            fake_seg = mock.Mock(start=0.0, text="hello")
            env = {"HUGGINGFACE_TOKEN": "hf_x", "ELEVENLABS_API_KEY": "el_x"}
            with mock.patch.dict(os.environ, env, clear=True), \
                 mock.patch.object(audio2md, "whisper_transcribe", return_value=([fake_seg], 2.0)), \
                 mock.patch.object(audio2md, "_run_pyannote", return_value=self._fake_diarization()), \
                 mock.patch.object(audio2md, "confirm_cloud_upload", return_value=True) as confirm, \
                 mock.patch.object(audio2md, "transcribe_elevenlabs",
                                   return_value=([("Speaker A", 0.0, 1.0, "hi"), ("Speaker B", 1.0, 2.0, "hey")], 2.0)) as cloud_tx, \
                 mock.patch.object(audio2md, "_merge_whisper_diarization") as local_merge, \
                 mock.patch.object(audio2md, "notify"):
                audio2md.process_file(str(audio_file))

            confirm.assert_called_once_with("interview.m4a", n_speakers=2)
            cloud_tx.assert_called_once()
            local_merge.assert_not_called()
            md = audio_file.with_suffix(".md").read_text(encoding="utf-8")
            self.assertIn("ElevenLabs", md)

    def test_declining_upload_without_hf_token_uses_local_whisper(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio_file = Path(tmp) / "private.m4a"
            audio_file.write_bytes(b"fake")
            fake_seg = mock.Mock(start=0.0, text="secret note")
            env = {"ELEVENLABS_API_KEY": "el_x"}
            with mock.patch.dict(os.environ, env, clear=True), \
                 mock.patch.object(audio2md, "whisper_transcribe", return_value=([fake_seg], 2.0)), \
                 mock.patch.object(audio2md, "confirm_cloud_upload", return_value=False) as confirm, \
                 mock.patch.object(audio2md, "transcribe_elevenlabs") as cloud_tx, \
                 mock.patch.object(audio2md, "notify"):
                audio2md.process_file(str(audio_file))

            confirm.assert_called_once_with("private.m4a")
            cloud_tx.assert_not_called()
            md = audio_file.with_suffix(".md").read_text(encoding="utf-8")
            self.assertIn("secret note", md)
            self.assertIn("Whisper", md)


if __name__ == "__main__":
    unittest.main()
