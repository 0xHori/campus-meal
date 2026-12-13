"""Conservative consistency checks for explicit ingredients, not a recipe database."""
import re

RULES={
    'Молоко':r'\b(молок|сыр|сливк|кефир|сметан|творог|сливочн)',
    'Яйца':r'\b(яйц|яич|майонез)',
    'Соя':r'\b(соев|тофу|соя)',
    'Орехи':r'\b(орех|миндал|фундук|кешью)',
    'Арахис':r'\bарахис',
    'Глютен':r'\b(макарон|пшенич|булгур|перлов|кускус|гренк|сухари|хлеб)',
    'Сельдерей':r'\bсельдер',
    'Кунжут':r'\bкунжут',
    'Рыба':r'\b(сайда|сайды|судак|минтай|горбуш|треск|тун[еца]|рыб)',
    'Морепродукты':r'\b(кальмар|кревет|мидии|коктейль морской)',
    'Мясо':r'\b(куриц|курин|говядин|свинин|индейк|ветчин)'
}


def validate_labels(dish):
    ingredients=dish['ingredients'].lower().replace('соевое молоко','соевый напиток')
    missing=[name for name,rx in RULES.items()
             if name not in dish['tags'] and re.search(rx,ingredients)]
    if missing:
        raise ValueError('Сверьте состав и отметьте теги — '+', '.join(missing))
