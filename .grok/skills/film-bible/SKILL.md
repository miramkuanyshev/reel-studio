---
name: film-bible
description: >
  Write and check a style bible, character sheet and shot list before rendering.
  Use for storyboard, style, characters, shots, camera, palette, a short film plan.
metadata:
  short-description: "Style, characters and shot list, checked before any render"
user-invocable: false
---

# Film bible

Три файла — договор между текстом и монтажом. Рендер до проверки запрещён.

`style.json`: 2–5 цветов `#rrggbb`, не больше двух шрифтов, аспект `9:16`,
`16:9` или `1:1`, безопасные поля (у вертикали текст не в верхних 220 и нижних
420 пикселях). Один акцент. Один приём движения на ролик, не набор эффектов.

`characters.json`: у каждого `name`, `look` (что видно), `must_not` (чего не
делать с лицом и телом). Одинаковый look во всех кадрах. Не выдумывать живого
узнаваемого человека.

`shots.json`: непрерывная лента. У кадра `id`, `start`, `end`, `action`,
`camera`. Конец одного — начало следующего. Сумма равна `duration`.

Проверка:

```
python3 .grok/skills/film-bible/scripts/validate_bible.py <папка>
```

Принципы кадра, без чужих агентов: предвкушение перед действием, камера едет
по дуге или медленно наезжает, второе движение слабее первого, один смысл на
кадр, склейка на действии. Платные модели, Remotion и Manim здесь не ставятся.
