# openspec-schema Specification

## Purpose

Defines the project-local OpenSpec workflow schema the kit installs: which files land under
`openspec/schemas/`, how they are named and rendered, and why schemas owned by the project are
left alone.

## Requirements

### Requirement: Установка локальной схемы

Если в проекте есть каталог `openspec/`, установка SHALL ставить каталог
`openspec/schemas/alxmrz_spec_schema/` с файлом `schema.yaml` и шаблонами
`templates/proposal.md`, `templates/spec.md`, `templates/design.md`, `templates/tasks.md`.

#### Scenario: Схема и шаблоны
- **WHEN** установка проходит в проект с инициализированным `openspec/`
- **THEN** в проекте есть `openspec/schemas/alxmrz_spec_schema/schema.yaml` и четыре шаблона в `templates/`

#### Scenario: `openspec/` ещё нет
- **WHEN** каталога `openspec/` в проекте нет
- **THEN** схема не ставится, каталог не создаётся, установка печатает подсказку `openspec init` и завершается успешно

#### Scenario: Пробный запуск
- **WHEN** установка запускается с `--dry-run` в проекте с `openspec/`
- **THEN** ни схема, ни её шаблоны не записываются, но их пути есть в плане

### Requirement: Имя схемы в пространстве kit-а

Схема SHALL называться `alxmrz_spec_schema`, чтобы не совпадать с именами схем, которые проект
или `openspec` создают сами.

#### Scenario: Имя внутри файла
- **WHEN** открыт установленный `openspec/schemas/alxmrz_spec_schema/schema.yaml`
- **THEN** первая строка — `name: alxmrz_spec_schema`

#### Scenario: Схема видна CLI
- **WHEN** в проекте выполняется `openspec schemas`
- **THEN** `alxmrz_spec_schema` перечислена как проектная схема

### Requirement: Обобщённый шаблон

Шаблон схемы SHALL быть нейтральным к конкретному проекту: без имён его файлов, команд запуска
и предметной области. Форма артефактов — таблица правил `П1…Пn`, вертикальные срезы, строки
«Демо» и «Проверка», остановка на подтверждение правил — SHALL сохраняться.

#### Scenario: Нет привязки к предметной области
- **WHEN** открыт установленный шаблон схемы
- **THEN** в нём нет упоминаний конкретной игры, `npm run tests` и файлов конкретного проекта

#### Scenario: Форма владельца сохранена
- **WHEN** открыт установленный `templates/proposal.md`
- **THEN** в нём есть таблица `| # | Правило | Было → Стало |` и разделы `Процессы`, `Ломается`, `Вне рамок`

### Requirement: Чужая схема не трогается

Каталоги схем, которые kit не ставил, MUST NOT читаться, изменяться или удаляться.

#### Scenario: Своя схема рядом
- **WHEN** в проекте есть `openspec/schemas/other/schema.yaml`
- **THEN** после установки файл побайтово прежний

#### Scenario: Схема kit-а перезаписывается
- **WHEN** файл `openspec/schemas/alxmrz_spec_schema/schema.yaml` изменён вручную и установка запущена снова
- **THEN** файл снова содержит содержимое из kit-а

### Requirement: Границы записи для схемы

Установка SHALL писать схему только внутри проекта. Симлинк на месте `openspec/`,
`openspec/schemas/` или файла схемы MUST NOT разыменовываться, а установка остальных файлов
SHALL завершаться успешно.

#### Scenario: Симлинк вместо каталога схемы
- **WHEN** `openspec/schemas/alxmrz_spec_schema` — симлинк на каталог вне проекта
- **THEN** каталог по ссылке не изменяется, установка печатает предупреждение и завершается успешно

#### Scenario: Симлинк вместо файла схемы
- **WHEN** `openspec/schemas/alxmrz_spec_schema/schema.yaml` — симлинк на файл вне проекта
- **THEN** файл по ссылке не изменяется, а остальные файлы схемы и `openspec/config.yaml` обрабатываются как обычно

#### Scenario: Схема не ставится, конфиг дополняется
- **WHEN** каталог схемы — симлинк, а `openspec/config.yaml` существует
- **THEN** схема не записывается, но отсутствующие блоки конфига всё равно дописываются
