import math, re, csv, io, json, unicodedata
from flask import Flask, request, jsonify, render_template
from experiments import (KMEANS_RESTARTS, K_NEIGHBORS, SEED, FOLDS,
                         build_report, dataset_metadata)

app = Flask(__name__)

# ---------------------------------------------------------------- METADATA
META = {
    "euclidean":      {"label": "Евклидово",       "type": "Расстояние", "kinds": ["vector"],
                       "formula": "d = √Σ(aᵢ − bᵢ)²",
                       "description": "Длина прямого отрезка между концами векторов."},
    "manhattan":      {"label": "Манхэттенское",    "type": "Расстояние", "kinds": ["vector"],
                       "formula": "d = Σ|aᵢ − bᵢ|",
                       "description": "Сумма длин перемещений по координатным осям."},
    "chebyshev":      {"label": "Чебышева",         "type": "Расстояние", "kinds": ["vector"],
                       "formula": "d = max |aᵢ − bᵢ|",
                       "description": "Наибольшее различие среди координат."},
    "cosine":         {"label": "Косинусная",       "type": "Сходство",   "kinds": ["vector"],
                       "formula": "s = (a · b) / (‖a‖₂ ‖b‖₂)",
                       "description": "Показывает сходство направлений, а не длин."},
    "jaccard":        {"label": "Жаккара",          "type": "Сходство",   "kinds": ["set", "vector"],
                       "formula": "s = |A ∩ B| / |A ∪ B|",
                       "description": "Для множеств или позиций единиц в двоичных векторах."},
    "hamming":        {"label": "Хэмминга",         "type": "Расстояние", "kinds": ["text", "vector"],
                       "formula": "d = Σ [aᵢ ≠ bᵢ]",
                       "description": "Число несовпадающих позиций в последовательностях равной длины."},
    "jaro_winkler":   {"label": "Джаро–Винклера",   "type": "Сходство",   "kinds": ["text"],
                       "formula": "s = J + ℓ · 0,1 · (1 − J) при J > 0,7",
                       "description": "Совпадения в окнах и бонус за общий префикс длиной до четырёх символов."},
    "levenshtein":    {"label": "Левенштейна",      "type": "Расстояние", "kinds": ["text"],
                       "formula": "Dᵢⱼ = min(Dᵢ₋₁,ⱼ + 1; Dᵢ,ⱼ₋₁ + 1; Dᵢ₋₁,ⱼ₋₁ + [aᵢ ≠ bⱼ])",
                       "description": "Минимальное число односимвольных вставок, удалений и замен."},
}

GEOMETRIC = {"euclidean", "manhattan", "chebyshev", "cosine"}
LIMIT, DIMS, MAX_TEXT = 40, 256, 128
WS = r"[\s\u001c-\u001f]"

# ---------------------------------------------------------------- helpers
class InputError(Exception):
    pass

def trim(s: str) -> str:
    return re.sub(rf"^{WS}+|{WS}+$", "", s)

def parts(s: str):
    s = trim(s)
    return re.split(rf"{WS}+|[,;]", s) if s else []

def chars(s: str):
    # Unicode code points
    return list(s)

def numeric(raw: str) -> float:
    s = trim(raw)
    # map unicode decimal digits to ascii
    out = []
    for ch in s:
        if ch.isdecimal() and not ch.isascii():
            out.append(str(unicodedata.digit(ch)))
        else:
            out.append(ch)
    s = "".join(out)
    if re.fullmatch(r"[+-]?(inf(inity)?|nan)", s, re.I):
        if s.lower().endswith("nan"):
            return float("nan")
        return -float("inf") if s.startswith("-") else float("inf")
    if not re.fullmatch(r"[+-]?(?:[0-9](?:_?[0-9])*(?:\.(?:[0-9](?:_?[0-9])*)?)?|\.[0-9](?:_?[0-9])*)(?:[eE][+-]?[0-9](?:_?[0-9])*)?", s):
        raise InputError("Координаты должны быть числами. Десятичный знак — точка.")
    return float(s.replace("_", ""))

