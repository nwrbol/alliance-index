# Альянс Алтын — дизайн-система

Русская версия ниже, English version at the end of the file.

**«Альянс Алтын»** — золотодобывающая компания из Кыргызстана. Дизайн-система описывает фирменный стиль корпоративного сайта и цифровых продуктов компании: цвета, шрифты, сетку, компоненты и правила их использования. Сайт двуязычный (русский и кыргызский).

## Что где лежит

| Папка или файл | Что внутри |
|---|---|
| `README.md` | Этот файл: обзор, основы стиля, список компонентов |
| `С_чего_начать.txt` | Короткая памятка: где что лежит и главные правила |
| `styles.css` | Входной файл стилей, подключает `colors_and_type.css` |
| `colors_and_type.css` | Корпоративные токены (цвета, шрифты, отступы, скругления, анимация) и базовые стили элементов |
| `components/` | Готовые React-компоненты (`<Name>.jsx`, `<Name>.d.ts`, `<Name>.card.html` для просмотра), собранные в `_ds_bundle.js` |
| `assets/` | Официальные логотипы в SVG (цветной и монохромный, фавиконы), фото, текстуры |
| `fonts/` | Шрифт Onest (официальный файл) |
| `preview/` | Карточки с цветами, шрифтами и отступами (открываются в браузере) |
| `ui_kits/website/` | Интерактивный пример корпоративного сайта в фирменном стиле |

---

## Компоненты

Собраны в `_ds_bundle.js` и доступны через `window.AllianceAltynDesignSystem_ab1ff2`. Каждый компонент использует глобальный `React`, один раз подключает свои стили на токенах и принимает свойства, описанные в соседнем файле `.d.ts`. Значения взяты с корпоративного сайта **alliance-altyn.kg** и из официального UI-кита.

