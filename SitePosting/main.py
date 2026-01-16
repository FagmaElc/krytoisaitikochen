import os
import sqlite3
import uuid
from flask import Flask, render_template, request, redirect, url_for, session, abort, flash
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import pandas as pd
from docx import Document
from io import BytesIO
from flask import send_file

# Конфигурация
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.secret_key = 'Сложная_секретная_строка_для_сессий_лучше_длинная_и_случайная'

# Создаём папку для загрузок, если её нет
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Проверка расширения файла
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.template_filter("chr_upper")
def chr_upper(index):
    return chr(ord("А") + index)

# Инициализация базы данных
def init_db():
    with sqlite3.connect("posts.db") as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            );
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS groups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            );
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS grades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                subject TEXT NOT NULL,
                grade INTEGER CHECK(grade >= 2 AND grade <= 5),
                FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
            );
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                group_id INTEGER,
                FOREIGN KEY(group_id) REFERENCES groups(id) ON DELETE CASCADE
            );
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS leaders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                number INTEGER,
                full_name TEXT,
                group_name TEXT,
                avg_last_semester REAL,
                avg_previous_semester REAL,
                bonus_points REAL,
                total_score REAL
            );
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                full_name TEXT
            );
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS tests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                user_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS test_questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                test_id INTEGER,
                question TEXT NOT NULL,
                FOREIGN KEY(test_id) REFERENCES tests(id) ON DELETE CASCADE
            );
        ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS test_options (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question_id INTEGER NOT NULL,
                option_text TEXT NOT NULL,
                is_correct INTEGER DEFAULT 0,
                FOREIGN KEY(question_id) REFERENCES test_questions(id)
            );
        ''')
        conn.execute('''
              CREATE TABLE IF NOT EXISTS matching_pairs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL,
    left_text TEXT NOT NULL,
    right_text TEXT NOT NULL,
    FOREIGN KEY (question_id) REFERENCES test_questions(id) ON DELETE CASCADE
);
      

                ''')
        conn.execute('''
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                image TEXT,
                image2 TEXT,
                image3 TEXT,
                user_id INTEGER,
                subject_id INTEGER,
                is_news INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id),
                FOREIGN KEY(subject_id) REFERENCES subjects(id)
            );
        ''')
        conn.execute('''
                    CREATE TABLE IF NOT EXISTS matching_answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL UNIQUE,
    correct_answer TEXT,
    FOREIGN KEY(question_id) REFERENCES test_questions(id) ON DELETE CASCADE
);

                ''')



        # Пример добавления колонок в posts, если нужно
        cur = conn.execute("PRAGMA table_info(posts);")
        columns = [row[1] for row in cur.fetchall()]
        if "is_news" not in columns:
            conn.execute("ALTER TABLE posts ADD COLUMN is_news INTEGER DEFAULT 0;")
        if "image2" not in columns:
            conn.execute("ALTER TABLE posts ADD COLUMN image2 TEXT;")
        if "image3" not in columns:
            conn.execute("ALTER TABLE posts ADD COLUMN image3 TEXT;")

        # Добавление дефолтных пользователей
        users = [
            ("admin", "password123", "Администратор"),
            ("ivanov", "ivanov123", "Иванов Иван Иванович"),
            ("petrova", "petrova456", "Петрова Анна Сергеевна")
        ]
        for username, password, full_name in users:
            cur = conn.execute("SELECT 1 FROM users WHERE username = ?", (username,))
            if not cur.fetchone():
                pw_hash = generate_password_hash(password)
                conn.execute(
                    "INSERT INTO users (username, password_hash, full_name) VALUES (?, ?, ?)",
                    (username, pw_hash, full_name)
                )

        # Добавление предметов
        subjects = ["Новости","Мероприятия","Математика", "Физика", "Информатика", "Химия","История","Литература",
                    "Английский","Об.и защ. род.","Обществознание","МКБ","Генетика","Ок.мед.услуг","Сан. сод. палат",
                    "ДиЛ Терапия","ДиЛ Неврология","ДиЛ Инфекция","Здоровый Человек","ДиЛ Педиатрия","Культура Речи",
                    "Латынь","Физкультура","Паталогия","Психология","Об.уход","ПМСП","Осн.бер-пр-ва","Мед.соц.реабилитация",
                    "Геникология","ДиЛ Лор","ДиЛ Стоматология","ДиЛ Хирургия","ОБЖ","История России"]
        for subj in subjects:
            cur = conn.execute("SELECT 1 FROM subjects WHERE name = ?", (subj,))
            if not cur.fetchone():
                conn.execute("INSERT INTO subjects (name) VALUES (?)", (subj,))

        conn.commit()


# Главная страница: вывод постов и форма для публикации (если авторизован)
@app.route("/", methods=["GET", "POST"])
def index():
    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        subjects = conn.execute("SELECT * FROM subjects ORDER BY name").fetchall()

    selected_subject_id = request.args.get("subject_id")

    if request.method == "POST":
        if "user_id" not in session:
            abort(403)

        title = request.form.get("title")
        content = request.form.get("content")
        image_file = request.files.get("image")

        image_path = None
        if image_file and allowed_file(image_file.filename):
            ext = image_file.filename.rsplit('.', 1)[1].lower()
            filename = f"{uuid.uuid4().hex}.{ext}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(filepath)
            image_path = os.path.join('uploads', filename).replace('\\', '/')

        with sqlite3.connect("posts.db") as conn:
            conn.execute(
                "INSERT INTO posts (title, content, image, user_id, subject_id) VALUES (?, ?, ?, ?, ?)",
                (title, content, image_path, session["user_id"], selected_subject_id)
            )
            conn.commit()

        return redirect(url_for("index"))

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        posts = conn.execute("""
            SELECT posts.*, 
                   subjects.name AS subject_name, 
                   users.full_name AS author_name
            FROM posts
            LEFT JOIN subjects ON posts.subject_id = subjects.id
            LEFT JOIN users ON posts.user_id = users.id
            WHERE posts.is_news = 1
            ORDER BY posts.created_at DESC
        """).fetchall()

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        if selected_subject_id:
            posts = conn.execute("""
                SELECT posts.*, 
                       subjects.name AS subject_name, 
                       users.full_name AS author_name
                FROM posts
                LEFT JOIN subjects ON posts.subject_id = subjects.id
                LEFT JOIN users ON posts.user_id = users.id
                WHERE posts.subject_id = ?
                ORDER BY posts.created_at DESC
            """, (selected_subject_id,)
                                 ).fetchall()
        else:
            posts = conn.execute("""
                SELECT posts.*, 
                       subjects.name AS subject_name, 
                       users.full_name AS author_name
                FROM posts
                LEFT JOIN subjects ON posts.subject_id = subjects.id
                LEFT JOIN users ON posts.user_id = users.id
                ORDER BY posts.created_at DESC
            """).fetchall()

            with sqlite3.connect("posts.db") as conn:
                cur = conn.execute("PRAGMA table_info(posts);")
                columns = [row[1] for row in cur.fetchall()]
                if "is_news" not in columns:
                    conn.execute("ALTER TABLE posts ADD COLUMN is_news INTEGER DEFAULT 0;")
                conn.commit()

    return render_template("index.html", posts=posts, subjects=subjects, selected_subject_id=selected_subject_id)


# Удаление поста (только для авторизованных)
@app.route("/delete/<int:post_id>", methods=["POST"])
def delete_post(post_id):
    if "user_id" not in session:
        abort(403)

    user_id = session["user_id"]

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        post = conn.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()

        if not post:
            abort(404)

        # Проверка: пользователь должен быть автором поста
        if post["user_id"] != user_id:
            abort(403)

        # Удаление изображений
        for key in ["image", "image2", "image3"]:
            if post[key]:
                image_path = os.path.join('static', post[key])
                if os.path.exists(image_path):
                    try:
                        os.remove(image_path)
                    except Exception:
                        pass

        conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
        conn.commit()

    return redirect(url_for("index"))

# Страница логина
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        with sqlite3.connect("posts.db") as conn:
            conn.row_factory = sqlite3.Row
            user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            flash("Успешный вход!")
            return redirect(url_for("index"))
        else:
            flash("Неверный логин или пароль")

    return render_template("login.html")

# Логаут
@app.route("/logout")
def logout():
    session.clear()
    flash("Вы вышли из аккаунта")
    return redirect(url_for("index"))

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        abort(403)

    user_id = session["user_id"]
    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        posts = conn.execute("""
            SELECT posts.*, subjects.name AS subject_name
            FROM posts
            LEFT JOIN subjects ON posts.subject_id = subjects.id
            WHERE posts.user_id = ?
            ORDER BY posts.created_at DESC
            """, (user_id,)).fetchall()

        # Добавляем запрос на получение full_name
        user = conn.execute("SELECT full_name FROM users WHERE id = ?", (user_id,)).fetchone()
        full_name = user["full_name"] if user else session.get("username")

    return render_template("dashboard.html", posts=posts, username=session.get("username"), full_name=full_name)

@app.route("/dashboard/create", methods=["GET", "POST"])
def create_post():
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        subjects = conn.execute("SELECT * FROM subjects ORDER BY name").fetchall()

    if request.method == "POST":
        title = request.form.get("title")
        content = request.form.get("content")
        subject_id = request.form.get("subject_id")
        files = request.files.getlist("images")

        image_paths = []

        for file in files[:3]:  # Ограничим до 3 изображений
            if file and allowed_file(file.filename):
                ext = file.filename.rsplit('.', 1)[1].lower()
                filename = f"{uuid.uuid4().hex}.{ext}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                image_path = os.path.join('uploads', filename).replace('\\', '/')
                image_paths.append(image_path)

        # Добавим недостающие поля как None
        while len(image_paths) < 3:
            image_paths.append(None)

        with sqlite3.connect("posts.db") as conn:
            conn.execute(
                "INSERT INTO posts (title, content, image, image2, image3, user_id, subject_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (title, content, image_paths[0], image_paths[1], image_paths[2], session["user_id"], subject_id)
            )
            conn.commit()

        return redirect(url_for("dashboard"))

    return render_template("create_post.html", subjects=subjects)

@app.route("/dashboard/createnews", methods=["GET", "POST"])
def create_news():
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        subjects = conn.execute("SELECT * FROM subjects ORDER BY name").fetchall()

    if request.method == "POST":
        title = request.form.get("title")
        content = request.form.get("content")
        subject_id = request.form.get("subject_id")
        files = request.files.getlist("images")

        image_paths = []

        for file in files[:3]:  # Ограничим до 3 изображений
            if file and allowed_file(file.filename):
                ext = file.filename.rsplit('.', 1)[1].lower()
                filename = f"{uuid.uuid4().hex}.{ext}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                image_path = os.path.join('uploads', filename).replace('\\', '/')
                image_paths.append(image_path)

        # Добавим недостающие поля как None
        while len(image_paths) < 3:
            image_paths.append(None)

        with sqlite3.connect("posts.db") as conn:
            conn.execute(
                "INSERT INTO posts (title, content, image, image2, image3, user_id, subject_id, is_news) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (title, content, image_paths[0], image_paths[1], image_paths[2], session["user_id"], subject_id, 1)
            )
            conn.commit()

        return redirect(url_for("dashboard"))

    return render_template("create_news.html", subjects=subjects)

@app.route("/dashboard/edit/<int:post_id>", methods=["GET", "POST"])
def edit_post(post_id):
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        post = conn.execute("SELECT * FROM posts WHERE id = ? AND user_id = ?", (post_id, session["user_id"])).fetchone()
        if not post:
            abort(404)

    if request.method == "POST":
        title = request.form.get("title")
        content = request.form.get("content")
        image_file = request.files.get("image")

        image_path = post["image"]

        if image_file and allowed_file(image_file.filename):
            # Удаляем старую картинку, если есть
            if image_path:
                try:
                    os.remove(os.path.join('static', image_path))
                except Exception:
                    pass

            ext = image_file.filename.rsplit('.', 1)[1].lower()
            filename = f"{uuid.uuid4().hex}.{ext}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(filepath)
            image_path = os.path.join('uploads', filename).replace('\\', '/')

        with sqlite3.connect("posts.db") as conn:
            conn.execute(
                "UPDATE posts SET title = ?, content = ?, image = ? WHERE id = ? AND user_id = ?",
                (title, content, image_path, post_id, session["user_id"])
            )
            conn.commit()

        return redirect(url_for("dashboard"))

    return render_template("edit_post.html", post=post)

@app.route("/grading_system", methods=["GET", "POST"])
def grading_system():
    result = None

    if request.method == "POST":
        try:
            count_5 = int(request.form.get("count_5", 0))
            count_4 = int(request.form.get("count_4", 0))
            count_3 = int(request.form.get("count_3", 0))
            count_2 = int(request.form.get("count_2", 0))

            total = count_5 + count_4 + count_3 + count_2
            if total == 0:
                raise ValueError("Общее количество оценок не может быть ноль")

            avg = (5 * count_5 + 4 * count_4 + 3 * count_3 + 2 * count_2) / total
            success = ((count_5 + count_4 + count_3) / total) * 100
            quality = ((count_5 + count_4) / total) * 100

            result = {
                "total": total,
                "average": round(avg, 2),
                "success": round(success, 2),
                "quality": round(quality, 2)
            }
        except Exception as e:
            flash(f"Ошибка: {e}", "error")

    return render_template("grading_system.html", result=result)
@app.route("/upload_leaders", methods=["GET", "POST"])
def upload_leaders():
    if "user_id" not in session:
        abort(403)

    if request.method == "POST":
        file = request.files.get("file")
        if not file:
            flash("Файл не выбран", "error")
            return redirect(request.url)

        filename = secure_filename(file.filename)
        if not filename.endswith(('.xlsx', '.xls')):
            flash("Только Excel файлы допустимы", "error")
            return redirect(request.url)

        try:
            df = pd.read_excel(file)

            required_columns = [
                "№", "Фамилия Имя Отчество", "Группа",
                "Средний Бал за Прошлый семестр",
                "Средний Бал за Предыдущий семестр",
                "Дополнительные Балы", "Общий результат"
            ]
            if not all(col in df.columns for col in required_columns):
                flash("Excel файл не содержит все необходимые столбцы", "error")
                return redirect(request.url)

            with sqlite3.connect("posts.db") as conn:
                conn.execute("DELETE FROM leaders")  # Очистим старые данные
                for _, row in df.iterrows():
                    conn.execute("""
                        INSERT INTO leaders (number, full_name, group_name, avg_last_semester, avg_previous_semester, bonus_points, total_score)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        row["№"],
                        row["Фамилия Имя Отчество"],
                        row["Группа"],
                        row["Средний Бал за Прошлый семестр"],
                        row["Средний Бал за Предыдущий семестр"],
                        row["Дополнительные Балы"],
                        row["Общий результат"]
                    ))
                conn.commit()

            flash("Данные успешно загружены!", "success")
            return redirect(url_for("top_students"))
        except Exception as e:
            flash(f"Ошибка обработки файла: {e}", "error")

    return render_template("upload_leaders.html")
@app.route("/top_students")
def top_students():
    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        students = conn.execute("""
            SELECT * FROM leaders
            ORDER BY total_score DESC
            LIMIT 30
        """).fetchall()

    return render_template("top_students.html", students=students)

@app.route("/dashboard/groups", methods=["GET", "POST"])
def manage_groups():
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        if request.method == "POST":
            group_name = request.form.get("group_name")
            if group_name:
                conn.execute("INSERT INTO groups (name) VALUES (?)", (group_name,))
                conn.commit()
                flash("Группа добавлена!")

        groups = conn.execute("SELECT * FROM groups").fetchall()

    return render_template("groups.html", groups=groups)
@app.route("/dashboard/group/<int:group_id>", methods=["GET", "POST"])
def manage_group(group_id):
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row

        if request.method == "POST":
            if "add_student" in request.form:
                full_name = request.form.get("full_name")
                conn.execute("INSERT INTO students (full_name, group_id) VALUES (?, ?)", (full_name, group_id))
                conn.commit()
                flash("Студент добавлен")

            elif "delete_student" in request.form:
                student_id = request.form.get("student_id")
                conn.execute("DELETE FROM students WHERE id = ?", (student_id,))
                conn.execute("DELETE FROM grades WHERE student_id = ?", (student_id,))
                conn.commit()
                flash("Студент удален")

        group = conn.execute("SELECT * FROM groups WHERE id = ?", (group_id,)).fetchone()
        students = conn.execute("SELECT * FROM students WHERE group_id = ?", (group_id,)).fetchall()
        grades = conn.execute("SELECT * FROM grades WHERE student_id IN (SELECT id FROM students WHERE group_id = ?)", (group_id,)).fetchall()

    return render_template("group_detail.html", group=group, students=students, grades=grades)
@app.route("/dashboard/group/<int:group_id>/save_grades", methods=["POST"])
def save_grades(group_id):
    if "user_id" not in session:
        abort(403)

    data = request.form
    with sqlite3.connect("posts.db") as conn:
        for key, value in data.items():
            if key.startswith("grade_"):
                _, student_id, subject = key.split("_", 2)
                student_id = int(student_id)
                grade = int(value) if value else None
                if grade:
                    conn.execute("""
                        INSERT OR REPLACE INTO grades (student_id, subject, grade)
                        VALUES (?, ?, ?)
                    """, (student_id, subject, grade))
        conn.commit()

    flash("Оценки сохранены")
    return redirect(url_for("manage_group", group_id=group_id))
@app.route("/dashboard/subjects", methods=["GET", "POST"])
def manage_subjects():
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        if request.method == "POST":
            subject_name = request.form.get("subject_name")
            if subject_name:
                try:
                    conn.execute("INSERT INTO subjects (name) VALUES (?)", (subject_name,))
                    conn.commit()
                    flash("Предмет добавлен!", "success")
                except sqlite3.IntegrityError:
                    flash("Такой предмет уже существует.", "error")

        subjects = conn.execute("SELECT * FROM subjects ORDER BY name").fetchall()

    return render_template("manage_subjects.html", subjects=subjects)

@app.route("/dashboard/subjects/delete/<int:subject_id>", methods=["POST"])
def delete_subject(subject_id):
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
        conn.commit()

    flash("Предмет удалён", "success")
    return redirect(url_for("manage_subjects"))
@app.route("/dashboard/students", methods=["GET", "POST"])
def manage_students():
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row

        # Добавление предмета
        if request.method == "POST" and "add_subject" in request.form:
            subject_name = request.form.get("subject_name")
            if subject_name:
                try:
                    conn.execute("INSERT INTO subjects (name) VALUES (?)", (subject_name,))
                    conn.commit()
                    flash("Предмет добавлен!", "success")
                except sqlite3.IntegrityError:
                    flash("Такой предмет уже существует.", "error")

        # Удаление предмета (если передан параметр delete_subject_id)
        delete_subject_id = request.args.get("delete_subject_id")
        if delete_subject_id:
            conn.execute("DELETE FROM subjects WHERE id = ?", (delete_subject_id,))
            conn.commit()
            flash("Предмет удален!", "success")
            return redirect(url_for("manage_students"))

        # Загружаем предметы и студентов
        subjects = conn.execute("SELECT * FROM subjects ORDER BY name").fetchall()
        students = conn.execute("SELECT * FROM students ORDER BY name").fetchall()

    return render_template("manage_students.html", subjects=subjects, students=students)
@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/specialist')
def specialist():
    return render_template('spec.html')

@app.route("/tests/delete/<int:test_id>", methods=["POST"])
def delete_test(test_id):
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.execute("DELETE FROM test_options WHERE question_id IN (SELECT id FROM test_questions WHERE test_id = ?)", (test_id,))
        conn.execute("DELETE FROM test_questions WHERE test_id = ?", (test_id,))
        conn.execute("DELETE FROM tests WHERE id = ? AND user_id = ?", (test_id, session["user_id"]))
        conn.commit()

    flash("Тест удалён", "success")
    return redirect(url_for("list_tests"))

@app.route("/tests/create", methods=["GET", "POST"])
def create_test():
    if "user_id" not in session:
        abort(403)

    if request.method == "POST":
        title = request.form.get("title")
        user_id = session["user_id"]

        with sqlite3.connect("posts.db") as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO tests (title, user_id) VALUES (?, ?)", (title, user_id))
            test_id = cursor.lastrowid

            i = 0
            while True:
                question = request.form.get(f"question_{i}")
                if not question:
                    break

                # Убираем тип, фиксируем single_choice
                qtype = "single_choice"

                cursor.execute("INSERT INTO test_questions (test_id, question, type) VALUES (?, ?, ?)",
                               (test_id, question, qtype))
                question_id = cursor.lastrowid

                options = request.form.getlist(f"option_{i}[]")
                correct_index = request.form.get(f"correct_{i}")

                for idx, opt_text in enumerate(options):
                    is_correct = 1 if correct_index is not None and int(correct_index) == idx else 0
                    cursor.execute(
                        "INSERT INTO test_options (question_id, option_text, is_correct) VALUES (?, ?, ?)",
                        (question_id, opt_text, is_correct))

                i += 1

            conn.commit()

        flash("Тест успешно создан!", "success")
        return redirect(url_for("list_tests"))

    return render_template("create_test.html")


@app.route("/tests")
def list_tests():
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row
        tests = conn.execute("SELECT * FROM tests WHERE user_id = ? ORDER BY created_at DESC", (session["user_id"],)).fetchall()

    return render_template("tests_list.html", tests=tests)


@app.route("/tests/export/<int:test_id>")
def export_test(test_id):
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row

        test = conn.execute(
            "SELECT * FROM tests WHERE id = ? AND user_id = ?",
            (test_id, session["user_id"])
        ).fetchone()
        if not test:
            abort(404)

        questions = conn.execute(
            "SELECT * FROM test_questions WHERE test_id = ?",
            (test_id,)
        ).fetchall()

    doc = Document()
    doc.add_heading(test["title"], 0)
    correct_answers = []

    for i, q in enumerate(questions, 1):
        qtype = q["type"]
        doc.add_paragraph(f"{i}. {q['question']}", style="List Number")

        if qtype == "single_choice":
            with sqlite3.connect("posts.db") as conn:
                conn.row_factory = sqlite3.Row
                options = conn.execute(
                    "SELECT option_text, is_correct FROM test_options WHERE question_id = ? ORDER BY id",
                    (q["id"],)
                ).fetchall()

            answer_letters = []
            for idx, opt in enumerate(options):
                letter = chr(ord('А') + idx)
                text = f"{letter}) {opt['option_text']}"
                doc.add_paragraph(text,)

                if opt["is_correct"]:
                    answer_letters.append(letter)

            if answer_letters:
                correct_answers.append(f"{i}) {', '.join(answer_letters)}")
            else:
                correct_answers.append(f"{i}) ---")

        else:
            # На всякий случай, если появится другой тип — просто пропускаем
            continue

    doc.add_page_break()
    doc.add_heading("Правильные ответы", level=1)
    for ans in correct_answers:
        doc.add_paragraph(ans)

    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name=f"{test['title']}.docx")



@app.route("/tests/<int:test_id>")
def view_test(test_id):
    if "user_id" not in session:
        abort(403)

    with sqlite3.connect("posts.db") as conn:
        conn.row_factory = sqlite3.Row

        test = conn.execute(
            "SELECT * FROM tests WHERE id = ? AND user_id = ?",
            (test_id, session["user_id"])
        ).fetchone()
        if not test:
            abort(404)

        questions = conn.execute(
            "SELECT * FROM test_questions WHERE test_id = ?",
            (test_id,)
        ).fetchall()

        detailed_questions = []
        for q in questions:
            options = conn.execute(
                "SELECT option_text, is_correct FROM test_options WHERE question_id = ? ORDER BY id",
                (q["id"],)
            ).fetchall()

            detailed_questions.append({
                "question": q["question"],
                "type": q["type"],
                "options": options
            })

    return render_template("test_detail.html", test=test, questions=detailed_questions)


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