def fmt_num(x):
    """Format like the JS fmt() — compact, comma decimal, up to ~5 sig digits."""
    if isinstance(x, str):
        return x
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return str(x)
    if x == 0:
        return "0"
    a = abs(x)
    if a >= 1e5 or a < 1e-4:
        s = f"{x:.4e}"
        mant, exp = s.split("e")
        mant = mant.rstrip("0").rstrip(".").replace(".", ",")
        sign = "+" if int(exp) >= 0 else "-"
        return f"{mant}e{sign}{abs(int(exp)):02d}"
    # fixed
    decimals = max(0, 4 - int(math.floor(math.log10(a))))
    s = f"{x:.{decimals}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")

def length(x):
    if isinstance(x, str):
        return len(chars(x))
    if isinstance(x, set):
        return len(x)
    return len(x)

def parse(raw: str, kind: str):
    if not isinstance(raw, str):
        raise InputError("Ожидалась строка ввода.")
    if len(raw) > 6000:
        raise InputError("Одно поле ввода слишком длинное.")
    raw = unicodedata.normalize("NFC", raw)
    if kind == "text":
        if len(chars(raw)) > MAX_TEXT:
            raise InputError(f"Строка длиннее {MAX_TEXT} символов.")
        return raw
    if kind == "set":
        terms = [t for t in (trim(x) for x in re.split(r"[,;]", raw)) if t]
        if len(terms) > DIMS:
            raise InputError(f"В множестве не более {DIMS} элементов.")
        return set(terms)
    if kind != "vector":
        raise InputError("Неизвестный тип объектов.")
    p = parts(raw)
    if not (1 <= len(p) <= DIMS):
        raise InputError(f"Нужно от 1 до {DIMS} координат.")
    vals = [numeric(x) for x in p]
    for v in vals:
        if math.isnan(v) or math.isinf(v) or abs(v) > 1e9 or (v != 0 and abs(v) < 1e-100):
            raise InputError("Координаты должны быть конечными: 0 или от 10⁻¹⁰⁰ до 10⁹ по модулю.")
    return vals

def config(p):
    if not isinstance(p, dict):
        raise InputError("Ожидался JSON-объект.")
    name = p.get("metric")
    kind = p.get("kind")
    norm = p.get("norm", "none")
    if name not in META:
        raise InputError("Выберите меру.")
    if kind not in META[name]["kinds"]:
        raise InputError("Мера не определена для выбранного типа данных.")
    if norm not in ("none", "l2"):
        raise InputError("Неизвестная нормализация.")
    if norm == "l2" and (kind != "vector" or name not in GEOMETRIC):
        raise InputError("Нормализация применяется только к геометрическим мерам.")
    return name, kind, norm

def normalize(row, mode):
    if mode == "none":
        return row
    L = math.sqrt(sum(x * x for x in row))
    return [x / L for x in row] if L else list(row)

