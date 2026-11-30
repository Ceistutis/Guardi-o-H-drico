"""Teste da tela única pela API oficial de testes do Streamlit (modo demonstração)."""
from pathlib import Path
import unittest
from streamlit.testing.v1 import AppTest
from app.core.models import Scenario


def textos(app) -> str:
    return " ".join(m.value for m in app.markdown)


def botao(app, inicio: str):
    return next(b for b in app.button if b.label.startswith(inicio))


class AppTests(unittest.TestCase):
    def test_tela_unica_cenarios_e_reinicio(self):
        app = AppTest.from_file(str(Path(__file__).parents[1] / "main.py"), default_timeout=20).run()
        self.assertEqual(list(app.exception), [])
        self.assertIn("OPERAÇÃO NORMAL", textos(app))
        self.assertIn("VAZÃO", textos(app))

        app.selectbox[0].select(Scenario.HIGH).run()
        self.assertEqual(list(app.exception), [])
        self.assertIn("ATENÇÃO · CONSUMO", textos(app))

        app.selectbox[0].select(Scenario.LEAK).run()
        self.assertEqual(list(app.exception), [])
        self.assertIn("ALERTA · VAZAMENTO", textos(app))
        self.assertTrue(botao(app, "Abrir válvula").disabled)
        source = app.session_state.source
        session_id = source.get_latest().session_id
        botao(app, "Marcar").click().run()
        self.assertEqual(list(app.exception), [])
        self.assertTrue(source.get_latest().water_detected)

        botao(app, "Pausar").click().run()
        self.assertTrue(app.session_state.demo.paused)
        botao(app, "Continuar").click().run()
        self.assertFalse(app.session_state.demo.paused)

        app.selectbox[0].select(Scenario.OFFLINE).run()
        self.assertTrue(botao(app, "Fechar válvula").disabled)

        botao(app, "Reiniciar").click().run()
        self.assertEqual(list(app.exception), [])
        self.assertNotEqual(app.session_state.source.get_latest().session_id, session_id)


if __name__ == "__main__":
    unittest.main()
