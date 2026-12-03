from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pilot_feedback import Feedback
from security import make_hash
from streamlit.testing.v1 import AppTest

HASH = make_hash("test-only-password")
USERS = {name: {"role": role, "password_hash": HASH} for name, role in (
    ("learner-a", "student"), ("learner-b", "student"), ("educator", "admin"),
)}
WORKSPACE = "Pilot · Eğitici geri bildirimi"


class PilotTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name, "feedback.sqlite3")

    def store(self, name, role="student"):
        return Feedback(self.path, {"username": name, "role": role})

    def login(self, user, pilot=True):
        app = AppTest.from_file("student_app.py", default_timeout=20)
        app.secrets["users"] = USERS
        app.secrets["pilot_feedback"] = {"enabled": pilot, "db_path": str(self.path)}
        app.run()
        app.text_input[0].set_value(user)
        app.text_input[1].set_value("test-only-password")
        app.button[0].click().run()
        if pilot:
            app.radio(key="workspace_mode").set_value(WORKSPACE).run()
        self.assertFalse(app.exception)
        return app

    def click(self, app, label):
        matches = [button for button in app.button if button.label == label]
        self.assertEqual(len(matches), 1, label)
        matches[0].click().run()
        self.assertFalse(app.exception)

    def test_streamlit_round_trip_separate_sessions(self):
        a = self.login("learner-a")
        self.assertTrue(a.get("plotly_chart"))
        a.text_area[0].set_value("Düzenli, 60/dk.")
        self.click(a, "Eğiticiye gönder")
        self.assertIn("Eğitici yanıtı bekleniyor.", [v.value for v in a.info])
        teacher = self.login("educator")
        self.assertIn("Düzenli, 60/dk.", [v.value for v in teacher.text])
        teacher.text_area[0].set_value("Doğru. RR aralığı 1 saniye.")
        self.click(teacher, "Yanıtı gönder")
        self.click(a, "Geri bildirimi kontrol et")
        self.assertIn("Doğru. RR aralığı 1 saniye.", [v.value for v in a.text])
        reopened = self.login("learner-a")
        self.assertIn("Doğru. RR aralığı 1 saniye.", [v.value for v in reopened.text])
        other = self.login("learner-b")
        self.assertNotIn("Doğru. RR aralığı 1 saniye.", [v.value for v in other.text])
        self.assertNotIn("Düzenli, 60/dk.", [v.value for v in other.text])

    def test_feature_off_hides_workspace(self):
        a = self.login("learner-a", pilot=False)
        self.assertNotIn(WORKSPACE, a.radio(key="workspace_mode").options)
        self.assertFalse(self.path.exists())

    def test_fifteen_simultaneous_students_and_duplicate_send(self):
        def act(i):
            user = self.store(f"test-student-{i}")
            return user.submit(f"Sentetik yorum {i}"), user.submit("ikinci gönderim")

        with ThreadPoolExecutor(max_workers=15) as pool:
            results = list(pool.map(act, range(15)))
        self.assertEqual(results, [(True, False)] * 15)
        rows = self.store("educator", "admin").for_teacher()
        self.assertEqual({row["observation"] for row in rows}, {f"Sentetik yorum {i}" for i in range(15)})

    def test_single_reply_and_not_overwritten(self):
        student = self.store("learner-a")
        student.submit("yorum")
        teacher = self.store("educator", "admin")
        self.assertTrue(teacher.reply(student.mine()["id"], "ilk yanıt"))
        self.assertFalse(teacher.reply(student.mine()["id"], "ikinci yanıt"))
        self.assertEqual(self.store("learner-a").mine()["feedback"], "ilk yanıt")
        self.assertIsNone(self.store("learner-b").mine())

    def test_roles_only(self):
        student = self.store("learner-a")
        with self.assertRaises(PermissionError):
            student.for_teacher()
        with self.assertRaises(PermissionError):
            self.store("educator", "admin").mine()
        with self.assertRaises(PermissionError):
            self.store("resident", "resident")

    def test_text_limits(self):
        for text in ("    ", "x" * 1001):
            with self.assertRaises(ValueError):
                self.store("learner-a").submit(text)
        self.assertIsNone(self.store("learner-a").mine())
