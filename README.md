> [!IMPORTANT]
> **18 декабря 2026 · Разработка классической GtaUmerla завершена.**
>
> Версия [0.8.1](https://github.com/TechNoLimitDEV/GtaUmerla/releases/tag/v0.8.1) завершает эту линейку. Исходный код и прежние сборки останутся доступны.
> Дальнейшая работа идёт в отдельной ветке [GTAPROECTOR](https://github.com/TechNoLimitDEV/GtaUmerla/tree/GTAPROECTOR). В фокусе версии 0.1.0 — вывод изображения с карты захвата или из Streamlabs, генерация кадров и эффекты ReShade. Новый проект устанавливается отдельно.

<div align="center">

# GtaUmerla

**Захват HDMI с PS5 и обработка видео на Windows x64**

[![Windows x64](https://img.shields.io/github/v/release/TechNoLimitDEV/GtaUmerla?label=Windows%20x64&color=ff9759&style=for-the-badge)](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest)
[![Windows build](https://img.shields.io/github/actions/workflow/status/TechNoLimitDEV/GtaUmerla/build-windows.yml?branch=main&label=Windows%20build&style=for-the-badge)](https://github.com/TechNoLimitDEV/GtaUmerla/actions)

**[Скачать лаунчер](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla-Launcher.exe)**　·　[Portable ZIP](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla-Portable.zip)　·　[Установщик EXE](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla.exe)

[Быстрый старт](#быстрый-старт)　·　[Если нет изображения](#если-на-ноутбуке-чёрный-экран)　·　[English](#english)　·　[Сообщить об ошибке](https://github.com/TechNoLimitDEV/GtaUmerla/issues)

</div>

## Что нового в GtaUmerla 0.8.1

**18 декабря 2026** · [Релиз и контрольные суммы](https://github.com/TechNoLimitDEV/GtaUmerla/releases/tag/v0.8.1) · [История версий](CHANGELOG.md)

В версии **0.8.1** лаунчер, стартовый экран, панель просмотра и окно RTX получили единое название **GtaUmerla**. Настройки предыдущей установки сохраняются. В сборку входят все изменения версии 0.8.0.

| Что изменилось | Как это использовать |
| --- | --- |
| **Захват HDMI** | «Авто» принимает согласованный HD-формат, даже если он отличается от запрошенного. Для карты с нестандартным разрешением или частотой выберите **Как у карты**. |
| **Вывод изображения** | Превью появляется с первым пригодным кадром. При затемнениях и загрузочных экранах соединение остаётся открытым. Исправлена обработка RGB-строк с выравниванием и потоков YUY2, NV12 и MJPEG. |
| **Интерфейс** | Откройте файл, демо или захват на стартовом экране. Справа сворачивайте разделы обработки. Под видео сравнивайте оригинал и результат в режиме **A/B**. |
| **DLSS FG + Reflex · экспериментально** | В разделе **Кадры** выберите 2×, 3× или 4× и откройте окно RTX. В комплекте NVIDIA Streamline 2.14.1 и отключённый по умолчанию MFG-Unlocker 1.7.3. Поддержку проверяет драйвер. |
| **Lossless Scaling** | Настройки перенесены в **Кадры**. Нажмите **F10**, чтобы открыть чистое окно, затем активируйте LSFG в приложении Lossless Scaling. |

![GtaUmerla 0.8.1 — превью HDMI, видеоэффекты и мониторинг](assets/GtaUmerla-workspace.png)

## Какую версию скачать

| Файл для Windows x64 | Назначение |
| --- | --- |
| [GtaUmerla-Launcher.exe](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla-Launcher.exe) | Установка и восстановление. Выберите папку, лаунчер загрузит архив и сверит SHA-256. Для обновления скачайте лаунчер новой версии. |
| [GtaUmerla-Portable.zip](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla-Portable.zip) | Без установки. Распакуйте архив целиком и запустите GtaUmerla.exe. Сохраните папку Data и файл portable.txt. |
| [GtaUmerla.exe](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla.exe) | Обычный установщик Windows с ярлыком в меню «Пуск». |

Для установки без сети положите лаунчер и ZIP **одной версии** в одну папку. Перед обновлением закройте приложение. SHA-256 всех трёх файлов указаны на [странице релиза](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest).

## Быстрый старт

1. Подключите PS5 к HDMI-входу карты захвата, а карту к компьютеру с Windows 11 x64. Для минимальной задержки выведите изображение на телевизор через HDMI passthrough.
2. Скачайте [GtaUmerla-Launcher.exe](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla-Launcher.exe). Нажмите «Выбрать папку». Для непустого каталога лаунчер предложит вложенную папку GtaUmerla. Проверьте путь, нажмите «Установить», затем «Запустить». Лаунчер запомнит ваш выбор.
3. Нажмите значок **Обновить**, выберите USB-карту **по названию** (например, USB Video или HDMI Capture), оставьте **Авто · 1080/720** и **Авто** и нажмите **Подключить**. Дождитесь LIVE. Сначала проверьте «Оригинал». Чтобы включить эффекты, нажмите «С обработкой» и выберите Clean HDR Lite или Performance. Сравните результат с оригиналом в режиме A/B.

### Если на ноутбуке чёрный экран

1. Проверьте подключение **PS5 → HDMI IN карты → USB 3.0 ноутбука**. В списке выберите карту, а не встроенную веб-камеру. После переподключения нажмите «Обновить».
2. Закройте OBS, «Камеру» и другие программы захвата. В параметрах конфиденциальности Windows проверьте разрешение для классических приложений на доступ к камере.
3. По умолчанию приложение запрашивает **1920×1080 при 60 FPS**, затем 30 FPS. Если экран остаётся пустым, выберите **Как у карты** в списке форматов и подключитесь снова. В этом режиме доступно и 640×480. Если карта работает в OBS, закройте OBS перед подключением. Проверьте «1080p30» с FFmpeg, MJPEG или YUY2. Режимы 720p доступны также вручную. Фактическое разрешение отображается в блоке «Видеовход».
4. Если карта видна, но сигнала нет, проверьте источник вне приложения в «Камере» Windows, затем закройте её. Для игровой трансляции проверьте совместимость HDMI-сигнала и HDCP. Защищённые видеосервисы не предназначены для захвата.

## Источники и оформление

![Orbit, Sunset и Boreal](assets/themes.jpg)

Выберите оформление справа вверху. «В студию» открывает панель обработки. Кнопка GtaUmerla возвращает к источникам после отключения. «Открыть видео» воспроизводит локальный видеофайл без звука.

**Карта захвата.** Закройте программы, которые используют карту. Нажмите «Обновить». Поиск использует DirectShow и Media Foundation, включая независимый опрос устройств через системный перечислитель DirectShow. При необходимости выберите «По имени» и введите точное имя устройства из OBS или Streamlabs. «Режимы карты» запрашивает у драйвера разрешения, пиксельные форматы и интервалы кадров. Частоты из диапазона драйвера могут потребовать ручной проверки. Доступность устройства и поддержка декодирования зависят от драйвера. Специализированные SDK карт не включены.

В автоматическом режиме студия пробует 1080p60/30, формат драйвера и 720p60/30. При другом согласованном формате от 1280×720 студия сохраняет видеопоток. Режим **Как у карты** открывает источник без запроса разрешения, частоты и кодека, включая SD-видео. В ручном режиме можно выбрать вход до 3840×2160 при доступном RGB24-преобразовании. Кадры для обработки уменьшаются до 1920×1080. Частоты выше 60 FPS не предлагаются.

**Демо** открывает тестовый кадр без PS5 и камеры. На вкладке **Качество** выберите Sunset, Neon Rain или Noir, измените силу эффекта и сдвиньте границу **Сравнить A/B**. Кадр пересчитывается при изменении настроек. Частота кадров для статической сцены не выводится. «Оригинал» отключает обработку.

### Рендеринг

- На Windows при запуске студия запрашивает композицию окон Qt Widgets через Direct3D 12. Виджеты рисует Qt. Для диагностики задайте `$env:GTAUMERLA_RASTER="1"` в PowerShell перед запуском.
- При обработке видео **Авто** отдаёт приоритет аппаратному WebGPU через D3D12, затем другим аппаратным адаптерам WebGPU. **WebGPU · Direct3D 12** ограничивает выбор этим API. **Обычный** использует прежний путь CUDA/CPU. Под регулятором показан реальный путь обработки видео. Наведите курсор, чтобы увидеть адаптер или причину перехода на резервный режим. После ошибки для повторной попытки смените рендерер и вернитесь к исходному.
- Базовая коррекция и 18 дополнительных эффектов выполняются одним вычислительным проходом WGSL. Эффекты включают ночное видение, псевдотепловую палитру, контурную стилизацию, CRT и разделение цветовых каналов. Сила и название входят в пользовательские пресеты. При переходе на CUDA/CPU остаётся базовая коррекция. Цвет и свечение могут отличаться.
- Порядок обработки — захват BGR, нейрофильтр при необходимости, коррекция, чтение результата в память, опциональный NIS на D3D11 или CPU, сравнение A/B, вывод Qt. Обмен данными с GPU может добавить задержку. Для замеров сравнивайте P95 на одном и том же входе. Это обработка SDR-видео, включая захват геймплея GTA VI с консоли.

### Кадры → DLSS Frame Generation + Reflex · экспериментально

1. В Windows x64 включите аппаратное планирование GPU (HAGS), обновите драйвер NVIDIA и перезагрузите ПК. Откройте видео или начните захват. Статическое демо для генерации кадров не подходит.
2. На вкладке **Кадры** выберите **2×, 3× или 4×**. Для RTX 20/30 включите **MFG-Unlocker 1.7.3**. Для RTX 40 начните с 2× без модуля. На RTX 50 сначала попробуйте штатный режим. Модуль сообщества по умолчанию выключен. Его меню открывается клавишей Backspace. Оставьте режим Follow game, чтобы управлять множителем из студии.
3. Нажмите **Открыть вывод RTX**. Отдельное окно Direct3D 12 проверяет DLSS FG и Reflex через [NVIDIA Streamline 2.14.1](https://github.com/NVIDIA-RTX/Streamline/releases/tag/v2.14.1). Если драйвер сообщает меньший предел, выберите доступный множитель и откройте окно снова. Esc закрывает вывод. При смене разрешения вывод нужно открыть заново.

Выбранное значение означает запрос. Статус окна показывает число кадров по данным Streamline за последний вызов Present. При отсутствии дополнительных кадров студия показывает ожидание. Метрики внизу относятся к самой студии. Сбой RTX оставляет доступным обычный просмотр. F10 переключает вывод на окно для Lossless Scaling.

HDMI и видеофайлы не содержат глубину сцены и векторы движения движка. Студия оценивает движение по двум кадрам, использует плоскую глубину и передаёт изображение вместе с игровым HUD. Возможны искажения текста, артефакты при перекрытиях и дополнительная задержка. Reflex работает в приложении Windows. Частота игры на консоли остаётся прежней. Работа на конкретных моделях RTX, выигрыш по задержке и сравнение качества с FSR пока не проверены.

Сборка из исходников использует команду `python tools/build_rtx.py` в x64 Native Tools Command Prompt for VS 2022. Скрипт скачивает SDK и [MFG-Unlocker](https://github.com/dashdogy/MFG-Unlocker/releases/tag/v1.7.3), сверяет SHA-256 и собирает папку `rtx`. В установщике и portable она находится в `_internal`. Игровые папки не используются. [Уведомления о лицензиях](THIRD_PARTY_NOTICES.md).

### Lossless Scaling

1. В разделе **Кадры → Lossless Scaling** укажите установленный Lossless Scaling и нажмите «Запустить LS». Выберите желаемые LSFG и масштабирование. Профиль восстанавливается после сохранения и следующего запуска студии.
2. Настройте те же параметры в самом LS. Если нужна только генерация кадров, оставьте масштабирование выключенным. При выборе LS1, FSR или NIS в разделе LS студия приостанавливает собственный NIS на время работы чистого окна.
3. Выберите «С обработкой» или «Оригинал», нажмите **F10** и примените горячую клавишу LS к окну **GtaUmerla - Clean Output**. В нём нет панелей студии, перевода и телеметрии. Окно перемещается мышью. **Esc** или **F10** в этом окне закрывает его и возвращает настройки масштаба. В режиме A/B линия сравнения остаётся частью видео.

Студия не меняет файлы настроек LS и не включает LSFG самостоятельно. Показания FPS относятся к приложению до генерации кадров. Видеопоток не изменяет игру на PS5.

Для проверки из исходников запустите `.venv\Scripts\python -m unittest discover -s tests -v`. Установите `$env:TEST_WEBGPU="1"` для проверки WGSL на доступном адаптере, в том числе программном.

## Установка на D: или другой диск

При ошибке Setup 1 скачайте **GtaUmerla-Portable.zip**, распакуйте целиком в пустую папку и запустите GtaUmerla.exe внутри неё. Сохраните portable.txt. В папке Data лежат настройки, модели и временные файлы студии. Новый лаунчер использует тот же ZIP без запуска Setup.

## Если появляется Failed to extract PIL

Закройте старый однофайловый EXE. Откройте **GtaUmerla-Launcher.exe** из свежего релиза. Для восстановления закройте студию, выберите папку установленного приложения и нажмите **Обновить / починить**. Не перемещайте EXE отдельно от _internal. Если GitHub недоступен с компьютера, перенесите оба файла одного релиза в одну папку. Лаунчер проверит SHA-256 архива **GtaUmerla-Portable.zip** перед запуском. Старые версии лаунчера привязаны к своему релизу.

## Масштабирование в 0.6.2 BETA

Выберите **Качество → NVIDIA Image Scaling**. Включится просмотр с обработкой. Сравните половины кадра в A/B, настройте резкость и сохраните PNG в выходном разрешении. «Оригинал» временно отключает эффекты и масштабирование. Параметры входа и частота захвата остаются прежними.

| Режим приложения | Масштаб | Выход при 1920 × 1080 |
| --- | --- | --- |
| Скорость | ×1,25 | 2400 × 1350 |
| Баланс | ×1,5 | 2880 × 1620 |
| Качество | ×2 | 3840 × 2160 |

Под регулятором резкости показаны выходной размер и активный алгоритм. **NIS · D3D11** использует [NVIDIA Image Scaling SDK](https://github.com/NVIDIAGameWorks/NVIDIAImageScaling/tree/35e13ba316c98eeecf16f37eae70ce88019911f6) для SDR-видео. [Лицензия MIT](NIS/LICENSE.txt). CUDA не требуется. **CPU · Bicubic** включается при недоступности NIS. Если кадры задерживаются, уменьшите коэффициент или отключите масштабирование.

[DLSS Super Resolution](https://github.com/NVIDIA-RTX/Streamline/blob/main/docs/ProgrammingGuideDLSS.md) требует глубины и векторов движения от игры. По HDMI поступает уже готовое видео. NIS обрабатывает каждый кадр отдельно и не повышает FPS игры.

## Захват и установка

**Установка.** Приложение и его библиотеки устанавливаются один раз в выбранную папку. Настройки, загруженные модели и дополнительные компоненты остаются в профиле пользователя.

**Видео.** Новый модуль DirectShow подключается к устройству через Windows, выбирает доступный режим карты и передаёт последний кадр в приложение. После DirectShow режим «Авто» проверяет доступные варианты OpenCV и FFmpeg. Для ручной проверки выберите DirectShow, DS · MJPEG, DS · YUY2 или DS · NV12. Закройте OBS и Streamlabs, чтобы освободить карту. LIVE появляется с первым пригодным кадром. В ручном режиме проверьте, что карта действительно выдаёт выбранное разрешение. В режиме «Оригинал» нейрофильтр и эффекты отключены.

**USB и NVIDIA на ноутбуках.** Захват работает без установки CUDA. Приложение проверяет NVML, CUDA Driver и затем NVIDIA SMI. Отсутствие показаний температуры или загрузки больше не исключает видеокарту из списка. Во время захвата мониторинг работает через NVML без вызовов консольных утилит.

Для ускорения отключите захват и откройте **GPU → Проверить GPU → Настроить CUDA**. При согласии установщик скачает компоненты CuPy 14 и CUDA 12 в профиль Windows. Для этого нужен интернет и несколько гигабайт свободного места. После установки выполняется проверка фильтра на GPU. Журнал установки находится в `%LOCALAPPDATA%\GtaUmerla\cuda_install.log`.

| Раздел | Что попробовать |
| --- | --- |
| **Качество** | Ползунок «Шум и детали» регулирует локальную нейросетевую коррекцию яркости. При 0% фильтр отключён. Семь пресетов меняют цвет и эффекты. |
| **Кадры** | Откройте экспериментальный вывод RTX или настройте внешнее окно для Lossless Scaling. |
| **Цвет** | Настройте палитру, резкость, экспозицию, свечение и другие эффекты. Кнопка «Снимок» сохраняет текущий кадр в PNG. |
| **HUD** | Выберите задания и субтитры, только нижнюю часть экрана или весь кадр. Символ ◆ отмечает вероятную цель задания. |
| **GPU** | Включите оверлей клавишей **F8**. Розовая линия показывает бюджет обработки. График хранит до 120 замеров. |
| **Профили** | Сохраните настройки, экспортируйте пресет, проверьте обновления. |

### Перевод английской речи по субтитрам

Включите английские субтитры в игре. В **HUD** включите Smart HUD и выберите **English**, нажмите **Скачать Argos · 196 МБ** и дождитесь проверки SHA-256. Переключатель **Локальный перевод · EN → RU** включится после загрузки. Перевод работает без интернета. Приложение читает видимый текст и не распознаёт звук. При пропусках попробуйте «Только субтитры» и увеличьте шрифт в игре.

Tesseract с английскими и русскими моделями входит в установщик. [Модель Argos EN → RU](https://community.libretranslate.com/t/new-argos-model-en-ru-and-ru-en/872/) хранится в `%LOCALAPPDATA%\GtaUmerla\translate-en_ru-1_9`. Кадры и распознанные строки обрабатываются локально. Загрузка модели, проверка релизов и необязательная установка CUDA используют интернет.

### Производительность

- **F11** открывает полноэкранный режим. **Esc** или **F11** возвращают в студию. **F8** работает в обоих режимах.
- Цель 30, 45 или 60 FPS задаёт бюджет **обработки**. Режим «Авто» использует частоту карты захвата. Отображаемый FPS относится к приложению. Обработка ограничена 1080p60.
- При перегрузке адаптивный режим снижает эффекты и с уровня L2 приостанавливает нейрофильтр. С запасом времени качество возвращается. Для слабых ПК начните с Performance и 0% нейрообработки.
- CUDA 12 для поддерживаемых NVIDIA устанавливается по желанию. CPU доступен и на AMD/Intel. Нейрофильтр и перевод работают на CPU. Генерацией кадров LSFG занимается отдельное приложение Lossless Scaling.
- Программа обрабатывает захваченное видео без изменения файлов игры и настроек PS5. Она не восстанавливает скрытую геометрию сцены. OCR и перевод могут ошибаться.

### Запуск из исходников

Чтобы проверить изменения из исходников, установите Python 3.11 x64 и выполните в папке проекта:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

### Обновления и поддержка

Начиная с 0.4.0 сборки 2 приложение проверяет GitHub Releases при запуске и каждые 15 минут. Установку запускаете вы. [Версия 0.8.0](https://github.com/TechNoLimitDEV/GtaUmerla/releases/tag/v0.8.0) доступна для отката.

[GitHub Issues](https://github.com/TechNoLimitDEV/GtaUmerla/issues) · [Telegram](https://t.me/Sokratsq). Укажите версию Windows, модель карты захвата, GPU, драйвер и шаги воспроизведения. Уберите личные данные со скриншотов.

---

## English

**[GtaUmerla 0.8.1 for Windows x64](https://github.com/TechNoLimitDEV/GtaUmerla/releases/tag/v0.8.1)** · [Launcher](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla-Launcher.exe) · [Portable ZIP](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla-Portable.zip) · [Setup](https://github.com/TechNoLimitDEV/GtaUmerla/releases/latest/download/GtaUmerla.exe)

Version 0.8.1 unifies the GtaUmerla name across all windows and retains the 0.8.0 capture fixes, collapsible controls and experimental RTX output. If the preview is blank, close other capture apps, select **Driver default** and reconnect. Active capture now stays connected through fades to black.

GtaUmerla requests Qt window composition via D3D12 on Windows. Use Demo → Quality → Neon Rain → Compare A/B without a capture card. The WebGPU path runs a single WGSL pass with 18 optional looks, then reads pixels back for optional NIS, screenshots and the Qt preview. Auto prefers hardware D3D12. If WebGPU fails, the classic CUDA/CPU pipeline keeps the base correction and skips the extra look. Set `GTAUMERLA_RASTER=1` before starting to disable the requested Qt compositor.

**Frames → DLSS Frame Generation** opens a separate D3D12 presenter for moving video. Enable HAGS, select 2×–4× and open RTX output. Reflex is automatic. The optional community MFG-Unlocker 1.7.3 targets RTX 20/30 and higher multipliers on RTX 40. Try RTX 50 without it first. Streamline checks support at runtime. Use Follow game in the Backspace menu. Esc closes the presenter. Optical flow and flat depth approximate missing engine data. Expect potential HUD artifacts and added latency. Hardware compatibility and quality have not been validated on RTX. Run `python tools/build_rtx.py` from an x64 MSVC prompt to build this optional component from source.

Use Frames → Lossless Scaling → F10 for a borderless output without studio controls. Configure and activate LSFG inside Lossless Scaling. Choosing external scaling pauses the studio upscaler until you close the output with Esc.

Select **Quality → NVIDIA Image Scaling** for D3D11 spatial upscaling with adjustable sharpness. Performance, Balanced and Quality scale each dimension by 1.25×, 1.5× and 2×. The output label identifies CPU fallback. Original bypasses scaling. HDMI capture does not provide game motion vectors or depth for DLSS.

**GtaUmerla 0.8.1** processes a PS5 HDMI capture feed on Windows 11 x64. Use the launcher to install or repair a portable copy. The standalone installer adds a Start menu shortcut. Keep the installed executable alongside its _internal directory. Auto starts with a native DirectShow capture graph and falls back to FFmpeg and OpenCV. Manual DirectShow formats include MJPEG, YUY2 and NV12. Connect the card, click **Refresh**, select the capture card by name and click **Connect**. Auto tries 1080p60/30 and accepts negotiated HD video. If the screen stays blank, choose **Driver default** to leave size, codec and frame rate untouched, including SD modes. Close OBS first. Start in Original and select Enhanced for effects. Use HDMI passthrough to a TV for the lowest input latency.

- **Quality / Color** offers seven presets and a CPU neural filter for detail and noise. Set strength to zero to bypass it. The network is trained on procedural edges and noise. Its weights and [training script](tools/train_detail.py) are included in this repository.
- **HUD** uses bundled English and Russian OCR. For offline English-to-Russian subtitles choose English and download the optional Argos model once (196 MB, SHA-256 checked). Frames and recognized text stay on your PC. Text recognition and translations may be inaccurate.
- **GPU** shows processing time for up to 120 frames. **F8** toggles telemetry. **F11** toggles fullscreen and **Esc** exits it. Adaptive quality can suspend the neural filter under sustained load. FPS describes app throughput, independent of console or LSFG frame rates.
- **Profiles** manages presets and release checks. **Frames** manages the external output. GitHub checks run at startup and every 15 minutes. Updates require manual installation.
- Processing is capped at 1080p60. Disconnect capture before using GPU → Rescan GPU → Set up CUDA. Detection tolerates missing sensors and falls back from NVML to the CUDA driver and NVIDIA SMI. Optional CUDA setup downloads several GB of components and tests GPU computation. CPU processing works without CUDA. The app does not modify the game or console. LSFG runs in Lossless Scaling.

[Report an issue](https://github.com/TechNoLimitDEV/GtaUmerla/issues) with your Windows version, capture card, GPU, driver and reproduction steps. Omit personal information.

### Capture libraries

The Windows build includes [PyAV](https://github.com/PyAV-Org/PyAV) and its [FFmpeg libraries](https://github.com/PyAV-Org/pyav-ffmpeg). See the respective projects for source and licensing.
