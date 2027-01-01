# Студия вертикального видео

Локальный конвейер для роликов 1080×1920. Картинка, монтаж, проверка файла и озвучка собираются на своей машине. Облачный рендер не нужен.

Навыки лежат в `skills/`. В каждой папке есть `SKILL.md` и скрипты. Их может читать любая нейросеть, которая открывает файлы и запускает команды. К одному приложению они не привязаны.

## Что умеет

- Заводит папку фильма: бриф, стиль, персонажи, раскадровка.
- Проверяет бриф до рендера.
- Собирает титр из картинки, без браузера.
- Монтирует ролик по одному `edit.json` и бракует файл, если проверка не прошла.
- Ставит локальную речь и Blender, если их ещё нет.

## Чего в репозитории нет

Веса модели речи и сам Blender сюда не входят. Их скачивает `video-studio/experiment/install_studio.sh`:

- ffmpeg, если его нет в системе
- Python-окружение и CPU-сборки PyTorch
- `Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice` и `Systran/faster-whisper-tiny`
- Blender 4.2.16 под Linux

Скрипт рассчитан на дерево файлов в `/workspace`.

## Установка

```bash
git clone https://github.com/miramkuanyshev/reel-studio.git /workspace
bash /workspace/video-studio/experiment/install_studio.sh
```

Нужны Linux, Python 3 и выход в сеть на время загрузки. Модель речи весит около 2 ГБ.

## Собрать ролик

```bash
export PATH="/workspace/video-studio/bin:$PATH"
python3 skills/video-director/scripts/new_project.py my-film
python3 skills/film-bible/scripts/validate_bible.py my-film
python3 skills/motion-local/scripts/motion.py my-film/title.json
python3 skills/ffmpeg-finish/scripts/render_edl.py my-film/edit.json
python3 skills/ffmpeg-finish/scripts/qa.py my-film/out/final.mp4 \
  --expect 1080x1920@30 --sheet my-film/out/sheet.png
```

Ролик готов, только если проверка прошла без `fail`. Подробности: [video-studio/README.md](video-studio/README.md).

## Лицензия

Свой код — MIT, см. [LICENSE](LICENSE). Скрипты в `skills/ffmpeg-finish` взяты из [agentic-video-edits-gen](https://github.com/MichaelAchugwo/agentic-video-edits-gen) (MIT, Майкл Ачугво), текст лицензии лежит рядом с ними. Модель речи, которую ставит скрипт, распространяется под Apache-2.0. Blender, который ставит скрипт, под GPL: в этот репозиторий его файлы не входят.

---

# Vertical video studio

A local pipeline for 1080×1920 videos. Pictures, the edit, the file check and speech all run on your machine. No cloud render.

Skills live in `skills/`. Each folder has a `SKILL.md` and scripts. Any model that can open a file and run a command can use them. They are not tied to one app.

## What it does

- Creates a film folder: brief, style, characters, shot list.
- Checks the brief before rendering.
- Builds a title card from a still image, without a browser.
- Cuts the film from one `edit.json` and fails the job if the check fails.
- Installs local speech and Blender when they are missing.

## What is not in the repository

Speech weights and Blender itself are not stored here. `video-studio/experiment/install_studio.sh` downloads them:

- ffmpeg, if the system does not have it
- a Python environment and the CPU builds of PyTorch
- `Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice` and `Systran/faster-whisper-tiny`
- Blender 4.2.16 for Linux

The script expects the tree to live at `/workspace`.

## Install

```bash
git clone https://github.com/miramkuanyshev/reel-studio.git /workspace
bash /workspace/video-studio/experiment/install_studio.sh
```

You need Linux, Python 3 and a network connection while the downloads run. The speech model is about 2 GB.

## Make a film

```bash
export PATH="/workspace/video-studio/bin:$PATH"
python3 skills/video-director/scripts/new_project.py my-film
python3 skills/film-bible/scripts/validate_bible.py my-film
python3 skills/motion-local/scripts/motion.py my-film/title.json
python3 skills/ffmpeg-finish/scripts/render_edl.py my-film/edit.json
python3 skills/ffmpeg-finish/scripts/qa.py my-film/out/final.mp4 \
  --expect 1080x1920@30 --sheet my-film/out/sheet.png
```

The film is done only when the check reports no `fail`. Details: [video-studio/README.md](video-studio/README.md).

## License

Original code is MIT. See [LICENSE](LICENSE). The scripts in `skills/ffmpeg-finish` come from [agentic-video-edits-gen](https://github.com/MichaelAchugwo/agentic-video-edits-gen) (MIT, Michael Achugwo); their license file sits next to them. The speech model installed by the script is Apache-2.0. Blender, also installed by the script, is GPL, and its files are not in this repository.
