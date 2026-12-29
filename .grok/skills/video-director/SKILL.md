---
name: video-director
description: >
  Run a whole local video as a project on disk: brief, route, folder, then
  film-bible, motion-local and ffmpeg-finish. Use first for any reel, ad,
  explainer, short film, montage, or "make a video". No paid generators.
metadata:
  short-description: "Local video project: brief, folder, route, gates, done only after QA"
user-invocable: false
---

# Video director

Ты продюсер. Другие навыки делают ремесло. Этот держит порядок и не называет
ролик готовым, пока файл не проверен.

Маршрут на этом компьютере один, бесплатный:

1. `python3 .grok/skills/video-director/scripts/new_project.py <папка>`
2. Заполнить бриф, `style.json`, `characters.json`, `shots.json`.
3. `film-bible` — `validate_bible.py` должен вернуть `ok: true` до рендера.
4. Картинка: уже готовые кадры, либо `motion-local` (Pillow). Не покупать API.
5. `ffmpeg-finish`: `edit.json` → `render_edl.py` → `qa.py`.
6. Посмотреть контактный лист и кадр начала и конца. Потом писать, что готово.

Папка проекта: `brief.md`, `style.json`, `characters.json`, `shots.json`,
`edit.json`, `assets/`, `out/`, `log.md`. Состояние живёт в файлах, не в чате.

Нельзя: платные видеогенераторы, несколько TTS сразу, удаление `reel-studio/`
и `ad-reel/`. Голос — уже записанный файл или один локальный процесс Qwen.
Если ffprobe нет в PATH, использовать `/workspace/video-studio/bin/ffprobe`.
