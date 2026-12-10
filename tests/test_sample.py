from io import BytesIO
from struct import pack, unpack_from
import wave
from unittest import TestCase
from tools.sample import make_tone, snd_from_wav, TONE_FILE, TONE_SAMPLES


class SampleTests(TestCase):
    def test_synthetic_mono_sample_has_matching_header_and_payload(self):
        data = make_tone()
        self.assertEqual(TONE_FILE, b"TOOLDEMOSND")
        self.assertEqual(data[:2], b"\x01\x02")
        self.assertEqual(data[2:18], b"TOOLDEMO        ")
        self.assertEqual(unpack_from("<IIII", data, 22), (0, TONE_SAMPLES, TONE_SAMPLES, 0))
        self.assertEqual(len(data), 38 + 2 * TONE_SAMPLES)
        self.assertEqual(data[38:40], b"\0\0")
        self.assertEqual(data[-2:], b"\0\0")
        self.assertNotEqual(data[40:-2], bytes(len(data)-42))

    def test_wav_import_keeps_pcm_and_uses_real_frame_count(self):
        wav = BytesIO()
        pcm = pack("<hhh", -32768, 0, 32767)
        with wave.open(wav, "wb") as audio:
            audio.setparams((1, 2, 44100, 0, "NONE", "not compressed"))
            audio.writeframes(pcm)
        wav.seek(0)
        snd = snd_from_wav(wav)
        self.assertEqual(unpack_from("<IIII", snd, 22), (0, 3, 3, 0))
        self.assertEqual(snd[38:], pcm)

    def test_wav_import_rejects_wrong_format_or_oversize_samples(self):
        for channels, width, rate, count in (
            (2, 2, 44100, 1), (1, 1, 44100, 1), (1, 2, 48000, 1),
            (1, 2, 44100, 0), (1, 2, 44100, 44101),
        ):
            with self.subTest(channels=channels, width=width, rate=rate, count=count):
                wav = BytesIO()
                with wave.open(wav, "wb") as audio:
                    audio.setparams((channels, width, rate, 0, "NONE", "not compressed"))
                    audio.writeframes(bytes(channels * width * count))
                wav.seek(0)
                with self.assertRaises(ValueError):
                    snd_from_wav(wav)

    def test_identifies_the_supported_snd_profile(self):
        from hashlib import sha256
        from tools.sample import describe_snd

        payload = make_tone()
        report = describe_snd(payload)
        self.assertEqual(report["sound_name"], "TOOLDEMO")
        self.assertEqual(report["pcm_frames"], TONE_SAMPLES)
        self.assertEqual(report["pcm_sha256"], sha256(payload[38:]).hexdigest())

    def test_rejects_mismatched_header_or_truncated_pcm(self):
        from tools.sample import describe_snd

        payload = make_tone()
        renamed = bytearray(payload)
        renamed[2] = ord("R")
        for data in (payload[:20], payload[:-1], renamed):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                describe_snd(data)
