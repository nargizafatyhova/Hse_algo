# Бинарные деревья

| Задача | Код | Проверки |
|---|---|---|
| [Вставка и шесть обходов](tree_traversal/) | [BinarySearchTree](tree_traversal/main.py) | [9 тестов](tree_traversal/test_main.py) |
| [Проверка BST](validate_bst/) | [is_valid_bst](validate_bst/main.py) | [7 тестов](validate_bst/test_main.py) |
| [Проверка баланса](balanced_binary_tree/) | [is_balanced](balanced_binary_tree/main.py) | [6 тестов](balanced_binary_tree/test_main.py) |

Из каталога `Binary_Tree` можно запустить каждый набор отдельно. Нужна только стандартная библиотека Python 3.

```sh
python3 -m unittest discover -s tree_traversal
python3 -m unittest discover -s validate_bst
python3 -m unittest discover -s balanced_binary_tree
```
