# Студия вертикального видео

Локальный конвейер для роликов 1080×1920. Картинка, монтаж, проверка файла и озвучка собираются на своей машине. Облачный рендер не нужен.

Навыки лежат в `skills/`. В каждой папке есть `SKILL.md` и скрипты. Их может читать любая нейросеть, которая открывает файлы и запускает команды. К одному приложению они не привязаны.

## Что умеет

- Заводит папку фильма: бриф, стиль, персонажи, раскадровка.
- Проверяет бриф до рендера.
- Собирает титр из картинки, без браузера.
- Монтирует ролик по одному `edit.json` и бракует файл, если проверка не прошла.
- Ставит локальную речь, Blender, пословные таймкоды и шаблон Remotion, если их ещё нет.

## Чего в репозитории нет

Веса моделей и сам Blender сюда не входят. Их скачивает `video-studio/experiment/install_studio.sh` из корня репозитория:

- ffmpeg, если его нет в системе
- Python-окружение и CPU-сборки PyTorch
- `Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice` и `Systran/faster-whisper-tiny`
- отдельное окружение `faster-whisper` для пословных таймкодов
- пакеты Remotion, если есть `node` и `npm`
- Blender 4.2.16 под Linux

Каталог установки — корень репозитория. `STUDIO_ROOT` подменяет его.

## Установка

```bash
git clone https://github.com/miramkuanyshev/reel-studio.git
cd reel-studio
bash video-studio/experiment/install_studio.sh
```

Флаги `--without-whisper` и `--without-remotion` пропускают новые части и не трогают Blender. `--with-whisper` и `--with-remotion` оставляют их включёнными, так и стоит по умолчанию.

Нужны Linux, Python 3 и выход в сеть на время загрузки. Модель речи весит около 2 ГБ. Для Remotion ещё Node.js.

## Remotion

Шаблон вертикального ролика: `remotion/`. Композиция `Plates` — плашки и подсветка слов. `Scene3D` — тот же персонаж на Three.js. Кадр 1080×1920, 30 fps.

```bash
bash scripts/render_remotion.sh Plates out/plates.mp4
bash scripts/render_remotion.sh Scene3D out/scene3d.mp4
```

Свой текст передаётся пропсами. Время ролика берётся из конца `words`, но не короче двух секунд.

```bash
bash scripts/render_remotion.sh Plates out/plates.mp4 --props=props.json
```

```json
{"kicker":"утро","title":"Одна фраза","words":[{"word":"Кожаный","start":0.1,"end":0.6}]}
```

Если в системе уже есть Chromium, рендер берёт его. Иначе скрипт ставит браузер Remotion. На выходе H.264, `yuv420p`. Пакет Remotion не под лицензией MIT: у него своя лицензия, код студии её не меняет.

## Таймкоды слов

```bash
python3 scripts/whisper_timestamps.py --input voice.wav --output words.json --ass captions.ass --srt captions.srt
```

По умолчанию язык `ru`, модель `small`, счёт `int8` на CPU. Если `small` не скачалась, берётся `base`. JSON подходит и монтажу (`segments[].words`), и Remotion (`words`). Файл `.ass` — караоке для `skills/ffmpeg-finish`.

## Собрать ролик

```bash
export PATH="$PWD/video-studio/bin:$PATH"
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
- Installs local speech, Blender, word timestamps and a Remotion template when they are missing.

## What is not in the repository

Model weights and Blender itself are not stored here. `video-studio/experiment/install_studio.sh` downloads them from the repository root:

- ffmpeg, if the system does not have it
- a Python environment and the CPU builds of PyTorch
- `Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice` and `Systran/faster-whisper-tiny`
- a separate `faster-whisper` environment for word timestamps
- the Remotion packages, when `node` and `npm` are present
- Blender 4.2.16 for Linux

The install root is the repository. Set `STUDIO_ROOT` to override it.

## Install

```bash
git clone https://github.com/miramkuanyshev/reel-studio.git
cd reel-studio
bash video-studio/experiment/install_studio.sh
```

`--without-whisper` and `--without-remotion` skip the new pieces and leave Blender alone. `--with-whisper` and `--with-remotion` keep them on, which is already the default.

You need Linux, Python 3 and a network connection while the downloads run. The speech model is about 2 GB. Remotion also needs Node.js.

## Remotion

The vertical template lives in `remotion/`. `Plates` is title cards plus word highlighting. `Scene3D` is the same character in Three.js. The frame is 1080×1920 at 30 fps.

```bash
bash scripts/render_remotion.sh Plates out/plates.mp4
bash scripts/render_remotion.sh Scene3D out/scene3d.mp4
```

Pass your own copy as props. The duration follows the last `words` time and is never shorter than two seconds.

```bash
bash scripts/render_remotion.sh Plates out/plates.mp4 --props=props.json
```

```json
{"kicker":"утро","title":"Одна фраза","words":[{"word":"Кожаный","start":0.1,"end":0.6}]}
```

An already installed Chromium is used when it is on `PATH`. Otherwise the script installs Remotion's browser. The file is H.264, `yuv420p`. Remotion is not MIT-licensed; the studio code does not change that.

## Word timestamps

```bash
python3 scripts/whisper_timestamps.py --input voice.wav --output words.json --ass captions.ass --srt captions.srt
```

Defaults are language `ru`, model `small`, CPU compute `int8`. If `small` cannot be downloaded, the script uses `base`. The JSON feeds both the edit (`segments[].words`) and Remotion (`words`). The `.ass` file is karaoke for `skills/ffmpeg-finish`.

## Make a film

```bash
export PATH="$PWD/video-studio/bin:$PATH"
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
