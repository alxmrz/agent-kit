# openspec-config Specification

## Purpose

Defines how the kit extends the project's `openspec/config.yaml` with the artifact rules and
operation guidance it ships, while leaving every value the project already set untouched.

## Requirements

### Requirement: Дополнение конфига отсутствующими блоками

При наличии `openspec/config.yaml` установка SHALL дописывать только отсутствующие
верхнеуровневые блоки `schema`, `context`, `rules` и `operations`. Существующие блоки MUST NOT
переписываться, а их порядок, комментарии и отступы MUST сохраняться.

#### Scenario: Только `schema`
- **WHEN** в конфиге есть только `schema: alxmrz_spec_schema`
- **THEN** после установки в нём появляются `context`, `rules` и `operations`, а `schema` остаётся первой строкой

#### Scenario: Блок уже есть
- **WHEN** в конфиге уже есть блок `context: |` со своим текстом
- **THEN** текст проекта не меняется и не дополняется

### Requirement: Дополнение подразделов rules и operations

Если блок `rules` или `operations` существует, установка SHALL дописывать в него только
отсутствующие подразделы (`rules.proposal`, `rules.specs`, `rules.design`, `rules.tasks`,
`operations.apply`, `operations.archive`), сохраняя чужие подразделы дословно.

#### Scenario: Своё правило proposal
- **WHEN** в конфиге есть `rules.proposal` с правилом проекта
- **THEN** это правило остаётся, а `specs`, `design` и `tasks` дописываются после него

#### Scenario: Отступ проекта
- **WHEN** существующий блок `rules` использует отступ 4 пробела
- **THEN** дописанные подразделы используют тот же отступ

### Requirement: `schema` не перезаписывается

Существующее значение `schema:` SHALL оставаться прежним при любом значении, включая
`spec-driven`. Установка SHALL печатать подсказку с готовой строкой для перехода на схему kit-а.

#### Scenario: Дефолтная схема
- **WHEN** в конфиге стоит `schema: spec-driven`
- **THEN** значение остаётся `spec-driven`, а в выводе есть `schema: alxmrz_spec_schema` как предложение

#### Scenario: Своя схема
- **WHEN** в конфиге стоит `schema: mvp`
- **THEN** значение остаётся `mvp`

### Requirement: Кодировка и форматирование конфига

Установка SHALL сохранять CRLF, отступы и порядок блоков существующего файла. Если дописывать
нечего, файл MUST NOT перезаписываться.

#### Scenario: CRLF
- **WHEN** конфиг использует CRLF
- **THEN** после установки все строки файла по-прежнему с CRLF

#### Scenario: Повторный запуск
- **WHEN** установка запускается повторно без изменений в kit-е
- **THEN** `openspec/config.yaml` побайтово прежний

### Requirement: Неподдержанная структура

Если блок нельзя дополнить построчно (`rules: {}`, `rules: []`, встроенная структура),
установка MUST NOT менять этот блок и SHALL напечатать предупреждение. Остальные блоки
дописываются, установка завершается успешно.

#### Scenario: Пустой `rules: {}`
- **WHEN** в конфиге стоит `rules: {}`
- **THEN** блок остаётся прежним, печатается предупреждение, остальные блоки дописываются

#### Scenario: Верхний уровень — список
- **WHEN** `openspec/config.yaml` содержит список (`- a`) вместо отображения
- **THEN** файл не изменяется, печатается предупреждение о ручном дополнении

#### Scenario: Файл не читается
- **WHEN** `openspec/config.yaml` нельзя прочитать как UTF-8
- **THEN** файл не изменяется, печатается предупреждение

### Requirement: Создание и отсутствие конфига

Если `openspec/` есть, а `openspec/config.yaml` нет, установка SHALL создать его из шаблона kit-а
с `schema: alxmrz_spec_schema`. Без каталога `openspec/` конфиг MUST NOT создаваться.

#### Scenario: Конфига нет
- **WHEN** установка проходит в проект с `openspec/` без конфига
- **THEN** конфиг создан и содержит `schema`, `context`, `rules` и `operations`

#### Scenario: `openspec/` нет
- **WHEN** каталога `openspec/` в проекте нет
- **THEN** `openspec/config.yaml` не создаётся

### Requirement: Симлинк вместо конфига

Если `openspec/config.yaml` — симлинк, установка MUST NOT писать по нему и MUST NOT
разыменовывать ссылку. Установка остальных файлов SHALL завершаться успешно.

#### Scenario: Симлинк
- **WHEN** `openspec/config.yaml` — симлинк на файл вне проекта
- **THEN** файл по ссылке не изменяется, установка печатает пропуск и завершается успешно