| Компонент | Путь | Описание |
|---|---|---|
| `Button` | `components/Button/` | `variant`: primary (жёлтая) · secondary (оранжевая) · inverted (#262626) · white · outline · filter · text (капс, растущее подчёркивание) · icon; `size` big/small; `counter`; `onDark` |
| `IconButton` | `components/IconButton/` | Квадрат 40px, радиус 12 (24px для small); primary жёлтая · secondary тёмная · no-back-white/black · inverted круглая; `label` для «RU» |
| `Cross` | `components/CrossGrid/` | Плюс-метка: 40×40 (20 на мобильном), перекладины 12×2; `color`, `bg` |
| `CrossGrid` | `components/CrossGrid/` | Геосетка: 6 колонок (2 на мобильном), отступы 40px, линии 1px по середине отступов, плюсы на пересечениях |
| `CrossGridItem` | `components/CrossGrid/` | `span` 2/4, `interactive` (при наведении линии и плюсы становятся оранжевыми), `href` |
| `SectionTitle` | `components/SectionTitle/` | Оранжевая подпись капсом (или `variant="heading"` 32/600), линия и три плюса на 1/7, 3/7, 5/7 |
| `DecorLine` | `components/DecorLine/` | Линии 1px с плюсами и зазором 14px; белые поверх фото |
| `LinkCard` | `components/LinkCard/` | Заголовок 24px, стрелка ↗ справа вверху, картинка справа внизу с радиусом 24; живёт внутри `CrossGridItem` |
| `LangSwitch` | `components/LangSwitch/` | Тёмный квадрат «RU» с выпадающим списком (Русский / Кыргызча / English); `light` = белый круг на прозрачной шапке |
| `Tag` | `components/Tag/` | По умолчанию капс 12/500, контурная таблетка; `active`/наведение заливает #222; inverted; заливки dark/ghost/yellow/orange/soft |
| `Badge` | `components/Tag/` | Статусы: norma #00948D · avariya #E22D00 · success #00A53D · error #E82D37 · info #0073FF · pending (#FFECC5) · neutral |
| `Input` | `components/Field/` | Высота 52, радиус 12, белое поле; `label`, `helper`, `error`, disabled |
| `Textarea` | `components/Field/` | Та же анатомия, вертикальное изменение размера |
| `Select` | `components/Field/` | Нативный select в стиле Input, `options`, `placeholder` |
| `Checkbox` | `components/Choice/` | 16×16, радиус 4, оранжевая заливка и белая галочка; `surface` = #F4F4F4 в списках |
| `Radio` | `components/Choice/` | Оранжевое кольцо и точка 8px с анимацией |
| `StatCard` | `components/StatCard/` | Карточка KPI, цифры шрифтом Lato; `tone` light / yellow / dark |
| `Tabs` | `components/Tabs/` | `variant` pill / underline |
| `FileUploader` | `components/FileUploader/` | Серая зона загрузки, пунктир до заполнения |

Подключение на любой странице:

```html
<link rel="stylesheet" href="styles.css">
<script src="react.development.js"></script><script src="react-dom.development.js"></script>
<script src="_ds_bundle.js"></script>
<script>
  const { Button, Input } = window.AllianceAltynDesignSystem_ab1ff2;
  ReactDOM.createRoot(root).render(React.createElement(Button, { variant: 'primary' }, 'Оставить заявку'));
</script>
```

## Что взято с сайта alliance-altyn.kg

- **Правило палитры.** Жёлтый `#FCB018` для основных кнопок и жёлтых поверхностей; оранжевый `#FF760D` только акцент (подписи разделов, плюсы, чекбоксы, вторичная кнопка); `#262626` для инвертированных кнопок и контролов; `#121212` текст и тёмные фоны. Новые цвета не добавлять.
- **Геосетка** — фирменный приём: контент в ячейках, отступы 40px, линии 1px по середине отступов, плюсы «+» в белых квадратах 40×40 на каждом пересечении (линии не доходят до плюса 14px). Серые плюсы на карточках-ссылках становятся оранжевыми при наведении; оранжевые плюсы на статичных блоках с фактами. Компоненты `CrossGrid`, `Cross`, `SectionTitle`, `DecorLine`.
- **Характер шрифта.** Onest 400 для заголовков с плотным интерлиньяжем: главный экран 80/92%, заголовки панелей 38/108%, заголовки карточек 24/112%; капс 12/500 для подписей, вкладок и текстовых кнопок. Кнопки 16/400/112%.
- **Скругления.** 24 (карточки, картинки), 12 (иконки-кнопки, мобильные кнопки), 16 (десктопные кнопки, поля), 20 (плашка главного экрана), 60 (большие серые панели), 100 (таблетки).
- **Шапка.** Фиксированная, прозрачная с `blur(50px)`, белая навигация 14/500; жёлтые квадраты для поиска и меню, тёмный квадрат для языка.
- **Анимация.** Любое изменение цвета `.3s`; подчёркивание текстовой кнопки растёт слева направо; точка радиокнопки масштабируется.
- **Портал вакансий** (тёмный текст на жёлтом, заголовки 600, линии `#E9E9E9`, контейнер 1240) собирается переопределением токенов (`--btn-primary-fg`, `--line`), а не новыми компонентами.

---

## Содержание и тон

**Языки.** Основной текст на русском, местами кыргызский. Бренд говорит от первого лица множественного числа («мы»): официально, уверенно, без панибратства.

**Тон.** Формальный, корпоративный, утвердительный. Короткие информативные предложения о производстве, фактах и сроках. Без маркетинговых восторгов, восклицательных знаков и обращения на «ты/вы» в заголовках.

**Регистр.** Заголовки и подписи статусов в обычном регистре предложения («Прием заявок», «Отменен», «Завершен»).

**Эмодзи.** Не используются.

**Цифры.** Числа — элемент дизайна: крупно, шрифтом Lato или Onest, для статистики и KPI. Числовые стили — отдельная категория типографики.

---

## Визуальные основы

### Цвета (по разделу 01 «Цветовая палитра» официального гайдлайна)
- **Жёлтый `#FCB018`** — основной цвет бренда
- **Оранжевый `#FF760D`** — только акцент
- **Белый `#FFFFFF`**, **чёрный `#000000`**
- Нейтральные: **тёмно-серый `#333333`**, **серый `#646464`**, **светло-серый `#A7A7A7`**
- Сигнальные: **«Норма» `#00948D`** (бирюзовый, не зелёный), **«Авария» `#E22D00`**
- **Градиент** — мягкий металл-в-золото (`#D4D9DE → #FFB347`), для главных экранов и брендовых поверхностей

Жёлтый — главный, оранжевый — подсветка, не заливка. Жёлтый и оранжевый не смешивать в градиент: фирменный градиент серебро → золото.

### Типографика
- **Onest** — основной шрифт (текст, заголовки, интерфейс). Геометрический гротеск с кириллицей. Официальный файл в `fonts/`.
- **Lato** — для крупных цифр (статистика, годы).

Шкала плотная: Display 56/36, H1 48, H2 36, H3 24, H4 20, Body 16/14. Интерлиньяж узкий (1.08 для display, 1.50 для текста). Межбуквенный интервал у display слегка отрицательный.

### Отступы
Базовая единица 4px. Ряд: 8, 12, 16, 20, 24, 32, 40, 48, 64, 80, 120. Широкие поля страницы: на десктопе 100+ px по краям.

### Фоны
- Полноэкранные фотографии (золото, техника, пейзажи) на главных экранах.
- Светло-жёлтые панели `#FFE2A7` для группировки контента.
- Чёрные секции для фонда и статистики.
- Без градиентных фонов, повторяющихся паттернов и рисованных иллюстраций.

### Рамки и скругления
Карточки `20–30px`, секции `40–50px`, таблетки `999px`, кнопки таблеткой, мелкие чипы `20px`. Рамки тонкие (1px) и редкие: бренд предпочитает заливки, а не контуры.

### Тени
Минимальные. Только `shadow-sm` / `shadow-md` для плавающих карточек и модальных окон. Слои разделяются цветовыми блоками, а не тенями.

### Анимация
- Переходы короткие (150–250 мс), кривая `cubic-bezier(0.4, 0, 0.2, 1)`.
- Наведение — более тёмный или соседний оттенок, не прозрачность.
- Нажатие чуть темнее, без уменьшения.
- Без отскоков и пружин: бренд сдержанный.

### Изображения
- Тёплые, насыщенные: золото, индустриальный оранжевый, высокий контраст.
- Реальные фото производства, людей, пейзажей.
- Без обесцвечивания и ч/б, без стоковых иллюстраций.
- Часто во весь экран, белый текст поверх лёгкого тёмного градиента.

### Прозрачность и размытие
Для шапки поверх фото (чёрное размытие 10%) и виджетов поверх изображений (1–4%). Только ради контраста.

### Раскладка
- Фиксированная шапка, прозрачная поверх главного фото.
- Большие вертикальные отступы между секциями (80–120px).
- Карточки по сетке, ширина секций до ~1440.
- Мобильная версия: ширина 375/390, ритм сохраняется.

### Наведение и нажатие
- **Наведение:** более тёмный соседний оттенок (`--btn-primary-hover: #333333`) или оранжевый → orange-600.
- **Нажатие:** ещё на шаг темнее (`#000000` или orange-700).
- **Неактивно:** светло-серая заливка `#EAEAEA`, текст и иконка `#B2B2B2`.

### Карточки
- Скругление `20–30px`, заливка белая, светло-серая или светло-жёлтая.
- Обычно без рамок; если рамка, то `1px solid #EAEAEA`.
- Без теней, плоские.
- Карточки-виджеты (статистика, призывы к действию) могут быть оранжевыми или жёлтыми.

---

## Иконки

Линейные SVG на сетке 16px и 20px, толщина линии около 1px. Иконки контурные, не залитые (кроме шевронов). Каждая в квадрате (16×16, 20×20), глиф по центру с отступом ~4px. Цвет наследуется от текста (`currentColor`).

- Базовый набор: `arrow`, `arrow right`, `close`, `download`, декоративные плюсы и глиф логотипа.
- Иконочные шрифты не используются, только inline SVG.
- Эмодзи как иконки не используются.
- Для расширенного набора подходит **Lucide** (`https://unpkg.com/lucide-static`) как ближайший по стилю.

**Логотип:** только официальные файлы — `assets/logo-color-black.svg`, `logo-color-white.svg`, `logo-mono-black.svg`, `logo-mono-white.svg`, а также `favicon-color/gradient/mono-black/mono-white.svg`. Не перерисовывать и не перекрашивать; на жёлтом фоне использовать монохромный чёрный.

---

## UI-киты

| Продукт | Путь | Статус |
|---|---|---|
| Корпоративный сайт (десктоп) | `ui_kits/website/index.html` | Интерактивный пример главного экрана, разделов «Производство», «Фонд», «Карьера» |

---

## Как пользоваться

1. Подключите `styles.css` в `<head>` страницы.
2. Используйте семантические CSS-переменные (`--fg-primary`, `--bg-surface-1`, `--corp-orange` и другие), не сырые hex-коды.
3. Для текста используйте утилиты `.aa-*` или теги `h1–h4`.
4. Подключите `_ds_bundle.js` после React и берите компоненты из `window.AllianceAltynDesignSystem_ab1ff2`.
5. Логотипы и изображения копируйте из `assets/`, не перерисовывайте.
6. Образец раскладки — `ui_kits/website/`.

---
---

# Alliance Altyn — Design System

**Альянс Алтын (Alliance Altyn)** — a Kyrgyzstan-based gold mining and production company. The name combines Russian/English ("Альянс" / "Alliance") with Kyrgyz ("Алтын" = "Gold"). The design system supports a bilingual (Russian/Kyrgyz) corporate marketing website focused on operations, production, fund/sustainability work, and careers.

## Index

| Folder | What's there |
|---|---|
| `README.md` | This file — overview, content + visual foundations, component index |
| `С_чего_начать.txt` | Short guide in Russian: where things are and the main rules |
| `styles.css` | Design-system entry stylesheet — imports `colors_and_type.css` |
| `colors_and_type.css` | Corporate tokens (colors, type scale, spacing, radii, motion) + base element styles |
| `components/` | Compiled React components (`<Name>.jsx` + `<Name>.d.ts` + `<Name>.card.html` preview) → `_ds_bundle.js` |
| `assets/` | Official logo SVGs (colour / mono, favicons), hero photo, textures |
| `fonts/` | Onest variable font (official file) |
| `preview/` | Token & brand cards (open the HTML files in a browser) |
| `ui_kits/website/` | Interactive recreation of the Alliance Altyn marketing site |

---

## Components

Compiled into `_ds_bundle.js` and exposed on `window.AllianceAltynDesignSystem_ab1ff2`. Every component reads the global `React`, injects its own token-only CSS once, and takes the props declared in its sibling `.d.ts`. Values come from the corporate site **alliance-altyn.kg** and the official UI kit.

| Component | Path | Source | Notes |
|---|---|---|---|
| `Button` | `components/Button/` | site `.button` | `variant`: primary (yellow) · secondary (orange) · inverted (#262626) · white · outline · filter · text (caps, growing underline) · icon; `size` big/small; `counter`; `onDark` |
| `IconButton` | `components/IconButton/` | site `.icon-button` | 40px square, radius 12 (24px small); primary yellow · secondary dark · no-back-white/black · inverted round; `label` for “RU” |
| `Cross` | `components/CrossGrid/` | site `.plus` | the “+” pad: 40×40 (20 mobile), 12×2 bars; `color`, `bg` |
| `CrossGrid` | `components/CrossGrid/` | site `.cross-cards-lg` / `.grid-3x2` | геосетка: 6 cols (2 mobile), 40px gutters, 1px lines mid-gutter, crosses on intersections; computes last col/row |
| `CrossGridItem` | `components/CrossGrid/` | site `.cross-cards-lg__item` | `span` 2/4, `interactive` (hover → orange lines + crosses), `href` |
| `SectionTitle` | `components/SectionTitle/` | site `.section-title` | orange caps label (or `variant="heading"` 32/600) + line + three crosses at 1/7, 3/7, 5/7 |
| `DecorLine` | `components/DecorLine/` | site `.hero-special__overlay-lines` | 1px segments + crosses with the 14px gap; white over photo |
| `LinkCard` | `components/LinkCard/` | site `.footer-card` | 24px title, ↗ top-right, image bottom-right radius 24 — lives inside `CrossGridItem` |
| `LangSwitch` | `components/LangSwitch/` | site header | dark “RU” square → dark dropdown (Русский / Кыргызча / English); `light` = white circle on transparent header |
| `Tag` | `components/Tag/` | site `.tab` + UI kit `Tag` | default = caps 12/500 outline pill, `active`/hover fills #222; inverted; fill chips dark/ghost/yellow/orange/soft |
| `Badge` | `components/Tag/` | UI kit `Badge` + portal statuses | norma #00948D · avariya #E22D00 · success #00A53D · error #E82D37 · info #0073FF · pending (#FFECC5) · neutral |
| `Input` | `components/Field/` | UI kit `Input` | h52, radius 12, white; `label`, `helper`, `error`, disabled |
| `Textarea` | `components/Field/` | UI kit `Input` | same anatomy, vertical resize |
| `Select` | `components/Field/` | UI kit `Dropdown` | native select styled as Input, `options`, `placeholder` |
| `Checkbox` | `components/Choice/` | site 16×16 | radius 4, orange fill + white check; `surface` = #F4F4F4 in lists |
| `Radio` | `components/Choice/` | site 16×16 | orange ring + 8px dot scaling in |
| `StatCard` | `components/StatCard/` | UI kit `Cards` | KPI tile, Lato numeral; `tone` light / yellow / dark |
| `Tabs` | `components/Tabs/` | UI kit `Tabs` | `variant` pill / underline |
| `FileUploader` | `components/FileUploader/` | UI kit `FileUploader` | grey drop area, dashed until filled |

Usage in any page:

```html
<link rel="stylesheet" href="styles.css">
<script src="react.development.js"></script><script src="react-dom.development.js"></script>
<script src="_ds_bundle.js"></script>
<script>
  const { Button, Input } = window.AllianceAltynDesignSystem_ab1ff2;
  ReactDOM.createRoot(root).render(React.createElement(Button, { variant: 'primary' }, 'Оставить заявку'));
</script>
```

## What comes from alliance-altyn.kg

- **Palette rule.** Yellow `#FCB018` = primary buttons and yellow surfaces; orange `#FF760D` = accent only (section labels, crosses, checkboxes, secondary button); `#262626` = inverted buttons / controls; `#121212` = text and dark backgrounds. No new colours.
- **Геосетка (cross grid)** is the signature device: content in cells, 40px gutters, 1px lines in the middle of gutters, “+” in 40×40 white pads on every intersection (lines stop 14px short of the cross). Grey crosses on link cards turn orange on hover; orange crosses on static fact blocks. → `CrossGrid`, `Cross`, `SectionTitle`, `DecorLine`.
- **Type character.** Onest 400 for headings with tight leading: hero 80/92%, panel titles 38/108%, card titles 24/112%; caps 12/500 for labels, tabs and text buttons. Buttons 16/400/112%.
- **Radii.** 24 (cards, images), 12 (icon buttons, mobile buttons), 16 (desktop buttons, fields), 20 (hero plate), 60 (large grey panels), 100 (pills).
- **Header.** Fixed, transparent with `blur(50px)`, white nav 14/500; yellow icon squares for search/menu, dark square for language.
- **Motion.** Every colour change `.3s`; text-button underline grows left→right; radio dot scales in.
- **Vacancy portal adaptations** (dark text on yellow, 600 headings, `#E9E9E9` lines, fixed 1240 container) are applied via token overrides (`--btn-primary-fg`, `--line`) rather than new components.

---

## Content Fundamentals

**Languages.** Primary copy is in **Russian** (Cyrillic) with occasional Kyrgyz. The brand speaks from an **"мы" (we)** perspective — institutional, confident, never casual.

**Tone.** Formal, corporate, declarative. Sentences are short and informational. Copy describes operations, facts, and timelines — e.g. `"Фонд"`, `"Производство"`, `"Карьера"`, `"Месторождение"`, `"Прием заявок"`, `"Рассмотрение предложений"`. No marketing fluff, no exclamation marks, no second-person address ("ты/вы" are avoided in hero copy).

**Casing.** Sentence case for headlines in Russian. Status labels and tags use sentence case too (`"Прием заявок"`, `"Отменен"`, `"Завершен"`).

**Emoji.** None. Never. The brand is formal and icon-driven, not emoji-driven.

**Numbers.** Numerals are a design element — displayed large in `Lato` or `Onest` for stats and KPIs (e.g. `"5"`, `"75"`, production years, output tonnage). Number styles are a first-class type category.

---

## Visual Foundations

### Colors — per §01 «Цветовая палитра» of the official guideline
- **Жёлтый `#FCB018`** — *основной* (primary) brand color
- **Оранжевый `#FF760D`** — *акцентный* (accent) only
- **Белый `#FFFFFF`**, **Чёрный `#000000`**
- Neutrals: **Тёмно-серый `#333333`**, **Серый `#646464`**, **Светло-серый `#A7A7A7`**
- Signals: **Норма `#00948D`** (teal, not green), **Авария `#E22D00`**
- **Градиент** — soft metal-to-gold (`#D4D9DE → #FFB347`), used for hero / branding surfaces

Yellow is the hero; orange is a highlight, not a fill. Never blend them with a gradient — the signature gradient uses silver→gold instead.

### Typography
- **Onest** — primary typeface (body, display, UI). Modern geometric sans with Cyrillic support. The official font file is in `fonts/`.
- **Lato** — numeric display (stats, years).

Scale is tight and rational: Display 56/36, H1 48, H2 36, H3 24, H4 20, Body 16/14. Line-heights hug (1.08 for display, 1.50 for body). Letter-spacing slightly negative on display.

### Spacing
Base unit 4px. Common rhythms: 8, 12, 16, 20, 24, 32, 40, 48, 64, 80, 120. Generous page gutters — the marketing site uses 100+ px edge padding on desktop.

### Backgrounds
- Full-bleed photography (gold bars, mining equipment, landscapes) dominates hero sections.
- Solid light yellow `#FFE2A7` panels frame grouped content.
- Full black sections for "Fond" and statistics.
- No gradient backgrounds. No repeating patterns. No hand-drawn illustrations.

### Borders & Radii
Radii are opinionated: **cards `20–30px`**, **sections `40–50px`**, **pills `999px`**, **buttons `pill`**, **small chips `20px`**. Borders are thin (1px) and rare — brand prefers filled surfaces over outlined ones.

### Shadows
Minimal. Flat-but-warm aesthetic. Use only `shadow-sm` / `shadow-md` for floating cards and modals; the brand does not rely on elevation to separate layers — it uses color blocks.

### Animation
- Transitions are short (150–250ms) and eased with `cubic-bezier(0.4, 0, 0.2, 1)`.
- Hovers shift to a darker or adjacent shade (primary → 700 tone), never opacity.
- Press states slightly darken; no scale-shrink.
- No bounces, no springs, no playful motion. Brand is institutional.

### Imagery
- **Warm, saturated.** Gold tones, industrial orange, high-contrast.
- Real photography of mining operations, people, landscapes.
- Never desaturated / b&w. Never stock-illustration.
- Often full-bleed with text overlaid in white over a subtle dark gradient (the "protection gradient").

### Transparency & Blur
Used for the **sticky header over photography** (10% black blur) and for **widgets over imagery** (1–4% black blur). Never used frivolously — always to maintain contrast over varied backgrounds.

### Layout
- Fixed headers with mix-blend-mode-like transparency over hero imagery.
- Generous vertical rhythm between sections (80–120px).
- Cards snap to grid; section widths max ~1440.
- Mobile: 375/390 design width; scale shrinks but spatial rhythm is preserved.

### Hover / Press
- **Hover:** darker adjacent shade (`--btn-primary-hover: #333333`) or orange→orange-600.
- **Press:** one step darker still (`#000000` or orange-700).
- **Disabled:** light gray `#EAEAEA` fill with `#B2B2B2` text/icon.

### Cards
- Rounded `20–30px`, filled white or light gray or light yellow.
- No borders usually; if a border, `1px solid #EAEAEA`.
- No drop shadows on content cards; flat.
- Widget-style cards (stats, CTAs) may have an orange or yellow fill.

---

## Iconography

**Approach:** custom-drawn monoline SVGs at 16px and 20px grids, with stroke weight ~1px. Icons are **stroke-based, never filled**, except for the download/caret chevrons. All icons sit in a square frame (16×16, 20×20) with the glyph centered and ~4px padding. Icon color is inherited from parent text (`currentColor`).

- The core set: `arrow`, `arrow right`, `close`, `download`, plus decorative "plus" marks and logo glyph.
- **No icon font** is used. All icons are inline SVG.
- **No emoji.** Unicode glyphs are not used as icons.
- For broader coverage in UI kits, we substitute **Lucide** (`https://unpkg.com/lucide-static`) as the closest-match stroke-monoline family.

**Logo:** official vector files only — `assets/logo-color-black.svg`, `logo-color-white.svg`, `logo-mono-black.svg`, `logo-mono-white.svg`, plus `favicon-color/gradient/mono-black/mono-white.svg`. Never redraw or recolour; on yellow use the mono-black file.

---

## UI Kits

| Product | Path | Status |
|---|---|---|
| Marketing website (desktop) | `ui_kits/website/index.html` | Click-through recreation of hero, production, fund, and careers sections |

---

## How to use this system

1. Link `styles.css` in your HTML `<head>` (it pulls in the corporate tokens).
2. Use semantic CSS vars (`--fg-primary`, `--bg-surface-1`, `--corp-orange`, etc.) — avoid raw hex.
3. Use the `.aa-*` typography utilities or `h1–h4` directly.
4. Load `_ds_bundle.js` after React and mount components from `window.AllianceAltynDesignSystem_ab1ff2` (see Components).
5. Copy logos/images from `assets/`, never redraw.
6. For layout patterns, reference `ui_kits/website/` — it's the canonical interpretation.