# ---------------------------------------------------------------- measures
def measure(name, a, b, trace=False):
    if name not in META:
        raise InputError("Неизвестная мера.")
    steps = []
    def add(title, info, index=None):
        if trace:
            steps.append({"title": title, "info": info, "index": index})
    def result(value, distance, affinity, note=""):
        return {"value": value, "distance": distance, "affinity": affinity, "steps": steps, "note": note}
    def dist(d):  return result(d, d, 1.0 / (1.0 + d))
    def sim(s):   return result(s, 1.0 - s, s)

    if name in GEOMETRIC:
        if not a or len(a) != len(b):
            raise InputError("Для этой меры нужны два непустых вектора одинаковой размерности.")
        if name == "cosine":
            aa = math.sqrt(sum(x * x for x in a))
            bb = math.sqrt(sum(x * x for x in b))
            add("Длины векторов", f"‖A‖₂ = {fmt_num(aa)}; ‖B‖₂ = {fmt_num(bb)}.")
            if aa == 0 or bb == 0:
                note = "Направление нулевого вектора не определено: нет ни косинуса, ни угла."
                add("Нет определённого значения", note)
                return result(None, None, None, note)
            s = max(-1.0, min(1.0, sum((x / aa) * (y / bb) for x, y in zip(a, b))))
            if trace:
                dot = 0.0
                for i, (x, y) in enumerate(zip(a, b)):
                    dot += x * y
                    add(f"Координата {i + 1}",
                        f"{fmt_num(x)} × {fmt_num(y)} = {fmt_num(x * y)}; скалярная сумма = {fmt_num(dot)}.", i)
            ang = math.degrees(math.acos(s))
            add("Косинус и угол", f"s = {fmt_num(s)}; θ = arccos(s) = {fmt_num(ang)}°.")
            return result(s, 1.0 - s, (1.0 + s) / 2.0)
        total = 0.0
        for i, (x, y) in enumerate(zip(a, b)):
            delta = abs(x - y)
            term = delta * delta if name == "euclidean" else delta
            total = max(total, term) if name == "chebyshev" else total + term
            add(f"Координата {i + 1}",
                f"Aᵢ = {fmt_num(x)}, Bᵢ = {fmt_num(y)}; вклад = {fmt_num(term)}; " +
                ("текущий максимум" if name == "chebyshev" else "накопленная сумма") +
                f" = {fmt_num(total)}.", i)
        ans = math.sqrt(total) if name == "euclidean" else total
        add("Итог", ("Квадратный корень суммы" if name == "euclidean" else "Результат прохода") + f": {fmt_num(ans)}.")
        return dist(ans)

    if name == "jaccard":
        if not isinstance(a, set):
            if len(a) != len(b) or any(x not in (0, 1) for x in a) or any(x not in (0, 1) for x in b):
                raise InputError("Для Жаккара в режиме векторов нужны равнодлинные двоичные векторы (только 0 и 1). Для слов выберите «Множества».")
            a = {i + 1 for i, x in enumerate(a) if x == 1}
            b = {i + 1 for i, x in enumerate(b) if x == 1}
        both = a & b
        union = a | b
        if trace:
            add("Пересечение", f"A ∩ B = {{{', '.join(sorted(map(str, both)))}}}; элементов: {len(both)}.")
            add("Объединение", f"A ∪ B = {{{', '.join(sorted(map(str, union)))}}}; элементов: {len(union)}.")
        if not union:
            add("Два пустых множества", "Принимаем J(∅,∅) = 1: множества равны.")
            return sim(1.0)
        s = len(both) / len(union)
        add("Доля пересечения", f"{len(both)} / {len(union)} = {fmt_num(s)}.")
        return sim(s)

    a_input, b_input = a, b
    if isinstance(a, str): a = chars(a)
    if isinstance(b, str): b = chars(b)

    if name == "hamming":
        if len(a) != len(b):
            raise InputError("Расстояние Хэмминга определено только для последовательностей одной длины.")
        d = 0
        for i, (x, y) in enumerate(zip(a, b)):
            d += int(x != y)
            add(f"Позиция {i + 1}", f"{x} {'=' if x == y else '≠'} {y}; несовпадений: {d}.", i)
        add("Итог", f"Различаются {d} из {len(a)} позиций.")
        return dist(d)

    if name == "levenshtein":
        if len(b) > len(a):
            a, b = b, a
        prev = list(range(len(b) + 1))
        if trace:
            add("Начальный ряд", "Расстояние от пустого префикса до префиксов столбцов: " + ", ".join(map(str, prev)) + ".")
        for i in range(1, len(a) + 1):
            cur = [i]
            for j in range(1, len(b) + 1):
                cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + int(a[i - 1] != b[j - 1])))
            prev = cur
            if trace:
                add(f"Префикс {i} · «{a[i - 1]}»", "Ряд динамической программы: " + ", ".join(map(str, cur)) + ".")
        add("Правый нижний элемент", f"Минимум операций = {prev[-1]}.")
        return dist(prev[-1])

    # jaro_winkler
    if a_input == b_input:
        add("Совпадение", "Строки полностью равны, в том числе если обе пустые.")
        return sim(1.0)
    if not a or not b:
        add("Пустая строка", "При одной пустой строке сходство равно 0.")
        return sim(0.0)
    win = max(0, len(a) // 2 - 1) if len(a) >= len(b) else max(0, len(b) // 2 - 1)
    win = max(0, max(len(a), len(b)) // 2 - 1)
    fa = [False] * len(a); fb = [False] * len(b)
    matches = 0
    add("Ширина окна", f"Допустимый сдвиг: ±{win} поз.")
    for i, ca in enumerate(a):
        for j in range(max(0, i - win), min(len(b), i + win + 1)):
            if not fb[j] and ca == b[j]:
                fa[i] = fb[j] = True
                matches += 1
                add(f"Совпадение «{ca}»", f"A[{i + 1}] ↔ B[{j + 1}].", i)
                break
    if not matches:
        add("Нет совпадений", "Ни одна свободная позиция в окне не совпала.")
        return sim(0.0)
    s1 = [a[i] for i in range(len(a)) if fa[i]]
    s2 = [b[j] for j in range(len(b)) if fb[j]]
    t = sum(int(s1[k] != s2[k]) for k in range(min(len(s1), len(s2)))) / 2
    J = (matches / len(a) + matches / len(b) + (matches - t) / matches) / 3
    prefix = 0
    for i in range(min(4, len(a), len(b))):
        if a[i] == b[i]:
            prefix += 1
        else:
            break
    score = J + (prefix * 0.1 * (1 - J) if J > 0.7 else 0)
    add("Сходство Джаро", f"Совпадений m = {matches}; полутранспозиций t = {fmt_num(t)}; J = {fmt_num(J)}.")
    add("Поправка за префикс", f"ℓ = {prefix}; " + ("J > 0,7, бонус применён" if J > 0.7 else "J ≤ 0,7, бонус не применяется") + f"; s = {fmt_num(score)}.")
    return sim(score)

# ---------------------------------------------------------------- pair / collection
def pair(p):
    name, kind, norm = config(p)
    a = normalize(parse(p["a"], kind), norm)
    b = normalize(parse(p["b"], kind), norm)
    r = measure(name, a, b, trace=True)
    geometry = None
    if kind == "vector" and len(a) == len(b) and len(a) in (2, 3):
        val = measure("cosine", a, b)["value"]
        geometry = {"a": a, "b": b, "degrees": None if val is None else math.degrees(math.acos(max(-1, min(1, val))))}
    return {**r, "geometry": geometry, "dim": length(a)}

# ---------------------------------------------------------------- CSV
def read_rows(text, sep):
    rows, row, value, state = [], [], "", 0
    def put_field():
        nonlocal value, state
        row.append(value); value = ""; state = 0
    def put_row():
        put_field()
        if any(trim(s) for s in row):
            rows.append(row.copy())
        row.clear()
    i = 0
    while i < len(text):
        c = text[i]
        if state == 2:
            if c == '"': state = 3
            else: value += c
            i += 1; continue
        if state == 3 and c == '"':
            value += '"'; state = 2; i += 1; continue
        if c == sep: put_field(); i += 1; continue
        if c in "\r\n":
            if c == "\r" and i + 1 < len(text) and text[i + 1] == "\n": i += 1
            put_row(); i += 1; continue
        if state == 3:
            raise InputError("Ошибка разбора CSV: ожидался разделитель после закрывающей кавычки")
        if state == 0 and c == '"': state = 2; i += 1; continue
        value += c; state = 1; i += 1
    if state == 2: raise InputError("Ошибка разбора CSV: неожиданный конец данных")
    if state != 0 or row: put_row()
    return rows

def import_csv(raw, kind):
    if not isinstance(raw, str) or not trim(raw):
        raise InputError("Добавьте непустой CSV.")
    if len(raw) > 120000:
        raise InputError("CSV должен занимать не более 120 000 символов.")
    if kind not in ("vector", "text", "set"):
        raise InputError("Неизвестный тип данных.")
    raw = re.sub(r"^\ufeff+", "", raw)
    header = re.split(r"[\r\n\v\f\u001c-\u001e\u0085\u2028\u2029]", raw, maxsplit=1)[0]
    sep = ";" if (";" in header and "," not in header) else ","
    rows = read_rows(raw, sep)
    if not rows: raise InputError("CSV пуст.")
    head = [trim(x).lower() for x in rows[0]]
    if head[0] not in ("id", "name", "имя", "объект"):
        raise InputError("Первая колонка заголовка CSV: id или имя.")
    if len(head) < 2 or any(not c for c in head) or len(set(head)) != len(head):
        raise InputError("Нужны непустые уникальные имена столбцов.")
    if kind != "vector" and len(head) != 2:
        raise InputError("Для строк/множеств нужны два столбца: id,text. Значения с запятыми заключайте в кавычки.")
    if not (2 <= len(rows) - 1 <= LIMIT):
        raise InputError(f"В CSV должно быть от 2 до {LIMIT} объектов.")
    labels = set(); out = []
    for idx, row in enumerate(rows[1:], start=2):
        line = f"Строка CSV {idx}: "
        if len(row) != len(head):
            raise InputError(line + f"ожидалось {len(head)} полей, получено {len(row)}.")
        label = trim(row[0])
        if not label or len(chars(label)) > 60 or label in labels:
            raise InputError(line + "ID должен быть непустым, уникальным и не длиннее 60 символов.")
        labels.add(label)
        value = row[1]
        if kind == "vector":
            coords = [trim(x) for x in row[1:]]
            try:
                for c in coords: numeric(c)
            except Exception:
                raise InputError(line + "нужна одна числовая координата на ячейку (точка для дроби).")
            value = " ".join(coords)
        try:
            parse(value, kind)
        except InputError as e:
            raise InputError(line + str(e))
        out.append({"label": label, "raw": value})
    return out

def collection(p):
    name, kind, norm = config(p)
    rows = import_csv(p["csv"], kind)
    n = len(rows)
    q = p.get("query", 0)
    if not isinstance(q, int) or not (0 <= q < n):
        raise InputError("Номер объекта вне коллекции.")
    data = [normalize(parse(r["raw"], kind), norm) for r in rows]
    if kind == "vector" and any(len(x) != len(data[0]) for x in data):
        raise InputError("Векторы коллекции должны иметь одинаковую размерность.")
    raw = [[None] * n for _ in range(n)]
    matrix = [[None] * n for _ in range(n)]
    missing = 0
    for i in range(n):
        for j in range(i, n):
            if name == "hamming" and length(data[i]) != length(data[j]):
                missing += 1; continue
            r = measure(name, data[i], data[j])
            raw[i][j] = raw[j][i] = r["value"]
            matrix[i][j] = matrix[j][i] = r["affinity"]
            if r["affinity"] is None: missing += 1
    sign = 1 if META[name]["type"] == "Расстояние" else -1
    order = [j for j in range(n) if j != q and raw[q][j] is not None]
    order.sort(key=lambda j: (sign * (raw[q][j] - 0), j))
    scale = {"cosine": "S = (1 + cos θ) / 2.",
             "distance": "S = 1 / (1 + d)."}.get(
        name, "S = s, исходное сходство." if sign == -1 else "S = 1 / (1 + d).")
    if name != "cosine" and sign == 1: scale = "S = 1 / (1 + d)."
    if sign == -1 and name != "cosine": scale = "S = s, исходное сходство."
    return {"rows": rows, "matrix": matrix, "raw": raw, "query": q,
            "neighbors": [{"index": j, "label": rows[j]["label"], "value": raw[q][j], "affinity": matrix[q][j]} for j in order],
            "scale": scale, "missing": missing}

# ---------------------------------------------------------------- Flask routes
@app.route("/api/config")
def api_config():
    return jsonify({
        "metrics": META,
        "order": list(META.keys()),
        "examples": EXAMPLES,
        "example_order": ["distance"] + [k for k in EXAMPLES if k != "distance"],
        "experiment": {
            "datasets": dataset_metadata(),
            "protocol": {"folds": FOLDS, "seed": SEED, "k": K_NEIGHBORS,
                         "restarts": KMEANS_RESTARTS},
            "norms": {"none": "Без нормировки", "l2": "L₂-нормировка строк",
                      "zscore": "Стандартизация (z)"},
        },
    })


@app.route("/api/experiments", methods=["GET", "POST"])
def api_experiments():
    try:
        return jsonify(build_report())
    except Exception as exc:
        app.logger.exception("Experiment failed")
        return jsonify({"error": "Не удалось выполнить эксперимент: " + str(exc)}), 500


@app.route("/api/import", methods=["POST"])
def api_import():
    try:
        d = request.get_json(force=True)
        return jsonify({"rows": import_csv(d["csv"], d["kind"])})
    except InputError as exc:
        return jsonify({"error": str(exc)}), 400
    except (KeyError, TypeError, ValueError):
        return jsonify({"error": "Некорректный запрос импорта CSV."}), 400

@app.route("/api/pair", methods=["POST"])
def api_pair():
    try:
        return jsonify(pair(request.get_json(force=True)))
    except InputError as e:
        return jsonify({"error": str(e)}), 400

@app.route("/api/matrix", methods=["POST"])
def api_matrix():
    try:
        return jsonify(collection(request.get_json(force=True)))
    except InputError as e:
        return jsonify({"error": str(e)}), 400

@app.route("/")
def index():
    return render_template("index.html")

# ---------------------------------------------------------------- examples
EXAMPLES = {
    "distance": {"label": "Расстояние · 2D (3–4–5)", "kind": "vector", "metric": "euclidean",
                 "csv": "id,x,y\nA,1,1\nB,4,5\nC,-2,1\nD,1,-1\n"},
    "plane":   {"label": "Направления · 2D", "kind": "vector", "metric": "cosine",
                "csv": "id,x,y\nA,3,1\nB,1,3\nC,-2,2\nD,-3,-1\nE,2,-1\nF,4,0\n"},
    "space":   {"label": "Направления · 3D", "kind": "vector", "metric": "cosine",
                "csv": "id,x,y,z\nA,3,1,2\nB,-1,3,2\nC,2,2,-1\nD,-2,-1,3\nE,1,-2,1\n"},
    "iris":    {"label": "Ирисы Фишера · 4D", "kind": "vector", "metric": "euclidean",
                "csv": "id,sepal_length,sepal_width,petal_length,petal_width\n"
                       "setosa #1,5.1,3.5,1.4,0.2\nsetosa #2,4.9,3.0,1.4,0.2\nsetosa #3,4.7,3.2,1.3,0.2\n"
                       "versicolor #51,7.0,3.2,4.7,1.4\nversicolor #52,6.4,3.2,4.5,1.5\nversicolor #53,6.9,3.1,4.9,1.5\n"
                       "virginica #101,6.3,3.3,6.0,2.5\nvirginica #102,5.8,2.7,5.1,1.9\nvirginica #103,7.1,3.0,5.9,2.1\n"},
    "names":   {"label": "Написание имён", "kind": "text", "metric": "jaro_winkler",
                "csv": "id,text\nИмя A,MARTHA\nИмя B,MARHTA\nИмя C,MARTA\nИмя D,MARTIN\nИмя E,MIKE\n"},
    "words":   {"label": "Правка слов", "kind": "text", "metric": "levenshtein",
                "csv": "id,text\nСлово A,кот\nСлово B,кит\nСлово C,скот\nСлово D,коты\nСлово E,китёнок\n"},
    "codes":   {"label": "Кодовые слова", "kind": "text", "metric": "hamming",
                "csv": "id,text\nA,101101\nB,100101\nC,101001\nD,011101\nE,000000\n"},
    "sets":    {"label": "Теги документов", "kind": "set", "metric": "jaccard",
                "csv": 'id,text\nТекст A,"поиск, граф, данные"\nТекст B,"граф, сети, данные"\n'
                       'Текст C,"текст, поиск"\nТекст D,"сеть, байт"\nТекст E,"данные, обучение"\n'},
    "binary":  {"label": "Двоичные признаки", "kind": "vector", "metric": "jaccard",
                "csv": "id,x1,x2,x3,x4\nA,1,0,1,1\nB,1,1,0,1\nC,0,0,1,1\nD,0,1,0,0\n"},
}

if __name__ == "__main__":
    app.run(debug=True)
