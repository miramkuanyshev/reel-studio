---
name: still-motion
description: >
  Animate a still photograph on CPU: cut the character out, move the head
  and a limb, blink, push the camera, shift depth layers, flicker a lamp.
  Use when a picture must become a shot and a zoom is not enough.
metadata:
  short-description: "Still photo to character motion, OpenCV, no GPU"
user-invocable: false
---

# Still motion

Кадр уже есть. Этот навык двигает то, что внутри кадра, а не только масштаб.

```
python3 .grok/skills/still-motion/scripts/animate.py scene.json
```

Сцена — JSON:

- `image` — исходный кадр
- `output` — mp4
- `duration`, `fps`
- `character.box` — где искать персонажа, доли кадра
- `character.exclude` — многоугольники, которые персонажем не являются (лист бумаги)
- `parts` — кости. У части есть `pivot`, `polygon` (или `rest` для оставшегося тела), `rotate`, `bob`, `scale`, `period`
- `blink` — закрыть глаза
- `camera` — dolly, pan и параллакс по глубине
- `glow`, `rain` — отдельные объекты
- `scratch` — тихий звук пера, громкость которого следует за скоростью руки

Что запускается здесь, на 4 ГБ и без видеокарты:

- OpenCV: маска, inpaint, warpAffine, remap
- NumPy: жесткая кость, глубина, звук пера
- ffmpeg: H.264, yuv420p, звук

Что изучено и сознательно не ставится:

- puppet-warp (ARAP) — нужен scikit-image и scikit-learn, сетка на весь портрет тяжёлая
- image2live2d — нужны уже разрезанные слои и плеер
- Parallax Studio, Flowmotion — интерфейс и отдельные модели глубины
- FOMM, TPS motion, SadTalker, RIFE, Depth Anything — видеокарта или несколько гигабайт весов

Правила:

- камера едет, но хотя бы одна часть тела или объект едет отдельно от камеры
- кисть и карандаш — одна жёсткая кость вокруг запястья, не отдельный стикер на весь торс
- зазор, который открылся после поворота, закрашивается только он, не весь персонаж
- `one_way` не даёт кости пойти в сторону, где картинка рвётся
- звук пера громче, когда рука быстрее
