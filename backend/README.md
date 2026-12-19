# Модерация объявлений

Python 3.12. Из backend выполните `pip install -r requirements.txt`, затем `fastapi dev`. Тесты запускаются командой `python -m pytest`.

POST /predict принимает JSON по схеме Ad из /docs. Ответ true означает нарушение (неподтверждённый продавец без фотографий). Пример запроса

```json
{"seller_id":1,"is_verified_seller":false,"item_id":2,"name":"Стол","description":"Дуб","category":1,"images_qty":0}
```
