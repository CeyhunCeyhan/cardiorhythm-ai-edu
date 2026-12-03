"""Single-instance pilot feedback for one synthetic exercise. No images or AI."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3

CASE = "regular60"
MAX_NOTE = 1000
_FIELDS = "id, student, observation, feedback"
_SCHEMA = """
CREATE TABLE IF NOT EXISTS pilot_submission (
    id INTEGER PRIMARY KEY,
    case_id TEXT NOT NULL CHECK (case_id = 'regular60'),
    student TEXT NOT NULL,
    observation TEXT NOT NULL CHECK (length(observation) BETWEEN 1 AND 1000),
    feedback TEXT CHECK (feedback IS NULL OR length(feedback) BETWEEN 1 AND 1000),
    UNIQUE (case_id, student)
);
"""


def _note(value):
    value = value.strip() if isinstance(value, str) else ""
    if not 1 <= len(value) <= MAX_NOTE:
        raise ValueError("Metin 1–1000 karakter arasında olmalı.")
    return value


class Feedback:
    """Use the server-authenticated identity, never a role from a form."""

    def __init__(self, path, identity):
        self.path = Path(path)
        if not self.path.is_absolute() or not self.path.parent.is_dir():
            raise ValueError("Kalıcı pilot dosya yolu yapılandırılmamış.")
        self.username = identity.get("username")
        self.role = identity.get("role")
        if not isinstance(self.username, str) or not self.username or self.role not in {"student", "admin"}:
            raise PermissionError("Bu pilot için yetki yok.")

    def _require(self, role):
        if self.role != role:
            raise PermissionError("Bu işlem için yetki yok.")

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute(_SCHEMA)
                yield db
        finally:
            db.close()

    def submit(self, text):
        self._require("student")
        with self._db() as db:
            result = db.execute(
                "INSERT INTO pilot_submission(case_id, student, observation) VALUES (?,?,?) "
                "ON CONFLICT(case_id, student) DO NOTHING",
                (CASE, self.username, _note(text)),
            )
            return result.rowcount == 1

    def mine(self):
        self._require("student")
        with self._db() as db:
            result = db.execute(
                f"SELECT {_FIELDS} FROM pilot_submission WHERE case_id=? AND student=?",
                (CASE, self.username),
            ).fetchone()
            return dict(result) if result else None

    def for_teacher(self):
        self._require("admin")
        with self._db() as db:
            rows = db.execute(
                f"SELECT {_FIELDS} FROM pilot_submission WHERE case_id=? "
                "ORDER BY feedback IS NOT NULL, id", (CASE,),
            ).fetchall()
            return [dict(row) for row in rows]

    def reply(self, submission_id, text):
        self._require("admin")
        with self._db() as db:
            result = db.execute(
                "UPDATE pilot_submission SET feedback=? WHERE case_id=? AND id=? AND feedback IS NULL",
                (_note(text), CASE, submission_id),
            )
            return result.rowcount == 1


def render_feedback(st, config, identity):
    if identity.get("role") not in {"student", "admin"}:
        st.info("Bu pilot yalnızca öğrenci ve eğitici rollerine açık.")
        return
    st.subheader("Pilot · Eğitici geri bildirimi")
    st.caption("Yalnızca sentetik eğitim EKG’si. Hasta bilgisi yazmayın. AI kullanılmaz.")
    try:
        store = Feedback(config.get("db_path", ""), identity)
        if identity["role"] == "admin":
            _teacher_screen(st, store)
        else:
            _student_screen(st, store)
    except sqlite3.Error:
        st.error("Pilot kaydına erişilemedi. Daha sonra tekrar deneyin.")
    except ValueError as err:
        st.error(str(err))


def _student_screen(st, store):
    import plotly.graph_objects as go
    from student_cases import waveform

    t, y, _, _ = waveform(CASE)
    figure = go.Figure(go.Scatter(x=t, y=y, mode="lines", line={"color": "#17324D"}))
    figure.update_layout(height=250, margin={"l": 14, "r": 14, "t": 12, "b": 26},
                         xaxis_title="Saniye", yaxis={"visible": False})
    st.plotly_chart(figure, use_container_width=True, config={"displaylogo": False})
    st.write("Atımlar düzenli mi? Yaklaşık kalp hızını ve nasıl hesapladığını yaz.")
    item = store.mine()
    if item:
        st.success("Yorumun gönderildi.")
        st.text(item["observation"])
        if item["feedback"] is None:
            st.info("Eğitici yanıtı bekleniyor.")
            st.button("Geri bildirimi kontrol et")
        else:
            st.subheader("Eğitici geri bildirimi")
            st.text(item["feedback"])
        return
    with st.form("pilot_student"):
        comment = st.text_area("EKG yorumun", max_chars=MAX_NOTE)
        sent = st.form_submit_button("Eğiticiye gönder", type="primary")
    if sent:
        store.submit(comment)
        st.rerun()


def _teacher_screen(st, store):
    st.caption("Eğitici notu: sentetik vakada RR aralığı 1 saniye, hız 60/dk.")
    rows = store.for_teacher()
    if not rows:
        st.info("Henüz öğrenci yorumu yok.")
    st.button("Listeyi yenile")
    for item in rows:
        st.text(f"Öğrenci: {item['student']}")
        st.text(item["observation"])
        if item["feedback"] is not None:
            st.text(item["feedback"])
            continue
        with st.form(f"pilot_teacher_{item['id']}"):
            comment = st.text_area("Geri bildirim", max_chars=MAX_NOTE)
            sent = st.form_submit_button("Yanıtı gönder", type="primary")
        if sent:
            store.reply(item["id"], comment)
            st.rerun()
