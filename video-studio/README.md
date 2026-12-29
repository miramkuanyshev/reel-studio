# Локальная студия

Четыре навыка в `.grok/skills/`. Их читает Grok Bot, скрипты можно запустить и руками.

1. **video-director** — папка проекта и порядок работ.
2. **film-bible** — стиль, персонажи, раскадровка, проверка до рендера.
3. **motion-local** — титр с наездом и полосой, из картинки, без браузера.
4. **ffmpeg-finish** — монтаж одним `edit.json` и проверка файла.

## Как снять ролик

```bash
export PATH="/workspace/video-studio/bin:$PATH"
python3 .grok/skills/video-director/scripts/new_project.py my-film
# править brief.md, style.json, characters.json, shots.json
python3 .grok/skills/film-bible/scripts/validate_bible.py my-film
python3 .grok/skills/motion-local/scripts/motion.py my-film/title.json
python3 .grok/skills/ffmpeg-finish/scripts/render_edl.py my-film/edit.json
python3 .grok/skills/ffmpeg-finish/scripts/qa.py my-film/out/final.mp4 \
  --expect 1080x1920@30 --sheet my-film/out/sheet.png
```

Готово только если QA без `fail` и контактный лист просмотрен.

Проверка, что конвейер жив:

```bash
export PATH="/workspace/video-studio/bin:$PATH"
python3 video-studio/demo/run_demo.py
```

Результат: `video-studio/demo/out/final.mp4`.
