---
name: motion-local
description: >
  Draw motion graphics locally with Pillow and ffmpeg: eased titles, a moving
  bar, a slow drift over a still. Use for titles, lower thirds, end cards,
  kinetic type, motion design, when no paid renderer is allowed.
metadata:
  short-description: "Local eased titles and cards, Pillow to ffmpeg"
user-invocable: false
---

# Motion, local

Движение рисуется кодом и собирается ffmpeg. Браузер, After Effects, Lottie,
ElevenLabs и стоковые API не нужны и не подключаются.

Сцена — JSON рядом с фоном:

```json
{"width":1080,"height":1920,"fps":30,"duration":4,
 "background":"bg.png","title":"СТУДИЯ","subtitle":"одна фраза",
 "paper":"#f4efe4","accent":"#c4552a","output":"title.mp4"}
```

```
python3 .grok/skills/motion-local/scripts/motion.py scene.json
```

Правила, которые здесь обязательны:

- вход за 0.4–0.7 с, ease-out, не линейно;
- одна строка за раз, не больше шести слов;
- текст по центру или в средней трети, не под кнопки Reels;
- фон чуть едет, чтобы кадр не был стоп-кадром;
- выход — H.264, yuv420p, со своей тихой дорожкой, чтобы монтаж его принял.

Ken Burns, склейки и музыка живут в `ffmpeg-finish`, не здесь.
