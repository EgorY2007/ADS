# Наборы данных

## Iris

150 наблюдений, 4 числовых признака (длина и ширина чашелистика и лепестка), 3 класса
по 50 объектов. Файл `iris.csv` содержит заголовок `id,sepal_length,sepal_width,petal_length,petal_width,label,source`.

Источник: Iris [Dataset] / R. A. Fisher. UCI Machine Learning Repository, 1988.
DOI 10.24432/C56C76. <https://archive.ics.uci.edu/dataset/53/iris>.

## Wine

178 вин, 13 числовых химических признаков, 3 сорта. Файл `wine.csv` содержит
`id,alcohol,malic_acid,ash,alkalinity_of_ash,magnesium,total_phenols,flavonoids,non_flavonoid_phenols,proanthocyanins,colour_intensity,hue,od_of_diluted_wines,proline,label,source`.

Источник: Wine [Dataset] / S. Aeberhard, M. Forina. UCI Machine Learning Repository,
1992. DOI 10.24432/C5PC7J. <https://archive.ics.uci.edu/dataset/109/wine>.

## SMS

Файл `texts.csv` содержит 298 коротких сообщений: 149 обычных (ham) и 149 спам (spam).

Исходный корпус SMS Spam Collection v.1 содержит 5 574 сообщения: 4 827 обычных
и 747 спам. Использована следующая воспроизводимая процедура:

1. Оставлены сообщения длиной не более 128 символов: 4 282 сообщения
   (4 119 обычных и 163 спам).
2. Внутри каждого класса удалены повторяющиеся тексты: осталось 3 892 уникальных
   обычных сообщения и 149 уникальных spam-сообщений.
3. Генератор `random.Random(34)` перемешал список каждого класса; из каждого класса
   взяты первые 149 сообщений. Поскольку уникальных коротких spam-сообщений ровно
   149, они вошли все; обычные сообщения составили выборку 149 из 3 892.
4. Тем же генератором перемешан порядок итоговых 298 строк.

Такое балансирование 50/50 задано намеренно и не отражает исходную долю спама
(13,4 %); оно удобно для сравнения мер, но ограничивает перенос выводов на
несбалансированный поток сообщений.

Источник: SMS Spam Collection [Dataset] / T. A. Almeida, J. M. G. Hidalgo,
A. Yamakami. UCI Machine Learning Repository, 2011. DOI 10.24432/C5CC84.
<https://archive.ics.uci.edu/dataset/228/sms+spam+collection>.
