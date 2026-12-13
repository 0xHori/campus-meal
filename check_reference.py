"""Check the real CSV adapter against the standalone HTTP reference, without publishing."""
import storage

def probe():
    expected=storage.load(storage.ROOT/'dishes.csv')
    actual=storage.load(storage.ROOT/'lookup-demo.csv')
    if actual!=expected:
        raise SystemExit('Ответ справочника не совпал с эталоном. Проверьте reference.py и REF_URL.')
    item=actual[0]
    print(f"{item['name']} — {item['kcal']} ккал, Б {item['protein']} г, Ж {item['fat']} г, У {item['carbs']} г. Каталог БД не изменён.")

if __name__=='__main__':
    probe()
