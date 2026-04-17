# Coqui TTS — Project Notes

## generate_voices.py

Generates one MP3 audio file per XTTS-v2 built-in speaker **or** clones a custom voice from a reference WAV file. Built-in speaker output is English (`{speaker_name}_en.mp3`); cloned output uses the specified language (`{stem}_cloned_{lang}.mp3`).

### Requirements

```bash
pip install lameenc   # pure-Python MP3 encoder; falls back to .wav without it
```

### Usage

```bash
# Basic — generates all 57+ XTTS-v2 built-in voices
python generate_voices.py --text "Hello, this is a voice sample."

# Custom output directory
python generate_voices.py --text "Hello world" --output-dir ./samples

# Use GPU (significantly faster)
python generate_voices.py --text "Hello world" --gpu

# Use a locally downloaded model instead of downloading
python generate_voices.py --text "Hello world" \
  --model-path /path/to/model.pth \
  --config-path /path/to/config.json

# Regenerate a specific built-in voice (overwrites existing file)
python generate_voices.py --text "Hello world" --voice "Craig Gutsy"

# Re-generate all files even if they already exist
python generate_voices.py --text "Hello world" --no-skip-existing

# Clone a single voice from a reference WAV
python generate_voices.py --text "Hello world" --clone-wav my_voice.wav

# Clone multiple voices at once
python generate_voices.py --text "Hello world" --clone-wav alice.wav bob.wav

# Clone in a different language (XTTS-v2 supports 17 languages)
python generate_voices.py --text "Bonjour le monde" --clone-wav my_voice.wav --language fr

# Batch-clone every WAV in a directory
python generate_voices.py --text "Hello world" --clone-dir ./my_wavs/
```

### CLI Flags

| Flag | Short | Default | Description |
|---|---|---|---|
| `--text` | `-t` | required | The sentence to synthesize |
| `--output-dir` | `-o` | `./voice_samples` | Directory to write MP3 files |
| `--gpu` | | off | Use CUDA GPU for inference |
| `--model-path` | `-m` | None | Path to local `.pth` model file (avoids re-download) |
| `--config-path` | `-c` | None | Path to model `config.json` (required with `--model-path`) |
| `--voice` | `-v` | None | Regenerate one specific built-in speaker by name (case-insensitive) |
| `--no-skip-existing` | | off | Re-generate files that already exist |
| `--clone-wav` | | None | One or more reference WAV files for voice cloning (activates clone mode) |
| `--clone-dir` | | None | Directory of WAV files to batch-clone (activates clone mode) |
| `--language` | | `en` | Language code for cloned output (clone mode only) |

### Modes

The script operates in one of two modes determined by the presence of clone flags:

- **Built-in speaker mode** (default): iterates over all XTTS-v2 built-in speakers (or a single one with `--voice`).
- **Clone mode** (`--clone-wav` / `--clone-dir`): synthesises `--text` in each reference voice using XTTS-v2's zero-shot cloning (`speaker_wav`). The `--voice` flag is ignored in this mode.

### How it works

1. **Model loading** — Loads XTTS-v2 either by name (auto-downloads to `~/.local/share/tts/`) or from a local path via `--model-path` + `--config-path`.
2. **Built-in speaker iteration** — Calls `tts.speakers` to get all built-in speaker names, then synthesizes the input text once per speaker using `tts.tts(text, speaker=speaker, language="en")`.
3. **Voice cloning** — Calls `tts.tts(text, speaker_wav=path, language=lang)` for each reference WAV. XTTS-v2 extracts a speaker embedding from the reference audio and uses it directly — no training required.
4. **MP3 conversion** — Since the Coqui API only saves WAV natively, each output is first written to a temp WAV file, then encoded to MP3 via `lameenc` at 128 kbps. The temp file is deleted after conversion. If `lameenc` is not installed, the WAV is kept directly.
5. **Skip logic** — Already-generated files are skipped by default to allow resuming interrupted runs. Using `--voice` always forces regeneration for that speaker regardless of this setting.
6. **Error handling** — Failures on individual speakers/files are caught and logged without stopping the rest of the run.

### Output

**Built-in speakers:**
```
voice_samples/
  Craig_Gutsy_en.mp3
  Ana_Florence_en.mp3
  Claribel_Dervla_en.mp3
  ...
```

**Cloned voices** (output named after the reference WAV stem):
```
voice_samples/
  my_voice_cloned_en.mp3
  alice_cloned_fr.mp3
  bob_cloned_en.mp3
```

### Local model cache

If XTTS-v2 has already been downloaded, the cached files are at:

```
~/.local/share/tts/tts_models--multilingual--multi-dataset--xtts_v2/
  model.pth
  config.json
  vocab.json
  speakers_xtts.pth
```

Pass these paths to `--model-path` and `--config-path` to skip the download check.
