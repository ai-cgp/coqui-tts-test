#!/usr/bin/env python3
"""Generate MP3 samples for all XTTS-v2 built-in speakers, or clone a custom voice.

Built-in speaker mode (default):
    python generate_voices.py --text "Hello, this is a voice sample."
    python generate_voices.py --text "Hello world" --output-dir ./samples --gpu

Voice-cloning mode (pass one or more reference WAV files):
    python generate_voices.py --text "Hello world" --clone-wav my_voice.wav
    python generate_voices.py --text "Hello world" --clone-wav a.wav b.wav --language fr
    python generate_voices.py --text "Hello world" --clone-dir ./my_wavs/

Requirements:
    pip install lameenc   # for MP3 encoding (falls back to .wav if not installed)
"""

import argparse
import os
import sys
import tempfile
import wave
from pathlib import Path

# ---------------------------------------------------------------------------
# MP3 conversion helpers
# ---------------------------------------------------------------------------

try:
    import lameenc
    HAS_LAMEENC = True
except ImportError:
    HAS_LAMEENC = False


def wav_to_mp3(wav_path: str, mp3_path: str, bitrate: int = 128) -> None:
    """Convert a WAV file to MP3 using lameenc."""
    with wave.open(wav_path, "rb") as wf:
        n_channels = wf.getnchannels()
        frame_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)

    encoder = lameenc.Encoder()
    encoder.set_bit_rate(bitrate)
    encoder.set_in_sample_rate(frame_rate)
    encoder.set_channels(n_channels)
    encoder.set_quality(2)  # 2 = highest quality

    mp3_data = encoder.encode(raw)
    mp3_data += encoder.flush()

    with open(mp3_path, "wb") as f:
        f.write(mp3_data)


def save_audio(tts_instance, wav_array, output_path: str) -> str:
    """Save TTS output as MP3 (or WAV if lameenc is unavailable)."""
    if HAS_LAMEENC:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_wav = tmp.name
        try:
            tts_instance.synthesizer.save_wav(wav=wav_array, path=tmp_wav)
            wav_to_mp3(tmp_wav, output_path)
        finally:
            os.unlink(tmp_wav)
    else:
        # Fall back to WAV
        output_path = output_path.replace(".mp3", ".wav")
        tts_instance.synthesizer.save_wav(wav=wav_array, path=output_path)
    return output_path


def sanitize(name: str) -> str:
    """Make a string safe for use in a filename."""
    return name.replace(" ", "_").replace("/", "-").replace("\\", "-")


# ---------------------------------------------------------------------------
# Voice generation logic
# ---------------------------------------------------------------------------

def generate_xtts_voices(
    text: str,
    output_dir: Path,
    gpu: bool,
    skip_existing: bool,
    model_path: str | None = None,
    config_path: str | None = None,
    only_voice: str | None = None,
) -> None:
    """Generate one MP3 per XTTS-v2 built-in speaker (English)."""
    from TTS.api import TTS

    print("\n[XTTS-v2] Loading model...")
    if model_path and config_path:
        print(f"  model  : {model_path}")
        print(f"  config : {config_path}")
        tts = TTS(model_path=model_path, config_path=config_path)
    elif model_path:
        raise ValueError("--config-path is required when --model-path is provided.")
    else:
        tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
    if gpu:
        tts = tts.to("cuda")

    speakers = tts.speakers or []
    if not speakers:
        print("[XTTS-v2] No speakers found, skipping.")
        return

    if only_voice:
        matched = [s for s in speakers if s.lower() == only_voice.lower()]
        if not matched:
            close = [s for s in speakers if only_voice.lower() in s.lower()]
            if close:
                print(f"[XTTS-v2] Voice {only_voice!r} not found. Did you mean: {', '.join(close)}")
            else:
                print(f"[XTTS-v2] Voice {only_voice!r} not found. Available speakers:")
                for s in speakers:
                    print(f"  {s}")
            return
        speakers = matched
        skip_existing = False  # always regenerate when targeting a specific voice

    print(f"[XTTS-v2] Generating {len(speakers)} voice(s)...")
    for speaker in speakers:
        filename = f"{sanitize(speaker)}_en.mp3"
        out_path = str(output_dir / filename)

        if skip_existing and (Path(out_path).exists() or Path(out_path.replace(".mp3", ".wav")).exists()):
            print(f"  [skip] {filename}")
            continue

        try:
            wav = tts.tts(text=text, speaker=speaker, language="en")
            saved = save_audio(tts, wav, out_path)
            print(f"  [ok]   {Path(saved).name}")
        except Exception as e:
            print(f"  [err]  {filename}: {e}")


# ---------------------------------------------------------------------------
# Voice cloning logic
# ---------------------------------------------------------------------------

