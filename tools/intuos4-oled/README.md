# Intuos4 OLED · Blender 0.3.1

## Когда запускать

**Один раз перед включением аддона** установите утилиту. Если она уже работает по указанному пути, оставьте свою копию. При обычной работе Blender сам запускает скрипт для обновления подписей при получении фокуса и смене профиля, а также для возврата подписей при потере фокуса или отключении аддона. Переключение кольца само по себе не перерисовывает экраны.

**Вручную** запускайте скрипт только для проверки или смены подписи при закрытых Blender и менеджере профилей. Автозагрузка, отдельный демон и ежедневный запуск не нужны. Скрипт управляет дисплеями. Назначения кнопок задаёт аддон.

## Установка на Linux Mint / Ubuntu

Установите недостающие зависимости. Команда установки пакетов требует административных прав.

```sh
sudo apt install python3-pil fontconfig fonts-dejavu-core imagemagick usbutils
```

Откройте терминал в папке с загруженным файлом `intuos4oled.py` или в `tools/intuos4-oled` клонированного проекта. Команда ниже сохраняет имеющуюся копию без изменений.

```sh
mkdir -p "$HOME/tools/intuos4-oled"
cp -n intuos4oled.py "$HOME/tools/intuos4-oled/intuos4oled.py"
/usr/bin/python3 "$HOME/tools/intuos4-oled/intuos4oled.py" --help
```

В Blender через **Install from Disk** устанавливайте только `wacom_blender_context.py`. Утилита остаётся в домашней папке.

## Проверка без sudo

Для PTK-640 проверьте доступ к файлам устройства.

```sh
ls -l /sys/bus/hid/devices/*056A:00B9*/wacom_led/
id -nG
```

Нужны запись в `button0_rawimg` … `button7_rawimg`, чтение и запись `buttons_luminance` и `status_led0_select`. При отказе в доступе настройте права только для этого устройства через udev и группу wacom. Не запускайте Blender от root. Не используйте команду `init` этой утилиты — она открывает запись всем пользователям.

Следующая команда **изменит подпись верхнего экрана на TEST**. Она не сохраняет тестовую надпись в файле синхронизации и оставляет текущую яркость.

```sh
/usr/bin/python3 ~/tools/intuos4-oled/intuos4oled.py set -b 0 -t TEST --font 'DejaVu Sans' --nosync
```

Нумерация сверху вниз от 0 до 7. Если экран тёмный, добавьте `--lum 15` для максимальной яркости всех OLED (диапазон 0–15). Чтобы заменить TEST, повторите команду с нужным текстом или откройте Blender с включённым аддоном. Старое изображение прочитать с экрана нельзя.

При ошибке шрифта проверьте `fc-match 'DejaVu Sans'`. Для отрисовки нужна команда `convert` из ImageMagick. Без `--nosync` скрипт использует по умолчанию файл `~/.intuos`.

## English quick start

Install the dependencies and copy the helper once using the commands above. Keep an existing working copy. Install only the Blender add-on through **Install from Disk**. The add-on calls the helper automatically on focus and profile changes. No daemon or startup task is needed. With Blender and the profile manager closed, the optional TEST command changes the top display without saving the label. Ensure your user has access to the tablet LED controls. Avoid the helper's permissive `init` command.

## License

[San Vu Ngoc, intuos4-oled](https://github.com/sanette/intuos4-oled/tree/5149db22d2e86c0858fc65236f90c5ce5a86d848), 2019–2023. Distributed under [GNU GPL v3](LICENSE-GPL-3.0.txt). This copy includes a font lookup patch using file paths and `fc-match`. The Blender add-on is licensed separately under MIT.
