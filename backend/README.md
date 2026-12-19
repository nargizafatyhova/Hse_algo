# Модерация объявлений

Python 3.12. Из backend выполните `pip install -r requirements.txt`, затем `fastapi dev`. Тесты запускаются командой `python -m pytest`.

POST /predict принимает JSON по схеме Ad из /docs. Ответ true означает нарушение (неподтверждённый продавец без фотографий). Пример запроса

```json
{"seller_id":1,"is_verified_seller":false,"item_id":2,"name":"Стол","description":"Дуб","category":1,"images_qty":0}
```

## Поиск по идентификатору

В активированном виртуальном окружении после установки requirements.txt выполните следующие команды. Драйвер psycopg2 уже установлен в бинарном варианте.

```sh
pip install --no-deps yandex-pgmigrate==1.0.13
docker compose up -d --wait
pgmigrate -d db -t latest migrate
fastapi dev
```

POST /simple_predict принимает JSON `{"item_id":1}`. Получает объявление и статус продавца одним JOIN. Для отсутствующего объявления возвращает 404, для неверных данных 400. Чтобы сменить адрес PostgreSQL, задайте DATABASE_URL и передайте ту же строку подключения в pgmigrate через -c.

Для запуска тестов достаточно установить зависимости и pgmigrate. Команда `python -m pytest` создаёт временный PostgreSQL через pgserver, применяет миграцию и откатывает данные после каждого теста.