def clone_voices(
    text: str,
    output_dir: Path,
    gpu: bool,
    skip_existing: bool,
    reference_wavs: list[str],
    language: str = "en",
    model_path: str | None = None,
    config_path: str | None = None,
) -> None:
    """Clone each reference WAV and synthesise `text` in that voice."""
    from TTS.api import TTS

    if not reference_wavs:
        print("[clone] No reference WAV files found, skipping.")
        return

    print("\n[XTTS-v2] Loading model for voice cloning...")
    if model_path and config_path:
        print(f"  model  : {model_path}")
        print(f"  config : {config_path}")
        tts = TTS(model_path=model_path, config_path=config_path)
    elif model_path:
        raise ValueError("--config-path is required when --model-path is provided.")
    else:
        tts = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
    if gpu:
        tts = tts.to("cuda")

    print(f"[XTTS-v2] Cloning {len(reference_wavs)} voice(s) (language={language!r})...")
    for wav_path in reference_wavs:
        stem = Path(wav_path).stem
        filename = f"{sanitize(stem)}_cloned_{language}.mp3"
        out_path = str(output_dir / filename)

        if skip_existing and (Path(out_path).exists() or Path(out_path.replace(".mp3", ".wav")).exists()):
            print(f"  [skip] {filename}")
            continue

        if not Path(wav_path).exists():
            print(f"  [err]  {wav_path}: file not found")
            continue

        try:
            wav = tts.tts(text=text, speaker_wav=wav_path, language=language)
            saved = save_audio(tts, wav, out_path)
            print(f"  [ok]   {Path(saved).name}")
        except Exception as e:
            print(f"  [err]  {filename}: {e}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Generate MP3 voice samples for all XTTS-v2 built-in speakers, "
            "or clone a custom voice from a reference WAV file."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  # Built-in speakers\n"
            '  python generate_voices.py --text "Hello world"\n\n'
            "  # Clone a single voice\n"
            '  python generate_voices.py --text "Hello world" --clone-wav my_voice.wav\n\n'
            "  # Clone multiple voices\n"
            '  python generate_voices.py --text "Bonjour" --clone-wav a.wav b.wav --language fr\n\n'
            "  # Clone every WAV in a directory\n"
            '  python generate_voices.py --text "Hello world" --clone-dir ./my_wavs/'
        ),
    )
    parser.add_argument(
        "--text", "-t",
        required=True,
        help='Sentence to synthesize, e.g. --text "Hello, this is a voice sample."',
    )
    parser.add_argument(
        "--output-dir", "-o",
        default="./voice_samples",
        help="Directory to save MP3 files (default: ./voice_samples)",
    )
    parser.add_argument(
        "--gpu",
        action="store_true",
        help="Use GPU for inference (faster, requires CUDA)",
    )
    parser.add_argument(
        "--model-path", "-m",
        default=None,
        help="Path to a local model .pth file (skips download). Requires --config-path.",
    )
    parser.add_argument(
        "--config-path", "-c",
        default=None,
        help="Path to the model config.json file (required with --model-path).",
    )
    # --- built-in speaker options ---
    parser.add_argument(
        "--voice", "-v",
        default=None,
        help='Regenerate a specific built-in voice by name, e.g. --voice "Craig Gutsy". Case-insensitive.',
    )
    parser.add_argument(
        "--no-skip-existing",
        action="store_true",
        help="Re-generate files that already exist (default: skip existing)",
    )
    # --- voice-cloning options ---
    clone_group = parser.add_argument_group("voice cloning (activates clone mode when used)")
    clone_group.add_argument(
        "--clone-wav",
        nargs="+",
        metavar="WAV",
        default=None,
        help="One or more reference WAV file(s) to clone. Output: {stem}_cloned_{lang}.mp3",
    )
    clone_group.add_argument(
        "--clone-dir",
        metavar="DIR",
        default=None,
        help="Directory of reference WAV files to clone (processes all *.wav files inside).",
    )
    clone_group.add_argument(
        "--language",
        default="en",
        metavar="LANG",
        help="Language code for cloned output (default: en). XTTS-v2 supports: "
             "en, es, fr, de, it, pt, pl, tr, ru, nl, cs, ar, zh-cn, hu, ko, ja, hi.",
    )
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    skip_existing = not args.no_skip_existing

    if not HAS_LAMEENC:
        print(
            "WARNING: lameenc not installed — output will be saved as .wav instead of .mp3\n"
            "         Install with:  pip install lameenc\n"
        )

    print(f"Text   : {args.text!r}")
    print(f"Output : {output_dir.resolve()}")
    print(f"GPU    : {args.gpu}")

    # Determine mode: cloning takes priority when any clone flag is given.
    clone_wavs: list[str] = []
    if args.clone_wav:
        clone_wavs.extend(args.clone_wav)
    if args.clone_dir:
        clone_dir = Path(args.clone_dir)
        if not clone_dir.is_dir():
            print(f"ERROR: --clone-dir {args.clone_dir!r} is not a directory.", file=sys.stderr)
            sys.exit(1)
        found = sorted(clone_dir.glob("*.wav"))
        if not found:
            print(f"WARNING: no *.wav files found in {clone_dir.resolve()}")
        clone_wavs.extend(str(p) for p in found)

    if clone_wavs:
        print(f"Mode   : voice cloning ({len(clone_wavs)} reference file(s), language={args.language!r})")
        clone_voices(
            args.text, output_dir, args.gpu, skip_existing, clone_wavs,
            language=args.language,
            model_path=args.model_path,
            config_path=args.config_path,
        )
    else:
        print(f"Mode   : built-in speakers")
        generate_xtts_voices(
            args.text, output_dir, args.gpu, skip_existing,
            args.model_path, args.config_path, args.voice,
        )

    print("\nDone.")


if __name__ == "__main__":
    main()
