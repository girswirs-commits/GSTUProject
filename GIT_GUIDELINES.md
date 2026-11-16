# Правила работы с Git - GSTUProject

Репозиторий: https://github.com/girswirs-commits/GSTUProject
Структура: один репозиторий, код бэкенда - в папке `Back/`, фронтенда - в `front/PROJEKT_FRONT_ani_final/`.

---

## Формат коммитов (Conventional Commits)

```
<тип>(<область>): <краткое описание на русском, в повелительном наклонении>
```

**Типы:**
- `feat` - новая функция
- `fix` - исправление бага
- `docs` - только документация (README, комментарии)
- `style` - форматирование, отступы - без изменения логики
- `refactor` - переработка кода без изменения поведения
- `test` - добавление/правка тестов
- `chore` - рутина: зависимости, конфиги, настройка проекта

**Область** - `back` или `front`, плюс при желании конкретный модуль: `back(bookings)`, `front(catalog)`.

**Примеры:**
```
feat(back): добавить проверку пересечения дат при бронировании
fix(back): исправить редирект после логина через Keycloak
feat(front): шаблон личного кабинета с фильтром броней
docs: обновить README с инструкцией по запуску
chore: настроить requirements.txt
```

---

## Ветки

- `main` - стабильная ветка, изменения вносятся через Pull Request после проверки общего стенда.
- Рабочие ветки: `<тип>/<краткое-описание>`:
  - `feature/booking-overlap-check`
  - `fix/keycloak-token-refresh`
  - `docs/update-readme`

Одна ветка - одна задача. После мерджа PR в `main` - ветку удалить.

---

## Pull Request

- Название PR = суть изменения, тело - что сделано и зачем (`Closes #НОМЕР`, если привязано к issue).
- Перед мерджем - самопроверка (`git diff`), желательно ревью от другого участника.
- Для интеграционных веток используем Rebase and merge: рабочие коммиты сохраняют авторов, отдельный merge-коммит не создаётся. PR остаётся доступен в GitHub. Squash объединяет авторство в один коммит, поэтому не подходит, когда необходимо сохранить авторов отдельных работ.

---

## Шпаргалка основных команд

**Клонирование:**
```bash
git clone https://github.com/girswirs-commits/GSTUProject.git
cd GSTUProject
```

**Новая задача:**
```bash
git checkout main
git pull
git checkout -b feature/моя-задача
```

**Коммит только своей части (back или front отдельно):**
```bash
git add Back/      # или front/PROJEKT_FRONT_ani_final/
git commit -m "feat(back): ..."
git push -u origin feature/моя-задача
```

**Подтянуть чужие изменения:**
```bash
git checkout main
git pull
```

**Посмотреть, что изменилось перед коммитом:**
```bash
git status
git diff
```

**Удалить ветку после мерджа:**
```bash
git branch -d feature/моя-задача
git push origin --delete feature/моя-задача
```
