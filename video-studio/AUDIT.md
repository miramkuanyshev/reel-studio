# Аудит, 29 декабря 2026

Четыре репозитория прочитаны с диска (README, SKILL.md, скрипты, лицензии), а не по карточкам.

## Что взято

| Откуда | Что реально делает работу | Куда легло |
|---|---|---|
| [agentic-video-edits-gen](https://github.com/MichaelAchugwo/agentic-video-edits-gen) MIT | `probe.py`, `render_edl.py`, `qa.py`, `captions.py`, `grade.py`; схема папки и `edit.json` | `.grok/skills/ffmpeg-finish`, порядок в `video-director` |
| [Motion-graphics-skill](https://github.com/mattypark/Motion-graphics-skill) лицензии нет | Приёмы: ease-out, один смысл на кадр, безопасные поля 9:16, громкость −14, без логотипа в первой секунде | Переписано своими словами в `motion-local`. Код не копировался |
| [opencode-filmmaker](https://github.com/lostsock1/opencode-filmmaker) лицензии нет | Библия стиля, карточка персонажа, непрерывная раскадровка, проверка до рендера | Свой `validate_bible.py`. Скрипты PPQ/Remotion/Manim не копировались |
| [ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) MIT | Идея «одна команда, потом проверка файла» | Уже закрыта `render_edl.py` + `qa.py`. Rust-проект не собирался |

## Не ставилось

- Seedance, Higgsfield, ElevenLabs, Pexels, Pixabay, Firecrawl, Freesound, Lottie — платные или чужие API.
- Remotion, Manim, Motion Canvas, Demucs, Whisper-модели сверх уже лежащего Qwen — лишняя память.
- `render_html.py` из agentic: нужен Playwright на каждый кадр, на 4 ГБ это хуже Pillow.
- Сборка `ffmpeg-skill` на Rust: исходники на Rust, отдельного ffprobe в системе нет.
- 16 навыков OpenCode и 14 навыков agentic ради количества. Рабочих навыка четыре.

## Среда Grok Bot

Навык — папка `.grok/skills/<имя>/SKILL.md` с полями `name` и `description`.
Бот видит описание и открывает файл, когда просьба про видео. Формат Claude
`SKILL.md` читается, но пути `~/.claude` и `~/.config/opencode` здесь не
используются. Скрипт запускается обычным `python3` из этой среды.

Уже было и не трогалось: `ffmpeg` 7.0.2, Pillow, OpenCV, numpy, Qwen3-TTS,
`reel-studio/`, `ad-reel/`. Добавлен только `/workspace/video-studio/bin/ffprobe`
— маленькая замена отсутствующего бинарника.
