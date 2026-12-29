---
name: ffmpeg-finish
description: >
  Finish a video with ffmpeg: probe inputs, render one edit.json, burn captions,
  grade, and fail the job if QA fails. Use for cut, join, loudness, captions,
  vertical 9:16, contact sheet, "check the file".
metadata:
  short-description: "One-pass edit.json render plus a QA gate"
user-invocable: false
---

# FFmpeg finish

Скрипты в `scripts/` взяты из MIT-репозитория
[agentic-video-edits-gen](https://github.com/MichaelAchugwo/agentic-video-edits-gen)
(copyright 2026 Michael Achugwo, см. `LICENSE`) и слегка поправлены: контактный
лист указывает время кадра через Pillow: у здешнего ffmpeg нет фильтра drawtext.
Rust-пакет [ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) не
собирается: на машине нет отдельного ffprobe и мало памяти. Его место занимает
`/workspace/video-studio/bin/ffprobe`.

Порядок:

```
export PATH="/workspace/video-studio/bin:$PATH"
python3 .grok/skills/ffmpeg-finish/scripts/probe.py assets/*
python3 .grok/skills/ffmpeg-finish/scripts/render_edl.py edit.json
python3 .grok/skills/ffmpeg-finish/scripts/qa.py out/final.mp4 --expect 1080x1920@30 --sheet out/sheet.png
```

`edit.json`: клипы с `in`/`out` или картинка с `duration` и `motion` `zoom-in`,
`transition.fade`, голос, музыка с приглушением, `loudness: -14`, `captions`.
Один проход ffmpeg. Команда пишется рядом в `*.cmd.txt`.

QA обязан пройти до того, как ролик называют готовым: H.264, yuv420p, AAC,
faststart, громкость около −14 LUFS, без длинной черноты внутри. Предупреждение
о стоп-кадре — не провал, если удержание задумано. Контактный лист смотреть глазами.

`captions.py` — из текста и пауз в звуке. `grade.py --list` — имена цветовых
луков. Не запускать грейд и TTS в одном процессе: память 4 ГБ.
